# -*- coding: utf-8 -*-
"""Testa a classificação de PDF digital vs escaneado (auditoria.py) — a
lógica pura primeiro, depois um PDF sintético de verdade gerado com o
próprio PyMuPDF pra confirmar que amostrar_pdf() lê o arquivo certo."""
import pytest

fitz = pytest.importorskip("fitz")

from auditoria import amostrar_pdf, classificar_pdfs, eh_digital


def test_texto_com_conteudo_e_digital():
    texto = "Este é um texto normal com bastante conteúdo real, o suficiente pra passar do limiar padrão."
    assert eh_digital(texto) is True


def test_texto_vazio_nao_e_digital():
    assert eh_digital("") is False


def test_texto_curto_abaixo_do_limiar_nao_e_digital():
    # simula o "lixo" que às vezes sobra de um PDF escaneado (numeração de
    # página, timbre) sem ser conteúdo de verdade
    assert eh_digital("12", limiar=50) is False


def _criar_pdf_com_texto(caminho):
    doc = fitz.open()
    pagina = doc.new_page()
    pagina.insert_text((72, 72), "Este é um PDF de teste com bastante texto de verdade, " * 5)
    doc.save(str(caminho))
    doc.close()


def _criar_pdf_sem_texto(caminho):
    doc = fitz.open()
    doc.new_page()  # página em branco, sem nenhum texto — simula PDF escaneado
    doc.save(str(caminho))
    doc.close()


def test_amostrar_pdf_detecta_pdf_com_texto(tmp_path):
    caminho = tmp_path / "digital.pdf"
    _criar_pdf_com_texto(caminho)
    amostra = amostrar_pdf(caminho)
    assert eh_digital(amostra) is True


def test_amostrar_pdf_detecta_pdf_sem_texto(tmp_path):
    caminho = tmp_path / "escaneado.pdf"
    _criar_pdf_sem_texto(caminho)
    amostra = amostrar_pdf(caminho)
    assert eh_digital(amostra) is False


def test_classificar_pdfs_separa_digital_de_escaneado(tmp_path):
    digital = tmp_path / "digital.pdf"
    escaneado = tmp_path / "escaneado.pdf"
    _criar_pdf_com_texto(digital)
    _criar_pdf_sem_texto(escaneado)

    state_path = tmp_path / "_auditoria_pdf_state.json"
    digitais, escaneados, erros, esgotado = classificar_pdfs([digital, escaneado], state_path)

    assert digitais == [digital]
    assert escaneados == [escaneado]
    assert erros == []
    assert esgotado is False
    assert state_path.exists()


def test_classificar_pdfs_usa_cache_na_segunda_chamada(tmp_path, monkeypatch):
    digital = tmp_path / "digital.pdf"
    _criar_pdf_com_texto(digital)
    state_path = tmp_path / "_auditoria_pdf_state.json"

    classificar_pdfs([digital], state_path)  # primeira vez, abre o arquivo de verdade

    chamou = []
    original = fitz.open

    def fitz_open_espiao(*args, **kwargs):
        chamou.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(fitz, "open", fitz_open_espiao)
    digitais, escaneados, erros, esgotado = classificar_pdfs([digital], state_path)

    assert digitais == [digital]
    assert len(chamou) == 0  # nao reabriu — usou o cache do checkpoint
