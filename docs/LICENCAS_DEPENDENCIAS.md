# Licenças e atribuições de terceiros

O código original deste repositório foi licenciado pelo mantenedor sob **GNU Affero General Public License v3.0 (AGPL-3.0-only)**. Veja o arquivo [`LICENSE`](../LICENSE) e o [texto oficial](https://www.gnu.org/licenses/agpl-3.0.html).

A AGPL é uma licença de reciprocidade: exige o cumprimento das obrigações de disponibilização do código-fonte correspondente quando aplicável, incluindo regras para versões modificadas usadas em interação remota por rede. Permite uso comercial e cobrança; não concede direitos sobre marcas de terceiros. A motivação do projeto é colaboração comunitária, não exclusividade comercial.

## Componentes integrados

O repositório não contém cópias das bibliotecas ou seus pesos; o instalador obtém dependências em ambientes próprios. Cada projeto mantém suas autorizações e termos. A tabela é uma referência inicial, não uma conclusão jurídica de compatibilidade de todas as versões, formas de vinculação ou modelos.

| Componente | Licença/observação | Fonte oficial |
|---|---|---|
| PyMuPDF / 4LLM | Licenciamento dual AGPL v3 ou licença comercial Artifex. O 4LLM integra o PyMuPDF 2.x. | [PyMuPDF](https://github.com/pymupdf/PyMuPDF) · [Licenciamento](https://artifex.com/licensing/) |
| Docling | Código MIT; modelos podem ter licenças próprias. | [Projeto e licença](https://github.com/docling-project/docling) |
| MinerU 4.x | MinerU Open Source License, baseada em Apache 2.0 com cláusulas adicionais. Verifique a versão e os termos dos modelos; versões antigas podem diferir. | [Repositório](https://github.com/opendatalab/MinerU) · [Licença](https://github.com/opendatalab/MinerU/blob/master/LICENSE.md) |
| Tesseract | Apache 2.0 no motor; distribuição e arquivos de idioma devem ser revisados nas fontes respectivas. | [Projeto](https://github.com/tesseract-ocr/tesseract) |
| MarkItDown | MIT; extras opcionais também têm suas próprias dependências. | [Licença](https://github.com/microsoft/markitdown/blob/main/LICENSE) |
| Chroma | Apache 2.0; modelos de embeddings possuem termos separados. | [Licença](https://github.com/chroma-core/chroma/blob/main/LICENSE) |
| Python/Tkinter | Licenças dos respectivos componentes. | [Python](https://docs.python.org/3/license.html) · [Tcl/Tk](https://www.tcl-lang.org/software/tcltk/license.html) |

## Antes da distribuição

1. Confirme titularidade e autorização sobre todo o código e recursos visuais originais. O ícone existente não integra a seleção inicial de publicação até confirmação de sua origem.
2. Revise a combinação efetiva de dependências e licenças dos modelos, especialmente PyMuPDF e MinerU. A instalação isolada auxilia a modularidade, mas não é garantia jurídica de independência ou compatibilidade.
3. Ao fornecer binários, ambientes, instaladores com dependências, modelos ou serviços hospedados, confira e cumpra os termos aplicáveis, preserve avisos exigidos e disponibilize código-fonte conforme a licença.
4. Não redistribua conteúdo de usuários. Não use nomes ou logos de terceiros para sugerir afiliação ou endosso.

O nome de trabalho **DocForge Desktop** não representa afiliação a outros projetos denominados DocForge e ainda precisa de verificação de disponibilidade de nome/marca. Agradecimentos no README identificam os motores utilizados.

Nota: este documento é orientação técnica preliminar, não parecer jurídico. A licença [`LICENSE`](../LICENSE) governa o código próprio; a licença do componente prevalece para o componente de terceiros.

