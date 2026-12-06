from pathlib import Path

from chameleon.environment import DesktopDetector, IniEditor, ManagedBlock


def test_ini_editor_keeps_comments_and_unknown_keys(tmp_path: Path) -> None:
    path = tmp_path / "settings.ini"
    path.write_text("# mine\n[Settings]\ngtk-theme-name=Old\ncustom=1\n\n[Other]\nx=y\n")
    IniEditor().update(path, "Settings", {"gtk-theme-name": "New", "gtk-font-name": "Inter 11", "custom": None})
    text = path.read_text()
    assert "# mine" in text
    assert "gtk-theme-name=New" in text
    assert "gtk-font-name=Inter 11" in text
    assert "custom=" not in text
    assert IniEditor().read(path)["Other"] == {"x": "y"}


def test_ini_editor_creates_missing_section(tmp_path: Path) -> None:
    path = tmp_path / "new" / "file.conf"
    IniEditor().update(path, "General", {"theme": "KvArc"})
    assert IniEditor().read(path) == {"General": {"theme": "KvArc"}}


def test_managed_block_is_replaced_not_duplicated(tmp_path: Path) -> None:
    path = tmp_path / "kitty.conf"
    path.write_text("font_size 9\n")
    block = ManagedBlock("chameleon")
    block.write(path, "font_family A")
    block.write(path, "font_family B")
    text = path.read_text()
    assert text.count(">>> chameleon >>>") == 1
    assert "font_family B" in text and "font_family A" not in text
    assert text.startswith("font_size 9")


def test_desktop_detector_reads_hyprland_and_aliases() -> None:
    desktop = DesktopDetector({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME", "XDG_SESSION_TYPE": "wayland"}).detect()
    assert desktop.identifiers == ("gnome",)
    desktop = DesktopDetector({"HYPRLAND_INSTANCE_SIGNATURE": "x"}).detect()
    assert desktop.is_any("hyprland")


def test_top_block_stays_below_existing_css_imports(tmp_path: Path) -> None:
    path = tmp_path / "gtk.css"
    path.write_text("@import 'colors.css';\n\nwindow { color: red; }\n")
    ManagedBlock("chameleon").write(path, "@define-color accent_color #000000;", "/*", " */", at_top=True)
    lines = [line for line in path.read_text().splitlines() if line]
    assert lines[0] == "@import 'colors.css';"
    assert lines[1] == "/* >>> chameleon >>> */"
    assert lines[-1] == "window { color: red; }"


def test_portal_labels_and_dialog_providers(tmp_path: Path) -> None:
    from chameleon.catalog import PortalBackends
    from chameleon.configuration import Configuration
    from chameleon.models import Desktop

    portals = tmp_path / "share" / "xdg-desktop-portal" / "portals"
    portals.mkdir(parents=True)
    (portals / "gnome.portal").write_text("[portal]\nInterfaces=org.freedesktop.impl.portal.FileChooser;\n")
    (portals / "gtk.portal").write_text("[portal]\nInterfaces=org.freedesktop.impl.portal.FileChooser;\n")
    (portals / "kde.portal").write_text("[portal]\nInterfaces=org.freedesktop.impl.portal.FileChooser;\n")
    (portals / "gnome-keyring.portal").write_text("[portal]\nInterfaces=org.freedesktop.impl.portal.Secret;\n")
    (tmp_path / "share" / "xdg-desktop-portal" / "gnome-portals.conf").write_text("[preferred]\ndefault=gnome;gtk;\n")
    backends = PortalBackends(Configuration({"HOME": str(tmp_path), "XDG_DATA_DIRS": str(tmp_path / "share")}))
    assert [backend.name for backend in backends.dialog_providers()] == ["gnome", "kde"]
    assert backends.system_default_label(Desktop(("gnome",), "wayland")) == "GNOME (GTK)"
    assert backends.label("kde") == "KDE Plasma (Qt)"
