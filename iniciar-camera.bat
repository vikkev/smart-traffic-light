@echo off
setlocal EnableExtensions
rem Inicia a camera (main.py): YOLO detectando e contando os veiculos.
rem Dois cliques: pergunta se usa o video de exemplo ou a webcam.
rem Argumentos extras vao direto para o main.py, sem o menu.
rem
rem Exemplos:
rem   iniciar-camera.bat
rem   iniciar-camera.bat --mode demo --resize 640
rem   iniciar-camera.bat --source 0
rem
rem Mensagens sem acento de proposito: o prompt do Windows le o .bat na pagina OEM.

cd /d "%~dp0"
if errorlevel 1 goto :falha_pasta
title Semaforo - Camera (main.py)

if not exist "main.py" goto :falha_main

call :achar_python
if not defined PY goto :falha_python

%PY% -c "import cv2, numpy" >nul 2>&1
if errorlevel 1 goto :falha_deps
%PY% -c "import ultralytics" >nul 2>&1
if errorlevel 1 goto :falha_yolo
if not exist "yolov8s.pt" goto :falha_modelo

set "ARGS=%*"
if not "%~1"=="" goto :rodar

echo.
echo  === Camera: deteccao com YOLO (main.py) ===
echo.
echo   1 - Video de exemplo (samples\semaforo.mp4)  [padrao]
echo   2 - Webcam
echo.
set "OP="
set /p "OP=Escolha (1 ou 2) e aperte Enter: "
if defined OP set "OP=%OP:~0,1%"
if "%OP%"=="2" goto :webcam
set "ARGS=--mode demo --resize 640"
goto :rodar

:webcam
set "ARGS=--mode camera"

:rodar
echo.
echo Abrindo a camera. Para sair, aperte Q ou Esc na janela do video.
echo.
%PY% main.py %ARGS%
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo O programa encerrou com erro %RC%. Veja a mensagem acima.
if "%RC%"=="0" echo Camera encerrada.
goto :fim

:falha_pasta
echo Nao consegui entrar na pasta do script.
goto :fim_erro

:falha_main
echo Nao achei main.py ao lado deste script. Deixe o iniciar-camera.bat na pasta do projeto.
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

:falha_yolo
echo.
echo Falta a biblioteca ultralytics (o YOLO). Na pasta do projeto, rode:
echo   %PY% -m pip install ultralytics
goto :fim_erro

:falha_modelo
echo Nao achei o arquivo yolov8s.pt na pasta do projeto.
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
