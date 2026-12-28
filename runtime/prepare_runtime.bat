@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
title RVC Portable - Preparazione runtime
if not "%~1"=="" goto with_args

echo.
echo ============================================================
echo  RVC Portable - prepara Python 3.12 e i requirements
echo ============================================================
echo.
echo  1. Automatico: rileva NVIDIA (CUDA 11.8/12.8) oppure CPU
echo  2. Solo CPU
echo  3. NVIDIA CUDA 11.8 (RTX 40 e precedenti)
echo  4. NVIDIA CUDA 12.8 (RTX 50 / Blackwell / Hopper)
echo.
choice /c 1234 /n /m "Scelta [1]: "
if errorlevel 4 (
    set "RVC_PROFILE=cuda128"
    goto run_profile
)
if errorlevel 3 (
    set "RVC_PROFILE=cuda118"
    goto run_profile
)
if errorlevel 2 (
    set "RVC_PROFILE=cpu"
    goto run_profile
)
set "RVC_PROFILE=auto"

:run_profile
call "%~dp0..\setup.bat" --profile %RVC_PROFILE%
exit /b %errorlevel%

:with_args
call "%~dp0..\setup.bat" %*
exit /b %errorlevel%
