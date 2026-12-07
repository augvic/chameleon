import json
import logging
import re
import time

from ....configuration import Configuration
from ....environment import CommandRunner

logger = logging.getLogger(__name__)
DISPLAY_CONFIG = "org.gnome.Mutter.DisplayConfig"
DISPLAY_CONFIG_PATH = "/org/gnome/Mutter/DisplayConfig"
FRAME_SECONDS = 1 / 60
Ramps = list[list[int]]


class ScreenFade:
    """Fades whole monitors to black and back through their gamma ramps, on desktops built on Mutter (GNOME). Unlike
    a window drawn over the desktop, it also darkens GNOME's top bar and the pointer, so the shell can reload its
    theme unseen. The ramps in use are saved first, both to fade back to them exactly (Night Light included) and
    to put them back if the switcher dies while the screen is dark."""

    def __init__(self, configuration: Configuration, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner
        self.saved_file = configuration.cache_home / "chameleon" / "switcher-gamma.json"
        self.serial = ""
        self.original: dict[str, Ramps] = {}
        self.available = False

    def detect(self) -> bool:
        self.available = self.command_runner.exists("gdbus") and bool(self.active_crtcs())
        return self.available

    def down(self, seconds: float) -> None:
        """Blocks until the screen is black; meant for a worker thread."""
        self.original = {crtc: ramps for crtc in self.active_crtcs() if (ramps := self.read_ramps(crtc))}
        self.save()
        self.animate(1.0, 0.0, seconds)

    def up(self, seconds: float) -> None:
        self.animate(0.0, 1.0, seconds)
        self.restore()

    def restore(self) -> None:
        """Puts the saved ramps back, also those left behind by a switcher that died while the screen was dark."""
        if not self.original and self.saved_file.exists():
            try:
                self.original = {crtc: ramps for crtc, ramps in json.loads(self.saved_file.read_text(encoding="utf-8")).items()}
            except (OSError, ValueError):
                logger.warning("Unreadable saved gamma ramps in %s", self.saved_file)
            if self.original:
                self.active_crtcs()
        for crtc, ramps in self.original.items():
            self.write_ramps(crtc, ramps)
        self.original = {}
        self.saved_file.unlink(missing_ok=True)

    def animate(self, start: float, end: float, seconds: float) -> None:
        began = time.monotonic()
        while True:
            frame_began = time.monotonic()
            progress = min(1.0, (time.monotonic() - began) / seconds) if seconds > 0 else 1.0
            eased = 4 * progress**3 if progress < 0.5 else 1 - (-2 * progress + 2) ** 3 / 2
            level = start + (end - start) * eased
            for crtc, ramps in self.original.items():
                self.write_ramps(crtc, [[round(value * level) for value in ramp] for ramp in ramps])
            if progress >= 1.0:
                return
            time.sleep(max(0.0, FRAME_SECONDS - (time.monotonic() - frame_began)))

    def save(self) -> None:
        self.saved_file.parent.mkdir(parents=True, exist_ok=True)
        self.saved_file.write_text(json.dumps(self.original), encoding="utf-8")

    def call(self, method: str, *arguments: str) -> str | None:
        result = self.command_runner.run(
            ["gdbus", "call", "--session", "--dest", DISPLAY_CONFIG, "--object-path", DISPLAY_CONFIG_PATH, "--method", f"{DISPLAY_CONFIG}.{method}", *arguments],
            timeout=5,
        )
        return result.stdout if result.succeeded else None

    def active_crtcs(self) -> list[str]:
        """The CRTCs driving a monitor right now; also refreshes the serial every gamma call needs."""
        output = self.call("GetResources")
        match = re.match(r"\(uint32 (\d+), ", output or "")
        if output is None or match is None:
            return []
        self.serial = match.group(1)
        crtcs = self.first_list(output[match.end():])
        # (id, winsys id, x, y, width, height, current mode, ...): a mode of -1 means the CRTC is off.
        rows = re.findall(r"\((?:uint32 )?(\d+), (?:int64 )?-?\d+, -?\d+, -?\d+, \d+, \d+, (-?\d+),", crtcs)
        return [crtc for crtc, mode in rows if mode != "-1"]

    def first_list(self, text: str) -> str:
        depth = 0
        for position, character in enumerate(text):
            if character == "[":
                depth += 1
            elif character == "]":
                depth -= 1
                if depth == 0:
                    return text[: position + 1]
        return ""

    def read_ramps(self, crtc: str) -> Ramps:
        output = self.call("GetCrtcGamma", self.serial, crtc) or ""
        ramps = [[int(value) for value in re.findall(r"\d+", ramp.replace("uint16", ""))] for ramp in re.findall(r"\[([^\]]*)\]", output)]
        return ramps if len(ramps) == 3 and all(ramps) else []

    def write_ramps(self, crtc: str, ramps: Ramps) -> None:
        if not self.call("SetCrtcGamma", self.serial, crtc, *("@aq [" + ", ".join(map(str, ramp)) + "]" for ramp in ramps)):
            logger.warning("Could not set the gamma of CRTC %s", crtc)
