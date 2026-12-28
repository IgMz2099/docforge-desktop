#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
refazer_ocr.py — pega os `.md` que qualidade.py sinalizou como suspeitos
(texto quebrado, quase vazio, ruído de OCR), manda esse `.md` ruim pra
`_APAGAR\\ocr-ruim\\` (nunca apaga) e recoloca o PDF original na fila de OCR
da biblioteca dele — assim, da próxima vez que rodar `ocr_app.py`/`ocr_cli.py`
ali, ele reprocessa esse PDF via OCR de imagem, o que costuma corrigir tanto
ruído de scan quanto texto "colado" (extração digital de PDF malformado).

Só mexe em arquivo que consegue achar o PDF original correspondente com
segurança (nome exatamente igual, um candidato só). O resto fica listado
pra revisão manual.

Precisa que qualidade.py já tenha rodado (completo) nessa mesma pasta —
é ele que gera o `_qualidade_state.json` com os suspeitos.

Uso:
  python refazer_ocr.py                    -> a partir da pasta do projeto
  python refazer_ocr.py "C:\\VAULT-BIBLIOTECAS"   -> vault inteiro
  python refazer_ocr.py "C:\\uma\\biblioteca"      -> uma biblioteca só
  python refazer_ocr.py "C:\\uma\\biblioteca" --dry-run -> só mostra o plano, não move nada
"""
import argparse
import io
import json
import os
import re
import sys
from pathlib import Path

from _utils import mover_seguro, escrever_json_atomico, ColetorDeErros, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

RE_BIBLIOTECA_VAULT = re.compile(r"^\d+-Biblioteca", re.IGNORECASE)
PT_HINT = re.compile(r"[ãõáéíóúâêôçÃÕÁÉÍÓÚÂÊÔÇ]")
EXTS_ORIGINAL = {".pdf", ".doc", ".docx", ".epub", ".ppt", ".pptx"}
IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios", "_APAGAR", "MARKDOWN"}


def eh_pasta_vault(base: Path) -> bool:
    return any(p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name) for p in base.iterdir())


def localizar_biblioteca_root(alvo: Path, nome_biblioteca: str) -> Path:
    if eh_pasta_vault(alvo):
        candidato = alvo / nome_biblioteca
        if candidato.exists():
            return candidato
    return alvo


def localizar_original(biblioteca_root: Path, stem: str):
    candidatos = []
    for root, dirs, files in os.walk(biblioteca_root):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            p = Path(root) / name
            if p.stem == stem and p.suffix.lower() in EXTS_ORIGINAL:
                candidatos.append(p)
    return candidatos[0] if len(candidatos) == 1 else None


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--dry-run", action="store_true", help="só mostra o plano, não move nada")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("refazer_ocr", alvo)
    print(f"Log desta rodada: {log_path}")
    dry = args.dry_run
    prefixo = "[DRY-RUN] " if dry else ""
    erros = ColetorDeErros()

    state_path = alvo / "_qualidade_state.json"
    if not state_path.exists():
        print(f"Não achei {state_path.name}. Rode qualidade.py nessa pasta primeiro (precisa estar completo).")
        sys.exit(1)

    resultados = json.loads(state_path.read_text(encoding="utf-8"))["resultados"]
    suspeitos = [(f, r) for f, r in resultados.items() if r.get("suspeito") and Path(f).exists()]
    print(f"{prefixo}Suspeitos encontrados: {len(suspeitos)}")

    if not suspeitos:
        print("Nada suspeito pra reprocessar. Nada a fazer.")
        return

    filas_por_biblioteca = {}  # biblioteca_root -> {"fila_en": [...], "fila_pt": [...]}
    md_movidos = 0
    sem_original = []

    for f, r in suspeitos:
        origem_md = Path(f)
        nome_biblioteca = r.get("biblioteca", alvo.name)
        biblioteca_root = localizar_biblioteca_root(alvo, nome_biblioteca)

        original = localizar_original(biblioteca_root, origem_md.stem)
        if not original or original.suffix.lower() != ".pdf":
            # so a fila de OCR sabe lidar com PDF — .doc/.epub/etc precisam de
            # tratamento manual (reabrir e salvar de novo, por exemplo)
            sem_original.append((f, r.get("motivo", "")))
            continue

        # move o .md ruim pra _APAGAR/ocr-ruim (dentro da propria biblioteca)
        apagar_dir = biblioteca_root / "_APAGAR" / "ocr-ruim"
        destino_md = apagar_dir / origem_md.name
        n = 1
        while destino_md.exists():
            destino_md = apagar_dir / f"{origem_md.stem}_{n}{origem_md.suffix}"
            n += 1
        ok, erro = mover_seguro(origem_md, destino_md, dry_run=dry)
        if not ok:
            erros.registrar(str(origem_md), erro)
            continue
        md_movidos += 1

        rel = original.relative_to(biblioteca_root)
        fila = filas_por_biblioteca.setdefault(biblioteca_root, {"fila_en": [], "fila_pt": []})
        chave = "fila_pt" if PT_HINT.search(str(rel)) else "fila_en"
        if str(rel) not in fila[chave]:
            fila[chave].append(str(rel))

    # grava/mescla a fila de OCR de cada biblioteca afetada
    for biblioteca_root, nova_fila in filas_por_biblioteca.items():
        fila_path = biblioteca_root / "_ocr_fila.json"
        fila_atual = {"fila_en": [], "fila_pt": []}
        if fila_path.exists():
            fila_atual = json.loads(fila_path.read_text(encoding="utf-8"))
        for chave in ("fila_en", "fila_pt"):
            for rel in nova_fila[chave]:
                if rel not in fila_atual.setdefault(chave, []):
                    fila_atual[chave].append(rel)
        escrever_json_atomico(fila_path, fila_atual, dry_run=dry)

        # tira do checkpoint de OCR qualquer marca de "done" pra esses arquivos,
        # senao o motor de OCR pula achando que ja converteu
        estado_path = biblioteca_root / "_ocr_state.json"
        if estado_path.exists():
            estado = json.loads(estado_path.read_text(encoding="utf-8"))
            reprocessar = set(nova_fila["fila_en"] + nova_fila["fila_pt"])
            estado["done"] = [d for d in estado.get("done", []) if d not in reprocessar]
            estado["failed"] = [d for d in estado.get("failed", []) if d not in reprocessar]
            escrever_json_atomico(estado_path, estado, dry_run=dry)

    print(f"\n{'='*60}")
    print(f"  {prefixo}{md_movidos} .md ruim(ns) {'seriam ' if dry else ''}movido(s) pra _APAGAR\\ocr-ruim\\ (por biblioteca)")
    print(f"  {len(filas_por_biblioteca)} biblioteca(s) com fila de OCR atualizada:")
    for biblioteca_root, fila in filas_por_biblioteca.items():
        print(f"    - {biblioteca_root.name}: {len(fila['fila_en'])} inglês, {len(fila['fila_pt'])} português")
    if sem_original:
        print(f"\n  {len(sem_original)} suspeito(s) sem PDF original encontrado com segurança — revise manualmente:")
        for f, motivo in sem_original[:20]:
            print(f"    - {f}  ({motivo})")
        if len(sem_original) > 20:
            print(f"    ... e mais {len(sem_original) - 20}")
    print(f"\n  Próximo passo: rode ocr_app.py (ou o botão OCR do painel) em cada biblioteca listada acima.")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
