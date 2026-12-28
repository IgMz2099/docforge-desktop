# Ferramentas legadas

As 19 ações clássicas estão integradas à aplicação principal. Escolha o módulo lateral correspondente e acompanhe a execução em **Atividade**. Para instalar as dependências, use **Instalar utilitários** ou `python instalar_motores.py legado`. Os três motores v2 usam ambientes separados. O painel e os atalhos antigos foram arquivados localmente em `_antigos/`; a aplicação distribuída utiliza apenas as implementações ativas em `src/`.

> Atenção: o fluxo de manutenção pode renomear ou mover arquivos originais. Faça backup e use modo simulação antes de aplicar operações de organização. Nunca selecione a pasta do código como biblioteca. Alguns scripts usam padrões de pastas históricos; sempre passe o caminho exato de uma biblioteca quando executar pelo terminal.

Os arquivos a seguir estão em `src/`.

| Arquivo | Papel |
|---|---|
| `verificar.py` | Verificação de dependências e inspeção da biblioteca. |
| `limpar_pdfs_duplicados.py` | Identificação de PDFs idênticos por hash; move duplicatas para `_APAGAR`. |
| `renomear_titulo.py`, `desfazer_renomeacoes.py` | Propõe, aplica e desfaz renomeações. |
| `organizar.py` | Organiza documentos em pastas. |
| `auditoria.py` | Classifica o acervo para extração digital ou OCR; amostragem das primeiras páginas. |
| `converter.py` | Extração de texto de PDF e tentativa de conversão de formatos de escritório com MarkItDown. |
| `ocr_cli.py`, `ocr_core.py` | OCR clássico com Tesseract, fila e checkpoint. |
| `consolidar.py`, `separar_md.py` | Organização dos resultados. |
| `qualidade.py`, `refazer_ocr.py`, `limpar_duplicatas.py` | Heurísticas de qualidade textual, reprocessamento e manutenção. |
| `metadados.py`, `manifesto.py`, `certificar_corpus.py` | Metadados, índices e exportação de corpus. |
| `rag_indexar.py`, `rag_perguntar.py` | Indexação e busca semântica local; resposta remota opcional no CLI. |

## Dependências

As faixas estão em `requirements.txt`, `requirements-dev.txt` e `requirements-rag.txt`; a v2 usa faixas independentes definidas em `motores.py`. Os formatos de escritório podem exigir extras do MarkItDown conforme o formato. Tesseract deve ter os idiomas correspondentes instalados. Não há garantia de equivalência funcional entre o extrator clássico e os três novos motores.

## RAG opcional

Instale o ChromaDB no ambiente legado. O primeiro uso pode baixar um modelo de embeddings. Faça a indexação de uma biblioteca autorizada e consulte trechos. A função CLI `--responder` exige pacote `anthropic`, credencial no ambiente e acesso a uma API externa. O texto dos trechos selecionados e a pergunta podem ser enviados ao provedor; consulte [Privacidade](PRIVACIDADE.md).

O índice atual é experimental: não substitui conferência bibliográfica, não garante atualização automática de arquivos editados ou removidos e não constitui treinamento de modelos. Para evitar duplicação de versões, publique apenas um resultado por PDF.
