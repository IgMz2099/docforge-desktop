#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
desfazer_renomeacoes.py — desfaz a última rodada de renomear_titulo.py numa
biblioteca, lendo relatorios\\RENOMEACOES.md e devolvendo cada arquivo pro
nome anterior. Existe pra quando uma renomeação em lote sai errada (ex: o
título extraído era lixo) e "desfazer na mão" não é viável com dezenas de
arquivo.

Por padrão desfaz só o bloco mais recente (data mais nova) do arquivo de
log. Use --data AAAA-MM-DD pra escolher outro bloco.

Como o log só guarda o nome do arquivo (não a subpasta), a busca é
recursiva dentro da pasta: se achar exatamente 1 arquivo com aquele nome,
restaura; se achar 0 ou mais de 1, pula e avisa (pra não arriscar restaurar
o arquivo errado).

Uso:
  python desfazer_renomeacoes.py "C:\\uma\\biblioteca"                  -> só mostra o plano
  python desfazer_renomeacoes.py "C:\\uma\\biblioteca" --aplicar        -> desfaz de verdade
  python desfazer_renomeacoes.py "C:\\uma\\biblioteca" --data 2026-08-03 --aplicar
"""
import argparse
import io
import os
import re
import sys
from pathlib import Path

from _utils import mover_seguro, ColetorDeErros, iniciar_log

if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "_APAGAR"}

RE_CABECALHO_BLOCO = re.compile(r"^##\s*Renomeados em\s*(\d{4}-\d{2}-\d{2})\s*$")
RE_LINHA_RENOMEACAO = re.compile(r"^-\s*`(?P<novo>[^`]+)`\s*←\s*veio de\s*`(?P<original>[^`]+)`")


def ler_blocos(caminho_log: Path):
    """Devolve {data: [(novo, original), ...]} lendo o RENOMEACOES.md."""
    blocos = {}
    data_atual = None
    for linha in caminho_log.read_text(encoding="utf-8").splitlines():
        m_cabecalho = RE_CABECALHO_BLOCO.match(linha.strip())
        if m_cabecalho:
            data_atual = m_cabecalho.group(1)
            blocos.setdefault(data_atual, [])
            continue
        m_linha = RE_LINHA_RENOMEACAO.match(linha.strip())
        if m_linha and data_atual:
            blocos[data_atual].append((m_linha.group("novo"), m_linha.group("original")))
    return blocos


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def localizar_por_nome(alvo: Path, nome: str):
    """Acha arquivo(s) com esse nome exato em qualquer subpasta. Devolve a
    lista de caminhos encontrados (pra chamador decidir o que fazer se não
    for exatamente 1)."""
    return [f for f in _walk_podado(alvo) if f.name == nome]


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--data", default=None, help="data do bloco a desfazer (AAAA-MM-DD); padrão: a mais recente")
    ap.add_argument("--aplicar", action="store_true", help="desfaz de verdade; sem isso só mostra o plano")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("desfazer_renomeacoes", alvo)
    print(f"Log desta rodada: {log_path}")

    caminho_registro = alvo / "relatorios" / "RENOMEACOES.md"
    if not caminho_registro.exists():
        print(f"Não achei {caminho_registro} — nada pra desfazer nessa pasta.")
        sys.exit(0)

    blocos = ler_blocos(caminho_registro)
    if not blocos:
        print("RENOMEACOES.md existe mas não tem nenhum bloco reconhecível.")
        sys.exit(0)

    data_escolhida = args.data or max(blocos.keys())
    if data_escolhida not in blocos:
        print(f"Não achei bloco da data {data_escolhida}. Datas disponíveis: {', '.join(sorted(blocos.keys()))}")
        sys.exit(1)

    # se a mesma pasta rodou renomear_titulo.py --aplicar mais de uma vez no
    # mesmo dia, o bloco acumula as duas rodadas em sequencia (a segunda
    # rodada pode ter renomeado de novo um arquivo que a primeira ja tinha
    # mexido). Desfazer tem que ir do mais recente pro mais antigo, senao
    # procura pelo nome errado.
    entradas = list(reversed(blocos[data_escolhida]))
    print(f"Bloco escolhido: {data_escolhida} ({len(entradas)} renomeação(ões) registrada(s), desfazendo da mais recente pra mais antiga)")

    erros = ColetorDeErros()
    restaurados = 0
    pulados = []
    n = len(entradas)

    for i, (novo, original) in enumerate(entradas, 1):
        tag = f"[{i:>{len(str(n))}}/{n}] "
        candidatos = localizar_por_nome(alvo, novo)
        if len(candidatos) == 0:
            pulados.append((novo, original, "arquivo atual não encontrado (já foi mexido de novo depois?)"))
            continue
        if len(candidatos) > 1:
            pulados.append((novo, original, f"achei {len(candidatos)} arquivos com esse nome, ambíguo — pule e restaure na mão"))
            continue

        atual = candidatos[0]
        destino = atual.parent / original
        if destino.exists():
            pulados.append((novo, original, "já existe um arquivo com o nome original nessa pasta — não sobrescrevo"))
            continue

        status = "restaurado" if args.aplicar else "seria restaurado"
        print(f"  {tag}{atual.name} -> {original}  ({status})")
        if args.aplicar:
            ok, erro = mover_seguro(atual, destino)
            if ok:
                restaurados += 1
            else:
                erros.registrar(str(atual), erro)
        else:
            restaurados += 1

    print(f"\n{'='*60}")
    if args.aplicar:
        print(f"  {restaurados} arquivo(s) restaurado(s) de verdade pro nome original.")
    else:
        print(f"  {restaurados} arquivo(s) seriam restaurados — rode com --aplicar pra valer.")
    if pulados:
        print(f"  {len(pulados)} pulado(s):")
        for novo, original, motivo in pulados:
            print(f"    - `{novo}` (viria de `{original}`): {motivo}")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
