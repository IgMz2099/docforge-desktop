# -*- coding: utf-8 -*-
"""Testa verificar.py — em especial que 'pytest não instalado' nunca bloqueia
a checagem geral. Foi um bug real: um usuário sem pytest instalado viu a
checagem terminar em '[FALHOU]... resolva antes de rodar' mesmo com tudo
mais (pymupdf, markitdown, tesseract, pasta) perfeitamente OK — pytest é
uma ferramenta de validação opcional, não faz parte do pipeline."""
import subprocess

import verificar


class _ResultadoFalso:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_pytest_ausente_via_file_not_found_nao_bloqueia(monkeypatch):
    def levantar_erro(*args, **kwargs):
        raise FileNotFoundError("pytest nao encontrado")
    monkeypatch.setattr(subprocess, "run", levantar_erro)
    ok, msg = verificar.rodar_testes()
    assert ok is True
    assert "opcional" in msg


def test_pytest_ausente_via_modulo_nao_encontrado_nao_bloqueia(monkeypatch):
    # e o caso real que aconteceu: `python -m pytest` roda (python.exe existe),
    # mas devolve "No module named pytest" no stderr com codigo de saida != 0
    def resultado_falso(*args, **kwargs):
        return _ResultadoFalso(1, stderr="C:\\...\\python.exe: No module named pytest")
    monkeypatch.setattr(subprocess, "run", resultado_falso)
    ok, msg = verificar.rodar_testes()
    assert ok is True
    assert "opcional" in msg


def test_teste_que_realmente_falhou_bloqueia(monkeypatch):
    def resultado_falso(*args, **kwargs):
        return _ResultadoFalso(1, stdout="1 failed, 41 passed in 0.5s")
    monkeypatch.setattr(subprocess, "run", resultado_falso)
    ok, msg = verificar.rodar_testes()
    assert ok is False
    assert "FALHOU" in msg


def test_teste_que_passou_nao_bloqueia(monkeypatch):
    def resultado_falso(*args, **kwargs):
        return _ResultadoFalso(0, stdout="42 passed in 1.0s")
    monkeypatch.setattr(subprocess, "run", resultado_falso)
    ok, msg = verificar.rodar_testes()
    assert ok is True
    assert "[OK]" in msg


def test_encontra_pdf_duplicado_por_conteudo(tmp_path):
    conteudo = b"%PDF-1.4 conteudo identico de teste" * 100
    (tmp_path / "Livro.pdf").write_bytes(conteudo)
    (tmp_path / "Livro (1).pdf").write_bytes(conteudo)
    (tmp_path / "OutroLivro.pdf").write_bytes(b"conteudo bem diferente")
    grupos = verificar.encontrar_pdfs_duplicados(tmp_path)
    assert len(grupos) == 1
    (unico_grupo,) = grupos.values()
    assert len(unico_grupo) == 2


def test_pdf_mesmo_tamanho_conteudo_diferente_nao_e_duplicata(tmp_path):
    # mesmo tamanho em bytes nao e suficiente pra contar como duplicata --
    # so hash de conteudo igual conta
    (tmp_path / "A.pdf").write_bytes(b"AAAAAAAAAA")
    (tmp_path / "B.pdf").write_bytes(b"BBBBBBBBBB")
    grupos = verificar.encontrar_pdfs_duplicados(tmp_path)
    assert grupos == {}


def test_nao_confunde_pdf_com_outro_tipo_de_arquivo_igual(tmp_path):
    conteudo = b"conteudo identico"
    (tmp_path / "Livro.pdf").write_bytes(conteudo)
    (tmp_path / "Livro.md").write_bytes(conteudo)
    grupos = verificar.encontrar_pdfs_duplicados(tmp_path)
    assert grupos == {}
