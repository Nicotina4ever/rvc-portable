@echo off
setlocal
rem RVC Portable - avvio senza finestra console (pythonw).
rem Per il debug usa run-console.bat.

set "ROOT=%~dp0"
set "PY=%ROOT%runtime\pythonw.exe"
if not exist "%PY%" set "PY=%ROOT%.venv\Scripts\pythonw.exe"
set "READY=%ROOT%runtime\Lib\site-packages\fastapi\__init__.py"
if not exist "%PY%" goto install_runtime
if "%PY%"=="%ROOT%runtime\pythonw.exe" if not exist "%READY%" goto install_runtime
goto launch

:install_runtime
(
    echo.
    echo Runtime non pronto: avvio la configurazione automatica...
    call "%~dp0setup.bat" --no-pause
    if errorlevel 1 (
        echo.
        echo Configurazione non riuscita: rivedi il messaggio sopra.
        pause
        exit /b 1
    )
)

:launch
start "" "%PY%" "%ROOT%launch.py" %*
endlocal
