# -*- coding: utf-8 -*-
"""Testa separar_md.py: .md solto fora de MARKDOWN\\ é movido pra dentro
da árvore MARKDOWN\\ no mesmo caminho relativo; se já existir lá (cópia
redundante), vai pra _APAGAR\\ com log em RESTAURAR.md em vez de sobrepor
o que já estava na árvore oficial."""
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "separar_md.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_move_md_solto_pra_dentro_de_markdown(tmp_path):
    (tmp_path / "Mago" / "Livro.md").parent.mkdir(parents=True)
    (tmp_path / "Mago" / "Livro.md").write_text("conteúdo", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert not (tmp_path / "Mago" / "Livro.md").exists()
    assert (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").exists()


def test_dry_run_nao_move_nada(tmp_path):
    (tmp_path / "Mago").mkdir()
    (tmp_path / "Mago" / "Livro.md").write_text("conteúdo", encoding="utf-8")

    r = _rodar(tmp_path, "--dry-run")
    assert r.returncode == 0
    assert (tmp_path / "Mago" / "Livro.md").exists()
    assert not (tmp_path / "MARKDOWN").exists()


def test_copia_redundante_vai_pra_apagar_em_vez_de_sobrepor(tmp_path):
    (tmp_path / "MARKDOWN" / "Mago").mkdir(parents=True)
    (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").write_text("versão oficial", encoding="utf-8")
    (tmp_path / "Mago").mkdir()
    (tmp_path / "Mago" / "Livro.md").write_text("versão solta redundante", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    # a versao oficial em MARKDOWN\ nao foi sobrescrita
    assert (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").read_text(encoding="utf-8") == "versão oficial"
    assert not (tmp_path / "Mago" / "Livro.md").exists()
    apagar = list((tmp_path / "_APAGAR").glob("Livro__ja-existia-em-MARKDOWN*.md"))
    assert len(apagar) == 1
    assert apagar[0].read_text(encoding="utf-8") == "versão solta redundante"
    restaurar = (tmp_path / "_APAGAR" / "RESTAURAR.md").read_text(encoding="utf-8")
    assert "Livro" in restaurar


def test_ignora_md_que_ja_esta_dentro_de_markdown(tmp_path):
    (tmp_path / "MARKDOWN" / "Mago").mkdir(parents=True)
    (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").write_text("ok", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert "Nenhum .md solto" in r.stdout
