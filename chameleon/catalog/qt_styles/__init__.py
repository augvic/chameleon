from pathlib import Path

HOST_STYLE_PLUGIN_DIRECTORIES = (
    Path("/usr/lib/qt6/plugins/styles"),
    Path("/usr/lib64/qt6/plugins/styles"),
    Path("/usr/lib/x86_64-linux-gnu/qt6/plugins/styles"),
)


class QtStyles:
    """The widget style Qt apps get: Breeze when the host has it, since KDE apps are designed for it, else Fusion."""

    def preferred(self) -> str:
        for directory in HOST_STYLE_PLUGIN_DIRECTORIES:
            if directory.is_dir() and any("breeze" in plugin.stem.lower() for plugin in directory.glob("*.so")):
                return "Breeze"
        return "Fusion"
