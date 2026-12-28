# Arquitetura técnica

## Escopo

Desktop Windows, Python/Tkinter, processamento de arquivos locais. A aplicação é um orquestrador; não implementa redes neurais de OCR nem treina modelos. O código dos utilitários permanece modular e é acionado pela mesma interface.

```mermaid
flowchart TD
    UI[app.py — Tkinter] --> CORE[motores.py — catálogo e jobs]
    UI --> INST[instalar_motores.py]
    CORE --> W[motor_worker.py — processo isolado]
    W --> P[PyMuPDF 2.x]
    W --> D[Docling]
    W --> M[MinerU CLI 4.x]
    P --> PK[Pacotes de resultados independentes]
    D --> PK
    M --> PK
    PK --> PRE[Prévia e seleção de versão]
    PRE --> MD[MARKDOWN publicado]
    UI --> LEG[legacy_actions.py — utilitários integrados]
    LEG --> CLI[Scripts CLI e OCR com checkpoints]
```

## Estrutura de diretórios

```text
DocForge Desktop/
├── app.py                     # entrada estável, carrega src/app.py
├── instalar_motores.py        # entrada do instalador de dependências
├── validar_motores.py         # entrada dos testes reais
├── Abrir Painel.vbs           # atalho do projeto-fonte
├── src/                       # código Python ativo, incluindo utilitários integrados
├── assets/                    # ícone original
├── docs/                      # documentação
├── tests/                     # testes automatizados
├── packaging/                 # fonte e script do instalador Windows
├── dist/                      # executável e checksum gerados localmente
├── .runtime/                  # motores, preferências, jobs, validações e build local
├── .venv/                     # ambiente histórico local; não redistribuído
└── _antigos/                  # históricos privados, excluídos do GitHub
```

As entradas na raiz mantêm os atalhos e comandos antigos funcionais. Os caminhos dos ambientes permanecem os mesmos; não mova os ambientes virtuais, pois eles podem conter referências absolutas. Scripts CLI ativos em `src/` devem receber a pasta de biblioteca explicitamente.

## Componentes

| Arquivo | Responsabilidade |
|---|---|
| `app.py` | Interface, seleção da biblioteca, execução em thread, recebimento de eventos e leitura de resultados. |
| `motores.py` | Registro de motores, descoberta de PDFs, caminhos de runtime, hash, publicação e criação de jobs. |
| `motor_worker.py` | Seleção de adaptador, conversão por PDF, persistência do pacote e emissão de eventos. |
| `instalar_motores.py` | Criação do ambiente virtual próprio e instalação de pacotes por motor. |
| `legacy_actions.py` | Registro de ações e construção de argumentos para os utilitários integrados. |
| `visual_theme.py` | Tema gráfico centralizado em widgets nativos ttk. |
| `src/` | Código ativo, incluindo os scripts CLI integrados; painel antigo arquivado localmente. |
| `tests/` | Testes legados e testes de infraestrutura v2. |

## Fluxo e contratos

1. Descobre PDFs na biblioteca, excluindo árvores geradas, pastas ocultas e links simbólicos reconhecidos.
2. O job JSON informa `base`, `files`, `engine`, `options` e `auto_publish`.
3. A UI executa um worker por motor selecionado, sequencialmente, e lê stdout em segundo plano. Eventos estruturados começam por `@@CONVERSOR@@` e são JSON com `kind` (`start`, `result`, `error`, `fatal`, publicação etc.). Logs não estruturados são exibidos separadamente.
4. Calcula SHA-256 do original. A chave do pacote considera o hash do conteúdo (prefixo do SHA-256), versão do motor e opções. Um pacote finalizado previamente pode ser reaproveitado.
5. A conversão escreve em pasta temporária `.processando-*`; valida existência/conteúdo do Markdown e verifica se o PDF mudou durante a operação. Depois renomeia o diretório para o destino final. Pastas temporárias não são listadas como resultados.
6. Publicação cria novo Markdown em `MARKDOWN/<caminho relativo>.md`, não substitui um arquivo já existente e reescreve referências de imagens reconhecidas para o pacote original. A seleção múltipla nunca elege automaticamente um resultado vencedor.

### Metadados `resultado.json`

| Campo | Significado |
|---|---|
| `source` | Caminho relativo do PDF na biblioteca. |
| `engine`, `version` | Identificador e versão instalada do motor. |
| `sha256` | Hash completo do original. |
| `options` | Configuração de conversão. |
| `status`, `warnings` | Resultado `OK` ou `Revisar` e alertas. |
| `pages` | Quantidade informada ou `null` se não disponível. |
| `markdown` | Caminho relativo do Markdown no pacote. |
| `created` | Data/hora de criação. |

## Dependências e isolamento

Os ambientes `.runtime/pymupdf4llm/`, `.runtime/docling/`, `.runtime/mineru/` são locais e descartáveis. O código principal da UI usa biblioteca padrão. O PyMuPDF 2.x incorporou a função Markdown; `motor_worker.py` chama `Document.to_markdown`. Docling salva Markdown referenciado e JSON. MinerU usa `mineru-kit parse --format zip --tier standard`, com extração protegida contra caminhos fora da pasta de destino.

## Limites técnicos conhecidos

- Sem garantia de compatibilidade das APIs em todas as versões permitidas; instalação confirmada dos três motores, PyMuPDF validado independentemente; relatório independente dos demais pendente.
- Sem benchmark de fidelidade, análise visual generativa de figuras ou escolha automática do melhor motor.
- Sem banco de fila central, acompanhamento por página para todos os motores ou retomada dentro de um PDF interrompido; a reaplicação reutiliza pacotes concluídos.
- Log da UI é da sessão; resultados concluídos persistem. A opção de cancelamento Windows termina a árvore do processo iniciado pela aplicação.
- A lógica de deduplicação, RAG, metadados e outras funções legadas não foi redesenhada na v2. As saídas concorrentes ficam em `relatorios/`, excluído dos principais percursos legados.
- A interface foi validada no Windows; outros sistemas não foram testados.

## Testes

`python -m unittest discover -s tests -p test_motores_v2.py -v` executa testes sem baixar modelos. Testes de integração real devem usar PDFs sintéticos ou materiais licenciados e avaliar layout, texto, tabelas, OCR, imagens, consumo de recursos e tratamento de falhas. Não inclua documentos particulares nas fixtures.
