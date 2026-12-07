#!/usr/bin/env bash
# Builds dist/Chameleon-<version>-<arch>.AppImage.
#   PYTHON=...            interpreter with requirements-dev.txt installed (default: .venv/bin/python)
#   APPIMAGETOOL=...      path to appimagetool (default: downloaded once into packaging/appimage/tools)
#   ./build.sh --appdir-only   stop after assembling the AppDir
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HERE="$ROOT/packaging/appimage"
BUILD="$ROOT/build/appimage"
APPDIR="$BUILD/Chameleon.AppDir"
ARCH="$(uname -m)"
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
VERSION="$("$PYTHON" -c 'import sys; sys.path.insert(0, sys.argv[1]); from chameleon.configuration import Configuration; print(Configuration.version)' "$ROOT")"

freeze() {
    "$PYTHON" -m PyInstaller --noconfirm --clean --windowed --name chameleon \
        --distpath "$BUILD/frozen" --workpath "$BUILD/work" --specpath "$BUILD" \
        --paths "$ROOT" \
        --add-data "$ROOT/chameleon/ui/icon.png:chameleon/ui" \
        --add-data "$ROOT/chameleon/ui/profile_switcher/switcher_tray/tray-icon.svg:chameleon/ui/profile_switcher/switcher_tray" \
        --exclude-module tkinter \
        --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
        --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module PySide6.Qt3DCore \
        --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module PySide6.QtPdf \
        "$HERE/launcher.py"
}

assemble() {
    rm -rf "$APPDIR"
    mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
    cp -a "$BUILD/frozen/chameleon/." "$APPDIR/usr/bin/"
    install -m 755 "$HERE/AppRun" "$APPDIR/AppRun"
    install -m 644 "$HERE/io.github.chameleon.desktop" "$APPDIR/io.github.chameleon.desktop"
    install -m 644 "$HERE/io.github.chameleon.desktop" "$APPDIR/usr/share/applications/"
    install -m 644 "$ROOT/chameleon/ui/icon.png" "$APPDIR/io.github.chameleon.png"
    install -m 644 "$ROOT/chameleon/ui/icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/io.github.chameleon.png"
    ln -sf io.github.chameleon.png "$APPDIR/.DirIcon"
}

appimagetool_path() {
    if [[ -n "${APPIMAGETOOL:-}" ]]; then echo "$APPIMAGETOOL"; return; fi
    if command -v appimagetool >/dev/null; then command -v appimagetool; return; fi
    local tool="$HERE/tools/appimagetool-$ARCH.AppImage"
    if [[ ! -x "$tool" ]]; then
        mkdir -p "$HERE/tools"
        curl -fL -o "$tool" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage"
        chmod +x "$tool"
    fi
    echo "$tool"
}

freeze
assemble
if [[ "${1:-}" == "--appdir-only" ]]; then
    echo "AppDir ready: $APPDIR"
    exit 0
fi
mkdir -p "$ROOT/dist"
ARCH="$ARCH" "$(appimagetool_path)" "$APPDIR" "$ROOT/dist/Chameleon-$VERSION-$ARCH.AppImage"
echo "Built $ROOT/dist/Chameleon-$VERSION-$ARCH.AppImage"
