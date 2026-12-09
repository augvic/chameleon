import argparse
import logging
import sys
from pathlib import Path

from ..actions import Actions
from ..errors import SafeError
from ..serialization import AppearanceCodec

logger = logging.getLogger(__name__)
SWITCH_PROFILE = "--switch-profile"
SWITCHER_DAEMON = "--switcher-daemon"


class Cli:
    """Headless entry points, e.g. to re-apply a profile from a compositor's autostart."""

    def __init__(self, actions: Actions, codec: AppearanceCodec) -> None:
        self.actions = actions
        self.codec = codec

    def parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog="chameleon", description="Universal appearance settings for Linux desktops.")
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--apply", metavar="PROFILE.json", type=Path, help="apply a profile without opening the window")
        group.add_argument("--capture", action="store_true", help="print the current appearance as a profile")
        group.add_argument("--restore-original", action="store_true", help="restore the configuration saved before the first apply")
        group.add_argument("--list-targets", action="store_true", help="list configuration targets and whether they were detected")
        group.add_argument(
            "--integrate", action="store_true", help="point the application menu entry and the switcher shortcut at this AppImage, then exit"
        )
        group.add_argument(SWITCH_PROFILE, action="store_true", help="show the profile switcher (what the keyboard shortcut runs)")
        group.add_argument(SWITCHER_DAEMON, action="store_true", help=argparse.SUPPRESS)
        return parser

    def wants_cli(self, arguments: list[str]) -> bool:
        options = self.parser().parse_known_args(arguments)[0]
        return bool(options.apply or options.capture or options.restore_original or options.list_targets or options.integrate) or "-h" in arguments or "--help" in arguments

    def changes_the_desktop(self, arguments: list[str]) -> bool:
        """Applying, capturing or restoring a look; listing targets and help work anywhere."""
        options = self.parser().parse_known_args(arguments)[0]
        return bool(options.apply or options.capture or options.restore_original or options.integrate)

    def run(self, arguments: list[str], targets: list[tuple[str, str, bool]]) -> int:
        options = self.parser().parse_args(arguments)
        try:
            if options.apply:
                return self.apply(options.apply)
            if options.capture:
                sys.stdout.write(self.codec.dumps(self.actions.capture_appearance.execute()))
            elif options.restore_original:
                self.actions.restore_backup.execute("original")
                print("Original configuration restored.")
            elif options.integrate:
                self.integrate()
            elif options.list_targets:
                for key, label, available in targets:
                    print(f"{'✔' if available else '·'} {key:<20} {label}")
        except SafeError as error:
            print(f"chameleon: {error.message}", file=sys.stderr)
            return 1
        except Exception:
            logger.exception("Command failed")
            print("chameleon: internal error, see the log file.", file=sys.stderr)
            return 2
        return 0

    def integrate(self) -> None:
        if not self.actions.integrate_desktop.runs_from_appimage():
            print("Not running from an AppImage: the application menu entry is left as it is.")
        changed = self.actions.integrate_desktop.execute()
        print("\n".join(f"Updated the {item}." for item in changed) if changed else "Everything already points at this copy of Chameleon.")

    def apply(self, profile: Path) -> int:
        try:
            text = profile.read_text(encoding="utf-8")
        except OSError as error:
            raise SafeError(f"Could not read {profile}.") from error
        report = self.actions.apply_appearance.execute(self.codec.loads(text))
        for result in report.results:
            print(f"{'✔' if result.succeeded else '✘'} {result.label}" + (f": {result.message}" if result.message else ""))
        return 1 if report.failures else 0
