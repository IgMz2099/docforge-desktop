# -*- coding: utf-8 -*-
"""Testa renomear_titulo.py: a lógica pura primeiro (limpeza de título,
sanitização de nome, detecção de nome genérico), depois PDFs sintéticos de
verdade cobrindo os 3 métodos de extração (metadado, maior fonte, primeira
linha) e o caso "não dá pra saber"."""
import subprocess
import sys
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")

from renomear_titulo import (
    RE_ROTULO_TITULO,
    destino_livre,
    extrair_titulo,
    limpar_titulo_candidato,
    nome_parece_sem_sentido,
    sanitizar_nome_arquivo,
)

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "renomear_titulo.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_nome_so_numero_e_sem_sentido():
    assert nome_parece_sem_sentido("9788535914849") is True
    assert nome_parece_sem_sentido("scan001") is True


def test_nome_descritivo_nao_e_sem_sentido():
    assert nome_parece_sem_sentido("A Sombra do Vento") is False


def test_limpar_titulo_rejeita_lixo_de_metadado():
    assert limpar_titulo_candidato("Untitled") is None
    assert limpar_titulo_candidato("Microsoft Word - livro.doc") is None
    assert limpar_titulo_candidato("") is None
    assert limpar_titulo_candidato("12") is None  # curto demais


def test_limpar_titulo_aceita_titulo_de_verdade():
    assert limpar_titulo_candidato("  A Sombra   do Vento  ") == "A Sombra do Vento"


def test_limpar_titulo_rejeita_metadado_entre_parenteses():
    # caso real: PDF exportado do Word guarda o nome do arquivo-fonte
    # dentro de parenteses no metadado de titulo.
    assert limpar_titulo_candidato("(Microsoft Word - Mago, A ascen347343o.doc)") is None


def test_limpar_titulo_rejeita_nome_de_arquivo_de_outro_programa():
    # nome de arquivo de design (CorelDraw, Illustrator etc) vazando pro
    # metadado de titulo do PDF exportado -- nao e titulo de livro.
    assert limpar_titulo_candidato("FnFdD (Capas).cdr") is None
    assert limpar_titulo_candidato("Iteração.ai") is None
    assert limpar_titulo_candidato("Capa1.ai") is None
    assert limpar_titulo_candidato("000 - capa.cdr") is None


def test_limpar_titulo_rejeita_extensao_sozinha():
    assert limpar_titulo_candidato("docx") is None
    assert limpar_titulo_candidato("cdr") is None


def test_limpar_titulo_rejeita_legenda_de_scanner():
    assert limpar_titulo_candidato("Impressão de foto de página inteira") is None


def test_limpar_titulo_rejeita_texto_duplicado_por_sombra_decorativa():
    # caso real: capa com efeito de sombra/contorno desenha o mesmo texto
    # 2x sobreposto, e a extração (antes do dedupe) juntava as duas cópias.
    assert limpar_titulo_candidato("Crianças da Crianças da INQUISIÇÃO INQUISIÇÃO") is None
    assert limpar_titulo_candidato("Manual Manual o Narra o Narra or or") is None


def test_limpar_titulo_rejeita_letra_espacada():
    # caso real: capa com titulo em letra separada ("L I V R O..."), cada
    # letra vira um span/token de 1 caractere -- nao da pra remontar a
    # palavra com segurança, então rejeita em vez de arriscar juntar errado.
    assert limpar_titulo_candidato("L I V R O D E C L Ã") is None
    assert limpar_titulo_candidato("L I V R O D E C O N V E N Ç Ã O V") is None


def test_sanitizar_remove_caracteres_invalidos_do_windows():
    assert sanitizar_nome_arquivo('Título: "Especial"?') == "Título Especial"


def test_sanitizar_corta_nome_muito_longo():
    titulo = "A" * 300
    resultado = sanitizar_nome_arquivo(titulo)
    assert len(resultado) <= 150


def test_destino_livre_nao_sobrescreve(tmp_path):
    (tmp_path / "Livro.pdf").write_text("x")
    destino = destino_livre(tmp_path, "Livro", ".pdf")
    assert destino.name == "Livro (1).pdf"


def _pdf_com_metadado(caminho, titulo):
    doc = fitz.open()
    doc.new_page()
    doc.set_metadata({"title": titulo})
    doc.save(str(caminho))
    doc.close()


