#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rag_perguntar.py — consulta o índice criado por rag_indexar.py: pega os
pedaços de texto mais parecidos com a pergunta (por significado, não só
palavra-chave) e mostra de onde vieram.

Se a variável de ambiente ANTHROPIC_API_KEY estiver configurada (e o pacote
`anthropic` instalado), também gera uma resposta com Claude usando esses
pedaços como contexto — isso é RAG completo. Sem a chave, mostra só os
trechos recuperados (já é útil: cola isso em qualquer chat de IA como
contexto manual).

Uso:
  python rag_perguntar.py "qual a diferença entre hipnose e transe"
  python rag_perguntar.py "qual a diferença entre hipnose e transe" -k 8
  python rag_perguntar.py "qual a diferença entre hipnose e transe" --responder
"""
import argparse
import sys
from pathlib import Path

try:
    import chromadb
    from chromadb.utils import embedding_functions
except ImportError:
    print("Falta instalar: pip install -r requirements-rag.txt")
    sys.exit(1)

BASE_FERRAMENTAS = Path(__file__).resolve().parent.parent
RAG_DB_DIR = BASE_FERRAMENTAS / "rag_db"
NOME_COLECAO = "biblioteca"


def buscar(pergunta: str, k: int):
    if not RAG_DB_DIR.exists():
        print("Não achei o índice (rag_db\\). Rode 'python rag_indexar.py' primeiro.")
        sys.exit(1)
    ef = embedding_functions.DefaultEmbeddingFunction()
    client = chromadb.PersistentClient(path=str(RAG_DB_DIR))
    colecao = client.get_or_create_collection(NOME_COLECAO, embedding_function=ef)
    if colecao.count() == 0:
        print("O índice está vazio. Rode 'python rag_indexar.py' primeiro.")
        sys.exit(1)
    return colecao.query(query_texts=[pergunta], n_results=k)


def responder_com_claude(pergunta: str, trechos: list):
    try:
        import anthropic
    except ImportError:
        print("\n(pra gerar resposta com Claude, instale: pip install anthropic)")
        return
    import os
    chave = os.environ.get("ANTHROPIC_API_KEY")
    if not chave:
        print("\n(defina ANTHROPIC_API_KEY no ambiente pra gerar resposta automática)")
        return

    contexto = "\n\n---\n\n".join(
        f"[Fonte: {t['meta']['biblioteca']} / {t['meta']['tema']} / {t['meta']['arquivo']}]\n{t['texto']}"
        for t in trechos
    )
    prompt = (
        f"Responda a pergunta usando APENAS as informações nos trechos abaixo. "
        f"Se não tiver a resposta nos trechos, diga que não encontrou na biblioteca.\n\n"
        f"TRECHOS:\n{contexto}\n\nPERGUNTA: {pergunta}"
    )
    cliente = anthropic.Anthropic(api_key=chave)
    msg = cliente.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    print(f"\n{'='*60}\n  RESPOSTA\n{'='*60}")
    print(msg.content[0].text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pergunta")
    parser.add_argument("-k", type=int, default=5, help="quantos trechos buscar (padrão: 5)")
    parser.add_argument("--responder", action="store_true", help="gerar resposta com Claude a partir dos trechos")
    args = parser.parse_args()

    res = buscar(args.pergunta, args.k)
    docs = res["documents"][0]
    metas = res["metadatas"][0]
    dists = res.get("distances", [[None] * len(docs)])[0]

    trechos = [{"texto": d, "meta": m, "distancia": dist} for d, m, dist in zip(docs, metas, dists)]

    print(f"\n{'='*60}\n  {len(trechos)} trecho(s) mais parecido(s) com: \"{args.pergunta}\"\n{'='*60}")
    for i, t in enumerate(trechos, 1):
        m = t["meta"]
        print(f"\n[{i}] {m['biblioteca']} / {m['tema']} / {m['titulo']}  (pedaço {m['pedaco']+1}/{m['de']})")
        print(t["texto"][:400].strip() + ("..." if len(t["texto"]) > 400 else ""))

    if args.responder:
        responder_com_claude(args.pergunta, trechos)
    else:
        print(f"\n{'='*60}")
        print("Pra gerar uma resposta automática com Claude a partir desses trechos, rode de novo com --responder")
        print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
