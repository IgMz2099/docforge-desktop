#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
limpar_duplicatas.py — pega os grupos de conteúdo duplicado que
qualidade.py já encontrou (_qualidade_state.json) e MOVE as cópias extras
pra uma pasta "_APAGAR" (nunca apaga direto). De cada grupo, mantém 1 cópia
(a de nome mais "limpo") e move o resto — o `.md` duplicado e, quando dá
pra achar com segurança, o PDF/doc original correspondente.

Nada é apagado de verdade. _APAGAR\\RESTAURAR.md lista de onde cada arquivo
veio, pra desfazer na mão se precisar. Depois de conferir que está tudo
certo, é você quem decide esvaziar a pasta _APAGAR.

Uso:
  python limpar_duplicatas.py                    -> a partir da pasta do projeto
  python limpar_duplicatas.py "C:\\VAULT-BIBLIOTECAS"   -> vault inteiro
  python limpar_duplicatas.py "C:\\uma\\biblioteca"      -> uma biblioteca só
  python limpar_duplicatas.py "C:\\uma\\biblioteca" --dry-run -> só mostra o plano, não move nada

Precisa que qualidade.py já tenha rodado (completo) nessa mesma pasta antes
— é ele que gera o _qualidade_state.json com os hashes de conteúdo.
"""
import argparse
import io
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from _utils import mover_seguro, ColetorDeErros, iniciar_log

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

RE_SUFIXO_RUIM = re.compile(r"\s*[\(\[]\s*\d+\s*[\)\]]\s*$|\s*-?\s*c[oó]pia\s*\d*\s*$", re.IGNORECASE)
RE_PALAVRA = re.compile(r"[A-Za-zÀ-ÿ]{4,}")
# padroes de nome generico/sem informacao: codigo isbn puro, "document1",
# "PRELIMS", nome de app de scanner, foto de whatsapp, "untitled" etc.
# Um nome assim NUNCA deveria vencer um nome descritivo real, mesmo sendo
# mais curto — e o oposto do que "nome mais curto = mais limpo" sugeriria.
RE_GENERICO = re.compile(
    r"^\d{6,}|^document\d*$|^prelims$|camscanner|^new\s*doc|^doc-?\d|^img[-_]?\d|"
    r"^untitled|^sem\s*t[ií]tulo|^unknown|^scan\d*$|^\d{4}-\d{2}-\d{2}",
    re.IGNORECASE,
)
RE_LOCK_WORD = re.compile(r"^~\$")
EXTS_ORIGINAL = {".pdf", ".doc", ".docx", ".epub", ".ppt", ".pptx"}
IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios", "_APAGAR"}


def pontuar_nome(caminho: str) -> tuple:
    """Nota menor (ordenacao ascendente) = nome melhor = fica.
    Prioridade: 1) nunca manter nome generico/sem informacao (isbn puro,
    'document1', nome de scanner) se existir alternativa descritiva;
    2) preferir quem tem mais palavras reais (titulo de verdade);
    3) penalizar sufixo tipo '(2)'/'[3]'/'copia'; 4) desempate por
    comprimento (mais curto entre nomes igualmente descritivos)."""
    nome = Path(caminho).stem
    generico = bool(RE_GENERICO.search(nome))
    n_palavras = len(RE_PALAVRA.findall(nome))
    tem_sufixo_ruim = bool(RE_SUFIXO_RUIM.search(nome))
    return (1 if generico else 0, -n_palavras, 1 if tem_sufixo_ruim else 0, len(nome), nome.lower())


def localizar_original(caminho_md: Path) -> Path | None:
    """Procura, dentro da mesma biblioteca, um arquivo original (pdf/doc/epub)
    com o mesmo nome (stem) do .md. So move se achar exatamente 1 candidato
    — se for 0 ou mais de 1, não mexe (fica pra revisão manual)."""
    # sobe ate achar a raiz da biblioteca (pasta que nao esta dentro de MARKDOWN)
    partes = caminho_md.parts
    stem = caminho_md.stem

    # acha a raiz provavel: primeiro dir com "N-Biblioteca" ou o proprio pai da arvore de MD
    raiz = caminho_md.parent
    for _ in range(6):
        if raiz.parent == raiz:
            break
        if any(p.name.upper() == "MARKDOWN" or "markdown" in p.name.lower() for p in [raiz]):
            raiz = raiz.parent
            break
        raiz = raiz.parent
    else:
        raiz = caminho_md.parent

    candidatos = []
    for root, dirs, files in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            p = Path(root) / name
            if p.stem == stem and p.suffix.lower() in EXTS_ORIGINAL:
                candidatos.append(p)
    if len(candidatos) == 1:
        return candidatos[0]
    return None


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("pasta", nargs="?", default=None)
    ap.add_argument("--dry-run", action="store_true", help="só mostra o plano, não move nada")
    args = ap.parse_args()

    alvo = Path(args.pasta).resolve() if args.pasta else Path(__file__).resolve().parent.parent
    log_path = iniciar_log("limpar_duplicatas", alvo)
    print(f"Log desta rodada: {log_path}")
    dry = args.dry_run
    erros = ColetorDeErros()
    prefixo = "[DRY-RUN] " if dry else ""

    state_path = alvo / "_qualidade_state.json"
    if not state_path.exists():
        print(f"Não achei {state_path.name}. Rode qualidade.py nessa pasta primeiro (precisa estar completo).")
        sys.exit(1)

    resultados = json.loads(state_path.read_text(encoding="utf-8"))["resultados"]
    hashes = defaultdict(list)
    for f, r in resultados.items():
        if r.get("hash"):
            hashes[r["hash"]].append(f)
    grupos = {h: fs for h, fs in hashes.items() if len(fs) > 1}

    if not grupos:
        print("Nenhum grupo de duplicata encontrado. Nada a fazer.")
        return

    apagar_dir = alvo / "_APAGAR"
    if not dry:
        apagar_dir.mkdir(exist_ok=True)

    log = []
    md_movidos = 0
    originais_movidos = 0
    originais_ambiguos = 0
    locks_movidos = 0

    # arquivo de lock do Word (~$...) nunca e conteudo de verdade — sempre
    # descarta, mesmo que nao esteja num grupo de duplicata (as vezes o
    # unico "duplicado" dele e outro lock igualmente vazio)
    for f in list(resultados.keys()):
        if RE_LOCK_WORD.match(Path(f).name) and Path(f).exists():
            origem = Path(f)
            destino = apagar_dir / origem.name
            n = 1
            while destino.exists():
                destino = apagar_dir / f"{origem.stem}_{n}{origem.suffix}"
                n += 1
            ok, erro = mover_seguro(origem, destino, dry_run=dry)
            if not ok:
                erros.registrar(str(origem), erro)
                continue
            locks_movidos += 1
            log.append(f"- `{prefixo}{destino.name}` ← veio de `{origem}`  (lock file do Word, nunca é conteúdo real)")

    for h, arquivos in grupos.items():
        arquivos_validos = [f for f in arquivos if Path(f).exists() and not RE_LOCK_WORD.match(Path(f).name)]
        if len(arquivos_validos) < 2:
            continue
        arquivos_ordenados = sorted(arquivos_validos, key=pontuar_nome)
        mantido = arquivos_ordenados[0]
        extras = arquivos_ordenados[1:]

        for extra in extras:
            origem_md = Path(extra)
            destino_md = apagar_dir / f"{origem_md.stem}__{h[:8]}.md"
            n = 1
            while destino_md.exists():
                destino_md = apagar_dir / f"{origem_md.stem}__{h[:8]}_{n}.md"
                n += 1
            ok, erro = mover_seguro(origem_md, destino_md, dry_run=dry)
            if not ok:
                erros.registrar(str(origem_md), erro)
                continue
            md_movidos += 1
            log.append(f"- `{prefixo}{destino_md.name}` ← veio de `{origem_md}`  (mantido: `{mantido}`)")

            original = localizar_original(origem_md)
            if original:
                destino_orig = apagar_dir / f"{original.stem}__{h[:8]}{original.suffix}"
                n = 1
                while destino_orig.exists():
                    destino_orig = apagar_dir / f"{original.stem}__{h[:8]}_{n}{original.suffix}"
                    n += 1
                ok_o, erro_o = mover_seguro(original, destino_orig, dry_run=dry)
                if not ok_o:
                    erros.registrar(str(original), erro_o)
                    continue
                originais_movidos += 1
                log.append(f"  também moveu o original: `{prefixo}{destino_orig.name}` ← `{original}`")
            else:
                originais_ambiguos += 1

    if not dry:
        hoje = date.today().isoformat()
        restaurar_path = apagar_dir / "RESTAURAR.md"
        cabecalho = [
            f"# Itens movidos pra cá em {hoje}\n",
            "Nada foi apagado — só movido. Pra desfazer, mova o arquivo de volta pro",
            "caminho indicado. Depois de conferir que está tudo certo, você decide se",
            "esvazia essa pasta de vez.\n",
            f"- `.md` duplicados movidos: **{md_movidos}**",
            f"- Original (PDF/doc) correspondente também movido: **{originais_movidos}**",
            f"- Original não movido por ambiguidade (0 ou 2+ candidatos com esse nome): **{originais_ambiguos}** — revise manualmente",
            f"- Arquivos de lock do Word (`~$...`) descartados: **{locks_movidos}**\n",
            "## Detalhe\n",
        ]
        try:
            conteudo_anterior = restaurar_path.read_text(encoding="utf-8") if restaurar_path.exists() else ""
            restaurar_path.write_text("\n".join(cabecalho) + "\n".join(log) + "\n\n" + conteudo_anterior, encoding="utf-8")
        except OSError as e:
            erros.registrar("RESTAURAR.md", f"{type(e).__name__}: {e}")

    print(f"\n{'='*60}")
    print(f"  {prefixo}{md_movidos} .md duplicado(s) {'seriam ' if dry else ''}movido(s) pra _APAGAR\\")
    print(f"  {originais_movidos} original(is) correspondente(s) também {'seriam ' if dry else ''}movido(s)")
    print(f"  {originais_ambiguos} original(is) não movido(s) por ambiguidade — revise manualmente")
    print(f"  {locks_movidos} arquivo(s) de lock do Word descartado(s)")
    if not dry:
        print(f"  Detalhe completo: {restaurar_path}")
    print(f"{'='*60}\n")
    erros.imprimir_resumo()


if __name__ == "__main__":
    main()
