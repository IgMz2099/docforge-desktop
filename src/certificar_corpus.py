#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
certificar_corpus.py — a passada final: confirma que o conjunto de .md está
mesmo pronto pra virar base de treino/RAG, não só "convertido". Dois passos:

1. CERTIFICAÇÃO (rápida, roda inteira toda vez): confere se ainda sobra
   arquivo suspeito de OCR ruim, se ainda sobra duplicata, e se todo mundo
   tem metadado. Usa os checkpoints que qualidade.py e metadados.py já
   geraram — não recalcula do zero. Gera relatorios\\CORPUS_CERTIFICADO_<data>.md.

2. EXPORT (mais lenta, com checkpoint, só roda se você passar --exportar):
   gera corpus_export.jsonl com um registro por pedaço de texto (mesma
   lógica de divisão do rag_indexar.py), pronto tanto pra subir num banco
   vetorial quanto pra servir de matéria-prima pra montar pares de treino
   de fine-tuning depois — este script não decide qual dos dois uso você
   vai dar, só entrega o material limpo e rastreável (cada linha carrega
   biblioteca/tema/título/arquivo de origem).

Não muda nem move nenhum .md — só lê.

Uso:
  python certificar_corpus.py                       -> certifica a partir da pasta do projeto
  python certificar_corpus.py "C:\\VAULT-BIBLIOTECAS"      -> certifica o vault inteiro
  python certificar_corpus.py "C:\\uma\\biblioteca" --exportar  -> certifica e exporta o JSONL
