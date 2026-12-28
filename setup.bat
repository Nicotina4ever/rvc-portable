@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title RVC Portable - Installazione
rem ==========================================================================
rem  RVC Portable - installazione Windows minima (nessun Python richiesto prima).
rem  Scarica Python 3.12 portatile e installa i requirements nel runtime/ locale,
rem  scegliendo automaticamente il profilo (CPU, CUDA 11.8 o CUDA 12.8).
rem
rem  Uso:
rem    setup.bat                    installa runtime minimo e verifica (pausa finale)
rem    setup.bat --no-pause         per script/CI
rem    setup.bat --profile cpu      forza CPU (auto e' il default)
rem    setup.bat --with-training    aggiunge pesi base training (v2 48 kHz, ~400 MB)
rem    setup.bat --with-models      scarica Qwen3-TTS Base, LFM3 e runtime llama (~7 GB)
rem    setup.bat --no-training      salta i pacchetti del training (matplotlib)
rem    setup.bat --no-models        compatibilita': i modelli TTS non sono piu' scaricati di default
rem
rem  Variabili utente opzionali:
rem    RVC_RUNTIME_ZIP         usa un archivio locale invece del download
rem    RVC_RUNTIME_URL         URL alternativo dell'archivio
rem    RVC_RUNTIME_SHA256      hash alternativo
rem    RVC_TRAINING_PACK      zip locale dei pesi base training (v2 48k)
rem    RVC_PROFILE             auto (default: NVIDIA RTX 40 o precedenti -> CUDA 11.8;
rem                            RTX 50/Hopper -> CUDA 12.8; senza NVIDIA -> CPU) | cpu | cuda118 | cuda128
rem    RVC_NO_TRAINING=1       salta pacchetti e pesi del training
rem    RVC_NO_MODELS=0         scarica anche i modelli TTS/QA di base
rem ==========================================================================
set "ROOT=%CD%"
set "PY=%ROOT%\runtime\python.exe"

if not defined RVC_NO_PAUSE set "RVC_NO_PAUSE=0"
if not defined RVC_NO_TRAINING set "RVC_NO_TRAINING=0"
if not defined RVC_NO_MODELS set "RVC_NO_MODELS=1"
if not defined RVC_WITH_TRAINING set "RVC_WITH_TRAINING=0"
if not defined RVC_PROFILE set "RVC_PROFILE=auto"
set "RVC_FORCE_INSTALL=0"
:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--no-pause" set "RVC_NO_PAUSE=1"
if /i "%~1"=="--no-training" set "RVC_NO_TRAINING=1"
if /i "%~1"=="--no-training" set "RVC_WITH_TRAINING=0"
if /i "%~1"=="--with-training" set "RVC_WITH_TRAINING=1"
if /i "%~1"=="--with-training" set "RVC_FORCE_INSTALL=1"
if /i "%~1"=="--with-models" set "RVC_NO_MODELS=0"
if /i "%~1"=="--no-models" set "RVC_NO_MODELS=1"
if /i "%~1"=="--profile" set "RVC_PROFILE=%~2"
if /i "%~1"=="--profile" set "RVC_FORCE_INSTALL=1"
if /i "%~1"=="--profile" shift
shift
goto parse_args
:args_done

if not exist "%ROOT%\.tmp\setup" mkdir "%ROOT%\.tmp\setup" >nul 2>&1

if not exist "%PY%" goto fresh_install
if "%RVC_FORCE_INSTALL%"=="1" goto update_runtime
"%PY%" -B "%ROOT%\tools\bootstrap.py" --check >nul 2>&1
if errorlevel 1 goto update_runtime
goto verify

:update_runtime
set "RVC_INSTALL_PROFILE=auto"
if defined RVC_PROFILE set "RVC_INSTALL_PROFILE=%RVC_PROFILE%"
echo.
echo Aggiornamento profilo runtime ^(profilo %RVC_INSTALL_PROFILE%, no-training=%RVC_NO_TRAINING%^)...
set "BOOT_ARGS="
if "%RVC_NO_TRAINING%"=="1" set "BOOT_ARGS=--no-training"
"%PY%" -B "%ROOT%\tools\bootstrap.py" --install --profile %RVC_INSTALL_PROFILE% %BOOT_ARGS%
if errorlevel 1 goto fail
goto verify

:fresh_install

echo.
echo ============================================================
echo  RVC Portable - primo avvio: preparo il runtime del motore
echo ============================================================
echo.

set "RUNTIME_URL="
set "RUNTIME_SHA256="
set "RUNTIME_SIZE_MB="
set "RUNTIME_PARTS=1"
if exist "%ROOT%\install.conf" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%ROOT%\install.conf") do (
        if not "%%A"=="" set "%%A=%%B"
    )
)
rem Mappa le chiavi di install.conf sui nomi usati dallo script.
if defined RUNTIME_WINDOWS_URL set "RUNTIME_URL=%RUNTIME_WINDOWS_URL%"
if defined RUNTIME_WINDOWS_SHA256 set "RUNTIME_SHA256=%RUNTIME_WINDOWS_SHA256%"
if defined RUNTIME_WINDOWS_SIZE_MB set "RUNTIME_SIZE_MB=%RUNTIME_WINDOWS_SIZE_MB%"
if defined RVC_RUNTIME_URL set "RUNTIME_URL=%RVC_RUNTIME_URL%"
if defined RVC_RUNTIME_SHA256 set "RUNTIME_SHA256=%RVC_RUNTIME_SHA256%"
if defined RVC_RUNTIME_PARTS set "RUNTIME_PARTS=%RVC_RUNTIME_PARTS%"
if defined RUNTIME_WINDOWS_PARTS set "RUNTIME_PARTS=%RUNTIME_WINDOWS_PARTS%"
if "%RUNTIME_PARTS%"=="" set "RUNTIME_PARTS=1"

