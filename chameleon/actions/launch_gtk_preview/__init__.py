from ...environment import CommandRunner
from ...errors import SafeError

PREVIEW_PROGRAMS: dict[int, tuple[str, ...]] = {
    3: ("gtk3-widget-factory", "gtk3-demo"),
    4: ("gtk4-widget-factory", "gtk4-demo"),
}


class LaunchGtkPreview:
    """Opens a real GTK window rendered with a theme, without touching the user's configuration."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def is_supported(self, version: int) -> bool:
        return any(self.command_runner.exists(program) for program in PREVIEW_PROGRAMS[version])

    def execute(self, theme: str, version: int, dark: bool) -> None:
        program = next((name for name in PREVIEW_PROGRAMS[version] if self.command_runner.exists(name)), None)
        if program is None:
            package = "gtk3-demos" if version == 3 else "gtk4-demos"
            raise SafeError(f"Install the GTK {version} demo programs ({package} on most distributions) to preview themes live.")
        variant = f"{theme}:dark" if dark else theme
        self.command_runner.spawn([program], {"GTK_THEME": variant} if theme else {})