"""
import argparse
import io
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from _utils import escrever_json_atomico, iniciar_log
from manifesto import eh_pasta_vault, coletar_md, RE_BIBLIOTECA_VAULT

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

RE_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
TAMANHO_PEDACO = 1200
SOBREPOSICAO = 150
BUDGET_SEGUNDOS = 25
LIMIAR_METADADO_OK = 0.99  # 99% dos arquivos com front-matter conta como "ok"


def dividir_em_pedacos(texto: str, tamanho=TAMANHO_PEDACO, sobreposicao=SOBREPOSICAO):
    """Mesma lógica de rag_indexar.py, copiada aqui de propósito — esse
    script não deveria precisar do ChromaDB instalado só pra exportar
    texto puro em JSONL."""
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
                for i in range(0, len(p), tamanho - sobreposicao):
                    pedacos.append(p[i:i + tamanho])
                atual = ""
            else:
                atual = p
    if atual:
        pedacos.append(atual)
    return pedacos


def extrair_titulo_e_corpo(texto: str, nome_arquivo: str):
    titulo = Path(nome_arquivo).stem
    corpo = texto
    m = RE_FRONT_MATTER.match(texto)
    if m:
        corpo = texto[m.end():]
        for linha in m.group(1).splitlines():
            if linha.strip().startswith("titulo:"):
                titulo = linha.split(":", 1)[1].strip().strip('"')
    return titulo, corpo


def coletar_todos(alvo: Path):
    """Devolve lista de (biblioteca, biblioteca_dir, registro_manifesto)."""
    todos = []
    if eh_pasta_vault(alvo):
        bibliotecas = sorted(p for p in alvo.iterdir() if p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name))
        for bib in bibliotecas:
            for reg in coletar_md(bib, bib.name):
                todos.append((bib.name, bib, reg))
    else:
        for reg in coletar_md(alvo, alvo.name):
            todos.append((alvo.name, alvo, reg))
    return todos


def rodar_certificacao(alvo: Path, todos):
    caminhos_atuais = {str(bib_dir / reg["caminho_relativo"]) for _, bib_dir, reg in todos}
    total = len(caminhos_atuais)

    checklist = []
    tudo_ok = True

    # --- qualidade: suspeitos e duplicatas ainda existentes ---
    qualidade_path = alvo / "_qualidade_state.json"
    if not qualidade_path.exists():
        checklist.append(("FALTA", "qualidade.py nunca rodou nessa pasta — rode antes de certificar."))
        tudo_ok = False
    else:
        resultados = json.loads(qualidade_path.read_text(encoding="utf-8"))["resultados"]
        suspeitos = [f for f, r in resultados.items() if r.get("suspeito") and f in caminhos_atuais]
        hashes = defaultdict(list)
        for f, r in resultados.items():
            if r.get("hash") and f in caminhos_atuais:
                hashes[r["hash"]].append(f)
        grupos_dup = {h: fs for h, fs in hashes.items() if len(fs) > 1}

        if suspeitos:
            checklist.append(("FALHA", f"{len(suspeitos)} arquivo(s) ainda suspeito(s) de OCR ruim — rode refazer_ocr.py."))
            tudo_ok = False
        else:
            checklist.append(("OK", "Nenhum arquivo suspeito de OCR ruim restante."))

        if grupos_dup:
            n_extra = sum(len(fs) - 1 for fs in grupos_dup.values())
            checklist.append(("FALHA", f"{len(grupos_dup)} grupo(s) de duplicata restante(s) ({n_extra} arquivo(s) extra) — rode limpar_duplicatas.py."))
            tudo_ok = False
        else:
            checklist.append(("OK", "Nenhuma duplicata de conteúdo restante."))

        cobertos = len({f for f in resultados if f in caminhos_atuais})
        if cobertos < total:
            checklist.append(("AVISO", f"{total - cobertos} arquivo(s) novo(s) ainda não passaram por qualidade.py — rode de novo."))

    # --- metadados: cobertura de front-matter ---
    metadados_path = alvo / "_metadados_state.json"
    if not metadados_path.exists():
        checklist.append(("FALTA", "metadados.py nunca rodou nessa pasta — rode antes de certificar."))
        tudo_ok = False
    else:
        feitos = set(json.loads(metadados_path.read_text(encoding="utf-8"))["feitos"])
        cobertos = len(caminhos_atuais & feitos)
        cobertura = cobertos / total if total else 0
        if cobertura >= LIMIAR_METADADO_OK:
            checklist.append(("OK", f"{cobertos}/{total} arquivo(s) com metadado ({cobertura:.1%})."))
        else:
            checklist.append(("FALHA", f"Só {cobertos}/{total} arquivo(s) com metadado ({cobertura:.1%}) — rode metadados.py de novo."))
            tudo_ok = False

    # --- indice RAG: existe e cobre o corpus atual? (informativo, nao bloqueia) ---
    rag_state_path = alvo / "_rag_state.json"
    if rag_state_path.exists():
        indexados = set(json.loads(rag_state_path.read_text(encoding="utf-8")).get("indexados", []))
        cobertos = len(caminhos_atuais & indexados)
        checklist.append(("INFO", f"Índice RAG cobre {cobertos}/{total} arquivo(s) atuais."))
    else:
        checklist.append(("INFO", "Índice RAG ainda não foi gerado (rag_indexar.py) — só necessário se for usar RAG."))

    return tudo_ok, checklist, total


def gravar_relatorio(alvo: Path, tudo_ok, checklist, total):
    hoje = date.today().isoformat()
    rel_dir = alvo / "relatorios"
    rel_dir.mkdir(parents=True, exist_ok=True)
    rel_path = rel_dir / f"CORPUS_CERTIFICADO_{hoje}.md"

    linhas = [
        f"# Certificação do corpus — {hoje}\n",
        f"Pasta: `{alvo}`  |  Total de documentos: **{total}**\n",
        f"**Resultado: {'CERTIFICADO' if tudo_ok else 'NÃO CERTIFICADO — pendências abaixo'}**\n",
        "## Checklist\n",
    ]
    for nivel, msg in checklist:
        linhas.append(f"- **[{nivel}]** {msg}")
    linhas.append("")
    rel_path.write_text("\n".join(linhas), encoding="utf-8")
    return rel_path


def exportar_jsonl(alvo: Path, todos):
    export_path = alvo / "corpus_export.jsonl"
    state_path = alvo / "_certificar_export_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"exportados": []}
    exportados = set(state["exportados"])

    pendentes = [(bib, bib_dir, reg) for bib, bib_dir, reg in todos
                 if str(bib_dir / reg["caminho_relativo"]) not in exportados]
    print(f"Pedaços já exportados: {len(exportados)} arquivo(s) | faltam: {len(pendentes)} arquivo(s)")

    import time
    inicio = time.time()
    processados = 0
    total_pedacos_nesta_chamada = 0

    with export_path.open("a", encoding="utf-8") as fh:
        for bib, bib_dir, reg in pendentes:
            if time.time() - inicio > BUDGET_SEGUNDOS:
                print(f"\nTempo desta chamada esgotado — rode com --exportar de novo pra continuar (processei {processados} arquivo(s) agora).")
                break
            caminho = bib_dir / reg["caminho_relativo"]
            try:
                texto = caminho.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                print(f"  [ERRO ao ler] {caminho}: {e}")
                exportados.add(str(caminho))
                processados += 1
                continue

            titulo, corpo = extrair_titulo_e_corpo(texto, reg["arquivo"])
            pedacos = dividir_em_pedacos(corpo)
            for i, pedaco in enumerate(pedacos):
                registro = {
                    "id": f"{bib}::{reg['caminho_relativo']}::{i}",
                    "biblioteca": bib,
                    "tema": reg["tema"],
                    "titulo": titulo,
                    "arquivo": reg["arquivo"],
                    "caminho_relativo": reg["caminho_relativo"],
                    "pedaco_indice": i,
                    "total_pedacos": len(pedacos),
                    "texto": pedaco,
                }
                fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
                total_pedacos_nesta_chamada += 1

            exportados.add(str(caminho))
            processados += 1

    state["exportados"] = sorted(exportados)
    escrever_json_atomico(state_path, state)
    print(f"Processado(s) nesta chamada: {processados} arquivo(s) -> {total_pedacos_nesta_chamada} pedaço(s) gravado(s) em {export_path.name}")
    if len(exportados) < len(todos):
        print(f"Ainda faltam {len(todos) - len(exportados)} arquivo(s) — rode de novo com --exportar pra continuar.")
    else:
        print(f"\nExport completo: {export_path}")


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--exportar", action="store_true", help="gera/continua o corpus_export.jsonl")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("certificar_corpus", alvo)
    print(f"Log desta rodada: {log_path}")

    todos = coletar_todos(alvo)
    if not todos:
        print("Nenhum .md encontrado nessa pasta.")
        return

    tudo_ok, checklist, total = rodar_certificacao(alvo, todos)

    print(f"\n{'='*60}")
    print(f"  CERTIFICAÇÃO DO CORPUS — {total} documento(s)")
    print(f"{'='*60}")
    for nivel, msg in checklist:
        print(f"  [{nivel}] {msg}")
    print(f"{'='*60}")
    print(f"  Resultado: {'CERTIFICADO' if tudo_ok else 'NÃO CERTIFICADO — resolva as pendências acima'}")
    print(f"{'='*60}\n")

    rel_path = gravar_relatorio(alvo, tudo_ok, checklist, total)
    print(f"Relatório salvo em: {rel_path}\n")

    if args.exportar:
        if not tudo_ok:
            print("AVISO: exportando mesmo sem certificação completa — o JSONL vai carregar")
            print("as mesmas pendências listadas acima (duplicata, OCR ruim, etc.).\n")
        exportar_jsonl(alvo, todos)
    else:
        print("Pra gerar o corpus_export.jsonl (pedaços + metadado, pronto pra RAG ou pra")
        print("virar matéria-prima de fine-tuning), rode de novo com --exportar.")


if __name__ == "__main__":
    main()
