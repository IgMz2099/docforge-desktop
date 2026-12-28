#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
metadados.py — insere um cabeçalho YAML (front-matter) no topo de cada .md
que ainda não tem um: título, biblioteca, tema e data. Isso é o que separa
"monte de texto" de "base de conhecimento organizada" pra RAG/embeddings —
cada pedaço recuperado carrega de onde veio.

Idempotente: se o arquivo já começa com "---", pula (não duplica cabeçalho).
Roda com checkpoint (_metadados_state.json na pasta alvo) — em bibliotecas
grandes, se não terminar numa chamada só, rode de novo.

Uso:
  python metadados.py                    -> a partir da pasta do projeto
  python metadados.py "C:\\VAULT-BIBLIOTECAS"   -> vault inteiro
  python metadados.py "C:\\uma\\biblioteca"      -> uma biblioteca só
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

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios"}
RE_BIBLIOTECA_VAULT = re.compile(r"^\d+-Biblioteca", re.IGNORECASE)
BUDGET_SEGUNDOS = 25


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


def escapar_yaml(valor: str) -> str:
    valor = valor.replace('"', "'")
    return valor


def montar_front_matter(biblioteca_dir: Path, f: Path, nome_biblioteca: str) -> str:
    rel = f.relative_to(biblioteca_dir)
    partes = rel.parts
    tema = partes[0] if len(partes) > 1 else "(raiz)"
    if tema.upper() == "MARKDOWN" or "markdown" in tema.lower():
        tema = partes[1] if len(partes) > 2 else "(raiz)"

    titulo = f.stem
    titulo = re.sub(r"[_\-]+", " ", titulo)
    titulo = re.sub(r"\s+", " ", titulo).strip()

    linhas = [
        "---",
        f'titulo: "{escapar_yaml(titulo)}"',
        f'biblioteca: "{escapar_yaml(nome_biblioteca)}"',
        f'tema: "{escapar_yaml(tema)}"',
        f'arquivo: "{escapar_yaml(f.name)}"',
        "---",
        "",
        "",
    ]
    return "\n".join(linhas)


def main():
    alvo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("metadados", alvo)
    print(f"Log desta rodada: {log_path}")
    state_path = alvo / "_metadados_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"feitos": []}
    feitos = set(state["feitos"])

    todos = coletar_arquivos(alvo)
    pendentes = [(bib, bib_dir, f) for bib, bib_dir, f in todos if str(f) not in feitos]
    print(f"Total: {len(todos)} arquivo(s) .md | já tinham metadado (ou já processados): {len(todos) - len(pendentes)} | faltam: {len(pendentes)}")

    inicio = time.time()
    processados = pulados_ja_tinha = 0

    for bib, bib_dir, f in pendentes:
        if time.time() - inicio > BUDGET_SEGUNDOS:
            print(f"\nTempo desta chamada esgotado — rode de novo pra continuar (processei {processados} agora).")
            break
        try:
            texto = f.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"  [ERRO ao ler] {f}: {e}")
            feitos.add(str(f))
            processados += 1
            continue

        if texto.lstrip().startswith("---"):
            pulados_ja_tinha += 1
            feitos.add(str(f))
            processados += 1
            continue

        cabecalho = montar_front_matter(bib_dir, f, bib)
        f.write_text(cabecalho + texto, encoding="utf-8")
        feitos.add(str(f))
        processados += 1

    state["feitos"] = sorted(feitos)
    escrever_json_atomico(state_path, state)

    print(f"Processado(s) nesta chamada: {processados} ({pulados_ja_tinha} já tinham cabeçalho)")
    if len(feitos) < len(todos):
        print(f"Ainda faltam {len(todos) - len(feitos)} — rode 'python metadados.py \"{alvo}\"' de novo pra continuar.")
    else:
        print(f"\n{'='*60}\n  Concluído: {len(todos)} arquivo(s) com metadado.\n{'='*60}\n")


if __name__ == "__main__":
    main()
