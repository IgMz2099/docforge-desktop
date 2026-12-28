# -*- coding: utf-8 -*-
"""Testa a divisão em pedaços e extração de metadados usadas antes de
indexar pro RAG. Pula automaticamente se o ChromaDB não estiver instalado
nesta máquina (rode `pip install -r requirements-rag.txt` pra habilitar)."""
from pathlib import Path

import pytest

pytest.importorskip("chromadb")

from rag_indexar import dividir_em_pedacos, extrair_metadados  # noqa: E402


def test_texto_curto_vira_um_pedaco_so():
    texto = "Parágrafo único, bem curto."
    pedacos = dividir_em_pedacos(texto, tamanho=1200, sobreposicao=150)
    assert len(pedacos) == 1
    assert pedacos[0] == texto


def test_texto_longo_e_dividido_em_varios_pedacos():
    paragrafo = "Frase de exemplo repetida várias vezes pra dar tamanho. " * 30  # ~1740 chars
    texto = "\n\n".join([paragrafo] * 5)  # ~8700 chars
    pedacos = dividir_em_pedacos(texto, tamanho=1200, sobreposicao=150)
    assert len(pedacos) > 1
    # nenhum pedaço deveria passar muito do tamanho alvo (só passa quando
    # um parágrafo sozinho já é maior que o alvo, e mesmo assim é cortado)
    assert all(len(p) <= 1200 for p in pedacos)


def test_paragrafo_gigante_sozinho_e_cortado_na_marca():
    texto = "x" * 3000  # um "parágrafo" sem quebra nenhuma, maior que o alvo
    pedacos = dividir_em_pedacos(texto, tamanho=1200, sobreposicao=150)
    assert len(pedacos) >= 2
    assert all(len(p) <= 1200 for p in pedacos)


def test_nada_de_conteudo_se_perde_entre_os_pedacos():
    # sem sobreposicao, pra poder conferir que a soma bate com o original
    texto = "y" * 3000
    pedacos = dividir_em_pedacos(texto, tamanho=1000, sobreposicao=0)
    assert "".join(pedacos) == texto


def test_extrai_titulo_do_front_matter_quando_existe():
    texto = '---\ntitulo: "Nome Bonito do Livro"\nbiblioteca: Teste\n---\nConteúdo real aqui.'
    biblioteca_dir = Path("/vault/4-Biblioteca-teste")
    f = biblioteca_dir / "MARKDOWN" / "Tema X" / "nome-feio-do-arquivo.md"
    meta, corpo = extrair_metadados(biblioteca_dir, f, "Teste", texto)
    assert meta["titulo"] == "Nome Bonito do Livro"
    assert meta["tema"] == "Tema X"
    assert "Conteúdo real aqui." in corpo
    assert "titulo:" not in corpo  # front-matter não deve vazar pro corpo indexado


def test_usa_nome_do_arquivo_quando_nao_tem_front_matter():
    texto = "Só o conteúdo, sem cabeçalho nenhum."
    biblioteca_dir = Path("/vault/4-Biblioteca-teste")
    f = biblioteca_dir / "Tema Y" / "algum-arquivo.md"
    meta, corpo = extrair_metadados(biblioteca_dir, f, "Teste", texto)
    assert meta["titulo"] == "algum-arquivo"
    assert meta["tema"] == "Tema Y"
