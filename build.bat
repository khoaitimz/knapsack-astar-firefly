@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Chua co moi truong .venv. Dang chay setup.bat...
    call "%~dp0setup.bat"
    if errorlevel 1 exit /b 1
)

set "UV_EXE=uv"
where uv >nul 2>&1
if not errorlevel 1 goto :build
set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
if not exist "%UV_EXE%" if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"
if not exist "%UV_EXE%" (
    echo [LOI] Khong tim thay uv.
    exit /b 1
)

:build
echo Dang build onedir Windows x64...
"%UV_EXE%" run --locked --all-extras --all-groups pyinstaller --noconfirm --clean KnapsackSolver.spec
if errorlevel 1 (
    echo [LOI] PyInstaller build that bai.
    exit /b 1
)

"%UV_EXE%" run --no-sync python -c "from pathlib import Path; from shutil import make_archive; Path(make_archive('dist/KnapsackSolver-windows-x64.tmp', 'zip', root_dir='dist/KnapsackSolver')).replace('dist/KnapsackSolver-windows-x64.zip')"
if errorlevel 1 (
    echo [LOI] Khong tao duoc file ZIP.
    exit /b 1
)

echo.
echo [THANH CONG] EXE: dist\KnapsackSolver\KnapsackSolver.exe
echo [THANH CONG] ZIP: dist\KnapsackSolver-windows-x64.zip
exit /b 0
