# Publicação no GitHub — checklist do mantenedor

Sugestão provisória de nome: **DocForge Desktop**; slug `docforge-desktop`. Há outros produtos/projetos DocForge; confirme uma identidade suficientemente distinta antes de adotar ou registrar o nome. Não há liberação de marca verificada.

Descrição sugerida:

> Desktop utility for local batch PDF-to-Markdown conversion with PyMuPDF, Docling and MinerU.

Tópicos sugeridos: `python`, `tkinter`, `pdf-to-markdown`, `document-processing`, `ocr`, `docling`, `mineru`, `pymupdf`, `rag`, `windows`.

## Antes de enviar qualquer coisa

- [ ] Confirmar nome e titularidade/autorização de todo código e recursos que serão públicos.
- [ ] Ler o arquivo LICENSE (AGPL-3.0-only) e revisar licenças dos motores/modelos. Código aberto permite uso comercial, sob condições de reciprocidade; consulte [licenças](LICENCAS_DEPENDENCIAS.md).
- [ ] Confirmar que nenhuma biblioteca particular, credencial, saída gerada ou arquivo de ambiente será publicada.
- [ ] Instalar e testar um PDF sintético com cada motor, ou publicar explicitamente como prévia experimental sem declarar suporte validado.
- [ ] Testar instalação/desinstalação em Windows limpo e revisar o executável e checksum da release.
- [ ] Criar um repositório **vazio**, inicialmente privado para revisar o primeiro envio. Não selecionar README, LICENSE ou .gitignore automáticos, pois já existem localmente. Alterar para público somente após a revisão.
- [ ] Habilitar relatos privados de vulnerabilidades e proteções de branch quando apropriado.

## Comandos (PowerShell)

Abra a pasta do projeto e confirme que é a pasta correta. Se ainda não for um repositório Git:

```powershell
git init -b main
git status --short --untracked-files=all
```

Depois de conferir os arquivos detectados:

```powershell
git add .
git diff --cached --name-only
git diff --cached --stat
git diff --cached
```

**Pare e revise o diff antes de criar o commit.** A configuração de `.gitignore` foi construída por inclusão explícita; não force adição de arquivos ignorados. Nunca envie segredos, mesmo em repositório privado. Se algo indevido foi adicionado ao stage, remova da área de preparação, preservando o arquivo local.

Quando tudo estiver correto e a identidade Git estiver configurada:

```powershell
git commit -m "Initial development preview of DocForge Desktop"
```

No GitHub, copie a URL HTTPS do seu repositório vazio. Substitua a URL de exemplo pelo endereço correto:

```powershell
git remote add origin https://github.com/SEU-USUARIO/docforge-desktop.git
git remote -v
git push -u origin main
```

Revise a árvore, a licença reconhecida, o README, os resultados de GitHub Actions e a visibilidade. Não foi criado remoto nem realizado push durante a preparação local.

## Primeira release

Versão provisória `2.0.0-alpha.1` distingue a nova interface do histórico 1.x local. Crie uma pré-release no GitHub somente depois de autorizar o envio e revisar as notas. A release não deve conter pesos, ambientes Python, instaladores de terceiros ou PDFs sem permissão. Não anuncie binários nem precisão medida enquanto não houver validação.

Documentação oficial: [Adicionar código local ao GitHub](https://docs.github.com/pt/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github) e [licenciar um repositório](https://docs.github.com/pt/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).
