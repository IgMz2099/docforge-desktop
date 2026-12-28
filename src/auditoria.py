#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auditoria.py — passo 2 do pipeline (depois de organizar, antes de converter).
Olha cada documento e classifica o que ele realmente precisa ANTES de mexer
em qualquer coisa: PDF com camada de texto (conversão direta, rápida), PDF
sem camada de texto/escaneado (precisa de OCR), Word/PowerPoint/Excel/epub
(sempre conversão direta, não existe OCR pra esses formatos aqui), ou já
convertido (tem .md correspondente, nada a fazer).

Pra descobrir se um PDF tem camada de texto, abre e tenta extrair texto das
primeiras páginas — não salva nada, só olha. Rápido comparado a converter
(que extrai o livro inteiro) ou a OCR (que é o caro de verdade).

Com checkpoint (_auditoria_pdf_state.json): PDF já classificado antes e que
não mudou de tamanho/data não é reaberto de novo.

Regra: PDF dentro de .zip/.rar conta como já resolvido manualmente (não
entra como pendente).

Uso:
  python auditoria.py                    -> audita a partir da pasta do projeto
  python auditoria.py "C:\\outra\\pasta"   -> audita uma pasta especifica

Gera:
  relatorios/AUDITORIA_<data>.md   (relatorio legivel, com o que cada
                                     arquivo pendente realmente precisa)
  _ocr_fila.json                   (só os PDFs de verdade escaneados —
                                     não o pendente que só falta rodar
                                     converter.py)
