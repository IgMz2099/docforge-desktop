# -*- coding: utf-8 -*-
"""Testa a lógica de classificação de qualidade (qualidade.py), sem tocar
em nenhum arquivo real — só as funções puras de decisão."""
from qualidade import analisar, classificar, hash_conteudo


def test_texto_normal_nao_e_suspeito():
    texto = "Este é um texto normal, com bastante conteúdo alfanumérico e " * 20
    r = analisar(texto)
    assert r["suspeito"] is False


def test_arquivo_vazio_e_suspeito():
    r = analisar("")
    assert r["suspeito"] is True
    assert "vazio" in r["motivo"]


def test_texto_quase_vazio_e_suspeito():
    suspeito, motivo = classificar(n=100, proporcao=0.9, repeticoes=0)
    assert suspeito is True
    assert "quase vazio" in motivo


def test_pouco_alfanumerico_e_suspeito():
    suspeito, motivo = classificar(n=1000, proporcao=0.3, repeticoes=0)
    assert suspeito is True
    assert "alfanumérico" in motivo


def test_livro_grande_com_repeticao_absoluta_alta_mas_densidade_baixa_nao_e_suspeito():
    # um livro de 900 paginas pode ter 100 ocorrencias soltas de repeticao
    # (tabelas, separadores) sem que isso seja OCR ruim — o que importa e a
    # densidade por 100k caracteres, nao a contagem bruta
    n = 2_000_000
    suspeito, motivo = classificar(n=n, proporcao=0.9, repeticoes=100)
    assert suspeito is False


def test_documento_curto_com_muita_repeticao_e_suspeito():
    # mesma contagem bruta (100), mas num documento curto isso vira
    # densidade alta o suficiente pra ser sinal real de ruido de OCR
    n = 5_000
    suspeito, motivo = classificar(n=n, proporcao=0.9, repeticoes=100)
    assert suspeito is True
    assert "ruído de OCR" in motivo


def test_hash_ignora_diferenca_de_espaco_e_maiusculas():
    a = hash_conteudo("Texto de Teste\n\ncom  espaços")
    b = hash_conteudo("texto de teste com espaços")
    assert a == b


def test_hash_diferente_para_conteudo_diferente():
    a = hash_conteudo("texto A")
    b = hash_conteudo("texto B")
    assert a != b