def _pdf_com_titulo_em_fonte_grande(caminho):
    doc = fitz.open()
    pagina = doc.new_page()
    pagina.insert_text((72, 80), "Fundamentos de Física Quântica", fontsize=28)
    pagina.insert_text((72, 140), "capítulo 1: introdução, texto normal bem menor que o título. " * 3, fontsize=10)
    doc.save(str(caminho))
    doc.close()


def _pdf_em_branco(caminho):
    doc = fitz.open()
    doc.new_page()
    doc.save(str(caminho))
    doc.close()


def test_extrai_titulo_do_rotulo_de_creditos_mesmo_com_capa_diferente(tmp_path):
    # caso real que o usuário reportou: a capa mostra o slogan da coleção
    # ("Um Livro de Maravilhas para Mago: A Ascensão"), não o título do
    # livro -- o título de verdade só aparece na página de créditos,
    # rotulado como "Título Original:". Esse rótulo tem que vencer.
    caminho = tmp_path / "maafnfdd.pdf"
    doc = fitz.open()
    capa = doc.new_page()
    capa.insert_text((72, 80), "Um Livro de Maravilhas para Mago: A Ascensão", fontsize=24)
    creditos = doc.new_page()
    creditos.insert_text((72, 80), "Autores: Fulano e Sicrano", fontsize=10)
    creditos.insert_text((72, 100), "Titulo Original: Forged by Dragon's Fire", fontsize=10)
    doc.save(str(caminho))
    doc.close()
    titulo, metodo = extrair_titulo(caminho)
    assert titulo == "Forged by Dragon's Fire"
    assert metodo == "título original (créditos)"


def test_extrai_titulo_do_rotulo_mesmo_com_ocr_malformado(tmp_path):
    # caso real: página de créditos escaneada com OCR ruim quebra "Título"
    # em "T ítulo" (espaço extra) — o rótulo ainda tem que ser reconhecido,
    # mesmo que o texto do título em si também saia com ruído de OCR.
    caminho = tmp_path / "vamgds.pdf"
    doc = fitz.open()
    capa = doc.new_page()  # capa escaneada sem camada de texto (só imagem)
    creditos = doc.new_page()
    creditos.insert_text((72, 80), "CREDITOS DO ORIGINAL", fontsize=12)
    creditos.insert_text((72, 100), "T itulo Original: Guide co The Sabbar", fontsize=10)
    doc.save(str(caminho))
    doc.close()
    titulo, metodo = extrair_titulo(caminho)
    assert titulo == "Guide co The Sabbar"
    assert metodo == "título original (créditos)"


def test_rotulo_aceita_ponto_e_virgula_no_lugar_de_dois_pontos():
    # caso real: OCR trocou ":" por ";"
    assert limpar_titulo_candidato("Clanbook Nosferatu") == "Clanbook Nosferatu"
    m = RE_ROTULO_TITULO.match("Titulo Original; Clanbook Nosferatu")
    assert m and m.group(1) == "Clanbook Nosferatu"


def test_rotulo_aceita_pontuacao_perdida_pelo_ocr():
    # caso real: OCR comeu o ":" de vez, só sobrou o espaço
    m = RE_ROTULO_TITULO.match("Título original Clanbook Nosferatu.")
    assert m and m.group(1) == "Clanbook Nosferatu."


def test_rotulo_aceita_espaco_dentro_de_original():
    # caso real: OCR separou "Original" em "O riginal"
    m = RE_ROTULO_TITULO.match("T itulo O riginal: Clanbook - Nosferatu")
    assert m and m.group(1) == "Clanbook - Nosferatu"


def test_rotulo_nao_confunde_titulos_no_plural_com_o_rotulo():
    # bug real que aconteceu: deixar "[:;]" opcional fez "Títulos
    # originais: ..." (frase comum, plural, não é o rótulo) casar também,
    # comendo o "T í t u l o" e sobrando "s originais: ..." como se fosse
    # o título extraído. Isso não pode casar.
    assert RE_ROTULO_TITULO.match("Títulos originais: “Quotes from X” e “Y”") is None
    assert RE_ROTULO_TITULO.match("Títulos e subtítulos do capítulo 3") is None


