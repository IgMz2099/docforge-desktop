#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manifesto.py — varre o vault (ou uma biblioteca só) e gera um índice central
de todos os .md: biblioteca, tema, arquivo, tamanho, data, hash de conteúdo.

Serve de base pra tudo o que vem depois: checar qualidade, achar duplicata,
alimentar um pipeline de RAG. Gera dois arquivos, sempre atualizados do zero
(não acumula lixo de execuções antigas):

  manifesto.csv
  manifesto.json

Uso:
  python manifesto.py                    -> a partir da pasta do projeto
  python manifesto.py "C:\\VAULT-BIBLIOTECAS"   -> o vault inteiro (todas as
                                              bibliotecas N-Biblioteca-...)
  python manifesto.py "C:\\uma\\biblioteca"      -> só essa biblioteca
"""
import csv
import hashlib
import io
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from _utils import escrever_json_atomico, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios"}
RE_BIBLIOTECA_VAULT = re.compile(r"^\d+-Biblioteca", re.IGNORECASE)


def eh_pasta_vault(base: Path) -> bool:
    """Detecta se `base` é a raiz do vault (contém pastas tipo '1-Biblioteca-...')
    ou se já é uma biblioteca especifica."""
    return any(p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name) for p in base.iterdir())


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def coletar_md(biblioteca_dir: Path, nome_biblioteca: str):
    """So usa metadado (os.stat), nunca abre o conteudo do arquivo — ler
    centenas de .md por uma pasta de rede/montada e muito mais lento que
    listar. Tamanho em chars aqui e estimado a partir do tamanho em bytes
    (chute bom o suficiente pra um indice; quem precisar de hash de
    conteudo de verdade, pra achar duplicata, roda qualidade.py)."""
    registros = []
    for f in _walk_podado(biblioteca_dir):
        if f.suffix.lower() != ".md":
            continue
        rel = f.relative_to(biblioteca_dir)
        partes = rel.parts
        tema = partes[0] if len(partes) > 1 else "(raiz)"
        if tema.upper() in ("MARKDOWN",) or "markdown" in tema.lower():
            tema = partes[1] if len(partes) > 2 else "(raiz)"

        stat = f.stat()
        tamanho_bytes = stat.st_size
        registros.append({
            "biblioteca": nome_biblioteca,
            "tema": tema,
            "arquivo": f.name,
            "caminho_relativo": str(rel),
            "tamanho_bytes": tamanho_bytes,
            "paginas_estimadas": max(1, round(tamanho_bytes / 1800)) if tamanho_bytes else 0,
            "data_modificacao": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
        })
    return registros


def main():
    alvo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("manifesto", alvo)
    print(f"Log desta rodada: {log_path}")
    todos = []

    if eh_pasta_vault(alvo):
        print(f"Detectado: pasta do vault. Varrendo todas as bibliotecas em {alvo}\n")
        bibliotecas = sorted(p for p in alvo.iterdir() if p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name))
        for bib in bibliotecas:
            regs = coletar_md(bib, bib.name)
            print(f"  {bib.name}: {len(regs)} arquivo(s) .md")
            todos.extend(regs)
        saida_dir = alvo
    else:
        print(f"Detectado: biblioteca única. Varrendo {alvo}\n")
        regs = coletar_md(alvo, alvo.name)
        print(f"  {alvo.name}: {len(regs)} arquivo(s) .md")
        todos.extend(regs)
        saida_dir = alvo

    if not todos:
        print("\nNenhum .md encontrado.")
        return

    csv_path = saida_dir / "manifesto.csv"
    json_path = saida_dir / "manifesto.json"

    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        campos = list(todos[0].keys())
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(todos)

    escrever_json_atomico(json_path, todos)

    total_bytes = sum(r["tamanho_bytes"] for r in todos)
    total_paginas = sum(r["paginas_estimadas"] for r in todos)
    print(f"\n{'='*60}")
    print(f"  {len(todos)} documentos indexados")
    print(f"  ~{total_paginas:,} páginas estimadas | {total_bytes/1_000_000:,.1f} MB de texto")
    print(f"  Manifesto salvo em:\n    {csv_path}\n    {json_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
