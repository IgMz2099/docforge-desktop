# -*- coding: utf-8 -*-
"""Testa manifesto.py: detecção de pasta-vault vs biblioteca única, coleta
de metadado por .md sem abrir o conteúdo, e o comportamento de ponta a
ponta -- gera manifesto.csv/manifesto.json com um registro por .md, tanto
pra biblioteca única quanto pro vault inteiro (múltiplas bibliotecas)."""
import csv
import json
import subprocess
import sys
from pathlib import Path

from manifesto import coletar_md, eh_pasta_vault

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta):
    return subprocess.run(
        [sys.executable, str(BASE / "manifesto.py"), str(pasta)],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_eh_pasta_vault_true_com_biblioteca_numerada(tmp_path):
    (tmp_path / "1-Biblioteca-RPG").mkdir()
    assert eh_pasta_vault(tmp_path) is True


def test_eh_pasta_vault_false_sem_biblioteca_numerada(tmp_path):
    (tmp_path / "Mago").mkdir()
    assert eh_pasta_vault(tmp_path) is False


def test_coletar_md_extrai_tema_da_primeira_subpasta(tmp_path):
    (tmp_path / "Mago" / "Livro.md").parent.mkdir(parents=True)
    (tmp_path / "Mago" / "Livro.md").write_text("x" * 1800, encoding="utf-8")

    regs = coletar_md(tmp_path, "MinhaBiblioteca")
    assert len(regs) == 1
    r = regs[0]
    assert r["tema"] == "Mago"
    assert r["biblioteca"] == "MinhaBiblioteca"
    assert r["arquivo"] == "Livro.md"
    assert r["paginas_estimadas"] == 1


def test_coletar_md_pula_markdown_no_caminho_do_tema(tmp_path):
    (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").parent.mkdir(parents=True)
    (tmp_path / "MARKDOWN" / "Mago" / "Livro.md").write_text("x", encoding="utf-8")

    regs = coletar_md(tmp_path, "MinhaBiblioteca")
    assert regs[0]["tema"] == "Mago"


def test_gera_manifesto_csv_e_json_pra_biblioteca_unica(tmp_path):
    (tmp_path / "Mago").mkdir()
    (tmp_path / "Mago" / "Livro.md").write_text("conteúdo", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    csv_path = tmp_path / "manifesto.csv"
    json_path = tmp_path / "manifesto.json"
    assert csv_path.exists()
    assert json_path.exists()

    with csv_path.open(encoding="utf-8") as fh:
        linhas = list(csv.DictReader(fh))
    assert len(linhas) == 1
    assert linhas[0]["arquivo"] == "Livro.md"

    dados = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(dados) == 1


def test_gera_manifesto_pro_vault_inteiro_com_varias_bibliotecas(tmp_path):
    (tmp_path / "1-Biblioteca-RPG" / "Mago").mkdir(parents=True)
    (tmp_path / "1-Biblioteca-RPG" / "Mago" / "Livro.md").write_text("a", encoding="utf-8")
    (tmp_path / "2-Biblioteca-Programacao" / "Python").mkdir(parents=True)
    (tmp_path / "2-Biblioteca-Programacao" / "Python" / "Livro.md").write_text("b", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    dados = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
    bibliotecas = {d["biblioteca"] for d in dados}
    assert bibliotecas == {"1-Biblioteca-RPG", "2-Biblioteca-Programacao"}


def test_sem_nenhum_md_nao_gera_arquivo(tmp_path):
    (tmp_path / "Mago").mkdir()

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert not (tmp_path / "manifesto.csv").exists()
    assert "Nenhum .md" in r.stdout
