#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
limpar_pdfs_duplicados.py — acha PDF com conteúdo byte a byte IDÊNTICO em
qualquer lugar da biblioteca (mesmo livro baixado 2x, às vezes com nome
completamente diferente) e move as cópias extras pra _APAGAR\\.

Diferente de qualidade.py + limpar_duplicatas.py (que comparam o CONTEÚDO
DE TEXTO do .md já convertido, e por isso só funcionam depois que a
biblioteca já passou por converter.py), este script compara o PDF original
diretamente por hash de conteúdo — funciona em qualquer biblioteca, mesmo
uma que ainda não converteu nada. Só pega cópia exata; não detecta duas
edições/scans diferentes do mesmo livro (isso exigiria comparar o texto,
não os bytes).

De cada grupo de duplicata, mantém a cópia de nome mais descritivo (mesmo
critério de limpar_duplicatas.py) e move o resto. Nada é apagado de
verdade — fica em _APAGAR\\RESTAURAR.md pra desfazer na mão se precisar.

Uso:
  python limpar_pdfs_duplicados.py                    -> a partir da pasta do projeto
  python limpar_pdfs_duplicados.py "C:\\uma\\biblioteca"
  python limpar_pdfs_duplicados.py "C:\\uma\\biblioteca" --dry-run -> só mostra o plano
"""
import argparse
import io
import os
import sys
from datetime import date
from pathlib import Path

from _utils import encontrar_duplicados_por_conteudo, mover_seguro, ColetorDeErros, iniciar_log
from limpar_duplicatas import pontuar_nome

if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios", "_APAGAR"}


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def coletar_pdfs(alvo: Path):
    return [f for f in _walk_podado(alvo) if f.suffix.lower() == ".pdf"]


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--dry-run", action="store_true", help="só mostra o plano, não move nada")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("limpar_pdfs_duplicados", alvo)
    print(f"Log desta rodada: {log_path}")
    dry = args.dry_run
    prefixo = "[DRY-RUN] " if dry else ""
    erros = ColetorDeErros()

    pdfs = coletar_pdfs(alvo)
    print(f"PDF encontrados: {len(pdfs)}")

    grupos = encontrar_duplicados_por_conteudo(pdfs)
    if not grupos:
        print("Nenhum PDF duplicado (conteúdo idêntico) encontrado. Nada a fazer.")
        return

    apagar_dir = alvo / "_APAGAR"
    if not dry:
        apagar_dir.mkdir(exist_ok=True)

    log = []
    movidos = 0
    espaco_liberado = 0

    # achata os grupos numa lista só de itens antes de processar -- só pra
    # poder mostrar "[i/n]" com o total de CÓPIAS EXTRAS de verdade (o que
    # importa pro progresso), em vez de um contador por grupo que reinicia
    # toda hora.
    itens = []
    for h, arquivos in grupos.items():
        arquivos_ordenados = sorted(arquivos, key=lambda p: pontuar_nome(str(p)))
        mantido = arquivos_ordenados[0]
        for extra in arquivos_ordenados[1:]:
            itens.append((h, mantido, extra))
    total_itens = len(itens)

    for i, (h, mantido, extra) in enumerate(itens, 1):
        tag = f"[{i:>{len(str(total_itens))}}/{total_itens}] "
        destino = apagar_dir / f"{extra.stem}__{h[:8]}{extra.suffix}"
        n = 1
        while destino.exists():
            destino = apagar_dir / f"{extra.stem}__{h[:8]}_{n}{extra.suffix}"
            n += 1
        tamanho = extra.stat().st_size if extra.exists() else 0
        ok, erro = mover_seguro(extra, destino, dry_run=dry)
        if not ok:
            erros.registrar(str(extra), erro)
            continue
        movidos += 1
        espaco_liberado += tamanho
        status = "seria movido" if dry else "movido"
        print(f"  {tag}{extra.name} -> _APAGAR\\{destino.name}  ({status}, mantido: {mantido.name})")
        log.append(f"- `{prefixo}{destino.name}` ← veio de `{extra}`  (mantido: `{mantido}`)")

    if not dry and log:
        hoje = date.today().isoformat()
        restaurar_path = apagar_dir / "RESTAURAR.md"
        cabecalho = [
            f"\n## PDF duplicados movidos em {hoje}\n",
            "Nada foi apagado — só movido. Pra desfazer, mova o arquivo de volta pro",
            "caminho indicado.\n",
        ]
        anterior = restaurar_path.read_text(encoding="utf-8") if restaurar_path.exists() else ""
        restaurar_path.write_text(anterior + "\n".join(cabecalho) + "\n".join(log) + "\n", encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"  {len(grupos)} grupo(s) de duplicata encontrado(s)")
    print(f"  {prefixo}{movidos} cópia(s) extra {'seriam ' if dry else ''}movida(s) pra _APAGAR\\ "
          f"(~{espaco_liberado / (1024**3):.2f} GB {'seriam ' if dry else ''}liberado(s))")
    if not dry and movidos:
        print(f"  Detalhe: {apagar_dir / 'RESTAURAR.md'}")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
