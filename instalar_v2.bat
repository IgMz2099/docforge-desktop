@echo off
cd /d "%~dp0"
echo === INSTALACAO DOS TRES MOTORES ===
python -u instalar_motores.py todos
echo.
echo === VALIDACAO DOS MOTORES INSTALADOS ===
python -u validar_motores.py
if errorlevel 1 (
    echo.
    echo Validacao incompleta. Confira o resumo e os logs acima.
) else (
    echo.
    echo Todos os motores passaram no teste basico.
)
pause
