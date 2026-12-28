# DocForge Desktop

**Protótipo experimental para explorar a conversão local de PDFs em Markdown. O projeto reúne testes com diferentes motores de conversão e OCR.**

[English overview](README.en.md) · [Guia do usuário](docs/GUIA_USUARIO.md) · [Arquitetura](docs/ARQUITETURA.md) · [Roteiro](docs/ROADMAP.md)

> **Candidata à versão pública 2.0.0-beta.1.** Os três motores foram instalados em Windows; PyMuPDF passou nos testes independentes de PDF digital e OCR. O mantenedor informou aprovação dos demais, ainda sem relatório independente recuperado. O instalador foi compilado e testado por extração; a instalação/desinstalação completa em Windows limpo continua pendente. Nenhuma release foi publicada.

## Por que existe?

DocForge Desktop nasceu de uma necessidade prática: preparar grandes bibliotecas de artigos, livros e manuais em PDF para pesquisa e aplicações de IA. Em vez de desenvolver um novo OCR ou parser, a aplicação oferece uma interface desktop unificada para motores especializados, preservando o documento de origem e a rastreabilidade das versões geradas.

## Instalador Windows

O executável local de distribuição é construído com `python packaging/build_installer.py`. Veja [instalação e compilação](docs/INSTALADOR_WINDOWS.md).

## Funcionalidades

- Seleção de PDFs em uma pasta, com opção de incluir subpastas e escolher documentos individuais.
- Três adaptadores de conversão selecionáveis, com execução em lote e isolamento de dependências.
- Configuração de OCR e idioma para PyMuPDF e Docling; OCR próprio no MinerU.
- Interface Windows em Python/Tkinter: progresso, log, interrupção e prévia textual do Markdown.
- Resultados separados por motor, hash do original, versão da dependência e opções.
- Publicação em uma árvore `MARKDOWN/`, sem substituir arquivos existentes.
- Ferramentas integradas na navegação lateral para organização, auditoria, OCR tradicional, deduplicação, metadados, qualidade, conversão clássica e indexação RAG.

## Motores

