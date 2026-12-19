@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Chua co moi truong .venv. Dang chay setup.bat...
    call "%~dp0setup.bat"
    if errorlevel 1 exit /b 1
)

where uv >nul 2>&1
if not errorlevel 1 (
    set "UV_EXE=uv"
    goto :run
)

if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
    goto :run
)

if exist "%USERPROFILE%\.cargo\bin\uv.exe" (
    set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"
    goto :run
)

echo [LOI] Khong tim thay uv. Chay lai setup.bat.
exit /b 1

:run
"%UV_EXE%" run --locked --all-extras --all-groups python main.py %*
exit /b %errorlevel%
