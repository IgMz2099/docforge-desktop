#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
renomear_titulo.py — descobre o título de verdade de cada PDF (olhando o
metadado do arquivo e o texto da primeira página) e propõe renomear o
arquivo pra esse título, no lugar de nome de scanner/código/número sem
sentido. Primeiro só mostra o plano (nada muda); só renomeia de verdade com
--aplicar.

Como descobre o título, em ordem (para no primeiro que der certo):
  1. Metadado "título" gravado dentro do próprio PDF (quando existe e não é
     lixo tipo "Untitled" ou "Microsoft Word - arquivo.doc").
  2. O texto de maior tamanho de fonte no terço de cima da primeira página
     — normalmente é o título de verdade, mais confiável que só pegar a
     primeira linha (que às vezes é cabeçalho, editora, número de página).
  3. Como último recurso, a primeira linha com conteúdo real da página 1.

Por padrão, só PROPÕE renomear os arquivos cujo nome atual parece "sem
sentido" (código/número/nome de scanner) — arquivo que já tem nome
descritivo não é mexido, mesmo que ache um título diferente, pra não
desfazer uma nomeação manual seguindo outro critério. Use --todos pra
propor renomear todo mundo onde achar um título, não só os genéricos.

Se o PDF tinha um .md correspondente em MARKDOWN\\, o .md é renomeado
junto, pra continuar batendo o nome dos dois (a maioria dos outros scripts
do toolkit depende disso).

Nunca sobrescreve nada — nome duplicado ganha sufixo numérico. Toda
renomeação de verdade fica registrada em relatorios\\RENOMEACOES.md, pra
desfazer na mão se precisar.

Uso:
  python renomear_titulo.py                       -> só mostra o plano
  python renomear_titulo.py "C:\\uma\\biblioteca"        -> plano numa biblioteca
  python renomear_titulo.py "C:\\uma\\biblioteca" --aplicar  -> renomeia de verdade
  python renomear_titulo.py "C:\\uma\\biblioteca" --aplicar --todos  -> renomeia
                                                                 também os que já
                                                                 tinham nome ok
