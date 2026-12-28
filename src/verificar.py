#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verificar.py — checagem de pré-voo do toolkit. Roda antes de confiar numa
rodada grande (principalmente as que mexem em arquivo): confirma que as
dependências estão instaladas, que a pasta alvo existe e pode ser escrita,
e roda a suíte de testes automatizados (tests/) pra garantir que a lógica
de decisão (qualidade, deduplicação, divisão em pedaços pro RAG) continua
se comportando como esperado.

Não muda nada na pasta alvo — é só leitura e um arquivo temporário que
apaga na hora.

Uso:
  python verificar.py                    -> checa a pasta do projeto
  python verificar.py "C:\\VAULT-BIBLIOTECAS"   -> checa o vault inteiro
  python verificar.py "C:\\uma\\biblioteca"      -> checa uma biblioteca só
"""
import io
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from _utils import encontrar_duplicados_por_conteudo

if __name__ == "__main__":  # so mexe no stdout quando roda como script,
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")  # nao quando importado (ex: pelos testes)

BASE = Path(__file__).resolve().parent.parent

IGNORAR_DIRS = {".claude", ".venv", "__pycache__", ".git", ".obsidian",
                "_ferramentas", "_antigos", "relatorios", "_APAGAR"}

CATEGORIAS = [
    ("PDF", {".pdf"}),
    ("Word", {".doc", ".docx"}),
    ("PowerPoint", {".ppt", ".pptx"}),
    ("Excel", {".xls", ".xlsx"}),
    ("Epub", {".epub"}),
    ("Imagem", {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp"}),
    ("Markdown (já convertido)", {".md"}),
    ("Compactado (zip/rar)", {".zip", ".rar", ".7z"}),
]


def categorizar(suffix: str) -> str:
    for nome, exts in CATEGORIAS:
        if suffix in exts:
            return nome
    return "Outro"


def listar_subpastas(alvo: Path):
    """Só as pastas de primeiro nível dentro de `alvo` (os "temas"), em
    ordem alfabética — não desce mais fundo, é só um resumo rápido."""
    return sorted(
        p.name for p in alvo.iterdir()
        if p.is_dir() and p.name not in IGNORAR_DIRS and not p.name.startswith(".")
    )


def escanear_conteudo(alvo: Path):
    """Conta arquivo por categoria (PDF, Word, Imagem etc.) em toda a pasta,
    recursivamente. Só olha nome/extensão, não abre nenhum arquivo — rápido
    mesmo em biblioteca grande."""
    contagem = Counter()
    outros_exemplos = Counter()
    for root, dirs, files in os.walk(alvo):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            suffix = Path(name).suffix.lower()
            categoria = categorizar(suffix)
            contagem[categoria] += 1
            if categoria == "Outro" and suffix:
                outros_exemplos[suffix] += 1
    return contagem, outros_exemplos


def encontrar_pdfs_duplicados(alvo: Path):
    """PDF com conteúdo byte a byte idêntico em qualquer lugar da pasta —
    normalmente o mesmo livro baixado 2x ('Livro.pdf' e 'Livro (1).pdf'),
    às vezes com nome completamente diferente. Só compara PDF (mesmo
    critério que o resto do toolkit usa pra 'documento original'); não
    detecta duas edições/scans diferentes do mesmo livro, só cópia exata."""
    pdfs = [f for f in _walk_util(alvo) if f.suffix.lower() == ".pdf"]
    return encontrar_duplicados_por_conteudo(pdfs)


def _walk_util(alvo: Path):
    for root, dirs, files in os.walk(alvo):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not d.startswith(".")]
        for name in files:
            yield Path(root) / name


def checar_dependencia(nome_import: str, nome_pip: str, obrigatoria: bool):
    try:
        __import__(nome_import)
        return True, f"  [OK] {nome_pip}"
    except ImportError:
        nivel = "FALTA" if obrigatoria else "opcional, falta"
        return (not obrigatoria), f"  [{nivel}] {nome_pip} -> pip install {nome_pip}"


def checar_tesseract():
    caminho = shutil.which("tesseract")
    if caminho:
        return True, f"  [OK] tesseract encontrado em {caminho}"
    return False, "  [FALTA] tesseract não está no PATH (necessário só pra OCR de PDF escaneado)"


def checar_pasta_escrevivel(alvo: Path):
    if not alvo.exists():
        return False, f"  [FALTA] a pasta não existe: {alvo}"
    if not alvo.is_dir():
        return False, f"  [ERRO] não é uma pasta: {alvo}"
    teste = alvo / ".verificar_escrita_tmp"
    try:
        teste.write_text("teste")
        teste.unlink()
        return True, f"  [OK] pasta existe e tem permissão de escrita: {alvo}"
    except OSError as e:
        return False, f"  [ERRO] pasta existe mas não consegui escrever nela: {e}"


def rodar_testes():
    """Devolve (ok, mensagem) — ok=True significa 'não precisa bloquear a
    rodada por causa disso'. Pytest não instalado é tratado como opcional
    (não bloqueia): ele só valida a lógica interna, não faz parte do
    pipeline em si. Teste que rodou de verdade e encontrou problema, sim,
    bloqueia — isso é diferente de "ferramenta de validação ausente"."""
    tests_dir = BASE / "tests"
    if not tests_dir.exists():
        return True, "  [opcional, falta] pasta tests\\ não encontrada"
    try:
        resultado = subprocess.run(
            [sys.executable, "-m", "pytest", str(tests_dir), "-q"],
            cwd=str(BASE), capture_output=True, text=True, timeout=120,
        )
    except FileNotFoundError:
        return True, "  [opcional, falta] pytest não está instalado -> pip install -r requirements-dev.txt"
    except subprocess.TimeoutExpired:
        return False, "  [ERRO] testes demoraram demais e foram interrompidos"

    saida = (resultado.stdout or "") + (resultado.stderr or "")
    if "no module named pytest" in saida.lower():
        return True, "  [opcional, falta] pytest não está instalado -> pip install -r requirements-dev.txt"

    ultima_linha_util = next((l for l in reversed(saida.strip().splitlines()) if l.strip()), "")
    passou = resultado.returncode == 0
    prefixo = "[OK]" if passou else "[FALHOU]"
    # so bloqueia de verdade quando o teste RODOU e ACHOU problema — pytest
    # ausente e tratado acima, antes de chegar aqui
    return passou, f"  {prefixo} testes automatizados: {ultima_linha_util}"


def main():
    alvo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE.parent
    print(f"\n{'='*60}\n  VERIFICAR: checagem de pré-voo\n{'='*60}\n")

    tudo_ok = True

    print("Dependências Python (conversão básica):")
    ok, msg = checar_dependencia("fitz", "pymupdf", obrigatoria=True)
    print(msg); tudo_ok &= ok
    ok, msg = checar_dependencia("markitdown", "markitdown", obrigatoria=True)
    print(msg); tudo_ok &= ok

    print("\nDependências Python (opcionais, por função):")
    ok, msg = checar_dependencia("chromadb", "chromadb (requirements-rag.txt)", obrigatoria=False)
    print(msg)
    ok, msg = checar_dependencia("pytest", "pytest (só pra rodar os testes)", obrigatoria=False)
    print(msg)

    print("\nOCR:")
    ok, msg = checar_tesseract()
    print(msg)

    print(f"\nPasta alvo ({alvo}):")
    ok, msg = checar_pasta_escrevivel(alvo)
    print(msg); tudo_ok &= ok

    if ok:
        subpastas = listar_subpastas(alvo)
        print(f"\nSubpastas de primeiro nível ({len(subpastas)}):")
        if subpastas:
            for nome in subpastas:
                print(f"  - {nome}")
        else:
            print("  (nenhuma — só tem arquivo solto na raiz)")

        contagem, outros_exemplos = escanear_conteudo(alvo)
        print("\nConteúdo por tipo (toda a pasta, recursivo):")
        if contagem:
            for nome, _exts in CATEGORIAS:
                if contagem.get(nome):
                    print(f"  {nome}: {contagem[nome]}")
            if contagem.get("Outro"):
                exemplos = ", ".join(f"{ext} ({n})" for ext, n in outros_exemplos.most_common(5))
                print(f"  Outro: {contagem['Outro']} ({exemplos})")
        else:
            print("  (nenhum arquivo encontrado)")

        if contagem.get("PDF"):
            print("\nPDF duplicados (conteúdo idêntico, byte a byte):")
            grupos = encontrar_pdfs_duplicados(alvo)
            if grupos:
                total_extras = sum(len(fs) - 1 for fs in grupos.values())
                espaco_gb = sum((len(fs) - 1) * fs[0].stat().st_size for fs in grupos.values()) / (1024 ** 3)
                print(f"  [AVISO] {len(grupos)} grupo(s), {total_extras} cópia(s) extra "
                      f"(~{espaco_gb:.2f} GB desperdiçado)")
                for fs in list(grupos.values())[:5]:
                    nomes = ", ".join(f.name for f in fs)
                    print(f"    - {nomes}")
                if len(grupos) > 5:
                    print(f"    ... e mais {len(grupos) - 5} grupo(s)")
                print("  Rode limpar_pdfs_duplicados.py pra mover as cópias extras pra _APAGAR\\.")
            else:
                print("  [OK] nenhum PDF duplicado encontrado")

    print("\nSuíte de testes (tests\\):")
    ok, msg = rodar_testes()
    print(msg); tudo_ok &= ok

    print(f"\n{'='*60}")
    if tudo_ok:
        print("  Tudo certo — pode rodar com confiança.")
    else:
        print("  Tem item marcado [FALTA]/[ERRO]/[FALHOU] acima — resolva antes de")
        print("  rodar uma etapa que mexe em arquivo de verdade (não em --dry-run).")
    print(f"{'='*60}\n")
    sys.exit(0 if tudo_ok else 1)


if __name__ == "__main__":
    main()
