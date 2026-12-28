# -*- coding: utf-8 -*-
"""Testa limpar_pdfs_duplicados.py: acha PDF com conteúdo (bytes) idêntico
independente do nome, mantém o de nome mais descritivo, move o resto pra
_APAGAR — sem depender de qualidade.py já ter rodado (esse script funciona
direto no PDF, antes de qualquer conversão)."""
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "limpar_pdfs_duplicados.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_dry_run_nao_move_nada(tmp_path):
    conteudo = b"conteudo identico" * 50
    (tmp_path / "9788500000000.pdf").write_bytes(conteudo)
    (tmp_path / "Livro Bom.pdf").write_bytes(conteudo)

    r = _rodar(tmp_path, "--dry-run")
    assert r.returncode == 0
    assert (tmp_path / "9788500000000.pdf").exists()
    assert (tmp_path / "Livro Bom.pdf").exists()
    assert not (tmp_path / "_APAGAR").exists()
    assert "1 grupo" in r.stdout


def test_aplicar_move_copia_generica_mantem_nome_descritivo(tmp_path):
    conteudo = b"conteudo identico" * 50
    (tmp_path / "9788500000000.pdf").write_bytes(conteudo)
    (tmp_path / "Livro Bom.pdf").write_bytes(conteudo)

    r = _rodar(tmp_path)
    assert r.returncode == 0
    # o nome descritivo fica no lugar original
    assert (tmp_path / "Livro Bom.pdf").exists()
    # o nome generico (isbn puro) foi movido pra _APAGAR, nao apagado
    assert not (tmp_path / "9788500000000.pdf").exists()
    apagar = tmp_path / "_APAGAR"
    assert apagar.exists()
    movidos = list(apagar.glob("9788500000000*.pdf"))
    assert len(movidos) == 1
    assert (apagar / "RESTAURAR.md").exists()


def test_linha_por_arquivo_tem_prefixo_de_progresso(tmp_path):
    # painel.py usa esse prefixo "[i/n]" pra atualizar a barra de progresso
    conteudo = b"conteudo identico" * 50
    (tmp_path / "9788500000000.pdf").write_bytes(conteudo)
    (tmp_path / "Livro Bom.pdf").write_bytes(conteudo)

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert "[1/1] 9788500000000.pdf ->" in r.stdout


def test_conteudo_diferente_nao_mexe_em_nada(tmp_path):
    (tmp_path / "A.pdf").write_bytes(b"conteudo A")
    (tmp_path / "B.pdf").write_bytes(b"conteudo B, bem diferente")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert (tmp_path / "A.pdf").exists()
    assert (tmp_path / "B.pdf").exists()
    assert not (tmp_path / "_APAGAR").exists()
