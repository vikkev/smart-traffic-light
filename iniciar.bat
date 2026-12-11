@echo off
setlocal EnableExtensions
rem Abre o painel do Semaforo Inteligente (app.py).
rem Dois cliques: abre uma janela para escolher a Camera (main.py) ou o SUMO.
rem
rem Mensagens sem acento de proposito: o prompt do Windows le o .bat na pagina OEM.

cd /d "%~dp0"
if errorlevel 1 goto :falha_pasta

if not exist "%~dp0app.py" goto :falha_app

set "PY="
set "SEM_CONSOLE="

if exist "%~dp0.venv\Scripts\pythonw.exe" (
  set "PY=%~dp0.venv\Scripts\pythonw.exe"
  set "SEM_CONSOLE=1"
  goto :abrir
)
if exist "%~dp0venv\Scripts\pythonw.exe" (
  set "PY=%~dp0venv\Scripts\pythonw.exe"
  set "SEM_CONSOLE=1"
  goto :abrir
)
if exist "%~dp0.venv\Scripts\python.exe" (
  set "PY=%~dp0.venv\Scripts\python.exe"
  goto :abrir
)
if exist "%~dp0venv\Scripts\python.exe" (
  set "PY=%~dp0venv\Scripts\python.exe"
  goto :abrir
)

where pyw >nul 2>&1
if errorlevel 1 goto :tenta_py
pyw -3 -c "import sys" >nul 2>&1
if errorlevel 1 goto :tenta_py
set "PY=pyw -3"
set "SEM_CONSOLE=1"
goto :abrir

:tenta_py
where py >nul 2>&1
if errorlevel 1 goto :tenta_pythonw
py -3 -c "import sys" >nul 2>&1
if errorlevel 1 goto :tenta_pythonw
set "PY=py -3"
goto :abrir

:tenta_pythonw
where pythonw >nul 2>&1
if errorlevel 1 goto :tenta_python
pythonw -c "import sys" >nul 2>&1
if errorlevel 1 goto :tenta_python
set "PY=pythonw"
set "SEM_CONSOLE=1"
goto :abrir

:tenta_python
where python >nul 2>&1
if errorlevel 1 goto :falha_python
python -c "import sys" >nul 2>&1
if errorlevel 1 goto :falha_python
set "PY=python"
goto :abrir

:abrir
if defined SEM_CONSOLE goto :abrir_sem_console

if "%PY:~0,3%"=="py " (
  %PY% "%~dp0app.py" %*
) else (
  "%PY%" "%~dp0app.py" %*
)
if errorlevel 1 goto :falha_app_erro
exit /b 0

:abrir_sem_console
if "%PY:~0,4%"=="pyw " (
  start "" %PY% "%~dp0app.py" %*
) else if "%PY%"=="pythonw" (
  start "" %PY% "%~dp0app.py" %*
) else (
  start "" "%PY%" "%~dp0app.py" %*
)
if errorlevel 1 goto :falha_app_erro
exit /b 0

:falha_pasta
echo Nao consegui entrar na pasta do script.
goto :fim_erro

:falha_app
echo Nao achei app.py ao lado deste script. Deixe o iniciar.bat na pasta do projeto.
goto :fim_erro

:falha_python
echo.
echo Nao encontrei o Python. Instale o Python 3.10 ou mais novo em https://www.python.org/downloads/
echo e marque a opcao "Add python.exe to PATH" durante a instalacao.
goto :fim_erro

:falha_app_erro
echo.
echo Nao consegui abrir o painel. Tente rodar na pasta do projeto:
echo   python app.py
goto :fim_erro

:fim_erro
echo.
echo Pressione qualquer tecla para fechar.
pause >nul
exit /b 1
