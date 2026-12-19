@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo [1/4] Kiem tra uv...
where uv >nul 2>&1
if not errorlevel 1 (
    set "UV_EXE=uv"
) else (
    set "UV_EXE="
    if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
    if not defined UV_EXE if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"
    if defined UV_EXE goto :uv_ready

    echo uv chua duoc cai. Dang cai uv theo phuong thuc chinh thuc...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if errorlevel 1 (
        echo [LOI] Khong cai duoc uv.
        exit /b 1
    )
    if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
    if not defined UV_EXE if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"
    if not defined UV_EXE (
        echo [LOI] Da cai uv nhung khong tim thay uv.exe.
        exit /b 1
    )
)

:uv_ready
echo [2/4] Cai Python 3.12 rieng cho du an...
"%UV_EXE%" python install 3.12
if errorlevel 1 (
    echo [LOI] Khong lay duoc Python 3.12 qua uv.
    exit /b 1
)

echo [3/4] Dong bo moi truong theo uv.lock...
"%UV_EXE%" sync --locked --all-extras --all-groups
if errorlevel 1 (
    echo [LOI] Dong bo dependency that bai. Kiem tra ket noi Internet va uv.lock.
    exit /b 1
)

echo [4/4] Kiem tra import toi thieu...
"%UV_EXE%" run --locked --all-extras --all-groups python -c "import numpy, PySide6, matplotlib; from algorithms.astar import solve_astar; from algorithms.firefly import solve_firefly; print('Import OK')"
if errorlevel 1 (
    echo [LOI] Import kiem tra that bai.
    exit /b 1
)

echo.
echo [THANH CONG] Moi truong da san sang. Chay run.bat de mo ung dung.
exit /b 0