"""
import argparse
import io
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

from _utils import escrever_json_atomico, mover_seguro, ColetorDeErros, iniciar_log
from limpar_duplicatas import RE_GENERICO, RE_PALAVRA

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

try:
    import fitz  # pymupdf
except ImportError:
    fitz = None

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios", "_APAGAR"}
RE_INVALIDO_WINDOWS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# lixo de metadado "classico": as vezes vem entre parenteses tipo
# "(Microsoft Word - livro.doc)", por isso o "\(?" no comeco. Tambem cobre
# legenda padrao de app de scanner em portugues ("Impressao de foto de
# pagina inteira" e variantes).
RE_LIXO_METADADO = re.compile(
    r"^\(?\s*(microsoft\s*word|untitled|document\d*|www\.|https?://|sem\s*t[ií]tulo|"
    r"novo\s*documento|new\s*document|impress[aã]o\s*de\s*foto|p[aá]gina\s*inteira|"
    r"digitaliza[cç][aã]o|scan\d*)\b",
    re.IGNORECASE,
)
# titulo de metadado que na verdade e nome de arquivo de outro programa
# vazando pro PDF exportado (CorelDraw, Illustrator, InDesign, Word, Office,
# imagem) — ".cdr", ".ai" etc no meio do texto e forte sinal de que isso NAO
# e um titulo de livro, e sim o nome do arquivo-fonte do design.
RE_PARECE_ARQUIVO_DE_OUTRO_PROGRAMA = re.compile(
    r"\.(cdr|ai|indd|psd|eps|docx?|pptx?|xlsx?|jpe?g|png|tiff?)(\)|\s|$)",
    re.IGNORECASE,
)
# candidato que e SO uma extensao de arquivo (metadado corrompido guardou
# só isso) — "docx", "cdr" etc sozinho, sem mais nada.
RE_SO_EXTENSAO = re.compile(
    r"^(doc|docx|cdr|ai|indd|psd|eps|jpe?g|png|tiff?|pdf|xls|xlsx|ppt|pptx)$",
    re.IGNORECASE,
)
LIMITE_NOME = 150
BUDGET_SEGUNDOS = 25
# sobe este numero toda vez que mexer na logica de extracao/limpeza de
# titulo (extrair_titulo* ou limpar_titulo_candidato) — o cache de
# checkpoint (_renomear_titulo_state.json) so invalida por tamanho/data do
# PDF, entao um conserto no CODIGO nunca invalidava sozinho um titulo ja
# cacheado do jeito errado. Bug real: renomeou 52 arquivo pra nome-lixo
# porque o cache tinha o titulo extraido ANTES do conserto do filtro.
VERSAO_LOGICA = 8


def nome_parece_sem_sentido(stem: str) -> bool:
    """Mesma régua de 'nome genérico' que limpar_duplicatas.py já usa e já
    testou — código/ISBN puro, nome de scanner, ou simplesmente nenhuma
    palavra real de 4+ letras no nome (só número/sigla)."""
    if RE_GENERICO.search(stem):
        return True
    return len(RE_PALAVRA.findall(stem)) == 0


RE_PALAVRA_REPETIDA = re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE)


def _parece_letra_espacada(t: str) -> bool:
    """Capa com titulo em letras separadas ('L I V R O') vira token de 1
    caractere cada quando a fonte quebra cada letra num span proprio — nao
    da pra reconstruir a palavra com seguranca (perderia onde comeca/acaba
    cada palavra de verdade), entao rejeita em vez de arriscar juntar
    errado."""
    tokens = [tok for tok in t.split(" ") if tok]
    if len(tokens) < 6:
        return False
    # só conta como "letra solta" token de 1 LETRA de verdade — ruído de
    # OCR também produz token de 1 caractere que é pontuação solta
    # ("l'lonk -", "C l.111 ..."), e isso não é o mesmo problema de capa
    # com título espaçado letra por letra; contar pontuação como "letra
    # espaçada" gerava falso positivo e rejeitava título que só estava
    # com ruído de OCR, não espaçado de verdade.
    unicos = sum(1 for tok in tokens if len(tok) == 1 and tok.isalpha())
    return (unicos / len(tokens)) >= 0.5


def _muito_ruido_de_ocr(t: str) -> bool:
    """Quando o rótulo 'Título Original:' é achado certo mas o OCR da
    página de créditos estava tão ruim que o texto do título virou quase
    só símbolo/número solto (ex: 'O ri1;i1'lil C~hul }),111l') — cai pra
    menos de 65% de caractere alfabético, bem abaixo de um título de
    verdade (mesmo um com número no meio, tipo 'RPG Dragão Brasil 058',
    fica bem acima disso). Não é perfeito (ruído leve ainda passa), mas
    pega o pior caso antes de propor um nome ilegível com confiança."""
    sem_espaco = t.replace(" ", "")
    if not sem_espaco:
        return True
    alfa = sum(1 for c in sem_espaco if c.isalpha())
    return (alfa / len(sem_espaco)) < 0.65


def limpar_titulo_candidato(texto: str):
    if not texto:
        return None
    t = re.sub(r"\s+", " ", texto).strip()
    if len(t) < 4:
        return None
    if RE_LIXO_METADADO.match(t):
        return None
    if RE_PARECE_ARQUIVO_DE_OUTRO_PROGRAMA.search(t):
        return None
    if RE_SO_EXTENSAO.match(t):
        return None
    if sum(1 for c in t if c.isalnum()) < 4:
        return None
    # texto duplicado (efeito de sombra/contorno no titulo da capa faz o
    # mesmo texto aparecer 2x sobreposto) que nao foi limpo antes de chegar
    # aqui, ou nome com letra espaçada — os dois sao sinal de extração
    # quebrada, mais seguro rejeitar (cai pro próximo método, ou fica "sem
    # título identificável") do que propor um nome errado com confiança.
    if RE_PALAVRA_REPETIDA.search(t):
        return None
    if _parece_letra_espacada(t):
        return None
    # rótulo "Título Original:" achado certo, mas o OCR da página de
    # créditos estava tão ruim que o texto do título virou quase só
    # símbolo/número solto — melhor "sem título identificável" do que
    # propor um nome ilegível com confiança.
    if _muito_ruido_de_ocr(t):
        return None
    return t


PAGINAS_CREDITOS = 15
# tolera várias formas que OCR ruim de página de créditos escaneada
# distorce esse rótulo, vistas em arquivos reais:
#   "t?"          -> perde a letra inicial ("ítulo original: ...")
#   "\s*" no meio -> separa letras ("T ítulo Original: ...", "O riginal")
#   "[:;]?"       -> troca ":" por ";", ou perde a pontuação de vez
#                    ("Titulo Original; ...", "Título onginal Clanbook...")
#   "(?!s)"       -> BUG REAL que isso corrigiu: sem essa checagem, "[:;]?"
#                    opcional deixava "Títulos originais: ..." (frase comum,
#                    plural) casar também, comendo o "T í t u l o" e sobrando
#                    só "s originais: ..." como "título" — rejeita qualquer
#                    coisa que continue com "s" logo depois de "tulo".
RE_ROTULO_TITULO = re.compile(
    r"^t?\s*[íi]tulo(?!s)\s*(?:o\s*riginal)?\s*[:;]?\s*(.+)$", re.IGNORECASE
)


def extrair_titulo_rotulo_creditos(caminho: Path):
    """Livro traduzido costuma ter uma página de créditos com uma linha
    tipo 'Título Original: Forged by Dragon's Fire' — quando existe, é o
    sinal mais confiável que tem (é literalmente rotulado como o título),
    bem mais confiável que 'maior fonte da capa', que às vezes pega o
    slogan da coleção em vez do título do livro específico."""
    doc = fitz.open(str(caminho))
    try:
        limite = min(doc.page_count, PAGINAS_CREDITOS)
        for i in range(limite):
            for linha in doc[i].get_text("text").splitlines():
                m = RE_ROTULO_TITULO.match(linha.strip())
                if m:
                    candidato = limpar_titulo_candidato(m.group(1))
                    if candidato:
                        return candidato
        return None
    finally:
        doc.close()


def extrair_titulo_metadado(caminho: Path):
    doc = fitz.open(str(caminho))
    try:
        return limpar_titulo_candidato(doc.metadata.get("title") or "")
    finally:
        doc.close()


def extrair_titulo_maior_fonte(caminho: Path):
    """Olha só a primeira página: pega o(s) texto(s) com o maior tamanho de
    fonte no terço de cima — normalmente é o título."""
    doc = fitz.open(str(caminho))
    try:
        if doc.page_count == 0:
            return None
        pagina = doc[0]
        altura = pagina.rect.height
        candidatos = []  # (tamanho_fonte, y0, texto)
        for bloco in pagina.get_text("dict").get("blocks", []):
            for linha in bloco.get("lines", []):
                for span in linha.get("spans", []):
                    texto = span.get("text", "").strip()
                    if not texto:
                        continue
                    y0, x0 = span["bbox"][1], span["bbox"][0]
                    if y0 > altura * 0.4:
                        continue
                    candidatos.append((span["size"], y0, x0, texto))
        if not candidatos:
            return None
        maior = max(c[0] for c in candidatos)
        # ordena por posicao de leitura (linha, depois esquerda->direita) —
        # nao só por y0, senao span de mesma altura (ex: titulo + sua sombra
        # decorativa desenhada por cima) pode sair fora de ordem.
        linha_titulo = sorted((c for c in candidatos if c[0] >= maior * 0.92), key=lambda c: (c[1], c[2]))
        # efeito de sombra/contorno costuma desenhar o MESMO texto de novo
        # bem perto (mesma linha, texto identico) — descarta a repeticao
        # adjacente antes de juntar, senao vira "Titulo Titulo".
        textos = []
        for _, _, _, texto in linha_titulo:
            if textos and textos[-1].strip().casefold() == texto.strip().casefold():
                continue
            textos.append(texto)
        return limpar_titulo_candidato(" ".join(textos))
    finally:
        doc.close()


def extrair_titulo_primeira_linha(caminho: Path):
    doc = fitz.open(str(caminho))
    try:
        if doc.page_count == 0:
            return None
        for linha in doc[0].get_text("text").splitlines():
            candidato = limpar_titulo_candidato(linha)
            if candidato:
                return candidato
        return None
    finally:
        doc.close()


def extrair_titulo(caminho: Path):
    """Tenta os métodos em ordem, para no primeiro que der um título
    plausível. Devolve (titulo_ou_None, metodo_usado).

    Rótulo de créditos vem primeiro porque é o único método que não é
    palpite: o próprio livro rotula aquele texto como 'o título'. Os
    outros dois são inferência (maior letra da capa, primeira linha) e já
    mostraram na prática que erram — pegam slogan da coleção ou subtítulo
    em vez do título do livro específico."""
    for func, nome_metodo in (
        (extrair_titulo_rotulo_creditos, "título original (créditos)"),
        (extrair_titulo_metadado, "metadado do PDF"),
        (extrair_titulo_maior_fonte, "maior fonte da 1ª página"),
        (extrair_titulo_primeira_linha, "primeira linha da 1ª página"),
    ):
        try:
            t = func(caminho)
        except Exception:
            continue
        if t:
            return t, nome_metodo
    return None, ""


def sanitizar_nome_arquivo(titulo: str) -> str:
    nome = RE_INVALIDO_WINDOWS.sub("", titulo)
    nome = re.sub(r"\s+", " ", nome).strip(" .")
    if len(nome) > LIMITE_NOME:
        nome = nome[:LIMITE_NOME].rstrip()
    return nome or "sem_titulo"


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def coletar_pdfs(alvo: Path):
    return sorted(f for f in _walk_podado(alvo) if f.suffix.lower() == ".pdf" and not f.name.startswith("~$"))


def destino_livre(pasta: Path, stem: str, suffix: str) -> Path:
    destino = pasta / f"{stem}{suffix}"
    n = 1
    while destino.exists():
        destino = pasta / f"{stem} ({n}){suffix}"
        n += 1
    return destino


def localizar_md_correspondente(alvo: Path, pdf: Path):
    """Acha o .md pareado com esse PDF dentro de MARKDOWN\\, se existir,
    preservando a mesma subpasta relativa."""
    md_dir = alvo / "MARKDOWN"
    if not md_dir.exists():
        return None
    try:
        rel = pdf.relative_to(alvo)
    except ValueError:
        return None
    candidato = md_dir / rel.with_suffix(".md")
    return candidato if candidato.exists() else None


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--aplicar", action="store_true", help="renomeia de verdade; sem isso só mostra o plano")
    ap.add_argument("--todos", action="store_true", help="propõe renomear até quem já tem nome com sentido")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("renomear_titulo", alvo)
    print(f"Log desta rodada: {log_path}")

    if fitz is None:
        print("Falta instalar: pip install -r requirements.txt (precisa do pymupdf pra ler o PDF)")
        sys.exit(1)

    pdfs = coletar_pdfs(alvo)
    print(f"PDF encontrados: {len(pdfs)}")

    state_path = alvo / "_renomear_titulo_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}

    inicio = time.time()
    tempo_esgotado = False
    erros = ColetorDeErros()
    propostas = []      # (pdf, nome_novo, metodo, era_generico, vai_mexer)
    sem_titulo = []
    ja_com_nome_certo = 0
    n_pdfs = len(pdfs)

    for i, pdf in enumerate(pdfs, 1):
        if time.time() - inicio > BUDGET_SEGUNDOS:
            tempo_esgotado = True
            break
        # linha de progresso -- sozinha, sem mudar nenhum "continue"/branch
        # existente abaixo, pra nao arriscar mexer na logica de extracao de
        # titulo (esse script ja teve incidente por causa de cache/logica
        # mal invalidada, entao aqui o cuidado e nao tocar no que decide o
        # titulo, so anunciar o progresso do escaneamento).
        print(f"  [{i:>{len(str(n_pdfs))}}/{n_pdfs}] {pdf.name}")
        try:
            stat = pdf.stat()
        except OSError as e:
            erros.registrar(str(pdf), str(e))
            continue
        fingerprint = f"{stat.st_size}:{int(stat.st_mtime)}"
        chave = str(pdf)
        cache = state.get(chave)
        if cache and cache.get("fingerprint") == fingerprint and cache.get("versao") == VERSAO_LOGICA:
            titulo, metodo = cache["titulo"], cache["metodo"]
        else:
            titulo, metodo = extrair_titulo(pdf)
            state[chave] = {"fingerprint": fingerprint, "titulo": titulo, "metodo": metodo, "versao": VERSAO_LOGICA}

        era_generico = nome_parece_sem_sentido(pdf.stem)

        if not titulo:
            sem_titulo.append((pdf, era_generico))
            continue

        nome_novo = sanitizar_nome_arquivo(titulo)
        if nome_novo.lower() == pdf.stem.lower():
            ja_com_nome_certo += 1
            continue

        vai_mexer = era_generico or args.todos
        propostas.append((pdf, nome_novo, metodo, era_generico, vai_mexer))

        # imprime aqui (linha por arquivo) só no modo plano — o painel usa
        # essas linhas pra preencher a tabela de resultados em tempo real,
        # igual já faz com organizar.py e converter.py.
        if not args.aplicar:
            status = "seria renomeado" if vai_mexer else "ignorado, nome não parece sem sentido"
            print(f"  {pdf.name} -> {nome_novo}{pdf.suffix}  ({status})")

    escrever_json_atomico(state_path, state)

    renomeados = 0
    mds_renomeados = 0
    if args.aplicar:
        restaurar_linhas = []
        n_propostas = len(propostas)
        for i, (pdf, nome_novo, metodo, era_generico, vai_mexer) in enumerate(propostas, 1):
            tag = f"[{i:>{len(str(n_propostas))}}/{n_propostas}] "
            if not vai_mexer:
                print(f"  {tag}{pdf.name} -> {nome_novo}{pdf.suffix}  (ignorado, nome não parece sem sentido)")
                continue
            destino = destino_livre(pdf.parent, nome_novo, pdf.suffix)
            ok, erro = mover_seguro(pdf, destino)
            if not ok:
                erros.registrar(str(pdf), erro)
                print(f"  {tag}{pdf.name} -> ERRO: {erro}")
                continue
            renomeados += 1
            print(f"  {tag}{pdf.name} -> {destino.name}  (renomeado)")
            restaurar_linhas.append(f"- `{destino.name}` ← veio de `{pdf.name}`  ({metodo})")

            md_correspondente = localizar_md_correspondente(alvo, pdf)
            if md_correspondente:
                destino_md = destino_livre(md_correspondente.parent, destino.stem, ".md")
                ok_md, erro_md = mover_seguro(md_correspondente, destino_md)
                if ok_md:
                    mds_renomeados += 1
                else:
                    erros.registrar(str(md_correspondente), erro_md)

        if restaurar_linhas:
            rel_dir = alvo / "relatorios"
            rel_dir.mkdir(exist_ok=True)
            restaurar_path = rel_dir / "RENOMEACOES.md"
            hoje = date.today().isoformat()
            cabecalho = f"\n## Renomeados em {hoje}\n\n"
            anterior = restaurar_path.read_text(encoding="utf-8") if restaurar_path.exists() else ""
            restaurar_path.write_text(anterior + cabecalho + "\n".join(restaurar_linhas) + "\n", encoding="utf-8")

    # --- relatorio ---
    rel_dir = alvo / "relatorios"
    rel_dir.mkdir(exist_ok=True)
    hoje = date.today().isoformat()
    rel_path = rel_dir / f"RENOMEAR_TITULO_{hoje}.md"
    linhas = [f"# Renomear por título — {hoje}\n", f"Pasta: `{alvo}`\n"]
    linhas.append("## Resumo\n")
    linhas.append(f"- PDF analisados: **{len(pdfs)}**")
    linhas.append(f"- Já tinham o nome certo (título = nome do arquivo): **{ja_com_nome_certo}**")
    linhas.append(f"- Sem título identificável: **{len(sem_titulo)}**")
    linhas.append(f"- Proposta de renomeação: **{len(propostas)}** ({sum(1 for p in propostas if p[3])} com nome genérico, {sum(1 for p in propostas if not p[3])} com nome já ok)")
    if args.aplicar:
        linhas.append(f"- Renomeados de verdade nesta rodada: **{renomeados}** PDF + **{mds_renomeados}** .md correspondente")
    linhas.append("")

    if propostas:
        linhas.append("## Propostas\n")
        linhas.append("| Nome atual | Nome novo | Método | Nome atual era genérico | " + ("Renomeado" if args.aplicar else "Seria renomeado") + " |")
        linhas.append("|---|---|---|---|---|")
        for pdf, nome_novo, metodo, era_generico, vai_mexer in propostas:
            linhas.append(f"| `{pdf.name}` | `{nome_novo}{pdf.suffix}` | {metodo} | {'sim' if era_generico else 'não'} | {'sim' if (vai_mexer and args.aplicar) else ('sim' if vai_mexer else 'não — rode com --todos')} |")
        linhas.append("")

    if sem_titulo:
        linhas.append("## Sem título identificável (nome não muda)\n")
        for pdf, era_generico in sem_titulo:
            marca = " — nome atual parece genérico, revise manualmente" if era_generico else ""
            linhas.append(f"- `{pdf.relative_to(alvo)}`{marca}")
        linhas.append("")

    rel_path.write_text("\n".join(linhas), encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"  {len(pdfs)} PDF | {ja_com_nome_certo} já com nome certo | {len(sem_titulo)} sem título identificável")
    print(f"  {len(propostas)} proposta(s) de renomeação")
    if args.aplicar:
        print(f"  {renomeados} PDF + {mds_renomeados} .md renomeado(s) de verdade")
        print(f"  Detalhe: {alvo / 'relatorios' / 'RENOMEACOES.md'}")
    else:
        print(f"  Nada foi renomeado ainda — rode com --aplicar quando conferir o relatório.")
    print(f"  Relatório completo: {rel_path.relative_to(alvo)}")
    if tempo_esgotado:
        print(f"\n  Tempo desta chamada esgotado — rode de novo pra continuar (o que já foi lido fica em cache).")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