"""
import sys
import io
import json
import os
import re
import time
from datetime import date
from pathlib import Path
from _utils import escrever_json_atomico, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

try:
    import fitz  # pymupdf
except ImportError:
    fitz = None

CONVERTIVEIS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".epub"}
IGNORAR_DIRS = {".venv", "__pycache__", ".claude", ".git", ".obsidian",
                "_ferramentas", "MARKDOWN", "_antigos", "relatorios"}

PT_HINT = re.compile(r"[ãõáéíóúâêôçÃÕÁÉÍÓÚÂÊÔÇ]")
LIMIAR_CARACTERES_DIGITAL = 50  # acima disso, considera que tem camada de texto de verdade
PAGINAS_AMOSTRA = 3  # nao precisa ler o PDF inteiro pra saber se tem texto
BUDGET_SEGUNDOS = 25


def norm_stem(p: Path) -> str:
    return p.stem.strip().lower()


def _walk_podado(base: Path, pastas_ignorar=None):
    """os.walk que poda diretorios pesados/irrelevantes ANTES de entrar neles
    (rglob nao poda, entra em tudo e so filtra depois — inviavel em pastas
    com .venv ou node_modules dentro)."""
    ignorar = IGNORAR_DIRS if pastas_ignorar is None else pastas_ignorar
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ignorar and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def coletar_arquivos(base: Path, exts):
    return [f for f in _walk_podado(base) if f.suffix.lower() in exts]


def coletar_md(base: Path):
    md_dir = base / "MARKDOWN"
    if not md_dir.exists():
        return []
    return [f for f in _walk_podado(md_dir, pastas_ignorar=set()) if f.suffix.lower() == ".md"]


def coletar_zips(base: Path):
    return [f for f in _walk_podado(base) if f.suffix.lower() in (".zip", ".rar")]


def classificar_idioma(rel: str) -> str:
    return "por" if PT_HINT.search(rel) else "eng"


def eh_digital(texto_amostra: str, limiar: int = LIMIAR_CARACTERES_DIGITAL) -> bool:
    """So aplica o limiar (nao abre arquivo) — separado de amostrar_pdf() pra
    poder testar sem precisar de um PDF de verdade."""
    n_alnum = sum(1 for c in texto_amostra if c.isalnum())
    return n_alnum > limiar


def amostrar_pdf(caminho: Path, paginas: int = PAGINAS_AMOSTRA) -> str:
    """Abre o PDF e extrai texto só das primeiras `paginas` — o bastante pra
    saber se tem camada de texto, sem pagar o custo de ler o livro inteiro."""
    doc = fitz.open(str(caminho))
    try:
        partes = []
        for i, pagina in enumerate(doc):
            if i >= paginas:
                break
            partes.append(pagina.get_text("text"))
        return "\n".join(partes)
    finally:
        doc.close()


def classificar_pdfs(pdfs_pendentes, state_path: Path):
    """Classifica cada PDF pendente em digital ou escaneado, usando checkpoint
    por (tamanho, mtime) — PDF que não mudou não é reaberto. Devolve
    (digitais, escaneados, erros, tempo_esgotado)."""
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    digitais, escaneados, erros = [], [], []
    inicio = time.time()
    tempo_esgotado = False

    for i, p in enumerate(pdfs_pendentes):
        if time.time() - inicio > BUDGET_SEGUNDOS:
            tempo_esgotado = True
            break
        chave = str(p)
        try:
            stat = p.stat()
        except OSError as e:
            erros.append((p, str(e)))
            continue
        fingerprint = f"{stat.st_size}:{int(stat.st_mtime)}"
        cache = state.get(chave)
        if cache and cache.get("fingerprint") == fingerprint:
            digital = cache["digital"]
        else:
            try:
                amostra = amostrar_pdf(p)
                digital = eh_digital(amostra)
            except Exception as e:
                erros.append((p, str(e)))
                continue
            state[chave] = {"fingerprint": fingerprint, "digital": digital}
        (digitais if digital else escaneados).append(p)

    escrever_json_atomico(state_path, state)
    return digitais, escaneados, erros, tempo_esgotado


def main():
    base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("auditoria", base)
    print(f"Log desta rodada: {log_path}")

    if fitz is None:
        print("Falta instalar: pip install -r requirements.txt (precisa do pymupdf pra abrir o PDF e ver se tem texto)")
        sys.exit(1)

    docs = coletar_arquivos(base, CONVERTIVEIS)
    mds = coletar_md(base)
    zips = coletar_zips(base)
    stems_md = set(norm_stem(m) for m in mds)

    pendentes = [d for d in docs if norm_stem(d) not in stems_md]
    ok = [d for d in docs if norm_stem(d) in stems_md]

    # lock files do Word (~$arquivo.docx) nao sao documentos reais
    pendentes = [p for p in pendentes if not p.name.startswith("~$")]

    pendentes_pdf = sorted(p for p in pendentes if p.suffix.lower() == ".pdf")
    pendentes_outros = sorted(p for p in pendentes if p.suffix.lower() != ".pdf")

    state_path = base / "_auditoria_pdf_state.json"
    digitais, escaneados, erros_leitura, tempo_esgotado = classificar_pdfs(pendentes_pdf, state_path)

    fila_en, fila_pt = [], []
    for p in sorted(escaneados):
        rel = str(p.relative_to(base))
        (fila_pt if classificar_idioma(rel) == "por" else fila_en).append(rel)

    fila_path = base / "_ocr_fila.json"
    escrever_json_atomico(fila_path, {"fila_en": fila_en, "fila_pt": fila_pt})

    # limpa do checkpoint de OCR qualquer arquivo que nao esteja mais pendente
    # de OCR de verdade (ex: virou digital numa reclassificacao, ou ja tem .md)
    estado_path = base / "_ocr_state.json"
    if estado_path.exists():
        estado = json.loads(estado_path.read_text(encoding="utf-8"))
        pendentes_ocr_rel = {str(p.relative_to(base)) for p in escaneados}
        estado["done"] = sorted(d for d in estado.get("done", []) if d in pendentes_ocr_rel)
        estado["failed"] = sorted(d for d in estado.get("failed", []) if d in pendentes_ocr_rel)
        escrever_json_atomico(estado_path, estado)

    # --- relatorio ---
    rel_dir = base / "relatorios"
    rel_dir.mkdir(exist_ok=True)
    hoje = date.today().isoformat()
    rel_path = rel_dir / f"AUDITORIA_{hoje}.md"

    linhas = []
    linhas.append(f"# Auditoria de conversão — {hoje}\n")
    linhas.append(f"Pasta auditada: `{base}`\n")
    linhas.append("## Resumo\n")
    linhas.append(f"- Documentos encontrados (fora de zip): **{len(docs)}**")
    linhas.append(f"- Já convertidos (.md correspondente existe): **{len(ok)}**")
    linhas.append(f"- PDF com camada de texto, pronto pra conversão direta: **{len(digitais)}**")
    linhas.append(f"- PDF escaneado, precisa de OCR: **{len(escaneados)}** ({len(fila_en)} inglês, {len(fila_pt)} português)")
    linhas.append(f"- Outro formato (Word/PowerPoint/Excel/epub), conversão direta: **{len(pendentes_outros)}**")
    linhas.append(f"- Arquivos .zip/.rar (considerados já tratados manualmente): **{len(zips)}**")
    if erros_leitura:
        linhas.append(f"- PDF que não consegui nem abrir pra classificar: **{len(erros_leitura)}** — veja detalhe abaixo")
    linhas.append("")

    if escaneados:
        linhas.append("## Pendentes — PDF escaneado (na fila de OCR)\n")
        for p in sorted(escaneados):
            linhas.append(f"- `{p.relative_to(base)}`")
        linhas.append("")

    if digitais:
        linhas.append("## Pendentes — PDF com texto (rode converter.py)\n")
        for p in sorted(digitais):
            linhas.append(f"- `{p.relative_to(base)}`")
        linhas.append("")

    if pendentes_outros:
        linhas.append("## Pendentes — outro formato (rode converter.py)\n")
        for p in sorted(pendentes_outros):
            linhas.append(f"- `{p.relative_to(base)}`")
        linhas.append("")

    if erros_leitura:
        linhas.append("## Erro ao abrir (revise manualmente — PDF pode estar corrompido)\n")
        for p, e in erros_leitura:
            linhas.append(f"- `{p.relative_to(base)}`: {e}")
        linhas.append("")

    if zips:
        linhas.append("## Zips/rars ignorados (assumidos como já tratados)\n")
        for z in zips:
            linhas.append(f"- `{z.relative_to(base)}`")
        linhas.append("")

    rel_path.write_text("\n".join(linhas), encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"  Documentos: {len(docs)} | OK: {len(ok)} | PDF digital: {len(digitais)} | PDF escaneado: {len(escaneados)} | Outro formato: {len(pendentes_outros)}")
    if erros_leitura:
        print(f"  Erro ao abrir: {len(erros_leitura)} PDF(s) — veja o relatório")
    print(f"  Fila de OCR atualizada: {len(fila_en)} em inglês, {len(fila_pt)} em português")
    print(f"  Relatório: {rel_path.relative_to(base)}")
    if tempo_esgotado:
        print(f"\n  Tempo desta chamada esgotado classificando PDF — rode auditoria.py de novo pra continuar")
        print(f"  (o que já foi classificado fica salvo, não reclassifica de novo).")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
