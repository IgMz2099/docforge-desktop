# -*- coding: utf-8 -*-
"""Testa metadados.py: montagem do front-matter YAML (função pura),
detecção de pasta-vault vs biblioteca única, e o comportamento de ponta a
ponta -- insere cabeçalho em .md que não tem, é idempotente em quem já
tem, e escreve o checkpoint pra retomar depois."""
import json
import subprocess
import sys
from pathlib import Path

from metadados import eh_pasta_vault, montar_front_matter

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta):
    return subprocess.run(
        [sys.executable, str(BASE / "metadados.py"), str(pasta)],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_montar_front_matter_inclui_titulo_biblioteca_tema_arquivo(tmp_path):
    bib_dir = tmp_path / "1-Biblioteca-RPG"
    f = bib_dir / "Mago" / "Grimorio_do-Mago.md"
    cabecalho = montar_front_matter(bib_dir, f, "1-Biblioteca-RPG")
    assert cabecalho.startswith("---\n")
    assert 'titulo: "Grimorio do Mago"' in cabecalho
    assert 'biblioteca: "1-Biblioteca-RPG"' in cabecalho
    assert 'tema: "Mago"' in cabecalho
    assert 'arquivo: "Grimorio_do-Mago.md"' in cabecalho


def test_montar_front_matter_escapa_aspas_no_titulo():
    bib_dir = Path("/x")
    f = bib_dir / 'Livro "Especial".md'
    cabecalho = montar_front_matter(bib_dir, f, "Bib")
    assert "Livro 'Especial'" in cabecalho
    assert cabecalho.count('"') == 8  # só as aspas delimitadoras do YAML


def test_montar_front_matter_usa_raiz_quando_arquivo_solto_na_biblioteca():
    bib_dir = Path("/x")
    f = bib_dir / "Solto.md"
    cabecalho = montar_front_matter(bib_dir, f, "Bib")
    assert 'tema: "(raiz)"' in cabecalho


def test_eh_pasta_vault_detecta_pasta_com_bibliotecas_numeradas(tmp_path):
    (tmp_path / "1-Biblioteca-RPG").mkdir()
    (tmp_path / "2-Biblioteca-Programacao").mkdir()
    assert eh_pasta_vault(tmp_path) is True


def test_eh_pasta_vault_falso_pra_biblioteca_unica(tmp_path):
    (tmp_path / "Mago").mkdir()
    assert eh_pasta_vault(tmp_path) is False


def test_insere_cabecalho_em_md_sem_metadado(tmp_path):
    (tmp_path / "Livro.md").write_text("Conteúdo original.", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    conteudo = (tmp_path / "Livro.md").read_text(encoding="utf-8")
    assert conteudo.startswith("---\n")
    assert "Conteúdo original." in conteudo


def test_e_idempotente_com_arquivo_que_ja_tem_cabecalho(tmp_path):
    original = '---\ntitulo: "Já Tinha"\n---\n\nConteúdo.'
    (tmp_path / "Livro.md").write_text(original, encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert (tmp_path / "Livro.md").read_text(encoding="utf-8") == original
    assert "já tinham cabeçalho" in r.stdout


def test_grava_checkpoint_com_arquivos_processados(tmp_path):
    (tmp_path / "Livro.md").write_text("Conteúdo.", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    state_path = tmp_path / "_metadados_state.json"
    assert state_path.exists()
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert any("Livro.md" in f for f in state["feitos"])
