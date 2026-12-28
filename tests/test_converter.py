# -*- coding: utf-8 -*-
"""Testa converter.py: extração de texto de PDF digital de verdade (via
fitz), reexecução segura (pula o que já converteu), e PDF sem texto
(escaneado) cai em "precisa OCR" em vez de gerar .md vazio ou dar erro."""
import subprocess
import sys
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta):
    return subprocess.run(
        [sys.executable, str(BASE / "converter.py"), str(pasta)],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def _pdf_com_texto(caminho: Path, texto: str):
    doc = fitz.open()
    pagina = doc.new_page()
    pagina.insert_text((72, 80), texto, fontsize=14)
    doc.save(str(caminho))
    doc.close()


def _pdf_em_branco(caminho: Path):
    doc = fitz.open()
    doc.new_page()
    doc.save(str(caminho))
    doc.close()


def test_converte_pdf_com_texto_para_md(tmp_path):
    _pdf_com_texto(tmp_path / "Livro.pdf", "Era uma vez um dragão muito sábio.")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    md = tmp_path / "MARKDOWN" / "Livro.md"
    assert md.exists()
    assert "dragão" in md.read_text(encoding="utf-8")
    assert "1 convertidos" in r.stdout


def test_reexecutar_pula_arquivo_ja_convertido(tmp_path):
    _pdf_com_texto(tmp_path / "Livro.pdf", "Texto original.")
    r1 = _rodar(tmp_path)
    assert r1.returncode == 0
    md = tmp_path / "MARKDOWN" / "Livro.md"
    assert md.exists()

    # muda o .md na mao pra confirmar que a segunda rodada NAO sobrescreve
    md.write_text("conteudo editado a mao", encoding="utf-8")
    r2 = _rodar(tmp_path)
    assert r2.returncode == 0
    assert "ja existia" in r2.stdout.lower() or "já existia" in r2.stdout.lower() or "1 ja existiam" in r2.stdout.lower()
    assert md.read_text(encoding="utf-8") == "conteudo editado a mao"


def test_pdf_escaneado_sem_texto_precisa_ocr_em_vez_de_gerar_md_vazio(tmp_path):
    _pdf_em_branco(tmp_path / "Scan.pdf")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert not (tmp_path / "MARKDOWN" / "Scan.md").exists()
    assert "precisam de OCR" in r.stdout
    lista = tmp_path / "_precisam_ocr.txt"
    assert lista.exists()
    assert "Scan.pdf" in lista.read_text(encoding="utf-8")


def test_preserva_estrutura_de_subpastas_em_markdown(tmp_path):
    (tmp_path / "Biblioteca Mago").mkdir()
    _pdf_com_texto(tmp_path / "Biblioteca Mago" / "Grimorio.pdf", "Conteúdo do grimório.")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert (tmp_path / "MARKDOWN" / "Biblioteca Mago" / "Grimorio.md").exists()
