# -*- coding: utf-8 -*-
"""Testa certificar_corpus.py: a lógica de checklist (rodar_certificacao)
com estados sintéticos, e confere que a cópia local de dividir_em_pedacos
não diverge silenciosamente da versão original em rag_indexar.py (ela foi
duplicada de propósito pra esse script não depender do ChromaDB, mas isso
só vale a pena se as duas continuarem se comportando igual)."""
import json

import pytest

from certificar_corpus import (
    dividir_em_pedacos,
    extrair_titulo_e_corpo,
    rodar_certificacao,
)


def test_extrai_titulo_do_front_matter():
    texto = '---\ntitulo: "Título Bonito"\n---\nCorpo do texto aqui.'
    titulo, corpo = extrair_titulo_e_corpo(texto, "arquivo-feio.md")
    assert titulo == "Título Bonito"
    assert corpo.strip() == "Corpo do texto aqui."


def test_usa_nome_do_arquivo_sem_front_matter():
    titulo, corpo = extrair_titulo_e_corpo("Só corpo, sem cabeçalho.", "meu-arquivo.md")
    assert titulo == "meu-arquivo"


def test_dividir_em_pedacos_bate_com_a_versao_do_rag_indexar():
    pytest.importorskip("chromadb")
    from rag_indexar import dividir_em_pedacos as dividir_original

    texto = ("Parágrafo de teste com conteúdo suficiente pra gerar mais de um pedaço. " * 40 +
             "\n\n" + "Outro parágrafo separado. " * 40)
    assert dividir_em_pedacos(texto) == dividir_original(texto)


def _estado_qualidade_ok(caminhos):
    return {"resultados": {c: {"suspeito": False, "hash": f"hash-{i}", "biblioteca": "Teste"}
                            for i, c in enumerate(caminhos)}}


def test_certificacao_falha_sem_estado_de_qualidade(tmp_path):
    (tmp_path / "livro.md").write_text("---\ntitulo: x\n---\nconteudo")
    todos = [("Teste", tmp_path, {"caminho_relativo": "livro.md", "arquivo": "livro.md", "tema": "(raiz)"})]
    tudo_ok, checklist, total = rodar_certificacao(tmp_path, todos)
    assert tudo_ok is False
    assert any("qualidade.py nunca rodou" in msg for _, msg in checklist)


def test_certificacao_falha_com_suspeito_restante(tmp_path):
    caminho = str(tmp_path / "livro.md")
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(
        {"resultados": {caminho: {"suspeito": True, "hash": "h1", "biblioteca": "Teste", "motivo": "OCR ruim"}}}
    ), encoding="utf-8")
    (tmp_path / "_metadados_state.json").write_text(json.dumps({"feitos": [caminho]}), encoding="utf-8")
    todos = [("Teste", tmp_path, {"caminho_relativo": "livro.md", "arquivo": "livro.md", "tema": "(raiz)"})]
    tudo_ok, checklist, total = rodar_certificacao(tmp_path, todos)
    assert tudo_ok is False
    assert any("suspeito" in msg and "OCR" in msg for _, msg in checklist)


def test_certificacao_passa_quando_tudo_limpo(tmp_path):
    caminho = str(tmp_path / "livro.md")
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(_estado_qualidade_ok([caminho])), encoding="utf-8")
    (tmp_path / "_metadados_state.json").write_text(json.dumps({"feitos": [caminho]}), encoding="utf-8")
    todos = [("Teste", tmp_path, {"caminho_relativo": "livro.md", "arquivo": "livro.md", "tema": "(raiz)"})]
    tudo_ok, checklist, total = rodar_certificacao(tmp_path, todos)
    assert tudo_ok is True


def test_certificacao_falha_com_duplicata_restante(tmp_path):
    c1, c2 = str(tmp_path / "a.md"), str(tmp_path / "b.md")
    estado = {"resultados": {
        c1: {"suspeito": False, "hash": "mesmo-hash", "biblioteca": "Teste"},
        c2: {"suspeito": False, "hash": "mesmo-hash", "biblioteca": "Teste"},
    }}
    (tmp_path / "_qualidade_state.json").write_text(json.dumps(estado), encoding="utf-8")
    (tmp_path / "_metadados_state.json").write_text(json.dumps({"feitos": [c1, c2]}), encoding="utf-8")
    todos = [
        ("Teste", tmp_path, {"caminho_relativo": "a.md", "arquivo": "a.md", "tema": "(raiz)"}),
        ("Teste", tmp_path, {"caminho_relativo": "b.md", "arquivo": "b.md", "tema": "(raiz)"}),
    ]
    tudo_ok, checklist, total = rodar_certificacao(tmp_path, todos)
    assert tudo_ok is False
    assert any("duplicata" in msg for _, msg in checklist)
