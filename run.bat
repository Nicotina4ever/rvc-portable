@echo off
setlocal
rem RVC Portable - avvio senza finestra console (pythonw).
rem Per il debug usa run-console.bat.

set "ROOT=%~dp0"
set "PY=%ROOT%runtime\pythonw.exe"
if not exist "%PY%" set "PY=%ROOT%.venv\Scripts\pythonw.exe"
if not exist "%PY%" (
    echo.
    echo Runtime non installato: avvio la configurazione automatica...
    call "%~dp0setup.bat" --no-pause
    if errorlevel 1 (
        echo.
        echo Configurazione non riuscita: rivedi il messaggio sopra.
        pause
        exit /b 1
    )
)

start "" "%PY%" "%ROOT%launch.py" %*
endlocal
