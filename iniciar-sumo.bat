@echo off
setlocal EnableExtensions
rem Abre o sumo-gui (python -m simulacao.demo).
rem Dois cliques: pergunta o cenario e o controle (fixo ou atuado).
rem Padrao: cenario desbalanceado, controle atuado (maior contraste com o fixo).
rem Argumentos extras vao direto para o demo, sem o menu.
rem
rem Exemplos:
rem   iniciar-sumo.bat
rem   iniciar-sumo.bat --cenario desbalanceado --controle fixo
rem   iniciar-sumo.bat --cenario pico --duracao 600
rem
rem Mensagens sem acento de proposito: o prompt do Windows le o .bat na pagina OEM.

cd /d "%~dp0"
if errorlevel 1 goto :falha_pasta
title Semaforo - SUMO

if not exist "simulacao\demo.py" goto :falha_demo

call :achar_python
if not defined PY goto :falha_python

%PY% -c "import numpy, matplotlib" >nul 2>&1
if errorlevel 1 goto :falha_deps
%PY% -c "import sumo" >nul 2>&1
if errorlevel 1 if not defined SUMO_HOME goto :falha_sumo

set "CEN=desbalanceado"
set "CTRL=atuado"
if not "%~1"=="" goto :com_args

echo.
echo  === Simulacao no SUMO ===
echo.
echo   Cenario:
echo   1 - Madrugada
echo   2 - Medio
echo   3 - Pico
echo   4 - Desbalanceado  [padrao]
echo.
set "OP="
set /p "OP=Escolha o cenario (1 a 4) e aperte Enter: "
if defined OP set "OP=%OP:~0,1%"
if "%OP%"=="1" set "CEN=madrugada"
if "%OP%"=="2" set "CEN=medio"
if "%OP%"=="3" set "CEN=pico"

echo.
echo   Controle:
echo   1 - Fixo (tempo de verde sempre igual)
echo   2 - Atuado (muda o verde conforme a fila)  [padrao]
echo.
set "OP="
set /p "OP=Escolha o controle (1 ou 2) e aperte Enter: "
if defined OP set "OP=%OP:~0,1%"
if "%OP%"=="1" set "CTRL=fixo"

echo.
echo Abrindo o sumo-gui: %CEN%, controle %CTRL%. Aguarde a janela.
%PY% -m simulacao.demo --cenario %CEN% --controle %CTRL%
goto :depois

:com_args
echo.
echo Abrindo o sumo-gui. Aguarde a janela.
%PY% -m simulacao.demo --cenario %CEN% --controle %CTRL% %*

:depois
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo A simulacao encerrou com erro %RC%. Veja a mensagem acima.
if "%RC%"=="0" echo Simulacao encerrada.
goto :fim

:falha_pasta
echo Nao consegui entrar na pasta do script.
goto :fim_erro

:falha_demo
echo Nao achei a pasta simulacao ao lado deste script. Deixe o iniciar-sumo.bat na pasta do projeto.
goto :fim_erro

:falha_python
echo.
echo Nao encontrei o Python. Instale o Python 3.10 ou mais novo em https://www.python.org/downloads/
echo e marque a opcao "Add python.exe to PATH" durante a instalacao.
goto :fim_erro

:falha_deps
echo.
echo Faltam bibliotecas do projeto. Na pasta do projeto, rode:
echo   %PY% -m pip install -r requirements.txt
goto :fim_erro

:falha_sumo
echo.
echo Nao encontrei o SUMO. Na pasta do projeto, rode:
echo   %PY% -m pip install eclipse-sumo
echo Ou instale o SUMO oficial em https://eclipse.dev/sumo/ e defina a variavel SUMO_HOME.
goto :fim_erro

:fim_erro
set "RC=1"

:fim
echo.
echo Pressione qualquer tecla para fechar.
pause >nul
endlocal & exit /b %RC%

:achar_python
set "PY="
if exist "%~dp0.venv\Scripts\python.exe" set PY="%~dp0.venv\Scripts\python.exe"
if not defined PY if exist "%~dp0venv\Scripts\python.exe" set PY="%~dp0venv\Scripts\python.exe"
if defined PY exit /b 0
where py >nul 2>&1
if errorlevel 1 goto :tenta_python
py -3 -c "import sys" >nul 2>&1
if errorlevel 1 goto :tenta_python
set "PY=py -3"
exit /b 0
:tenta_python
where python >nul 2>&1
if errorlevel 1 exit /b 1
python -c "import sys" >nul 2>&1
if errorlevel 1 exit /b 1
set "PY=python"
exit /b 0
