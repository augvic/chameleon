import json
from pathlib import Path

from ..configuration import Configuration
from ..models import QuickSwitch
from ..models.quick_switch import DEFAULT_SHORTCUT


class Preferences:
    """Chameleon's own settings, as opposed to the looks it applies: the profile switcher shortcut and which
    profile is currently in use."""

    def __init__(self, configuration: Configuration) -> None:
        self.path = configuration.preferences_file

    def read(self) -> dict[str, object]:
        try:
            document = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return document if isinstance(document, dict) else {}

    def write(self, key: str, value: object) -> None:
        document = self.read()
        document[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def quick_switch(self) -> QuickSwitch:
        raw = self.read().get("quick_switch")
        if not isinstance(raw, dict):
            return QuickSwitch()
        enabled = raw.get("enabled")
        shortcut = raw.get("shortcut")
        return QuickSwitch(
            enabled=enabled if isinstance(enabled, bool) else True,
            shortcut=shortcut if isinstance(shortcut, str) and shortcut else DEFAULT_SHORTCUT,
        )

    def save_quick_switch(self, quick_switch: QuickSwitch) -> None:
        self.write("quick_switch", {"enabled": quick_switch.enabled, "shortcut": quick_switch.shortcut})

    def login_screen_unattended(self) -> bool:
        """Whether the user allowed Chameleon to update the login screen without asking for the password."""
        return self.read().get("login_screen_unattended") is True

    def set_login_screen_unattended(self, allowed: bool) -> None:
        self.write("login_screen_unattended", allowed)

    def reopen_apps(self) -> str:
        """Whether a new look closes and reopens the apps that need it: "ask" each time, "always" or "never"."""
        value = self.read().get("reopen_apps")
        return value if value in ("ask", "always", "never") else "ask"

    def set_reopen_apps(self, choice: str) -> None:
        self.write("reopen_apps", choice)

    def declined_add_ons(self) -> set[str]:
        """Add-ons the user asked Chameleon not to offer again."""
        value = self.read().get("declined_add_ons")
        return {item for item in value if isinstance(item, str)} if isinstance(value, list) else set()

    def decline_add_ons(self, keys: list[str]) -> None:
        self.write("declined_add_ons", sorted(self.declined_add_ons() | set(keys)))

    def current_profile(self) -> str:
        value = self.read().get("current_profile")
        return value if isinstance(value, str) else ""

    def set_current_profile(self, path: Path) -> None:
        self.write("current_profile", str(path))
