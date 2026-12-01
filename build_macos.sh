#!/bin/bash
# 在 macOS 上打包 NetPad.app
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install PyQt6 PyQt6-QScintilla pyinstaller

.venv/bin/pyinstaller --clean --noconfirm netpad.spec

echo
echo "打包完成：$(pwd)/dist/NetPad.app"
echo "可以直接双击运行，或拖到「应用程序」文件夹。"