def test_rejeita_titulo_que_e_quase_so_ruido_nao_alfabetico():
    # caso real: o rótulo "Título Original:" foi achado certo, mas a
    # página de créditos escaneada tinha OCR tão ruim que o texto do
    # título em si virou quase só símbolo/número solto -- medido em cima
    # de casos reais: esses ficam entre 0.52-0.54 de razão alfabética,
    # bem abaixo de qualquer título de verdade.
    assert limpar_titulo_candidato("O ri1;i1'lil C~hul }),111l") is None
    assert limpar_titulo_candidato("C l.111 l'lonk -") is None


def test_aceita_titulo_de_verdade_mesmo_com_numero_ou_pontuacao():
    # títulos reais legítimos (inclusive com número, subtítulo com traço)
    # ficam entre 0.89-1.00 de razão alfabética -- não pode ser pego pelo
    # filtro de ruído.
    assert limpar_titulo_candidato("Forged by Dragon's Fire") == "Forged by Dragon's Fire"
    assert (
        limpar_titulo_candidato(
            "RPG Dragão Brasil 058 - Encarte Especial Temporada de Caça - Editora Trama"
        )
        == "RPG Dragão Brasil 058 - Encarte Especial Temporada de Caça - Editora Trama"
    )


def test_letra_espacada_nao_confunde_ruido_de_ocr_com_pontuacao_solta():
    # caso real: ruído de OCR ("C l.111 l'lonk -") tem token de 1
    # caractere que é traço/pontuação, não letra -- isso não é a mesma
    # coisa que capa com título espaçado letra por letra de verdade, e
    # antes disso vinha sendo rejeitado à toa (falso positivo).
    assert limpar_titulo_candidato("C l.111 l'lonk - Clan Book Something") is not None


def test_extrai_titulo_do_metadado(tmp_path):
    caminho = tmp_path / "9788500000000.pdf"
    _pdf_com_metadado(caminho, "O Alquimista")
    titulo, metodo = extrair_titulo(caminho)
    assert titulo == "O Alquimista"
    assert metodo == "metadado do PDF"


def test_ignora_metadado_lixo_e_usa_fonte_grande(tmp_path):
    caminho = tmp_path / "doc1.pdf"
    doc = fitz.open()
    pagina = doc.new_page()
    pagina.insert_text((72, 80), "Fundamentos de Física Quântica", fontsize=28)
    doc.set_metadata({"title": "Untitled"})
    doc.save(str(caminho))
    doc.close()
    titulo, metodo = extrair_titulo(caminho)
    assert titulo == "Fundamentos de Física Quântica"
    assert metodo == "maior fonte da 1ª página"


def test_extrai_titulo_da_fonte_grande_sem_metadado(tmp_path):
    caminho = tmp_path / "img_2024.pdf"
    _pdf_com_titulo_em_fonte_grande(caminho)
    titulo, metodo = extrair_titulo(caminho)
    assert "Física Quântica" in titulo
    assert metodo == "maior fonte da 1ª página"


def test_pdf_em_branco_nao_acha_titulo(tmp_path):
    caminho = tmp_path / "scan001.pdf"
    _pdf_em_branco(caminho)
    titulo, metodo = extrair_titulo(caminho)
    assert titulo is None


def test_modo_plano_imprime_linha_de_progresso_por_pdf_escaneado(tmp_path):
    # painel.py usa esse prefixo "[i/n]" pra atualizar a barra de progresso
    # -- essa linha é sempre impressa (mesmo pra PDF sem título achado),
    # de propósito: é a fase lenta (abrir e ler cada PDF) que mais precisa
    # de indicação de progresso, não só a fase de decidir o nome.
    _pdf_com_metadado(tmp_path / "9788500000000.pdf", "O Alquimista")

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert "  [1/1] 9788500000000.pdf" in r.stdout


def test_modo_aplicar_imprime_linha_de_progresso_por_proposta(tmp_path):
    _pdf_com_metadado(tmp_path / "9788500000000.pdf", "O Alquimista")

    r = _rodar(tmp_path, "--aplicar")
    assert r.returncode == 0
    assert "[1/1] 9788500000000.pdf -> O Alquimista.pdf  (renomeado)" in r.stdout
    assert (tmp_path / "O Alquimista.pdf").exists()
