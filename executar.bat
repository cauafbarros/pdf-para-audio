@echo off
setlocal EnableExtensions
chcp 65001 >nul

set "SCRIPT_DIR=%~dp0"
set "PDF_DIR=%SCRIPT_DIR%pdf"
set "AUDIO_DIR=%SCRIPT_DIR%pdf-audio"
set "VENV_DIR=%SCRIPT_DIR%.venv"
set "PYTHON_BIN=%VENV_DIR%\Scripts\python.exe"
set "REQ_FILE=%SCRIPT_DIR%requirements.txt"

if not exist "%PDF_DIR%" mkdir "%PDF_DIR%"
if not exist "%AUDIO_DIR%" mkdir "%AUDIO_DIR%"

if not exist "%PYTHON_BIN%" (
    echo [setup] Ambiente virtual ^(.venv^) nao encontrado. Criando agora...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [erro] Python nao encontrado no PATH. Instale Python 3.10+ e tente novamente.
        echo.
        pause
        exit /b 1
    )
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [erro] Falha ao criar o ambiente virtual.
        echo.
        pause
        exit /b 1
    )
    echo [setup] Instalando dependencias de requirements.txt...
    "%PYTHON_BIN%" -m pip install -r "%REQ_FILE%"
    if errorlevel 1 (
        echo [erro] Falha ao instalar dependencias.
        echo.
        pause
        exit /b 1
    )
)

"%PYTHON_BIN%" -c "import pymupdf, edge_tts, imageio_ffmpeg, mutagen, rich" >nul 2>&1
if errorlevel 1 (
    echo [setup] Dependencias ausentes no .venv. Instalando de requirements.txt...
    "%PYTHON_BIN%" -m pip install -r "%REQ_FILE%"
    if errorlevel 1 (
        echo [erro] Falha ao instalar dependencias.
        echo.
        pause
        exit /b 1
    )
)

"%PYTHON_BIN%" "%SCRIPT_DIR%processar_pasta.py" %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
pause
exit /b %EXIT_CODE%
