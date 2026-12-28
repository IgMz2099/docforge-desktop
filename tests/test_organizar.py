# -*- coding: utf-8 -*-
"""Testa organizar.py: a lógica pura de classificação por palavra-chave
primeiro (tokenizar, melhor_pasta), depois o comportamento de ponta a ponta
(mover arquivo solto pra pasta de tema, cair em Diversos quando não acha
match, não sobrescrever, mover o .md junto)."""
import subprocess
import sys
from pathlib import Path

from organizar import melhor_pasta, tokenizar

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "organizar.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_tokenizar_ignora_stopword_e_palavra_curta():
    assert tokenizar("O Livro de Magia") == ["livro", "magia"]


def test_tokenizar_normaliza_separadores():
    assert tokenizar("Manual_do-Mago.completo") == ["manual", "mago", "completo"]


def test_melhor_pasta_escolhe_maior_sobreposicao_de_palavra(tmp_path):
    p_mago = tmp_path / "Biblioteca Mago"
    p_vampiro = tmp_path / "Biblioteca Vampiro"
    p_mago.mkdir()
    p_vampiro.mkdir()
    escolhida = melhor_pasta("Grimorio do Mago Completo", [p_mago, p_vampiro])
    assert escolhida == p_mago


def test_melhor_pasta_retorna_none_sem_match(tmp_path):
    p_mago = tmp_path / "Biblioteca Mago"
    p_mago.mkdir()
    assert melhor_pasta("Culinária Vegana Fácil", [p_mago]) is None


def test_move_arquivo_solto_pra_pasta_de_tema_correspondente(tmp_path):
    (tmp_path / "Biblioteca Mago").mkdir()
    (tmp_path / "Grimorio do Mago.pdf").write_bytes(b"conteudo")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert not (tmp_path / "Grimorio do Mago.pdf").exists()
    assert (tmp_path / "Biblioteca Mago" / "Grimorio do Mago.pdf").exists()


def test_linha_por_arquivo_tem_prefixo_de_progresso(tmp_path):
    # painel.py usa esse prefixo "[i/n]" pra atualizar a barra de progresso
    # -- trava o formato aqui pra não quebrar o parsing sem perceber.
    (tmp_path / "Biblioteca Mago").mkdir()
    (tmp_path / "Grimorio do Mago.pdf").write_bytes(b"conteudo")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert "[1/1] Grimorio do Mago.pdf -> Biblioteca Mago/" in r.stdout


def test_dry_run_nao_move_nada(tmp_path):
    (tmp_path / "Biblioteca Mago").mkdir()
    (tmp_path / "Grimorio do Mago.pdf").write_bytes(b"conteudo")

    r = _rodar(tmp_path, "--dry-run")
    assert r.returncode == 0
    assert (tmp_path / "Grimorio do Mago.pdf").exists()
    assert not (tmp_path / "Biblioteca Mago" / "Grimorio do Mago.pdf").exists()


def test_sem_pasta_parecida_vai_pra_diversos(tmp_path):
    (tmp_path / "Biblioteca Mago").mkdir()
    (tmp_path / "Culinária Vegana Fácil.pdf").write_bytes(b"conteudo")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert (tmp_path / "Diversos" / "Culinária Vegana Fácil.pdf").exists()
    assert "Diversos" in r.stdout


def test_nao_sobrescreve_arquivo_que_ja_existe_no_destino(tmp_path):
    pasta_tema = tmp_path / "Biblioteca Mago"
    pasta_tema.mkdir()
    (pasta_tema / "Grimorio do Mago.pdf").write_bytes(b"versao antiga")
    (tmp_path / "Grimorio do Mago.pdf").write_bytes(b"versao nova")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    # nao mexeu em nenhuma das duas copias -- so avisou "ja existe"
    assert (tmp_path / "Grimorio do Mago.pdf").read_bytes() == b"versao nova"
    assert (pasta_tema / "Grimorio do Mago.pdf").read_bytes() == b"versao antiga"
    assert "já existe" in r.stdout


def test_move_md_correspondente_junto(tmp_path):
    (tmp_path / "Biblioteca Mago").mkdir()
    (tmp_path / "MARKDOWN").mkdir()
    (tmp_path / "Grimorio do Mago.pdf").write_bytes(b"conteudo")
    (tmp_path / "MARKDOWN" / "Grimorio do Mago.md").write_text("texto", encoding="utf-8")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert (tmp_path / "Biblioteca Mago" / "Grimorio do Mago.pdf").exists()
    assert (tmp_path / "MARKDOWN" / "Biblioteca Mago" / "Grimorio do Mago.md").exists()
    assert not (tmp_path / "MARKDOWN" / "Grimorio do Mago.md").exists()
