# DocForge Desktop

**Experimental prototype for exploring local PDF-to-Markdown conversion with different conversion and OCR engines.**

[Português (Brasil)](README.md) · [User guide (PT-BR)](docs/GUIA_USUARIO.md) · [Architecture (PT-BR)](docs/ARQUITETURA.md)

> Beta candidate (2.0.0-beta.1). Three engines are installed; PyMuPDF passed independent digital and scanned PDF tests. The maintainer reported success with the other engines; the independent results could not be retrieved. The installer was built and extraction-tested. Full clean-machine installation and uninstallation remain to be verified. No release has been published.

## Windows installer

Build locally with `python packaging/build_installer.py`. See [installer guide (PT-BR)](docs/INSTALADOR_WINDOWS.md).

## Features

- Select PDFs from a folder or its subfolders and process them in batches.
- Select one or more engines: PyMuPDF 4LLM (PyMuPDF 2.2+), Docling, MinerU.
- Isolated Python environments, independent outputs, source hashes and engine metadata.
- Local conversion, OCR options, progress, logs, and Markdown text preview.
- Optional publication to `MARKDOWN/` without overwriting existing files.
- Integrated library, OCR, quality, metadata, RAG and maintenance tools in one window.

## Quick start (Windows)

Install Python 3.12 or 3.13 with Tkinter, pip and venv. Python 3.13 was used to verify the UI. Engine compatibility depends on published wheels and model requirements. Tesseract with Portuguese and English is recommended for OCR.

Run `python app.py` or open `Abrir Painel.vbs`. Use the engine installation buttons, select a library, select engines, and convert. The first installation or model use requires internet access. Each engine has its own local environment under `.runtime/`.

Single-engine, warning-free results are also published in `MARKDOWN/` if the destination does not exist. With multiple engines, select one output per PDF before publishing. Original PDFs are not modified by the v2 conversion pipeline.

## Development

```powershell
python -m unittest discover -s tests -p test_motores_v2.py -v
```

These tests use mocked converters and test the infrastructure, not model fidelity. See the Portuguese documentation for additional details. Original code is licensed under [GNU AGPL v3.0 only](LICENSE); external engines and model weights are governed by their own licenses. See [third-party licensing notes](docs/LICENCAS_DEPENDENCIAS.md).

Do not publish private PDFs, generated Markdown, logs, model caches, API keys or vector databases. The optional legacy RAG response command can send excerpts to an external API when explicitly enabled.

