#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
organizar.py — encontra PDFs (e Word/PowerPoint/Excel/epub) soltos na RAIZ
de uma biblioteca e arquiva cada um na subpasta de tema já existente que
tiver mais palavras em comum com o nome do arquivo. Quando nenhuma pasta
bate, cria (ou usa) uma pasta "Diversos" e avisa no final, pra revisão manual.

Se o arquivo movido já tinha um .md correspondente dentro de MARKDOWN/, o .md
é movido junto, pra árvore de Markdown continuar espelhando a árvore de PDF.

É um classificador simples por palavra-chave (não lê o conteúdo do PDF) — bom
o suficiente pra a maioria dos casos, mas o que cair em "Diversos" vale dar
uma olhada manual depois.

Uso:
  python organizar.py                  -> organiza a partir da pasta do projeto
  python organizar.py "C:\\outra\\pasta" -> organiza uma pasta especifica
  python organizar.py "C:\\outra\\pasta" --dry-run -> só mostra o que faria, não move nada

Rode isso ANTES de converter.py, pra converter.py já gerar o .md na pasta
de tema certa.
"""
import argparse
import sys
import io
import re
from pathlib import Path

from _utils import mover_seguro, ColetorDeErros, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

EXTS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".epub"}
IGNORAR = {".claude", ".venv", "__pycache__", "_ferramentas", "MARKDOWN",
           "_antigos", "relatorios", "Diversos"}
STOPWORDS = {
    "de", "da", "do", "das", "dos", "e", "a", "o", "os", "as", "um", "uma",
    "para", "com", "em", "por", "the", "of", "and", "para", "sua", "seu",
}


def tokenizar(nome: str):
    nome = re.sub(r"[_\-.]", " ", nome)
    palavras = re.findall(r"[a-zA-ZÀ-ÿ]{3,}", nome.lower())
    return [p for p in palavras if p not in STOPWORDS]


def pastas_existentes(base: Path):
    return [p for p in base.iterdir() if p.is_dir() and p.name not in IGNORAR]


def melhor_pasta(nome_arquivo: str, pastas):
    palavras_arquivo = set(tokenizar(nome_arquivo))
    melhor, melhor_score = None, 0
    for pasta in pastas:
        palavras_pasta = set(tokenizar(pasta.name))
        score = len(palavras_arquivo & palavras_pasta)
        if score > melhor_score:
            melhor, melhor_score = pasta, score
    return melhor


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--dry-run", action="store_true", help="só mostra o que faria, não move nada")
    args = ap.parse_args()

    base = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("organizar", base)
    print(f"Log desta rodada: {log_path}")
    md_dir = base / "MARKDOWN"
    dry = args.dry_run
    erros = ColetorDeErros()

    soltos = sorted(f for f in base.iterdir() if f.is_file() and f.suffix.lower() in EXTS)
    if not soltos:
        print("Nenhum PDF/Word/PowerPoint/Excel/epub solto na raiz. Nada a fazer.")
        return

    pastas = pastas_existentes(base)
    prefixo = "[DRY-RUN] " if dry else ""
    print(f"\n{'='*60}\n  {prefixo}ORGANIZAR: {len(soltos)} arquivo(s) soltos em {base}\n{'='*60}")

    movidos = 0
    sem_match = []
    n = len(soltos)

    for i, arq in enumerate(soltos, 1):
        tag = f"[{i:>{len(str(n))}}/{n}] "
        pasta = melhor_pasta(arq.stem, pastas)
        if pasta is None:
            pasta = base / "Diversos"
            if not dry:
                pasta.mkdir(exist_ok=True)
            if pasta not in pastas:
                pastas.append(pasta)
            sem_match.append(arq.name)

        destino = pasta / arq.name
        if destino.exists():
            print(f"  {tag}{arq.name} -> já existe em {pasta.name}/, pulando")
            continue

        ok, erro = mover_seguro(arq, destino, dry_run=dry)
        if not ok:
            erros.registrar(arq.name, erro)
            continue
        movidos += 1
        print(f"  {tag}{prefixo}{arq.name} -> {pasta.name}/")

        if md_dir.exists():
            md_origem = md_dir / (arq.stem + ".md")
            if md_origem.exists():
                md_destino = md_dir / pasta.name / md_origem.name
                ok_md, erro_md = mover_seguro(md_origem, md_destino, dry_run=dry)
                if not ok_md:
                    erros.registrar(md_origem.name, erro_md)

    print(f"\n{'='*60}")
    print(f"  {movidos} arquivo(s) {'seriam ' if dry else ''}organizado(s).")
    if sem_match:
        print(f"  {len(sem_match)} foram para 'Diversos' por falta de pasta parecida — revise manualmente:")
        for s in sem_match:
            print(f"    - {s}")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
