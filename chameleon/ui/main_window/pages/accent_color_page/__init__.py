from .....palette.color_math import GNOME_ACCENTS
from ....context import UiContext
from ....widgets import ColorPicker, FormSection, PageScaffold, SwatchRow


class AccentColorPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__("Accent Color", "One color for the whole system: accents, buttons, switches, highlights and selected items, in every toolkit.")
        self.context = context
        section = FormSection(
            "Accent color",
            "Used as the accent and the selection color everywhere. GNOME's own accent setting only has named colors, so it gets the nearest one; every other target uses this exact color.",
        )
        self.presets = SwatchRow(GNOME_ACCENTS, show_custom=False)
        self.presets.color_chosen.connect(self.choose)
        section.add_row("Presets", self.presets)
        self.picker = ColorPicker()
        self.picker.color_changed.connect(self.choose)
        section.add_wide(self.picker)
        self.add(section)
        self.finish()
        self.refresh()

    def refresh(self) -> None:
        accent = self.context.draft.appearance.colors.accent
        self.presets.set_current(accent)
        self.picker.set_color(accent)

    def choose(self, color: str) -> None:
        self.context.draft.appearance.colors.accent = color
        self.presets.set_current(color)
        self.picker.set_color(color)
        self.context.draft.mark_changed()
