#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
separar_md.py — separa os `.md` que estão soltos junto com os PDFs (dentro
das pastas de tema) e os move pra uma árvore MARKDOWN\\ paralela, no mesmo
caminho relativo — a mesma convenção usada nas outras bibliotecas
(=Markdowns\\, Hipnose-MARKDOWN\\). Útil depois de reorganizar pastas na mão.

Se o arquivo já existir em MARKDOWN\\ no mesmo caminho, a cópia solta é
considerada redundante e vai pra _APAGAR\\ (nunca é apagada de verdade).

Uso:
  python separar_md.py                    -> a partir da pasta do projeto
  python separar_md.py "C:\\uma\\biblioteca"
  python separar_md.py "C:\\uma\\biblioteca" --dry-run -> só mostra o plano, não move nada
"""
import argparse
import io
import os
import sys
from pathlib import Path

from _utils import mover_seguro, ColetorDeErros, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios"}


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--dry-run", action="store_true", help="só mostra o plano, não move nada")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("separar_md", alvo)
    print(f"Log desta rodada: {log_path}")
    dry = args.dry_run
    prefixo = "[DRY-RUN] " if dry else ""
    erros = ColetorDeErros()
    markdown_dir = alvo / "MARKDOWN"
    apagar_dir = alvo / "_APAGAR"

    soltos = []
    for root, dirs, files in os.walk(alvo):
        rel_root = Path(root).relative_to(alvo)
        if rel_root.parts and rel_root.parts[0] in ("MARKDOWN", "_APAGAR"):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            if name.lower().endswith(".md"):
                soltos.append(Path(root) / name)

    if not soltos:
        print("Nenhum .md solto fora de MARKDOWN\\. Nada a fazer.")
        return

    print(f"{prefixo}Encontrei {len(soltos)} .md solto(s) fora de MARKDOWN\\.")

    movidos_md = apagados_dup = 0
    log = []
    for s in soltos:
        rel = s.relative_to(alvo)
        destino = markdown_dir / rel
        if destino.exists():
            if not dry:
                apagar_dir.mkdir(exist_ok=True)
            alvo_apagar = apagar_dir / f"{s.stem}__ja-existia-em-MARKDOWN{s.suffix}"
            n = 1
            while alvo_apagar.exists():
                alvo_apagar = apagar_dir / f"{s.stem}__ja-existia-em-MARKDOWN_{n}{s.suffix}"
                n += 1
            ok, erro = mover_seguro(s, alvo_apagar, dry_run=dry)
            if not ok:
                erros.registrar(str(s), erro)
                continue
            apagados_dup += 1
            log.append(f"- `{prefixo}{alvo_apagar.name}` ← veio de `{s}`  (já existia em `MARKDOWN\\{rel}`)")
        else:
            ok, erro = mover_seguro(s, destino, dry_run=dry)
            if not ok:
                erros.registrar(str(s), erro)
                continue
            movidos_md += 1

    if log and not dry:
        apagar_dir.mkdir(exist_ok=True)
        restaurar_path = apagar_dir / "RESTAURAR.md"
        cabecalho = "\n## .md soltos redundantes (já existiam em MARKDOWN\\) — separar_md.py\n\n"
        try:
            conteudo_anterior = restaurar_path.read_text(encoding="utf-8") if restaurar_path.exists() else ""
            restaurar_path.write_text(conteudo_anterior + cabecalho + "\n".join(log) + "\n", encoding="utf-8")
        except OSError as e:
            erros.registrar("RESTAURAR.md", f"{type(e).__name__}: {e}")

    print(f"\n{'='*60}")
    print(f"  {movidos_md} .md {'seriam ' if dry else ''}movido(s) pra MARKDOWN\\ (não existiam lá)")
    print(f"  {apagados_dup} .md solto(s) {'seriam ' if dry else ''}descartado(s) pra _APAGAR\\ (já existiam em MARKDOWN\\)")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
