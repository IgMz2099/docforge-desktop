#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rag_indexar.py — quebra os .md em pedaços (chunks) e indexa num banco
vetorial local (ChromaDB), pra depois consultar por significado (RAG) em vez
de precisar treinar/ajustar um modelo. É a etapa "aprender a biblioteca".

Primeira vez rodando: baixa um modelo de embedding pequeno (~80MB, MiniLM,
uma vez só, fica em cache local) — precisa de internet nessa hora. Depois
disso funciona 100% offline.

Idempotente e com checkpoint: guarda quais arquivos já foram indexados em
_rag_state.json, então rodar de novo só indexa o que é novo (útil quando
você adicionar biblioteca nova).

Uso:
  python rag_indexar.py                    -> indexa a partir da pasta do projeto
  python rag_indexar.py "C:\\VAULT-BIBLIOTECAS"   -> indexa o vault inteiro
  python rag_indexar.py "C:\\uma\\biblioteca"      -> indexa uma biblioteca só

O banco fica salvo em rag_db\\ (dentro de _ferramentas). Pra reindexar do
zero, apague a pasta rag_db\\ e o arquivo _rag_state.json e rode de novo.
"""
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from _utils import escrever_json_atomico, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

try:
    import chromadb
    from chromadb.utils import embedding_functions
except ImportError:
    print("Falta instalar: pip install -r requirements-rag.txt")
    sys.exit(1)

BASE_FERRAMENTAS = Path(__file__).resolve().parent.parent
RAG_DB_DIR = BASE_FERRAMENTAS / "rag_db"
NOME_COLECAO = "biblioteca"

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios"}
RE_BIBLIOTECA_VAULT = re.compile(r"^\d+-Biblioteca", re.IGNORECASE)
RE_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
BUDGET_SEGUNDOS = 25

TAMANHO_PEDACO = 1200
SOBREPOSICAO = 150


def eh_pasta_vault(base: Path) -> bool:
    return any(p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name) for p in base.iterdir())


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            if name.lower().endswith(".md"):
                yield Path(root) / name


def coletar_arquivos(alvo: Path):
    if eh_pasta_vault(alvo):
        bibliotecas = sorted(p for p in alvo.iterdir() if p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name))
        return [(bib.name, bib, f) for bib in bibliotecas for f in _walk_podado(bib)]
    return [(alvo.name, alvo, f) for f in _walk_podado(alvo)]


def extrair_metadados(biblioteca_dir: Path, f: Path, nome_biblioteca: str, texto: str):
    rel = f.relative_to(biblioteca_dir)
    partes = rel.parts
    tema = partes[0] if len(partes) > 1 else "(raiz)"
    if tema.upper() == "MARKDOWN" or "markdown" in tema.lower():
        tema = partes[1] if len(partes) > 2 else "(raiz)"

    titulo = f.stem
    corpo = texto
    m = RE_FRONT_MATTER.match(texto)
    if m:
        corpo = texto[m.end():]
        for linha in m.group(1).splitlines():
            if linha.strip().startswith("titulo:"):
                titulo = linha.split(":", 1)[1].strip().strip('"')

    return {"biblioteca": nome_biblioteca, "tema": tema, "arquivo": f.name, "titulo": titulo}, corpo


def dividir_em_pedacos(texto: str, tamanho=TAMANHO_PEDACO, sobreposicao=SOBREPOSICAO):
    """Quebra em paragrafos primeiro, depois agrupa paragrafos ate perto do
    tamanho alvo — assim o corte cai numa quebra natural, nao no meio de uma
    frase, sempre que der."""
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
    pedacos = []
    atual = ""
    for p in paragrafos:
        if len(atual) + len(p) + 2 <= tamanho:
            atual = (atual + "\n\n" + p) if atual else p
        else:
            if atual:
                pedacos.append(atual)
            if len(p) > tamanho:
                # paragrafo gigante sozinho (comum em .md sem quebra de linha) — corta na marra
                for i in range(0, len(p), tamanho - sobreposicao):
                    pedacos.append(p[i:i + tamanho])
                atual = ""
            else:
                atual = p
    if atual:
        pedacos.append(atual)
    return pedacos


def main():
    alvo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("rag_indexar", alvo)
    print(f"Log desta rodada: {log_path}")
    RAG_DB_DIR.mkdir(exist_ok=True)
    state_path = BASE_FERRAMENTAS / "_rag_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"indexados": []}
    indexados = set(state["indexados"])

    print("Carregando modelo de embedding (primeira vez baixa ~80MB, depois fica em cache local)...")
    ef = embedding_functions.DefaultEmbeddingFunction()
    client = chromadb.PersistentClient(path=str(RAG_DB_DIR))
    colecao = client.get_or_create_collection(NOME_COLECAO, embedding_function=ef)
    print("Modelo pronto.\n")

    todos = coletar_arquivos(alvo)
    pendentes = [(bib, bib_dir, f) for bib, bib_dir, f in todos if str(f) not in indexados]
    print(f"Total: {len(todos)} arquivo(s) .md | já indexados: {len(todos) - len(pendentes)} | faltam: {len(pendentes)}")

    inicio = time.time()
    processados = 0
    total_pedacos = 0

    for bib, bib_dir, f in pendentes:
        if time.time() - inicio > BUDGET_SEGUNDOS:
            print(f"\nTempo desta chamada esgotado — rode de novo pra continuar (processei {processados} arquivo(s) agora).")
            break
        try:
            texto = f.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"  [ERRO ao ler] {f}: {e}")
            indexados.add(str(f))
            processados += 1
            continue

        meta, corpo = extrair_metadados(bib_dir, f, bib, texto)
        pedacos = dividir_em_pedacos(corpo)
        if pedacos:
            ids = [f"{f}::{i}" for i in range(len(pedacos))]
            metadatas = [{**meta, "pedaco": i, "de": len(pedacos)} for i in range(len(pedacos))]
            colecao.add(ids=ids, documents=pedacos, metadatas=metadatas)
            total_pedacos += len(pedacos)

        indexados.add(str(f))
        processados += 1

    state["indexados"] = sorted(indexados)
    escrever_json_atomico(state_path, state)

    print(f"\nProcessado(s) nesta chamada: {processados} arquivo(s) | {total_pedacos} pedaço(s) novo(s) indexado(s)")
    if len(indexados) < len(todos):
        print(f"Ainda faltam {len(todos) - len(indexados)} — rode 'python rag_indexar.py \"{alvo}\"' de novo pra continuar.")
    else:
        print(f"\n{'='*60}\n  Índice completo: {colecao.count()} pedaço(s) no total.\n"
              f"  Consulte com: python rag_perguntar.py \"sua pergunta aqui\"\n{'='*60}\n")


if __name__ == "__main__":
    main()
