#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_utils.py — funções compartilhadas de segurança usadas pelos outros scripts
do toolkit. Não roda sozinho.

Duas responsabilidades:
1. escrever_json_atomico() — grava um checkpoint sem risco de corromper o
   arquivo se a escrita for interrompida no meio (queda de rede, energia,
   Ctrl+C). Escreve num arquivo temporário do lado e só troca de nome no
   final, que é uma operação atômica do sistema de arquivos.
2. mover_seguro() — encapsula shutil.move com try/except, pra um arquivo
   com problema (bloqueado, sem permissão, nome longo demais) não derrubar
   o script inteiro no meio do processamento dos outros. Devolve sempre
   (sucesso: bool, erro: str) em vez de deixar a exceção subir.

Ambos suportam dry_run=True, que só descreve o que faria sem tocar em nada
de verdade — usado pela flag --dry-run dos scripts que movem arquivo.
"""
import hashlib
import json
import os
import shutil
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def escrever_json_atomico(path: Path, dados, dry_run: bool = False) -> None:
    path = Path(path)
    if dry_run:
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    texto = json.dumps(dados, ensure_ascii=False, indent=2)
    tmp.write_text(texto, encoding="utf-8")
    os.replace(str(tmp), str(path))  # troca atômica no mesmo sistema de arquivos


def mover_seguro(origem: Path, destino: Path, dry_run: bool = False) -> tuple:
    """Move origem -> destino. Cria a pasta de destino se precisar.
    Retorna (sucesso, mensagem_erro_ou_vazia). Nunca lança exceção."""
    origem = Path(origem)
    destino = Path(destino)
    try:
        if dry_run:
            return True, ""
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(origem), str(destino))
        return True, ""
    except (OSError, PermissionError, shutil.Error) as e:
        return False, f"{type(e).__name__}: {e}"


def hash_arquivo(caminho: Path, bloco: int = 1024 * 1024) -> str:
    """SHA-256 do conteúdo do arquivo, lido em blocos (não carrega arquivo
    grande inteiro na memória)."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for pedaco in iter(lambda: f.read(bloco), b""):
            h.update(pedaco)
    return h.hexdigest()


def encontrar_duplicados_por_conteudo(arquivos) -> dict:
    """Agrupa arquivos por conteúdo IDÊNTICO (hash de verdade, não nome
    parecido nem título parecido — dois arquivos só entram no mesmo grupo
    se forem bit a bit iguais). Devolve {hash: [caminhos]} só dos grupos
    com 2+ arquivo.

    Otimização: só faz hash de arquivo que tem pelo menos outro do MESMO
    TAMANHO em bytes — tamanho diferente já garante que não é duplicata,
    evita ler o conteúdo inteiro de tudo à toa (importante com PDF grande)."""
    por_tamanho = defaultdict(list)
    for f in arquivos:
        try:
            por_tamanho[f.stat().st_size].append(f)
        except OSError:
            continue

    por_hash = defaultdict(list)
    for candidatos in por_tamanho.values():
        if len(candidatos) < 2:
            continue
        for f in candidatos:
            try:
                por_hash[hash_arquivo(f)].append(f)
            except OSError:
                continue

    return {h: fs for h, fs in por_hash.items() if len(fs) > 1}


class _Tee:
    """Duplica escrita pra vários streams ao mesmo tempo (ex: tela + arquivo)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, dados):
        for s in self.streams:
            s.write(dados)

    def flush(self):
        for s in self.streams:
            s.flush()


def iniciar_log(nome_script: str, pasta_base: Path) -> Path:
    """Faz toda saída (print) desta execução aparecer também num arquivo em
    relatorios\\, além de continuar no terminal como sempre. Chame uma vez,
    logo no início do main(). Devolve o caminho do log gerado — cada rodada
    grava o seu próprio arquivo, então nada é sobrescrito nem perdido depois
    que a janela do terminal fecha."""
    pasta_rel = Path(pasta_base) / "relatorios"
    pasta_rel.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = pasta_rel / f"log_{nome_script}_{ts}.log"
    arquivo_log = open(log_path, "w", encoding="utf-8")
    sys.stdout = _Tee(sys.stdout, arquivo_log)
    return log_path


class ColetorDeErros:
    """Acumula falhas item a item durante uma rodada, pra imprimir um
    resumo no final em vez de perder a lista no meio do log."""

    def __init__(self):
        self.itens = []

    def registrar(self, contexto: str, erro: str):
        self.itens.append((contexto, erro))

    def imprimir_resumo(self):
        if not self.itens:
            return
        print(f"\n{'!' * 60}")
        print(f"  {len(self.itens)} item(ns) com erro (pulados, resto processado normalmente):")
        for contexto, erro in self.itens[:30]:
            print(f"    - {contexto}: {erro}")
        if len(self.itens) > 30:
            print(f"    ... e mais {len(self.itens) - 30}")
        print(f"{'!' * 60}\n")
