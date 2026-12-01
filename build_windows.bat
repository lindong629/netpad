@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv" (
  py -3 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install PyQt6 PyQt6-QScintilla pyinstaller

pyinstaller --clean --noconfirm netpad.spec

echo.
echo 打包完成：%~dp0dist\NetPad.exe
pause
