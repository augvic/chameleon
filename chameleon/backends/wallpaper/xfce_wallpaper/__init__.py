from pathlib import Path

from ....environment import CommandRunner

IMAGE_STYLES: dict[str, str] = {"centered": "1", "wallpaper": "2", "stretched": "3", "scaled": "4", "zoom": "5", "spanned": "6"}


class XfceWallpaper:
    """Xfce keeps one wallpaper per monitor and workspace in xfconf; every one of them is updated."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def apply(self, desktop: Path, fit: str) -> None:
        listing = self.command_runner.run(["xfconf-query", "-c", "xfce4-desktop", "-l"])
        if not listing.succeeded:
            return
        for line in listing.stdout.splitlines():
            if line.endswith("/last-image"):
                self.command_runner.run(["xfconf-query", "-c", "xfce4-desktop", "-p", line, "-s", str(desktop)])
            elif line.endswith("/image-style"):
                self.command_runner.run(["xfconf-query", "-c", "xfce4-desktop", "-p", line, "-s", IMAGE_STYLES.get(fit, "5")])
