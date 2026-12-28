# -*- coding: utf-8 -*-
"""Testa refazer_ocr.py: localização segura do PDF original (unívoca ou
ambígua), e o comportamento de ponta a ponta -- .md suspeito some pra
_APAGAR\\ocr-ruim\\, o PDF correspondente entra na fila de OCR certa
(inglês/português por acento no caminho), e sem _qualidade_state.json o
script para com instrução clara em vez de inventar dado."""
import json
import subprocess
import sys
from pathlib import Path

from refazer_ocr import localizar_original

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "refazer_ocr.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def _estado_qualidade(pasta: Path, md_path: Path, biblioteca: str):
    return {
        "resultados": {
            str(md_path): {"suspeito": True, "motivo": "quase vazio", "biblioteca": biblioteca}
        }
    }


def test_localizar_original_acha_candidato_unico(tmp_path):
    (tmp_path / "Livro.pdf").write_bytes(b"x")
    achado = localizar_original(tmp_path, "Livro")
    assert achado == tmp_path / "Livro.pdf"


def test_localizar_original_none_quando_ambiguo(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "Livro.pdf").write_bytes(b"x")
    (tmp_path / "b" / "Livro.pdf").write_bytes(b"x")
    assert localizar_original(tmp_path, "Livro") is None


def test_localizar_original_none_quando_nao_acha():
    assert localizar_original(Path("/inexistente-de-verdade-xyz"), "Livro") is None


def test_para_com_instrucao_clara_sem_qualidade_state(tmp_path):
    r = _rodar(tmp_path)
    assert r.returncode != 0
    assert "qualidade.py" in r.stdout


def test_move_md_suspeito_e_atualiza_fila_de_ocr_ingles(tmp_path):
    (tmp_path / "Livro.pdf").write_bytes(b"x")
    md = tmp_path / "Livro.md"
    md.write_text("pouco texto", encoding="utf-8")
    estado = _estado_qualidade(tmp_path, md, tmp_path.name)
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(estado), encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert not md.exists()
    movido = tmp_path / "_APAGAR" / "ocr-ruim" / "Livro.md"
    assert movido.exists()

    fila = json.loads((tmp_path / "_ocr_fila.json").read_text(encoding="utf-8"))
    assert "Livro.pdf" in fila["fila_en"]
    assert "Livro.pdf" not in fila["fila_pt"]


def test_titulo_com_acento_vai_pra_fila_portugues(tmp_path):
    (tmp_path / "Visão.pdf").write_bytes(b"x")
    md = tmp_path / "Visão.md"
    md.write_text("pouco texto", encoding="utf-8")
    estado = _estado_qualidade(tmp_path, md, tmp_path.name)
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(estado), encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    fila = json.loads((tmp_path / "_ocr_fila.json").read_text(encoding="utf-8"))
    assert "Visão.pdf" in fila["fila_pt"]


def test_dry_run_nao_move_nada(tmp_path):
    (tmp_path / "Livro.pdf").write_bytes(b"x")
    md = tmp_path / "Livro.md"
    md.write_text("pouco texto", encoding="utf-8")
    estado = _estado_qualidade(tmp_path, md, tmp_path.name)
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(estado), encoding="utf-8")

    r = _rodar(tmp_path, "--dry-run")
    assert r.returncode == 0
    assert md.exists()
    assert not (tmp_path / "_APAGAR").exists()
