# Privacidade e segurança operacional

## Fluxos de dados

A interface v2 encaminha arquivos a processos locais correspondentes aos motores instalados. Não configura uma API externa de conversão. O programa cria jobs com caminhos absolutos em `.runtime/jobs/`, registra metadados de fonte e resultados, e guarda as preferências em `.runtime/preferencias.json`.

Ao instalar dependências ou executar modelos pela primeira vez, o ambiente pode acessar índices de pacotes e repositórios de pesos. Dependências externas possuem comportamentos e políticas próprias. MinerU recebe `MINERU_TELEMETRY_DISABLED=1` no ambiente do subprocesso; isso não constitui garantia absoluta de ausência de conexões de todas as dependências. Para requisitos estritos de isolamento, valide a configuração e o tráfego em ambiente controlado.

O módulo de IA integrado usa ChromaDB para criar um índice vetorial local (`rag_db/`). A opção de resposta externa na interface, mediante confirmação, ou no CLI `rag_perguntar.py --responder` utiliza Anthropic quando configurada; envia a pergunta e trechos recuperados da biblioteca, incluindo referências de origem. Não execute esse modo com documentos sigilosos sem autorização e avaliação das políticas do provedor.

## Dados que não pertencem ao repositório

- PDFs e documentos originais, imagens e Markdown derivados do acervo.
- Relatórios, logs, checkpoints, preferências e histórico de pastas.
- Chaves de API, arquivos `.env`, credenciais e tokens.
- Ambientes virtuais, bases vetoriais, caches e pesos de modelos.
- Arquivos de terceiros cuja redistribuição não foi autorizada.

A `.gitignore` usa uma lista explícita de arquivos e pastas de projeto para reduzir inclusões acidentais. Ainda é necessário revisar o conteúdo que será enviado. `.gitignore` não remove arquivos já rastreados e não pode impedir um `git add -f`.

## Operação segura

Use cópias de documentos na primeira execução. A conversão v2 não altera o PDF original, mas as ferramentas de manutenção podem mover e renomear originais. A publicação v2 não sobrescreve Markdown existente. Pacotes de resultados contêm conteúdo da fonte e devem receber os mesmos cuidados de confidencialidade.

Não considere um PDF não confiável automaticamente seguro: parsers e dependências podem conter vulnerabilidades. Mantenha o sistema e pacotes atualizados, execute sem privilégios administrativos e não passe documentos sensíveis a serviços externos sem autorização.

O rótulo `OK` não é certificação de integridade semântica ou fidelidade científica. Confira valores, fórmulas, tabelas, citações e OCR no documento original em usos relevantes.
