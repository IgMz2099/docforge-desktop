#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qualidade.py — lê o conteúdo de cada .md, sinaliza os que parecem ter saído
mal do OCR (texto pouco legível, quase vazio, cheio de ruído) e agrupa
arquivos com conteúdo idêntico (duplicatas). Gera um relatório em
relatorios/QUALIDADE_<data>.md.

Roda com checkpoint (_qualidade_state.json, na pasta alvo): se a biblioteca
for grande e não terminar numa chamada só, é só rodar de novo — continua de
onde parou.

Uso:
  python qualidade.py                    -> a partir da pasta do projeto
  python qualidade.py "C:\\VAULT-BIBLIOTECAS"   -> vault inteiro (todas as
                                              bibliotecas — duplicata entre
                                              bibliotecas diferentes também
                                              é detectada)
  python qualidade.py "C:\\uma\\biblioteca"      -> uma biblioteca só
"""
import hashlib
import io
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from _utils import escrever_json_atomico, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios"}
RE_BIBLIOTECA_VAULT = re.compile(r"^\d+-Biblioteca", re.IGNORECASE)
RE_REPETICAO = re.compile(r"(.)\1{4,}")
BUDGET_SEGUNDOS = 30  # deixa folga pro timeout de 45s de quem estiver chamando


def eh_pasta_vault(base: Path) -> bool:
    return any(p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name) for p in base.iterdir())


def _walk_podado(base: Path):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            if name.lower().endswith(".md"):
                yield Path(root) / name


def coletar_arquivos(alvo: Path):
    if eh_pasta_vault(alvo):
        bibliotecas = sorted(p for p in alvo.iterdir() if p.is_dir() and RE_BIBLIOTECA_VAULT.match(p.name))
        return [(bib.name, f) for bib in bibliotecas for f in _walk_podado(bib)]
    return [(alvo.name, f) for f in _walk_podado(alvo)]


def hash_conteudo(texto: str) -> str:
    normalizado = re.sub(r"\s+", " ", texto).strip().lower()
    return hashlib.sha256(normalizado.encode("utf-8", errors="ignore")).hexdigest()


def classificar(n: int, proporcao: float, repeticoes: int) -> tuple:
    """So aplica os limiares (nao le arquivo) — separado de analisar() pra
    poder recalibrar sem precisar reler tudo de novo."""
    motivos = []
    if n < 300:
        motivos.append("quase vazio (<300 caracteres)")
    if proporcao < 0.55:
        motivos.append(f"pouco texto alfanumérico ({proporcao:.0%})")
    # densidade (por 100 mil caracteres), nao contagem bruta — um livro de
    # 900 paginas tem naturalmente mais ocorrencias soltas (tabelas, sequencias
    # de DNA, separadores) que um documento curto, sem que isso signifique OCR pior
    densidade = (repeticoes / n * 100_000) if n else 0
    if densidade > 60:  # ~top 10% mais ruidoso do acervo (calibrado empiricamente, nao e ciencia exata)
        motivos.append(f"{repeticoes} trechos com caractere repetido ({densidade:.1f}/100k chars — ruído de OCR)")
    return bool(motivos), "; ".join(motivos)


def analisar(texto: str) -> dict:
    n = len(texto)
    if n == 0:
        return {"tamanho_chars": 0, "proporcao_alfanumerica": 0.0,
                "repeticoes_suspeitas": 0, "suspeito": True, "motivo": "arquivo vazio"}
    alnum = sum(1 for c in texto if c.isalnum())
    proporcao = alnum / n
    repeticoes = len(RE_REPETICAO.findall(texto))
    suspeito, motivo = classificar(n, proporcao, repeticoes)
    return {
        "tamanho_chars": n,
        "proporcao_alfanumerica": round(proporcao, 3),
        "repeticoes_suspeitas": repeticoes,
        "suspeito": suspeito,
        "motivo": motivo,
    }


def gerar_relatorio(alvo: Path, resultados: dict):
    suspeitos = sorted((f, r) for f, r in resultados.items() if r.get("suspeito"))
    hashes = defaultdict(list)
    for f, r in resultados.items():
        if r.get("hash"):
            hashes[r["hash"]].append(f)
    duplicatas = {h: fs for h, fs in hashes.items() if len(fs) > 1}

    rel_dir = alvo / "relatorios"
    rel_dir.mkdir(exist_ok=True)
    hoje = date.today().isoformat()
    rel_path = rel_dir / f"QUALIDADE_{hoje}.md"

    linhas = [
        f"# Auditoria de qualidade — {hoje}\n",
        f"Pasta: `{alvo}`\n",
        "## Resumo\n",
        f"- Total de `.md` analisados: **{len(resultados)}**",
        f"- Suspeitos de OCR ruim / texto quebrado: **{len(suspeitos)}**",
        f"- Grupos de conteúdo duplicado: **{len(duplicatas)}** ({sum(len(v) for v in duplicatas.values())} arquivos envolvidos)\n",
    ]
    if suspeitos:
        linhas.append("## Suspeitos de OCR ruim (revisar manualmente)\n")
        for f, r in suspeitos:
            linhas.append(f"- `{f}` — {r.get('motivo', '')}")
        linhas.append("")
    if duplicatas:
        linhas.append("## Conteúdo duplicado\n")
        for fs in duplicatas.values():
            linhas.append("- " + ", ".join(f"`{x}`" for x in fs))
        linhas.append("")

    rel_path.write_text("\n".join(linhas), encoding="utf-8")
    return rel_path, len(suspeitos), len(duplicatas)


def main():
    alvo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("qualidade", alvo)
    print(f"Log desta rodada: {log_path}")
    state_path = alvo / "_qualidade_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"resultados": {}}
    resultados = state["resultados"]

    todos = coletar_arquivos(alvo)
    pendentes = [(bib, f) for bib, f in todos if str(f) not in resultados]
    print(f"Total: {len(todos)} arquivo(s) .md | já analisados: {len(todos) - len(pendentes)} | faltam: {len(pendentes)}")

    inicio = time.time()
    processados_agora = 0
    for bib, f in pendentes:
        if time.time() - inicio > BUDGET_SEGUNDOS:
            print(f"\nTempo desta chamada esgotado — rode de novo pra continuar (processei {processados_agora} agora).")
            break
        try:
            texto = f.read_text(encoding="utf-8", errors="replace")
            info = analisar(texto)
            info["hash"] = hash_conteudo(texto)
        except Exception as e:
            info = {"suspeito": True, "motivo": f"erro ao ler: {e}"}
        info["biblioteca"] = bib
        resultados[str(f)] = info
        processados_agora += 1

    escrever_json_atomico(state_path, state)
    print(f"Processado(s) nesta chamada: {processados_agora}")

    if len(resultados) < len(todos):
        print(f"Ainda faltam {len(todos) - len(resultados)} — rode 'python qualidade.py \"{alvo}\"' de novo pra continuar.")
        return

    rel_path, n_susp, n_dup = gerar_relatorio(alvo, resultados)
    print(f"\n{'='*60}")
    print(f"  {len(resultados)} analisados | {n_susp} suspeitos | {n_dup} grupo(s) duplicado(s)")
    print(f"  Relatório: {rel_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
