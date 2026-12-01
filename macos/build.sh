#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
APP="build/NetPad.app"
rm -rf "$APP" build/NetPad
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -target $(uname -m)-apple-macosx13.0 -framework AppKit Sources/*.swift -o "$APP/Contents/MacOS/NetPad"
cp Info.plist "$APP/Contents/Info.plist"
cp Resources/netpad.icns "$APP/Contents/Resources/netpad.icns"
codesign --force --deep --sign - "$APP" >/dev/null
echo "built: $APP"
