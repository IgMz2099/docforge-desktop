# -*- coding: utf-8 -*-
"""Testa desfazer_renomeacoes.py: o parser do RENOMEACOES.md (que tem que
aguentar dois blocos da mesma data quando a rodada de renomear_titulo.py
--aplicar roda mais de uma vez no mesmo dia) e a busca de arquivo por nome."""
import subprocess
import sys
from pathlib import Path

from desfazer_renomeacoes import ler_blocos, localizar_por_nome

BASE = Path(__file__).resolve().parent.parent / 'src'


def _rodar(pasta, *args):
    return subprocess.run(
        [sys.executable, str(BASE / "desfazer_renomeacoes.py"), str(pasta), *args],
        cwd=str(BASE), capture_output=True, text=True, timeout=60,
    )


def test_ler_blocos_um_bloco_simples(tmp_path):
    log = tmp_path / "RENOMEACOES.md"
    log.write_text(
        "\n## Renomeados em 2026-08-03\n\n"
        "- `Livro Bom.pdf` ← veio de `maaldt.pdf`  (metadado do PDF)\n"
        "- `Outro Livro.pdf` ← veio de `vamcvf.pdf`  (maior fonte da 1ª página)\n",
        encoding="utf-8",
    )
    blocos = ler_blocos(log)
    assert list(blocos.keys()) == ["2026-08-03"]
    assert blocos["2026-08-03"] == [
        ("Livro Bom.pdf", "maaldt.pdf"),
        ("Outro Livro.pdf", "vamcvf.pdf"),
    ]


def test_ler_blocos_junta_duas_rodadas_da_mesma_data(tmp_path):
    # cenario real que causou o bug: renomear_titulo.py --aplicar rodou 2x
    # no mesmo dia, e cada rodada escreve seu proprio cabecalho "## Renomeados
    # em <data>" -- o parser tem que juntar as duas listas na ordem certa
    # (cronologica), pra quem for desfazer processar da mais recente pra
    # mais antiga.
    log = tmp_path / "RENOMEACOES.md"
    log.write_text(
        "\n## Renomeados em 2026-08-03\n\n"
        "- `Rodada Um.pdf` ← veio de `original.pdf`  (metadado do PDF)\n"
        "\n## Renomeados em 2026-08-03\n\n"
        "- `Rodada Dois.pdf` ← veio de `Rodada Um.pdf`  (metadado do PDF)\n",
        encoding="utf-8",
    )
    blocos = ler_blocos(log)
    assert blocos["2026-08-03"] == [
        ("Rodada Um.pdf", "original.pdf"),
        ("Rodada Dois.pdf", "Rodada Um.pdf"),
    ]


def test_ler_blocos_datas_diferentes_ficam_separadas(tmp_path):
    log = tmp_path / "RENOMEACOES.md"
    log.write_text(
        "\n## Renomeados em 2026-08-01\n\n"
        "- `A.pdf` ← veio de `a-antigo.pdf`  (metadado do PDF)\n"
        "\n## Renomeados em 2026-08-03\n\n"
        "- `B.pdf` ← veio de `b-antigo.pdf`  (metadado do PDF)\n",
        encoding="utf-8",
    )
    blocos = ler_blocos(log)
    assert set(blocos.keys()) == {"2026-08-01", "2026-08-03"}
    assert blocos["2026-08-01"] == [("A.pdf", "a-antigo.pdf")]
    assert blocos["2026-08-03"] == [("B.pdf", "b-antigo.pdf")]


def test_localizar_por_nome_acha_em_subpasta(tmp_path):
    sub = tmp_path / "Tema"
    sub.mkdir()
    alvo = sub / "Livro.pdf"
    alvo.write_text("x")
    achados = localizar_por_nome(tmp_path, "Livro.pdf")
    assert achados == [alvo]


def test_localizar_por_nome_detecta_ambiguidade(tmp_path):
    (tmp_path / "A").mkdir()
    (tmp_path / "B").mkdir()
    (tmp_path / "A" / "Igual.pdf").write_text("x")
    (tmp_path / "B" / "Igual.pdf").write_text("x")
    achados = localizar_por_nome(tmp_path, "Igual.pdf")
    assert len(achados) == 2


def test_localizar_por_nome_nao_acha(tmp_path):
    assert localizar_por_nome(tmp_path, "NaoExiste.pdf") == []


def test_linha_por_arquivo_tem_prefixo_de_progresso(tmp_path):
    # painel.py usa esse prefixo "[i/n]" pra atualizar a barra de progresso
    (tmp_path / "Livro Bom.pdf").write_bytes(b"x")
    rel_dir = tmp_path / "relatorios"
    rel_dir.mkdir()
    (rel_dir / "RENOMEACOES.md").write_text(
        "\n## Renomeados em 2026-08-03\n\n"
        "- `Livro Bom.pdf` ← veio de `maaldt.pdf`  (metadado do PDF)\n",
        encoding="utf-8",
    )

    r = _rodar(tmp_path)
    assert r.returncode == 0
    assert "[1/1] Livro Bom.pdf -> maaldt.pdf  (seria restaurado)" in r.stdout