| Motor | Uso pretendido | Implementação |
|---|---|---|
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) (4LLM) | PDF digital e conversão rápida | API Markdown do PyMuPDF 2.2+ |
| [Docling](https://github.com/docling-project/docling) | Layout, OCR e tabelas | API Python; Markdown + estrutura JSON |
| [MinerU](https://github.com/opendatalab/MinerU) | Documentos complexos | CLI `mineru-kit` 4.x, tier Standard, saída ZIP |

Os motores têm recursos, requisitos e licenças próprios. Os adaptadores foram implementados com base na documentação oficial; a compatibilidade e a qualidade nos documentos reais ainda requerem validação. Não é um ranking de precisão. Consulte [licenças das dependências](docs/LICENCAS_DEPENDENCIAS.md).

## Início rápido (Windows)

### Requisitos

- Windows com Python 3.12 ou 3.13, Tkinter, `venv` e `pip` (a interface foi verificada em Python 3.13). Python 3.12 é uma escolha inicial alternativa se algum motor não possuir wheels compatíveis.
- Acesso à internet para instalação inicial de pacotes e modelos. O tamanho e o tempo de download dependem do motor.
- Espaço em disco e recursos de CPU/RAM suficientes. Uma GPU compatível pode ajudar motores mais pesados.
- [Tesseract OCR para Windows](https://github.com/UB-Mannheim/tesseract/wiki), com `por` e `eng`, recomendado para OCR. Valide fontes e instaladores antes de executá-los.

### Executar

Na pasta extraída ou clonada, abra `Abrir Painel.vbs` ou execute:

```powershell
python app.py
```

A interface não exige instalar motores antes de abrir. Na primeira utilização:

1. Instale um motor de cada vez ou clique em **Instalar os 3**. Alternativamente, execute `instalar_v2.bat`.
2. Selecione a pasta dos documentos e escolha os PDFs.
3. Marque um ou mais motores e clique em **Converter seleção**.
4. Consulte **Resultados** e **Log de execução**.

Também é possível instalar pelo terminal, sem alterar os pacotes globais do Python:

```powershell
python instalar_motores.py pymupdf4llm
python instalar_motores.py docling
python instalar_motores.py mineru
```

Os ambientes são criados individualmente em `.runtime/`. A instalação concluída não garante que os pesos dos modelos já estejam em cache. Para diagnóstico e detalhes, leia o [guia](docs/GUIA_USUARIO.md).

## Como os resultados são organizados

```text
Biblioteca/
├── Tema/Artigo.pdf
├── MARKDOWN/Tema/Artigo.md                  # versão publicada
└── relatorios/conversoes_v2/
    ├── pymupdf4llm/Tema/Artigo.pdf/<hash-config>/
    ├── docling/Tema/Artigo.pdf/<hash-config>/
    └── mineru/Tema/Artigo.pdf/<hash-config>/
```

Cada pacote inclui um Markdown, `resultado.json` e arquivos complementares conforme o motor. O arquivo original permanece intacto durante a conversão v2. Ao selecionar somente um motor, a versão concluída sem alertas é publicada automaticamente em `MARKDOWN/` se não existir um arquivo naquele destino. Se selecionar vários motores, escolha explicitamente uma versão por documento em **Resultados** para publicar.

A execução de vários motores é sequencial para reduzir a concorrência por memória. Os links de imagens do Markdown publicado podem depender do pacote de resultados; mantenha o pacote ou copie-o integralmente ao transportar documentos.

## Privacidade

O fluxo de conversão v2 usa motores locais, sem configurar serviços remotos de conversão. A instalação e o primeiro uso de modelos podem baixar componentes externos. A função opcional de resposta RAG pode transmitir trechos e perguntas à API Anthropic quando habilitada e confirmada na interface ou acionada pelo CLI com `--responder`; não use esse modo com materiais confidenciais sem autorização. Não envie bibliotecas, chaves, logs nem acervos privados ao GitHub. Leia a [política de privacidade e limites](docs/PRIVACIDADE.md).

## Desenvolvimento e testes

```powershell
python -m unittest discover -s tests -p test_motores_v2.py -v
python -m compileall -q src app.py instalar_motores.py validar_motores.py packaging
```

Os testes v2 exercitam descoberta de arquivos, idempotência, isolamento dos pacotes, publicação sem sobrescrita, falhas, alertas e segurança básica de extração ZIP usando adaptadores simulados. Não medem fidelidade de OCR ou conversão de modelos reais. Os testes antigos precisam de bibliotecas opcionais. O [guia de contribuição](CONTRIBUTING.md) descreve como contribuir.

## Estado do projeto

- **Implementado:** orquestração, GUI, seleção de motores, armazenamento independente, fluxo de publicação, recuperação de resultados e adaptadores.
- **Verificado localmente:** onze testes de infraestrutura e integração, inicialização da interface, seleção de PDFs, conversor clássico e PyMuPDF em PDFs sintéticos digitais e digitalizados.
- **Pendente:** verificação independente da conversão Docling/MinerU, revisão de compatibilidade de versões e licenças, teste de instalação/desinstalação em Windows limpo e publicação de uma release.

## Documentação

- [Guia do usuário](docs/GUIA_USUARIO.md)
- [Arquitetura e contrato de saída](docs/ARQUITETURA.md)
- [Ferramentas legadas](docs/FERRAMENTAS_LEGADAS.md)
- [Privacidade e segurança operacional](docs/PRIVACIDADE.md)
- [Dependências e licenças](docs/LICENCAS_DEPENDENCIAS.md)
- [Roadmap](docs/ROADMAP.md)
- [Checklist de publicação no GitHub](docs/PUBLICACAO_GITHUB.md)
- [Histórico de versões](CHANGELOG.md)
- [Contribuição](CONTRIBUTING.md) e [relato de vulnerabilidades](SECURITY.md)

## Licença

O código original é distribuído sob a [GNU Affero General Public License v3.0 (AGPL-3.0-only)](LICENSE). A licença promove a reciprocidade e permite uso comercial nas condições previstas em seu texto. Este projeto não redistribui os motores, pesos ou documentos de usuários; as dependências instaladas separadamente seguem suas próprias licenças. Veja [licenças das dependências](docs/LICENCAS_DEPENDENCIAS.md).

## Agradecimentos

Aos projetos PyMuPDF (Artifex), Docling, MinerU (OpenDataLab), Tesseract, MarkItDown e Chroma pelos componentes que possibilitam o fluxo de processamento documental.

