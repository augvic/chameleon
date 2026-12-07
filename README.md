<div align="center">

<img src="icon.png" width="160" alt="Chameleon icon — a chameleon curled around a settings gear" />

# Chameleon

**One place to make every Linux app look the way you want — on any desktop.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Shell](https://img.shields.io/badge/Shell-Bash-4EAA25?logo=gnubash&logoColor=white)](https://www.gnu.org/software/bash/)
[![Linux](https://img.shields.io/badge/Linux-any%20desktop-FCC624?logo=linux&logoColor=black)](#-supported-desktops)
[![AppImage](https://img.shields.io/badge/Packaged%20as-AppImage-1793D1?logo=appimage&logoColor=white)](#-install)
[![mypy](https://img.shields.io/badge/mypy-strict-2A6DB2)](https://mypy.readthedocs.io/)
[![Architecture](https://img.shields.io/badge/Architecture-FCA-8A2BE2)](fractal-component-architecture)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 🦎 What is Chameleon?

Theming Linux is scattered across a dozen places: GSettings for GNOME, `settings.ini` and `gtk.css` for GTK 3 and 4, `kdeglobals` and color schemes for KDE, qt5ct/qt6ct for Qt elsewhere, Kvantum, `environment.d`, fontconfig, Xcursor, portals… Change one and the others drift apart, and apps end up half dark, half light.

Chameleon centralizes all of it behind a few simple choices. You pick **light or dark for GTK**, a **color scheme for Qt**, **one accent color**, your icons, cursor and fonts. Chameleon works out everything behind them and writes it to every place each toolkit actually reads, so GNOME apps, KDE apps, Qt apps, terminals and the desktop itself all match.

It previews before applying, backs up your original configuration first, and can always put it back.

## ✨ Features

| | Feature | What it does |
| --- | --- | --- |
| 🌗 | **Color schemes** | Light or dark for GTK (GTK 2/3/4, libadwaita **and the GNOME shell itself**). Any installed color scheme for Qt, including every Kvantum scheme, applied to all Qt apps **and to the whole KDE Plasma desktop**. |
| 🧪 | **Custom schemes** | Design your own scheme from four colors (background, surface, header bar, text), starting from Adwaita or any installed scheme, with a live preview. One scheme drives both GTK (libadwaita and GTK 3 colors over Adwaita) and Qt (a complete KDE color scheme). |
| 🎨 | **Accent color** | One color, from presets or a full color picker, used as accent and selection everywhere: GTK CSS, libadwaita, GSettings, Qt palettes and KDE color schemes. Custom colors are remembered exactly. |
| 🖼️ | **Wallpaper** | One picture for the desktop, lock screen and login screen, or a different one for each, picked from a gallery of installed backgrounds or any file. Works on GNOME, Cinnamon, MATE, KDE Plasma, Hyprland (hyprpaper, swww, hyprlock), Sway (swaylock) and Xfce. |
| 🔐 | **Login screen** | Detects the login service and gives it your cursor and accent color (GDM, SDDM, LightDM with the GTK and Slick greeters, greetd with ReGreet) and your background where it has one (all but GDM, whose background lives in compiled GNOME Shell system files). A cursor theme installed only in your home is copied where the login screen can read it. It asks for the administrator password only when something the login screen shows changes, the profile switcher included (before its fade). Or allow it once and it never asks again: a small checked helper and a polkit rule for your account only. |
| 📁 | **Folder colors** | Folders automatically take the accent color in any SVG icon theme, through a small derived theme. No root needed. |
| 🖼️ | **Icons** | Pick an icon theme once for GTK, Qt, KDE and XSETTINGS, with a live sample grid. |
| 🖱️ | **Cursors** | Theme and size for GTK, Qt, KDE, Hyprland (`hyprctl setcursor`), Sway (`seat xcursor_theme`), XWayland, the session and the login screen, with real cursor previews. |
| 🔤 | **Fonts** | Interface, document, monospace and title fonts, text scaling, antialiasing, hinting, fontconfig defaults, and per-app fonts for **kitty**, **foot** and **Ghostty**. |
| 💬 | **Dialogs** | Choose which desktop draws file pickers, screenshots, app choosers and other `xdg-desktop-portal` dialogs, overall or one by one. |
| 👀 | **Live Preview** | A GTK and a Qt window side by side, drawn with your accent, scheme, fonts, folders and cursors, updating while you edit. |
| ⚡ | **Profile switcher** | A keyboard shortcut (Super+Alt+P by default) brings up your profiles on screen with their wallpaper and accent color, starting on the one in use. Press it again to move on, like Alt+Tab; releasing the keys, Enter or a click switches behind a veil that fades to black and back onto the new look. Registered automatically in GNOME, KDE Plasma, Hyprland and Sway. The switcher stays running in the background, so it appears instantly, with a tray icon that opens Chameleon and switches profiles from a menu. |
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
- **Every target is always written**, whether or not that desktop is running right now, so switching desktops later just works.

## 🖥️ Supported desktops

GNOME · KDE Plasma · Hyprland · Sway and other wlroots compositors · Xfce · Cinnamon · MATE · LXQt · and anything else that reads the standard files.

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
| KDE apps & Plasma | `~/.config/kdeglobals`, a generated `~/.local/share/color-schemes/Chameleon-*.colors`, Plasma's own tools inside Plasma |
| Hyprland | `~/.config/hypr/chameleon.conf`, sourced from `hyprland.conf` |
| Sway | a marked `seat * xcursor_theme` block in `~/.config/sway/config` |
| XSETTINGS | `~/.config/xsettingsd/xsettingsd.conf` |
| Cursor fallback | `~/.icons/default/index.theme` |
| Session | `~/.config/environment.d/90-chameleon.conf` |
| Fonts | `~/.config/fontconfig/conf.d/50-chameleon.conf` |
| Portals | `~/.config/xdg-desktop-portal/portals.conf` |
| Terminals | a marked block in kitty, foot and Ghostty configs |
| Wallpaper | GSettings (GNOME, Cinnamon, MATE), `plasma-apply-wallpaperimage` and `kscreenlockerrc`, `~/.config/hypr/hyprpaper.conf` and `hyprlock.conf`, `~/.config/swaylock/config`, Sway's `output * bg`, xfconf |
| Login screen | through `chameleon-login-screen` and `pkexec` (with standing permission: `/usr/local/libexec/chameleon-login-screen` and `/etc/polkit-1/rules.d/50-chameleon-login-screen.rules`): `/usr/share/backgrounds/chameleon/` and the greeter's config (SDDM `theme.conf.user`, LightDM greeter `.conf`, `/etc/greetd/regreet.toml`); GDM `/etc/dconf/db/gdm.d/90-chameleon`; SDDM `/etc/sddm.conf.d/zz-chameleon.conf` and the `sddm` user's `kdeglobals`; the `lightdm` user's `gtk.css`; `/etc/greetd/regreet.css`; user-only cursor themes copied to `/usr/share/icons/` |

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

Chameleon adds itself to your application menu the first time it runs, on any desktop that follows the freedesktop menu standard (GNOME, KDE Plasma, Xfce, Cinnamon, and launchers such as rofi or fuzzel). Whenever you move it or run a newer AppImage, the menu entry, the profile switcher shortcut and its autostart follow it on their own. `--integrate` does the same without opening the window.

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

Handy in a compositor's autostart:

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
    │   ├── kde_plasma/  kde_applications/  kde_scheme_writer/
    │   ├── hyprland/  sway/  xsettings/  cursor_fallback/  session_environment/
    │   ├── fontconfig/  xdg_portal/
    │   ├── login_screen/       system_cursor_theme/
    │   ├── wallpaper/          gnome_wallpaper/  plasma_wallpaper/  hyprland_wallpaper/
    │   │                       sway_wallpaper/  xfce_wallpaper/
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
feat(backends/hyprland): Added hyprcursor support.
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

Made with 🦎 for a Linux desktop that looks like one piece.

</div>
