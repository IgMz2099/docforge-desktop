#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ocr_core.py — motor de OCR compartilhado por ocr_app.py (janela) e
ocr_cli.py (linha de comando). Nao roda sozinho.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from _utils import escrever_json_atomico

try:
    import fitz  # pymupdf
except ImportError:
    fitz = None

DPI = 200
PSM = "6"

# no Windows, todo subprocess.run de um programa de console (tesseract.exe)
# abre uma janela de CMD visivel por padrao, mesmo com capture_output=True —
# CREATE_NO_WINDOW evita isso. So existe no Windows, dai o getattr com
# fallback pra 0 (sem efeito) em outros sistemas.
_FLAGS_SEM_JANELA = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

TESSERACT_CANDIDATOS = [
    "tesseract",
    r"C:\DevWorkspace\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def localizar_tesseract():
    for cand in TESSERACT_CANDIDATOS:
        if shutil.which(cand) or Path(cand).exists():
            return cand
    return None


def carregar_estado(state_path: Path):
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {"current_file": None, "current_page": 0, "done": [], "failed": []}


def salvar_estado(state_path: Path, state: dict):
    escrever_json_atomico(state_path, state)


def carregar_fila(fila_path: Path):
    """Retorna lista de (caminho_relativo, idioma), en primeiro, depois pt."""
    fila = json.loads(fila_path.read_text(encoding="utf-8"))
    tarefas = [(rel, "eng") for rel in fila.get("fila_en", [])]
    tarefas += [(rel, "por") for rel in fila.get("fila_pt", [])]
    return tarefas


def ocr_pagina(tesseract_bin: str, page, lang: str):
    """Roda o tesseract numa pagina do PyMuPDF. Retorna (texto, stderr)."""
    pix = page.get_pixmap(dpi=DPI)
    img_bytes = pix.tobytes("png")
    r = subprocess.run(
        [tesseract_bin, "-", "-", "-l", lang, "--psm", PSM],
        input=img_bytes, capture_output=True, timeout=120,
        creationflags=_FLAGS_SEM_JANELA,
    )
    stderr = r.stderr.decode("utf-8", errors="replace")
    if r.returncode and "Failed loading language" not in stderr:
        raise RuntimeError(stderr.strip() or f"Tesseract retornou {r.returncode}")
    return r.stdout.decode("utf-8", errors="replace"), stderr


def converter_um_arquivo(base: Path, saida_base: Path, rel: str, lang: str,
                          tesseract_bin: str, state: dict, done: set, failed: set,
                          salvar_cb, progresso_cb=None, deve_parar=None, deve_pausar=None):
    """
    Converte um PDF escaneado inteiro (todas as paginas) para .md, com
    checkpoint incremental. Retorna "ok", "parcial" ou "erro_idioma".
    """
    import time

    origem = base / rel
    destino = saida_base / Path(rel).with_suffix(".md")
    destino.parent.mkdir(parents=True, exist_ok=True)

    try:
        doc = fitz.open(str(origem))
    except Exception as e:
        failed.add(rel)
        state["failed"] = sorted(failed)
        salvar_cb(state)
        return "erro", str(e)

    n_paginas = doc.page_count
    pagina_inicio = state["current_page"] if state.get("current_file") == rel else 0
    modo = "a" if pagina_inicio > 0 else "w"

    erro_idioma = False
    parado = False

    state["current_file"] = rel
    state["current_page"] = pagina_inicio
    salvar_cb(state)
    with doc, open(destino, modo, encoding="utf-8") as fout:
        for pagina in range(pagina_inicio, n_paginas):
            if deve_parar and deve_parar():
                parado = True
                break
            while deve_pausar and deve_pausar():
                time.sleep(0.3)
                if deve_parar and deve_parar():
                    parado = True
                    break
            if parado:
                break

            texto, err = ocr_pagina(tesseract_bin, doc[pagina], lang)
            if not texto.strip() and "Failed loading language" in err:
                erro_idioma = True
                break

            fout.write(texto)
            fout.write("\n\n---\n\n")
            fout.flush()
            state["current_file"] = rel
            state["current_page"] = pagina + 1
            salvar_cb(state)
            if progresso_cb:
                progresso_cb(pagina + 1, n_paginas)

    if erro_idioma:
        failed.add(rel)
        state["failed"] = sorted(failed)
        salvar_cb(state)
        return "erro_idioma", lang

    if parado:
        return "parcial", state["current_page"]

    done.add(rel)
    failed.discard(rel)
    state["failed"] = sorted(failed)
    state["done"] = sorted(done)
    state["current_file"] = None
    state["current_page"] = 0
    salvar_cb(state)
    return "ok", n_paginas
