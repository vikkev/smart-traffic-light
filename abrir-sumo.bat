@echo off
setlocal EnableExtensions
rem Abre o sumo-gui para a apresentacao do TCC.
rem Padrao: cenario desbalanceado, controle atuado (maior contraste com o fixo).
rem Entra na pasta deste script, usa ou cria o .venv e instala requirements.txt
rem com "python -m pip" quando precisa (evita pip.exe, que o AppLocker as vezes bloqueia).
rem
rem Mensagens sem acento de proposito: o prompt do Windows le o .bat na pagina OEM.
rem
rem Exemplos:
rem   abrir-sumo.bat
rem   abrir-sumo.bat --cenario pico
rem   abrir-sumo.bat --cenario medio --controle fixo --duracao 600
rem   abrir-sumo-fixo.bat

cd /d "%~dp0"
if errorlevel 1 goto :falha_pasta

if not exist "%~dp0requirements.txt" goto :falha_req

title Semaforo SUMO
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if exist "%VENV_PY%" goto :venv_ok
echo Criando o ambiente virtual .venv ...
call :criar_venv
if errorlevel 1 goto :falha_venv

:venv_ok
"%VENV_PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 goto :falha_versao

rem ACAO: nada, instalar ou carimbo.
rem Carimbo: 0 atual, 1 requirements.txt mais novo, 2 ainda sem carimbo.
set "ACAO=nada"
"%VENV_PY%" -c "import sumo" >nul 2>&1
if errorlevel 1 set "ACAO=instalar"

"%VENV_PY%" -c "import sys; from pathlib import Path; r=Path('requirements.txt'); s=Path('.venv')/'.requirements-instalados'; sys.exit(0 if s.is_file() and s.stat().st_mtime >= r.stat().st_mtime else (2 if not s.is_file() else 1))"
set "STAMP=%ERRORLEVEL%"
if "%ACAO%"=="nada" if "%STAMP%"=="1" set "ACAO=instalar"
if "%ACAO%"=="nada" if "%STAMP%"=="2" set "ACAO=carimbo"

if "%ACAO%"=="instalar" call :instalar
if "%ACAO%"=="instalar" if errorlevel 1 goto :falha_install
if "%ACAO%"=="carimbo" call :carimbo

echo Ambiente pronto.
if "%~1"=="" echo Cenario desbalanceado, controle atuado.
echo Abrindo o sumo-gui. Aguarde a janela.
echo.

set "PATH=%~dp0.venv\Scripts;%PATH%"
"%VENV_PY%" -m simulacao.demo --cenario desbalanceado --controle atuado %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo A simulacao encerrou com erro %RC%.
if "%RC%"=="0" echo Simulacao encerrada.
call :esperar
endlocal & exit /b %RC%

:falha_pasta
echo Nao consegui entrar na pasta do script.
goto :fim_erro

:falha_req
echo Nao achei requirements.txt ao lado deste script.
goto :fim_erro

:falha_venv
echo.
echo Nao consegui criar o .venv. Instale o Python 3.10 ou mais novo e tente de novo.
goto :fim_erro

:falha_versao
echo.
echo O .venv precisa de Python 3.10 ou mais novo.
goto :fim_erro

:falha_install
echo.
echo A instalacao falhou. Confira a conexao com a internet e o Python do .venv.
goto :fim_erro

:fim_erro
call :esperar
endlocal & exit /b 1

:carimbo
"%VENV_PY%" -c "from pathlib import Path; Path('.venv/.requirements-instalados').write_text('ok', encoding='utf-8')"
exit /b 0

:instalar
echo.
echo Instalando dependencias com python -m pip ...
echo Na primeira vez isso pode demorar.
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%~dp0requirements.txt"
if not errorlevel 1 goto :instalar_ok
echo Tentando de novo com python -m ensurepip ...
"%VENV_PY%" -m ensurepip --upgrade
if errorlevel 1 exit /b 1
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%~dp0requirements.txt"
if errorlevel 1 exit /b 1
:instalar_ok
call :carimbo
exit /b 0

:criar_venv
where py >nul 2>&1
if errorlevel 1 goto :criar_python
py -3 -m venv "%~dp0.venv"
if exist "%~dp0.venv\Scripts\python.exe" exit /b 0
:criar_python
where python >nul 2>&1
if errorlevel 1 goto :criar_python3
python -m venv "%~dp0.venv"
if exist "%~dp0.venv\Scripts\python.exe" exit /b 0
:criar_python3
where python3 >nul 2>&1
if errorlevel 1 exit /b 1
python3 -m venv "%~dp0.venv"
if exist "%~dp0.venv\Scripts\python.exe" exit /b 0
exit /b 1

:esperar
echo.
echo Pressione qualquer tecla para fechar.
pause >nul
exit /b 0
