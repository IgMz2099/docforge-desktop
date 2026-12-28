# Instalador Windows

O instalador `DocForge-Desktop-2.0.0-beta.1-Setup.exe` instala a aplicação para o usuário atual em `%LOCALAPPDATA%\Programs\DocForge Desktop`, com atalhos, entrada em Aplicativos instalados e desinstalador. Não exige administrador para instalar a aplicação. Não substitui a pasta de desenvolvimento.

O instalador detecta Python 3.12/3.13 de 64 bits com Tkinter e venv. Caso não encontre, pode solicitar autorização para instalá-lo por meio do WinGet, se disponível; sem WinGet ou se houver falha, mostra a página oficial de Python. Os motores e modelos são instalados posteriormente na própria aplicação. Tesseract continua opcional para certos fluxos de OCR; consulte o guia do usuário. Python e motores não são redistribuídos no executável.

A desinstalação remove apenas os arquivos distribuídos, atalhos e registro do aplicativo. Ambientes, modelos, preferências, índice e documentos permanecem; podem ser removidos manualmente após conferência e backup. A instalação não importa automaticamente ambientes de outra cópia da aplicação.

## Compilar

Windows com Python 3.12/3.13 e .NET Framework 4.8 (compilador C# incluído):

```powershell
python packaging/build_installer.py
```

A saída fica em `dist/`: instalador e checksum SHA-256 (o ZIP intermediário fica em `.runtime/build/`). O instalador contém apenas os arquivos explicitamente listados em `build_installer.py`, o ícone original, fontes e documentação. Nenhuma biblioteca pessoal ou ambiente é distribuído. O executável não possui assinatura Authenticode; o Windows pode exibir um aviso de fornecedor desconhecido. O checksum verifica integridade, não substitui assinatura digital. Antes de publicar, testar em uma instalação Windows limpa, validar dependências/licenças e confirmar a identidade pública do projeto.

## Validação sem instalar

```powershell
$dir = Join-Path $PWD 'dist\teste-extracao'
Start-Process -FilePath .\dist\DocForge-Desktop-2.0.0-beta.1-Setup.exe -ArgumentList "--extract-test `"$dir`"" -Wait
```

Essa opção extrai apenas o conteúdo para uma pasta inexistente, sem criar atalhos, alterar o registro ou instalar Python. O teste não substitui a instalação/desinstalação completa em Windows limpo.
