# -*- coding: utf-8 -*-
"""Testa a pontuação de nome descritivo (limpar_duplicatas.py) — a lógica
que decide qual cópia de um grupo duplicado é mantida. Nota menor = melhor
= fica. É a lógica que já corrigi uma vez no meio da sessão anterior por
estar favorecendo nome genérico sobre nome descritivo; estes testes existem
justamente pra essa inversão não voltar a acontecer sem eu perceber."""
from limpar_duplicatas import pontuar_nome


def test_nome_descritivo_vence_isbn_puro():
    caminhos = ["9788535914849.md", "A Sombra do Vento.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "A Sombra do Vento.md"


def test_nome_descritivo_vence_nome_de_scanner():
    caminhos = ["CamScanner 03-08-2026 14.32.md", "Introdução à Termodinâmica.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Introdução à Termodinâmica.md"


def test_nome_descritivo_vence_document_generico():
    caminhos = ["document1.md", "Fundamentos de Genética Molecular.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Fundamentos de Genética Molecular.md"


def test_sufixo_copia_perde_pro_nome_limpo():
    caminhos = ["Manual de Hipnose Clínica (2).md", "Manual de Hipnose Clínica.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Manual de Hipnose Clínica.md"


def test_mais_palavras_reais_vence_mesmo_sendo_mais_longo():
    # "Edição Comentada" acrescenta palavras de verdade (nao e so ruido) —
    # o algoritmo prioriza informacao (mais palavras) antes de comprimento,
    # entao o nome mais completo e o escolhido como canonico, nao o mais curto
    caminhos = ["Poesia Completa de Fernando Pessoa - Edição Comentada.md",
                "Poesia Completa de Fernando Pessoa.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Poesia Completa de Fernando Pessoa - Edição Comentada.md"


def test_com_mesma_quantidade_de_palavras_o_mais_curto_desempata():
    # mesma contagem de palavras reais (4) dos dois lados — aqui sim o
    # desempate por comprimento decide
    caminhos = ["Guia Completo de Nutrição Esportiva.md",
                "Guia Prático de Nutrição Esportiva.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Guia Prático de Nutrição Esportiva.md"


def test_data_pura_e_tratada_como_generica():
    caminhos = ["2024-01-15.md", "Curso Básico de Python.md"]
    melhor = min(caminhos, key=pontuar_nome)
    assert melhor == "Curso Básico de Python.md"
