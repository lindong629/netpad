# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：macOS 生成 .app，Windows 生成单文件 exe。"""

import sys

block_cipher = None

datas = [
    ("assets", "assets"),
    ("samples", "samples"),
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=["PyQt6.Qsci"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt6.QtWebEngineWidgets", "PyQt6.QtQuick", "PyQt6.QtQml"],
    noarchive=False,
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

if sys.platform == "darwin":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="NetPad",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
    )
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="NetPad")
    app = BUNDLE(
        coll,
        name="NetPad.app",
        icon="assets/netpad.icns",
        bundle_identifier="cc.wlgo.netpad",
        info_plist={
            "CFBundleName": "NetPad",
            "CFBundleDisplayName": "NetPad",
            "CFBundleShortVersionString": "0.9.18",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "NSHumanReadableCopyright": "NetPad 0.9.0",
            "CFBundleDocumentTypes": [
                {
                    "CFBundleTypeName": "Text / Config",
                    "CFBundleTypeRole": "Editor",
                    "LSHandlerRank": "Alternate",
                    "LSItemContentTypes": ["public.text", "public.plain-text"],
                }
            ],
        },
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="NetPad",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        icon="assets/netpad.ico" if sys.platform == "win32" else None,
    )
