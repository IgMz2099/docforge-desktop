# Guia do usuário

## 1. Instalar

1. Instale Python 3.12 ou 3.13 com Tkinter e pip; confirme com `python --version` e `python -c "import tkinter; print(tkinter.TkVersion)"`.
2. Para OCR, instale Tesseract a partir de sua distribuição confiável para Windows e os idiomas `por` e `eng`. Confira `tesseract --list-langs`. O programa também busca caminhos de instalação comuns.
3. Abra `Abrir Painel.vbs` ou `python app.py`. A interface pode abrir sem nenhum motor instalado.
4. Use **Instalar** na ficha de cada motor, ou **Instalar os 3**. O instalador cria ambientes separados em `.runtime/` e pode baixar dependências grandes. Na primeira conversão, Docling e MinerU também podem baixar modelos.

Se precisar instalar individualmente pelo terminal, use `python instalar_motores.py docling`, `python instalar_motores.py pymupdf4llm` ou `python instalar_motores.py mineru`. Quando um pacote falhar, tente novamente depois de conferir conexão, versão do Python e espaço disponível. Não reutilize um ambiente virtual criado com outro intérprete Python. Não desative mecanismos de segurança do sistema para instalar software.

Para uma instalação seguida de teste básico real, execute `instalar_v2.bat`. O teste cria dois PDFs sintéticos (digital e digitalizado), verifica o texto esperado, preservação do original e os pacotes Markdown. O relatório fica em `.runtime/validacao/`. Não utiliza documentos pessoais. Se os motores já estiverem instalados, execute `validar_v2.bat` para testar sem reinstalar.

## 2. Converter documentos

- Clique **Escolher pasta** e selecione a biblioteca. A opção de subpastas está ativa por padrão.
- No módulo **Conversão**, selecione um ou vários PDFs (Ctrl/Shift) ou use **Selecionar todos**. Clique duas vezes numa linha para abrir o PDF original.
- Escolha PyMuPDF4LLM, Docling ou MinerU; como ponto de partida, use um motor por vez. A escolha múltipla gera versões independentes e executa os motores em sequência.
- Habilite OCR e selecione `por+eng`, `por` ou `eng` para PyMuPDF e Docling. MinerU utiliza OCR automático próprio e não segue esses controles.
- Clique **Converter seleção**. A barra representa tarefas documento × motor respondidas, não progresso de cada página. O log permite acompanhar mensagens do motor. **Interromper** encerra o processo em curso; resultados concluídos continuam disponíveis.

## 3. Encontrar e publicar resultados

A aba **Resultados** apresenta o arquivo, motor, estado e páginas quando contabilizadas. A prévia é textual e limitada aos primeiros 30.000 caracteres; abra o pacote para ver o conteúdo completo.

- `OK`: resultado produzido sem alertas conhecidos; não equivale a revisão humana.
- `Revisar`: motor reportou execução parcial ou detectou problemas de cobertura.
- Falhas: ficam registradas no log da sessão; não geram pacote final de sucesso.

Um motor selecionado publica automaticamente resultados `OK` em `MARKDOWN/` se o destino ainda não existir. Para múltiplos motores, selecione uma versão por PDF e use **Publicar seleção em MARKDOWN**. Se uma versão original ou publicada tiver sido alterada, a aplicação evita publicar uma saída desatualizada/sobrescrever a existente. Para preservar figuras, mantenha o pacote de resultados e sua estrutura de links.

## 4. Solução de problemas

| Sintoma | O que verificar |
|---|---|
| Motor não instalado | Use o botão de instalação; verifique o log e o ambiente em `.runtime/`. |
| Falha de socket/rede (WinError 10013) | Verifique se o ambiente permite acesso ao índice de pacotes; não contorne restrições de rede. |
| Modelo não encontrado | A primeira execução pode precisar baixar pesos; consulte a documentação oficial do motor. |
| OCR ruim ou idioma errado | Confirme idiomas Tesseract, qualidade da digitalização e teste outro motor. |
| Conversão lenta | Selecione poucos PDFs e um motor; o desempenho depende do hardware e do documento. |
| Markdown não substituído | É comportamento deliberado. Revise e faça backup da versão publicada antes de removê-la manualmente, se desejar republicar. |
| Imagens não carregam | Preserve o diretório do pacote e use visualizador Markdown que resolva caminhos relativos. |
| Sem resultado de motor pesado | Consulte a documentação do motor, versões suportadas e o log; integração ainda em prévia. |

## 5. Ferramentas integradas

Use os módulos **Biblioteca**, **OCR e qualidade**, **IA e metadados** e **Manutenção** no menu lateral. O módulo **Atividade** concentra logs e progresso. O OCR clássico permite pausar, retomar e interromper após a página corrente. Consulte [o guia específico](FERRAMENTAS_LEGADAS.md). Operações de manutenção podem mover e renomear originais; utilize simulação, confirmação e backup. O painel antigo foi arquivado e não é necessário nem distribuído.
