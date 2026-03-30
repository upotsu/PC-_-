@echo off
setlocal
cd /d "%~dp0"

title kakeibo build
echo ============================================
echo kakeibo build start
echo workdir: %CD%
echo ============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] py command not found.
    echo Install Python or check PATH.
    echo.
    pause
    exit /b 1
)

echo [1/6] remove old build files...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist kakeibo.spec del /q kakeibo.spec
if exist build_log.txt del /q build_log.txt

echo [2/6] check required packages...
py -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
    echo [ERROR] PyInstaller not found. Run:
    echo py -m pip install pyinstaller
    echo.
    pause
    exit /b 1
)

echo [3/6] install/check runtime packages...
py -m pip install matplotlib pandas PySide6 >nul 2>nul

echo [4/6] build exe...
py -m PyInstaller --noconfirm --clean --windowed --onefile --name kakeibo --icon=kakeibo.ico --add-data "kakeibo.ico;." --add-data "kakeibo.png;." --hidden-import=matplotlib --hidden-import=matplotlib.backends.backend_qtagg main.py > build_log.txt 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] build failed.
    echo Open build_log.txt.
    echo.
    type build_log.txt
    echo.
    pause
    exit /b 1
)

echo [5/6] refresh icon cache...
ie4uinit.exe -ClearIconCache >nul 2>nul
taskkill /f /im explorer.exe >nul 2>nul
start explorer.exe

echo [6/6] done.
if exist dist\kakeibo.exe (
    echo [OK] dist\kakeibo.exe created.
    echo If taskbar icon is still old, unpin old icon and pin the new exe again.
) else (
    echo [WARN] dist\kakeibo.exe not found.
)
echo.
pause
