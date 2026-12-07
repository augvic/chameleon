from ....configuration import Configuration
from ....models import Appearance, LoginScreenChanges
from ....palette import ColorMath

SYSTEM_DATABASE = "system-db:gdm"
DEFAULT_PROFILE = "user-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n"


class GdmGreeter:
    """GDM's GNOME Shell reads the GNOME settings of the gdm user. A system dconf database layered under them keeps
    Chameleon's values out of GDM's own files, so GNOME updates never undo them."""

    def __init__(self, configuration: Configuration, color_math: ColorMath) -> None:
        root = configuration.system_root
        self.profile = root / "etc/dconf/profile/gdm"
        self.packaged_profile = root / "usr/share/dconf/profile/gdm"
        self.settings = root / "etc/dconf/db/gdm.d/90-chameleon"
        self.color_math = color_math

    def add(self, changes: LoginScreenChanges, appearance: Appearance) -> None:
        profile = self.profile_with_system_database()
        if profile is not None:
            changes.files[self.profile] = profile
        changes.files[self.settings] = self.settings_text(appearance)
        changes.commands.append(["dconf", "update"])

    def profile_with_system_database(self) -> str | None:
        """The profile GDM uses, with the system database added when it lacks one; None when nothing must change."""
        source = self.profile if self.profile.is_file() else self.packaged_profile
        if not source.is_file():
            return DEFAULT_PROFILE
        lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
        if any(line.strip() == SYSTEM_DATABASE for line in lines):
            return None
        # Databases listed first win, so the gdm user's own settings stay on top and GDM's defaults below.
        position = next((index + 1 for index, line in enumerate(lines) if line.strip().startswith("user-db:")), 0)
        return "\n".join([*lines[:position], SYSTEM_DATABASE, *lines[position:]]) + "\n"

    def settings_text(self, appearance: Appearance) -> str:
        values = [f"accent-color={self.quoted(self.color_math.nearest_gnome_accent(appearance.colors.accent))}"]
        if appearance.cursors.theme:
            values += [f"cursor-theme={self.quoted(appearance.cursors.theme)}", f"cursor-size={appearance.cursors.size}"]
        return "\n".join(["[org/gnome/desktop/interface]", *values]) + "\n"

    def quoted(self, value: str) -> str:
        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"


