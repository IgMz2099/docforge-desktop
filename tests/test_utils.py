# -*- coding: utf-8 -*-
"""Testa as funções de segurança compartilhadas (_utils.py): escrita
atômica de checkpoint e move seguro. São a base de resiliência de todo o
resto do toolkit, então merecem teste próprio."""
import json

from _utils import ColetorDeErros, escrever_json_atomico, mover_seguro


def test_escrever_json_atomico_grava_conteudo_correto(tmp_path):
    destino = tmp_path / "estado.json"
    escrever_json_atomico(destino, {"a": 1, "b": [1, 2, 3]})
    assert json.loads(destino.read_text(encoding="utf-8")) == {"a": 1, "b": [1, 2, 3]}


def test_escrever_json_atomico_nao_deixa_tmp_sobrando(tmp_path):
    destino = tmp_path / "estado.json"
    escrever_json_atomico(destino, {"x": True})
    tmp = destino.with_suffix(destino.suffix + ".tmp")
    assert not tmp.exists()


def test_escrever_json_atomico_dry_run_nao_grava_nada(tmp_path):
    destino = tmp_path / "estado.json"
    escrever_json_atomico(destino, {"a": 1}, dry_run=True)
    assert not destino.exists()


def test_mover_seguro_move_arquivo_de_verdade(tmp_path):
    origem = tmp_path / "origem.txt"
    origem.write_text("conteúdo")
    destino = tmp_path / "subpasta" / "destino.txt"
    ok, erro = mover_seguro(origem, destino)
    assert ok is True
    assert erro == ""
    assert not origem.exists()
    assert destino.read_text() == "conteúdo"


def test_mover_seguro_dry_run_nao_move_nada(tmp_path):
    origem = tmp_path / "origem.txt"
    origem.write_text("conteúdo")
    destino = tmp_path / "destino.txt"
    ok, erro = mover_seguro(origem, destino, dry_run=True)
    assert ok is True
    assert origem.exists()  # continua no lugar original
    assert not destino.exists()


def test_mover_seguro_arquivo_inexistente_nao_lanca_excecao(tmp_path):
    ok, erro = mover_seguro(tmp_path / "nao_existe.txt", tmp_path / "destino.txt")
    assert ok is False
    assert "FileNotFoundError" in erro


def test_coletor_de_erros_acumula_sem_lancar():
    c = ColetorDeErros()
    c.registrar("arquivo1.md", "erro qualquer")
    c.registrar("arquivo2.md", "outro erro")
    assert len(c.itens) == 2
    c.imprimir_resumo()  # só confirma que não lança exceção
