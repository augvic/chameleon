<div align="center">

<img src="icon.png" width="160" alt="Chameleon icon — a chameleon curled around a settings gear" />

# Chameleon

**One place to make GNOME and every app on it look the way you want.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Shell](https://img.shields.io/badge/Shell-Bash-4EAA25?logo=gnubash&logoColor=white)](https://www.gnu.org/software/bash/)
[![GNOME](https://img.shields.io/badge/Desktop-GNOME-4A86CF?logo=gnome&logoColor=white)](#-supported-desktop)
[![AppImage](https://img.shields.io/badge/Packaged%20as-AppImage-1793D1?logo=appimage&logoColor=white)](#-install)
[![mypy](https://img.shields.io/badge/mypy-strict-2A6DB2)](https://mypy.readthedocs.io/)
[![Architecture](https://img.shields.io/badge/Architecture-FCA-8A2BE2)](fractal-component-architecture)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 🔄 Becoming Theme My GNOME

Chameleon is moving into a native GNOME Shell extension, **Theme My GNOME** (`theme_my_gnome/`, TypeScript), that
keeps everything it does and reads its profiles and color schemes as they are. Until the move is done, the AppImage
below is what to install. Progress:

- [x] Project: build, tests and packing (`make build`, `make test`, `make pack`, `make install`)
- [x] Base: profiles and color schemes (models and their JSON format), color math, border gradients
- [x] Palette: custom scheme builder (with translucency), accent styles, Qt palettes, icon recoloring
- [x] Catalogs: installed GTK, icon, cursor and Kvantum themes, color schemes, fonts, wallpapers, portals
- [x] Synchronization: from the simple choices to every toolkit's settings
- [x] Targets: GNOME settings, GTK 2/3/4, the adw-gtk3 scheme theme, qt5ct/qt6ct, Kvantum and its translucent theme, KDE apps,
      fonts, cursors, session environment, portals, terminals, wallpaper, Tiling My GNOME, the Shell's overview stylesheet
      (put on GNOME Shell's own theme by the extension, so User Themes is no longer needed) and GDM, whose root helper
      takes over Chameleon's: its permission and files are removed or adopted
- [x] Actions: applying with a report per target, folders in the accent color, backups and restoring, capturing the current look,
  profiles (save, load, import, export), custom schemes, wallpapers, the login screen on its own
- [x] Shell: the worker process for the heavy work, the dark transition, the quick switcher, reopening apps where they were,
  the Shell stylesheet, the D-Bus service for the preferences window
- [x] Blur, in place of Blur my Shell: top bar, menus and Dash to Dock tinted with the scheme, and translucent windows
- [x] Preferences: schemes and their editor, accent, wallpaper, borders, icons, cursors, fonts, dialogs, profiles, backups
- [x] Migration from Chameleon (profiles, schemes, backups, settings, its switcher shortcut), add-ons, translations (pt_BR)

The extension is built with `make` and needs `node` and `npm`, `glib-compile-schemas`, `gjs` (tests), `msgfmt`
(translations) and `zip` (`make pack`). The test suite compares its results with Chameleon's (`tests/fixtures/`).

## 🦎 What is Chameleon?

Theming GNOME is scattered across a dozen places: GSettings, the Shell theme, `settings.ini` and `gtk.css` for GTK 3 and 4, `kdeglobals` and color schemes for KDE apps, qt5ct/qt6ct and Kvantum for Qt, `environment.d`, fontconfig, Xcursor, portals… Change one and the others drift apart, and apps end up half dark, half light.

Chameleon centralizes all of it behind a few simple choices. You pick **light or dark for GTK**, a **color scheme for Qt**, **one accent color**, your icons, cursor and fonts. Chameleon works out everything behind them and writes it to every place each toolkit actually reads, so GNOME itself, GTK apps, KDE and Qt apps and terminals all match.

Chameleon is made for GNOME only: every desktop themes itself in its own way, and doing one of them well beats patching many.

It previews before applying, backs up your original configuration first, and can always put it back.

## ✨ Features

| | Feature | What it does |
| --- | --- | --- |
| 🌗 | **Color schemes** | Light or dark for GTK (GTK 2/3/4, libadwaita **and the GNOME shell itself**). Any installed color scheme for Qt, including every Kvantum scheme, applied to all Qt and KDE apps. |
| 🧪 | **Custom schemes** | Design your own scheme from four colors (background, surface, header bar, text), starting from Adwaita or any installed scheme, with a live preview. One scheme drives both GTK (libadwaita and GTK 3 colors over Adwaita) and Qt (a complete KDE color scheme). |
| 🎨 | **Accent color** | One color, from presets or a full color picker, used as accent and selection everywhere: GTK CSS, libadwaita, GSettings, Qt palettes and KDE color schemes. Custom colors are remembered exactly. |
| 🖼️ | **Wallpaper** | One picture for the desktop and the lock screen, or a different one for each, picked from a gallery of installed backgrounds or any file. |
| 🔐 | **Login screen** | Gives GDM your color scheme, interface font, icon theme, cursor and accent color. User-only icon and cursor themes and TrueType or OpenType fonts are copied where GDM can read them. Chameleon asks for the administrator password when the login screen changes, including when switching profiles, or uses the standing permission granted through the Profiles page. |
| 📁 | **Folder colors** | Folders automatically take the accent color in any SVG icon theme, through a small derived theme. No root needed. |
| 🖼️ | **Icons** | Pick an icon theme once for GNOME, GTK, Qt and KDE apps, with a live sample grid. |
| 🖱️ | **Cursors** | Theme and size for GNOME, GTK, Qt and KDE apps, XWayland, the session and the login screen, with real cursor previews. |
| 🔤 | **Fonts** | Interface, document, monospace and title fonts, text scaling, antialiasing, hinting, fontconfig defaults, and per-app fonts for **kitty**, **foot** and **Ghostty**. |
| 💬 | **Dialogs** | Choose whether GNOME or KDE draws file pickers, screenshots, app choosers and other `xdg-desktop-portal` dialogs, overall or one by one. |
| 👀 | **Live Preview** | A GTK and a Qt window side by side, drawn with your accent, scheme, fonts, folders and cursors, updating while you edit. |
| ⚡ | **Profile switcher** | A keyboard shortcut (Super+Alt+P by default) brings up your profiles on screen with their wallpaper and accent color, starting on the one in use. Press it again to move on, like Alt+Tab; releasing the keys, Enter or a click switches behind a veil that fades to black and back onto the new look. Registered automatically as a GNOME shortcut. The switcher stays running in the background, so it appears instantly, with a tray icon that opens Chameleon and switches profiles from a menu. |
| 💾 | **Profiles** | Save, load, import and export complete looks as JSON. |
| 🛟 | **Backups** | Your original configuration is saved before the first Apply, a snapshot before every Apply, and any snapshot can be restored. |
| 🪞 | **Self-theming** | Chameleon wears the scheme, accent and font it applies, the moment you click Apply. |

## 🧠 How it stays coherent

You make the simple choices; Chameleon makes the technical ones for you:

- **GTK** always uses Adwaita in its light or dark form, so no third-party theme can break apps. GNOME gets `prefer-light` or `prefer-dark`, so the shell follows too.
- **Qt** gets the Breeze style, or Kvantum with the matching theme when you pick a Kvantum scheme, plus the best Qt platform theme installed (`kde`, then `qt6ct`, then `qt5ct`).
- **KDE color schemes** are rebuilt complete: groups a scheme leaves out (such as `Header`) are filled in so nothing renders white-on-white, and your accent is applied on top.
- **The appearance portal** always answers from GTK's settings, so libadwaita apps follow your GTK choice even when KDE draws the dialogs.
- **Custom schemes** keep Adwaita and only change its colors, through the named colors libadwaita and GTK 3 support, so apps never break; for Qt they become a regular KDE color scheme.

## 🖥️ Supported desktop

GNOME, on Wayland or X11, with GDM as the login screen. Elsewhere Chameleon says it only themes GNOME and changes nothing.

<details>
<summary><b>Everything Chameleon writes</b></summary>

| Target | Files and settings |
| --- | --- |
| GSettings | `org.gnome.desktop.interface` (theme, color scheme, accent, icons, cursor, fonts, scaling) |
| GTK 2 | `~/.gtkrc-2.0` |
| GTK 3 | `~/.config/gtk-3.0/settings.ini`, `gtk.css` |
| GTK 4 / libadwaita | `~/.config/gtk-4.0/settings.ini`, `gtk.css`, `gtk-dark.css` |
| Qt 5 / Qt 6 | `~/.config/qt5ct/`, `~/.config/qt6ct/` with a generated palette |
| Kvantum | `~/.config/Kvantum/kvantum.kvconfig` |
| KDE apps | `~/.config/kdeglobals`, a generated `~/.local/share/color-schemes/Chameleon-*.colors` |
| Cursor fallback | `~/.icons/default/index.theme` |
| Session | `~/.config/environment.d/90-chameleon.conf` |
| Fonts | `~/.config/fontconfig/conf.d/50-chameleon.conf` |
| Portals | `~/.config/xdg-desktop-portal/portals.conf` |
| Terminals | a marked block in kitty, foot and Ghostty configs |
| Wallpaper | GSettings (`org.gnome.desktop.background` and `org.gnome.desktop.screensaver`) |
| Login screen | through `chameleon-login-screen` and `pkexec` (with standing permission: `/usr/local/libexec/chameleon-login-screen` and `/etc/polkit-1/rules.d/50-chameleon-login-screen.rules`): `/etc/dconf/db/gdm.d/90-chameleon`, GNOME Shell's theme rebuilt in the scheme's colors, user-only icon and cursor themes copied to `/usr/share/icons/` and fonts to `/usr/local/share/fonts/chameleon-login/` |

`chameleon --list-targets` shows what is detected on your machine.

</details>

## 📦 Install

Download `Chameleon-<version>-x86_64.AppImage` from the [releases page](../../releases) or build it yourself, make it executable and run it:

```bash
chmod +x Chameleon-*-x86_64.AppImage
```

```bash
./Chameleon-*-x86_64.AppImage
```

Chameleon adds itself to GNOME's app grid the first time it runs. Whenever you move it or run a newer AppImage, the menu entry, the profile switcher shortcut and its autostart follow it on their own. `--integrate` does the same without opening the window.

> **Note:** Qt apps switch platform theme at your next login. Chameleon tells you when that is needed.

## 🛠️ Build from source

Clone with the architecture guide submodule:

```bash
git clone --recurse-submodules https://github.com/augvic/chameleon.git
```

Create a virtual environment with the development tools:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
```

Run it:

```bash
.venv/bin/python -m chameleon
```

### 📀 Build the AppImage

```bash
./packaging/appimage/build.sh
```

The script freezes the app with PyInstaller, assembles `build/appimage/Chameleon.AppDir` and packs it with `appimagetool` into `dist/Chameleon-<version>-<arch>.AppImage`.

- `appimagetool` is taken from `$APPIMAGETOOL`, then from `PATH`, and otherwise downloaded once from the AppImage project's GitHub releases into `packaging/appimage/tools/`.
- `--appdir-only` stops after assembling the AppDir.
- `--install` also installs it for you: it copies the AppImage to `~/Apps` (or `$CHAMELEON_INSTALL_DIR`), removes the previous Chameleon AppImage there, points the application menu and the profile switcher at the new one, and restarts the switcher.

```bash
./packaging/appimage/build.sh --install
```

```bash
APPIMAGETOOL=~/Apps/appimagetool-x86_64.AppImage ./packaging/appimage/build.sh
```

## ⌨️ Command line

Handy in scripts and autostart:

```bash
chameleon --apply ~/looks/night.json     # apply a profile without opening the window
chameleon --capture > current.json       # export what the system uses now
chameleon --restore-original             # undo everything Chameleon ever applied
chameleon --list-targets                 # what is detected on this machine
chameleon --switch-profile               # show the profile switcher (what the shortcut runs)
chameleon --integrate                    # point the menu entry and the switcher shortcut at this AppImage
```

## 🏗️ Architecture

Chameleon is built with **[Fractal Component Architecture](fractal-component-architecture)** (included as a submodule): the directory tree *is* the component tree. Every component is a folder whose `__init__.py` holds one class, container branches only re-export their children, external dependencies are reached through `Protocol`s, and `chameleon/__init__.py` is the composition root that builds and injects everything.

```text
chameleon/                      dev level: packaging, tests, tooling
└── chameleon/                  the software (composition root: Chameleon)
    ├── configuration/          XDG paths and constants, read once
    ├── environment/            command runner, desktop and login service detection, gsettings,
    │                           INI editor, managed blocks, Xcursor reader, login screen helper
    ├── catalog/                installed GTK themes, Qt styles and platform themes,
    │                           KDE color schemes, Kvantum, icons, cursors, fonts, portals, wallpapers
    ├── palette/                color math, accent stylesheet, Qt palette builder, SVG recolorer, custom scheme builder
    ├── formatting/             font strings for GTK, Qt 5 and Qt 6
    ├── synchronization/        turns the simple choices into per-toolkit decisions
    ├── backends/               one component per target, all honoring the Backend protocol
    │   ├── gnome_settings/  gtk2/  gtk3/  gtk4/  qt_ct/  kvantum/
    │   ├── gnome_shell_theme/  gtk_scheme_theme/  kvantum_scheme_theme/  tiling_my_gnome/
    │   ├── kde_applications/  kde_scheme_writer/  cursor_fallback/  session_environment/
    │   ├── fontconfig/  xdg_portal/
    │   ├── login_screen/       system_font/  system_icon_theme/
    │   ├── wallpaper/          gnome_wallpaper/
    │   └── app_fonts/          kitty/  foot/  ghostty/
    ├── serialization/          versioned, validated JSON profiles and custom schemes
    ├── actions/                one use case each: apply, capture, backups, profiles, custom schemes, preview
    ├── errors/                 SafeError and its specific cases
    ├── models/                 dataclass carriers (Appearance, ToolkitChoices, ApplyReport, …)
    ├── preferences/            Chameleon's own settings: switcher shortcut, current profile
    ├── cli/                    headless adapter
    └── ui/                     PySide6 adapter: draft, widgets, application theme, profile_switcher,
                                main_window/{pages, preview_window, apply_report_dialog}
```

Adding a new target means one folder under `backends/` and one line in `Backends`.

## 🧪 Development

```bash
.venv/bin/python -m pytest
```

```bash
.venv/bin/mypy
```

Type checking runs in `strict` mode with explicit `Any` disallowed. Commits follow the FCA convention `<type>(<changed components>): <description>`, for example:

```text
feat(gnome_shell_theme): Drew the overview in the scheme's colors.
```

## 🚀 Releases

GitHub builds and publishes the AppImage automatically ([`.github/workflows/release.yml`](.github/workflows/release.yml)). To release a version:

1. Bump the version in `chameleon/configuration/__init__.py` and `pyproject.toml`.
2. Commit, then tag and push:

```bash
git tag v0.2.0
```

```bash
git push origin main --tags
```

The workflow checks that the tag matches the app version, runs the tests and `mypy`, builds the AppImage on Ubuntu 22.04 (so it runs on any distribution with glibc 2.35 or newer), smoke-tests it and attaches it to a new release with generated notes. It can also be started by hand from the **Actions** tab, which only builds and keeps the AppImage as a downloadable artifact.

## 📄 License

Chameleon is released under the [MIT License](LICENSE). The [Fractal Component Architecture](fractal-component-architecture) guide included as a submodule has its own license (CC BY 4.0).

<div align="center">

Made with 🦎 for a GNOME desktop that looks like one piece.

</div>