rem Rilevamento hardware per il primo avvio: NVIDIA RTX 40 o precedenti -> CUDA 11.8,
rem NVIDIA Blackwell/Hopper (compute capability >= 9.0) -> CUDA 12.8, altrimenti CPU.
rem AMD/Intel/NPU non hanno un backend RVC dedicato: si usa CPU.
if /i "%RVC_PROFILE%"=="cpu" (
    set "RUNTIME_URL="
    echo Profilo CPU: runtime creato dai requirements, niente archivio CUDA.
)
if /i "%RVC_PROFILE%"=="cuda128" (
    set "RUNTIME_URL="
    echo Profilo CUDA 12.8: runtime creato dai requirements ^(RTX 50/Hopper^).
)
if /i "%RVC_PROFILE%"=="auto" (
    where nvidia-smi >nul 2>nul
    if errorlevel 1 (
        set "RVC_PROFILE=cpu"
        set "RUNTIME_URL="
        echo GPU NVIDIA non rilevata: uso il profilo CPU ^(AMD/Intel/NPU -> CPU^).
    ) else (
        set "RVC_CC="
        rem nvidia-smi puo' restituire ERROR su stdout se lo stdout e' una pipe (for /f):
        rem scriviamo la risposta su un file e la leggiamo con set /p.
        nvidia-smi --query-gpu=compute_cap --format=csv,noheader,nounits > "%ROOT%\.tmp\setup\rvc-compute-cap.txt" 2>nul
        if exist "%ROOT%\.tmp\setup\rvc-compute-cap.txt" set /p "RVC_CC="<"%ROOT%\.tmp\setup\rvc-compute-cap.txt"
        del /f /q "%ROOT%\.tmp\setup\rvc-compute-cap.txt" >nul 2>&1
        if defined RVC_CC (
            set "RVC_MAJOR="
            for /f "tokens=1 delims=. " %%M in ("!RVC_CC!") do set "RVC_MAJOR=%%M"
            echo(!RVC_MAJOR!| findstr /r "^[0-9][0-9]*$" >nul
            if not errorlevel 1 if !RVC_MAJOR! GEQ 9 (
                set "RVC_PROFILE=cuda128"
                set "RUNTIME_URL="
                echo GPU NVIDIA Blackwell/Hopper rilevata ^(compute capability !RVC_CC!^): runtime CUDA 12.8 creato dai requirements.
            ) else (
                set "RVC_PROFILE=cuda118"
                echo GPU NVIDIA rilevata ^(compute capability !RVC_CC!^): uso il runtime CUDA 11.8.
            )
        ) else (
            set "RVC_PROFILE=cuda118"
            echo GPU NVIDIA rilevata: uso il runtime CUDA 11.8.
        )
    )
)

set "ARCHIVE="
if not defined RVC_RUNTIME_ZIP goto choose_source
if exist "%RVC_RUNTIME_ZIP%" (
    set "ARCHIVE=%RVC_RUNTIME_ZIP%"
    echo Archivio locale: %ARCHIVE%
    goto extract_archive
)
echo ERRORE: RVC_RUNTIME_ZIP non esiste: %RVC_RUNTIME_ZIP%
goto fail

:choose_source
if "%RUNTIME_URL%"=="" goto build_runtime
echo URL runtime: %RUNTIME_URL%
if not "%RUNTIME_SIZE_MB%"=="0" if not "%RUNTIME_SIZE_MB%"=="" echo Dimensione attesa: ~%RUNTIME_SIZE_MB% MB
echo.
if not "%RUNTIME_PARTS%"=="1" goto download_parts

set "ARCHIVE=%ROOT%\.tmp\setup\rvc-runtime-%RANDOM%-%RANDOM%.zip"
if exist "%ARCHIVE%" del /f /q "%ARCHIVE%" >nul 2>&1
echo Download in corso (puo' richiedere diversi minuti)...
where curl.exe >nul 2>nul
if not errorlevel 1 (
    curl.exe -L --fail --retry 3 --progress-bar -o "%ARCHIVE%" "%RUNTIME_URL%"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%RUNTIME_URL%' -OutFile '%ARCHIVE%'"
)
if errorlevel 1 (
    echo.
    echo ERRORE durante il download. Controlla la connessione e riprova.
    goto fail
)
if not exist "%ARCHIVE%" (
    echo ERRORE: download non riuscito.
    goto fail
)
goto extract_archive

:download_parts
echo Download di %RUNTIME_PARTS% parti (limite GitHub per asset)...
set "PARTDIR=%ROOT%\.tmp\setup\rvc-runtime-parts-%RANDOM%-%RANDOM%"
mkdir "%PARTDIR%" >nul 2>&1
set "ARCHIVE=%ROOT%\.tmp\setup\rvc-runtime-full-%RANDOM%-%RANDOM%.zip"
for /l %%i in (1,1,%RUNTIME_PARTS%) do (
    set "IDX=00%%i"
    set "IDX=!IDX:~-3!"
    set "PART=!PARTDIR!\part.!IDX!"
    echo   parte !IDX! di %RUNTIME_PARTS%
    where curl.exe >nul 2>nul
    if not errorlevel 1 (
        curl.exe -L --fail --retry 3 --progress-bar -o "!PART!" "%RUNTIME_URL%.!IDX!"
    ) else (
        powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%RUNTIME_URL%.!IDX!' -OutFile '!PART!'"
    )
    if errorlevel 1 (
        echo.
        echo ERRORE durante il download della parte !IDX!.
        rmdir /s /q "%PARTDIR%" >nul 2>&1
        goto fail
    )
)
echo Ricompongo le parti...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$out=[IO.File]::OpenWrite('%ARCHIVE%'); Get-ChildItem -LiteralPath '%PARTDIR%' -File | Sort-Object Name | ForEach-Object { $in=[IO.File]::OpenRead($_.FullName); $in.CopyTo($out); $in.Dispose() }; $out.Dispose()"
if errorlevel 1 (
    echo ERRORE durante la ricomposizione delle parti.
    rmdir /s /q "%PARTDIR%" >nul 2>&1
    goto fail
)
rmdir /s /q "%PARTDIR%" >nul 2>&1
goto extract_archive

:extract_archive
if "%RUNTIME_SHA256%"=="" (
    echo ATTENZIONE: hash SHA-256 non configurato, verifica saltata.
) else (
    echo Verifica integrita' SHA-256...
    set "ACTUAL_SHA="
    for /f "skip=1 delims=" %%H in ('certutil -hashfile "%ARCHIVE%" SHA256 2^>nul') do (
        if not defined ACTUAL_SHA set "ACTUAL_SHA=%%H"
    )
    if not defined ACTUAL_SHA (
        for /f "usebackq delims=" %%H in (`powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '%ARCHIVE%').Hash" 2^>nul`) do set "ACTUAL_SHA=%%H"
    )
    set "ACTUAL_SHA=!ACTUAL_SHA: =!"
    if /i not "!ACTUAL_SHA!"=="%RUNTIME_SHA256%" (
        echo.
        echo ERRORE: hash SHA-256 non corrispondente.
        echo   atteso:   %RUNTIME_SHA256%
        echo   ottenuto: !ACTUAL_SHA!
        echo Se hai ricostruito il runtime, aggiorna install.conf con:
        echo   runtime\python.exe -B tools\build_runtime_asset.py --update-install-conf
        goto fail
    )
    echo Hash OK.
)

echo Estrazione del runtime in "%ROOT%" (qualche minuto)...
where tar.exe >nul 2>nul
if not errorlevel 1 (
    tar.exe -xf "%ARCHIVE%" -C "%ROOT%"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ARCHIVE%' -DestinationPath '%ROOT%' -Force"
)
if errorlevel 1 (
    echo ERRORE durante l'estrazione dell'archivio.
    goto fail
)
if not exist "%PY%" (
    echo ERRORE: estrazione incompleta: manca runtime\python.exe
    goto fail
)
if not defined RVC_RUNTIME_ZIP del /f /q "%ARCHIVE%" >nul 2>&1
rmdir /s /q "%ROOT%\.tmp\setup" >nul 2>&1

:verify
if not exist "%ROOT%\runtime\prepare_runtime.bat" if exist "%ROOT%\tools\templates\prepare_runtime.bat" copy /y "%ROOT%\tools\templates\prepare_runtime.bat" "%ROOT%\runtime\prepare_runtime.bat" >nul
echo.
echo Verifica dell'ambiente...
"%PY%" -B "%ROOT%\tools\bootstrap.py" --check
if errorlevel 1 (
    echo.
    echo Runtime presente ma incompleto: vedi messaggio sopra.
    goto fail
)

if "%RVC_NO_TRAINING%"=="1" goto no_training
if not "%RVC_WITH_TRAINING%"=="1" goto no_training_weights
echo.
echo Installazione dei pesi base per l'addestramento (v2 48 kHz)...
"%PY%" -B "%ROOT%\tools\install_components.py" --component training-pretrained-v2-48k
if errorlevel 1 (
    echo.
    echo Pesi base training non installati. Puoi riprovare da RVC Portable, sezione
    echo Componenti, oppure rilanciare setup.bat --with-training con connessione attiva.
    goto fail
)
goto skip_training

:no_training_weights
echo.
echo Pesi base training non scaricati: usa --with-training per installarli.
goto skip_training

:no_training
echo.
echo Pesi base training saltati: opzione --no-training.

:skip_training
if "%RVC_NO_MODELS%"=="1" echo.
if "%RVC_NO_MODELS%"=="1" echo Modelli TTS/QA non scaricati: usa --with-models oppure scaricali dalla vista Spazio.
if "%RVC_NO_MODELS%"=="1" goto skip_models
echo.
echo Download dei modelli TTS/QA di base (Qwen3-TTS Base, LFM3, runtime llama)...
"%PY%" -B "%ROOT%\tools\install_components.py" --component qwen3-tts-base-1.7b --component lfm3-audio-2b-q8 --component llama-runtime-win-x64
if errorlevel 1 (
    echo.
    echo AVVISO: modelli TTS/QA non scaricati. Potrai scaricarli dalla vista Spazio.
)
:skip_models
"%PY%" -B -m app --doctor
if errorlevel 1 (
    echo.
    echo Diagnostica con problemi: vedi messaggio sopra.
    goto fail
)

echo.
echo ============================================================
echo  Installazione completata. Avvia l'app con: run.bat
echo ============================================================
echo.
if "%RVC_NO_PAUSE%"=="1" exit /b 0
pause
exit /b 0

:build_runtime
echo.
echo Nessun archivio runtime in install.conf: preparo Python 3.12 portatile + dipendenze.
echo Tutto resta in "%ROOT%" ^(runtime, models, data, Modelli^).
if not exist "%ROOT%\.tmp\setup" mkdir "%ROOT%\.tmp\setup" >nul 2>&1
set "PY_URL=https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz"
if defined RVC_PYTHON_URL set "PY_URL=%RVC_PYTHON_URL%"
set "PY_ARCHIVE=%ROOT%\.tmp\setup\python312.tar.gz"
if exist "%PY_ARCHIVE%" del /f /q "%PY_ARCHIVE%" >nul 2>&1
echo Download Python 3.12 portatile...
where curl.exe >nul 2>nul
if not errorlevel 1 (
    curl.exe -L --fail --retry 3 --progress-bar -o "%PY_ARCHIVE%" "%PY_URL%"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%PY_URL%' -OutFile '%PY_ARCHIVE%'"
)
if not exist "%PY_ARCHIVE%" (
    echo ERRORE: download di Python 3.12 non riuscito. Controlla la connessione e riprova.
    goto fail
)
set "PBS_DIR=%ROOT%\.tmp\setup\pbs"
if exist "%PBS_DIR%" rmdir /s /q "%PBS_DIR%" >nul 2>&1
mkdir "%PBS_DIR%" >nul 2>&1
echo Estrazione Python 3.12...
where tar.exe >nul 2>nul
if errorlevel 1 (
    echo ERRORE: tar.exe non trovato ^(serve Windows 10 1803 o superiore^).
    goto fail
)
tar.exe -xzf "%PY_ARCHIVE%" -C "%PBS_DIR%"
if not exist "%PBS_DIR%\python\python.exe" (
    echo ERRORE: estrazione Python 3.12 incompleta.
    goto fail
)
if exist "%ROOT%\runtime" (
    xcopy /e /i /h /y /q "%PBS_DIR%\python" "%ROOT%\runtime" >nul
    if errorlevel 1 (
        echo ERRORE: copia di Python nella cartella runtime non riuscita.
        goto fail
    )
) else (
    move "%PBS_DIR%\python" "%ROOT%\runtime" >nul
)
if not exist "%PY%" (
    echo ERRORE: runtime\python.exe mancante dopo l'estrazione.
    goto fail
)
rmdir /s /q "%PBS_DIR%" >nul 2>&1
del /f /q "%PY_ARCHIVE%" >nul 2>&1
set "RVC_INSTALL_PROFILE=auto"
if defined RVC_PROFILE set "RVC_INSTALL_PROFILE=%RVC_PROFILE%"
echo Installazione dipendenze nel runtime unificato ^(profilo %RVC_INSTALL_PROFILE%, RVC 3.12, TTS^)...
echo Puo' richiedere alcuni minuti e ~4 GB di download.
set "BOOT_ARGS="
if "%RVC_NO_TRAINING%"=="1" set "BOOT_ARGS=--no-training"
"%PY%" -B "%ROOT%\tools\bootstrap.py" --install --profile %RVC_INSTALL_PROFILE% %BOOT_ARGS%
if errorlevel 1 (
    echo.
    echo ERRORE: installazione delle dipendenze non riuscita. Controlla la connessione e rilancia setup.bat.
    goto fail
)
goto verify

:no_config
echo ERRORE: runtime non disponibile.
goto fail

:fail
echo.
echo Installazione non completata.
if "%RVC_NO_PAUSE%"=="1" exit /b 1
pause
exit /b 1
