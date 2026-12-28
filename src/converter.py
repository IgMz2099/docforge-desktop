#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
converter.py — converte PDFs digitais e arquivos de escritorio (Word,
PowerPoint, Excel, imagens) para Markdown. E o passo 4 do pipeline (depois
de renomear, organizar e auditar) — renomear_titulo.py ja deixou os nomes
certos, organizar.py ja arquivou tudo na pasta de tema certa, e
auditoria.py ja te disse quais PDFs tem texto (esses aqui convertem
certinho) e quais sao escaneados (esses ficam pro OCR). Reexecutar e
seguro: arquivos ja convertidos sao pulados, e mesmo um PDF escaneado que
passar por aqui de novo so cai em "precisa OCR" sem dar erro.

Uso:
  python converter.py                  -> converte a partir da pasta do projeto
  python converter.py "C:\\outra\\pasta" -> converte uma pasta especifica

Cada pasta de assunto ganha uma subpasta MARKDOWN\\<assunto>\\ com os .md.
Reexecutar e seguro: arquivos ja convertidos sao pulados.
"""
import sys
import io
import os
from pathlib import Path

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

try:
    import fitz  # pymupdf
except ImportError:
    print("Falta instalar: pip install -r requirements.txt")
    sys.exit(1)

try:
    from markitdown import MarkItDown
except ImportError:
    MarkItDown = None

EXT_MARKITDOWN = {".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls",
                  ".png", ".jpg", ".jpeg", ".html", ".htm", ".txt", ".csv"}
IGNORAR = {".claude", ".venv", "__pycache__", "_ferramentas", "MARKDOWN", "_antigos", "relatorios", "_APAGAR"}
# arquivos que o proprio pipeline gera e que nunca sao material de biblioteca
ARQUIVOS_PROPRIOS = {"_precisam_ocr.txt", "_ocr_fila.json", "_ocr_state.json",
                     "_ultima_pasta.txt", "requirements.txt"}


def extrair_pdf_digital(pdf_path: Path) -> str:
    """Extrai texto de PDF que ja tem camada de texto (nao escaneado)."""
    doc = fitz.open(str(pdf_path))
    try:
        partes = [p.get_text("text").strip() for p in doc if p.get_text("text").strip()]
        return "\n\n".join(partes)
    finally:
        doc.close()


def listar_arquivos(pasta: Path):
    achados = []
    for root, dirs, files in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in IGNORAR and not d.startswith(".")]
        for name in files:
            if name in ARQUIVOS_PROPRIOS:
                continue
            f = Path(root) / name
            if f.suffix.lower() == ".pdf" or f.suffix.lower() in EXT_MARKITDOWN:
                achados.append(f)
    return sorted(achados)


def main():
    base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    saida = base / "MARKDOWN"
    saida.mkdir(exist_ok=True)

    md = MarkItDown() if MarkItDown else None
    arquivos = list(listar_arquivos(base))
    n = len(arquivos)
    print(f"\n{'='*60}\n  CONVERSAO: {n} arquivos em {base}\n{'='*60}")

    ok = pulados = precisam_ocr = erros = 0
    lista_ocr = []

    for i, arq in enumerate(arquivos, 1):
        rel = arq.relative_to(base)
        destino = saida / rel.with_suffix(".md")
        destino.parent.mkdir(parents=True, exist_ok=True)

        nome = str(rel)[:70]
        print(f"  [{i:>{len(str(n))}}/{n}] {nome}", end=" ... ", flush=True)

        if destino.exists():
            print("ja existe")
            pulados += 1
            continue

        texto = ""
        try:
            if arq.suffix.lower() == ".pdf":
                texto = extrair_pdf_digital(arq)
            elif md:
                texto = (md.convert(str(arq)).text_content or "")
            else:
                print("ERRO: markitdown nao instalado")
                erros += 1
                continue
        except Exception as e:
            print(f"ERRO: {str(e)[:60]}")
            erros += 1
            continue

        if texto.strip():
            destino.write_text(texto, encoding="utf-8")
            print(f"OK ({len(texto):,} chars)")
            ok += 1
        else:
            print("vazio — precisa OCR")
            precisam_ocr += 1
            lista_ocr.append(str(rel))

    print(f"\n{'='*60}")
    print(f"  {ok} convertidos | {pulados} ja existiam | {precisam_ocr} precisam de OCR | {erros} erros")
    if lista_ocr:
        (base / "_precisam_ocr.txt").write_text("\n".join(lista_ocr), encoding="utf-8")
        print(f"  Lista salva em _precisam_ocr.txt — se ainda não rodou auditoria.py nesta pasta,")
        print(f"  rode agora pra confirmar a fila de OCR antes de abrir o app de OCR.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
