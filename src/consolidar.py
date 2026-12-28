#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
consolidar.py — mescla os documentos e o MARKDOWN\\ de uma pasta de staging
pra dentro de uma biblioteca de destino, mantendo a mesma estrutura de
subpastas. Não sobrescreve nada que já exista no destino (é seguro rodar
de novo).

Uso típico: quando você converteu/organizou tudo numa pasta de trabalho
(ex: 0-PASTA-DE-CONVERSÃO-pdf-Markdown) e quer levar o resultado pra dentro
da biblioteca de verdade.

Uso:
  python consolidar.py "C:\\staging" "C:\\destino"
"""
import sys
import io
import os
import shutil
from pathlib import Path

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

EXTS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".epub"}
IGNORAR = {".claude", ".venv", "__pycache__", "_ferramentas", "MARKDOWN",
           "_antigos", "relatorios"}


def _walk_podado(base: Path, ignorar):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ignorar and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def copiar_arvore(origem: Path, destino: Path, extensoes, ignorar):
    copiados = pulados = 0
    for f in _walk_podado(origem, ignorar):
        if f.suffix.lower() not in extensoes:
            continue
        rel = f.relative_to(origem)
        alvo = destino / rel
        if alvo.exists():
            pulados += 1
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, alvo)
        copiados += 1
    return copiados, pulados


def main():
    if len(sys.argv) < 3:
        print('Uso: python consolidar.py "pasta_staging" "pasta_destino"')
        sys.exit(1)

    staging = Path(sys.argv[1]).resolve()
    destino = Path(sys.argv[2])

    if not staging.exists():
        print(f"Pasta de staging não existe: {staging}")
        sys.exit(1)
    destino.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*60}\n  CONSOLIDAR: {staging}\n           -> {destino}\n{'='*60}")

    docs_ok, docs_pulados = copiar_arvore(staging, destino, EXTS, IGNORAR)
    print(f"  Documentos originais: {docs_ok} copiados, {docs_pulados} já existiam no destino")

    staging_md = staging / "MARKDOWN"
    if staging_md.exists():
        md_ok, md_pulados = copiar_arvore(staging_md, destino, {".md"}, set())
        print(f"  Markdown: {md_ok} copiados, {md_pulados} já existiam no destino")
    else:
        print("  (staging não tem pasta MARKDOWN\\, nada de .md pra copiar)")

    print(f"{'='*60}\n")
    print("Nada foi apagado da pasta de staging — os originais continuam lá.")
    print("Depois de conferir que está tudo certo no destino, você pode limpar a staging manualmente.")


if __name__ == "__main__":
    main()
