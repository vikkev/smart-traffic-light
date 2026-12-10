@echo off
rem Mesmo cenario desbalanceado, com plano fixo, para contrastar com o atuado.
rem Argumentos extras tambem valem. O ultimo --cenario e o ultimo --controle vencem.
rem
rem Exemplos:
rem   abrir-sumo-fixo.bat
rem   abrir-sumo-fixo.bat --cenario madrugada

if not exist "%~dp0abrir-sumo.bat" goto :sem_atalho
echo Contraste: cenario desbalanceado, controle fixo.
call "%~dp0abrir-sumo.bat" --controle fixo %*
exit /b %ERRORLEVEL%

:sem_atalho
echo Nao achei abrir-sumo.bat ao lado deste script.
pause
exit /b 1
