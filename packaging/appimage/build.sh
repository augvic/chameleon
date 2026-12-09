#!/usr/bin/env bash
# Builds dist/Chameleon-<version>-<arch>.AppImage.
#   PYTHON=...            interpreter with requirements-dev.txt installed (default: .venv/bin/python)
#   APPIMAGETOOL=...      path to appimagetool (default: downloaded once into packaging/appimage/tools)
#   CHAMELEON_INSTALL_DIR=... where --install puts the AppImage (default: ~/Apps)
#   ./build.sh --appdir-only   stop after assembling the AppDir
#   ./build.sh --install       also install it for this user: copy it to CHAMELEON_INSTALL_DIR, replacing the
#                              previous Chameleon AppImage there, point the application menu and the profile
#                              switcher at it, and restart the switcher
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
        --add-data "$ROOT/chameleon/environment/login_screen_helper/chameleon-login-screen.sh:chameleon/environment/login_screen_helper" \
        --add-data "$ROOT/chameleon/backends/gnome_shell_theme/overview.css.in:chameleon/backends/gnome_shell_theme" \
        --add-data "$ROOT/chameleon/environment/open_windows/gnome_windows/extension:chameleon/environment/open_windows/gnome_windows/extension" \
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

switcher_pids() {
    pgrep -f -- '--switcher-daemon$' || true
}

install_for_user() {
    local built="$1"
    local directory="${CHAMELEON_INSTALL_DIR:-$HOME/Apps}"
    local target="$directory/$(basename "$built")"
    mkdir -p "$directory"
    # A running AppImage cannot be overwritten in place, but it can be replaced by a rename.
    install -m 755 "$built" "$target.new"
    mv -f "$target.new" "$target"
    local previous
    for previous in "$directory"/Chameleon-*-"$ARCH".AppImage; do
        if [[ "$previous" != "$target" && -f "$previous" ]]; then
            rm -f "$previous"
            echo "Removed $previous"
        fi
    done
    local running
    running="$(switcher_pids)"
    if [[ -n "$running" ]]; then
        # SIGTERM lets the switcher restore the screen's gamma if it was mid-fade.
        kill $running 2>/dev/null || true
        for _ in $(seq 50); do [[ -z "$(switcher_pids)" ]] && break; sleep 0.1; done
    fi
    "$target" --integrate
    local autostart="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/io.github.chameleon.switcher.desktop"
    if [[ -f "$autostart" ]]; then
        setsid -f "$target" --switcher-daemon >/dev/null 2>&1 < /dev/null
        echo "Restarted the profile switcher"
    fi
    echo "Installed $target"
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
if [[ "${1:-}" == "--install" ]]; then
    install_for_user "$ROOT/dist/Chameleon-$VERSION-$ARCH.AppImage"
fi
