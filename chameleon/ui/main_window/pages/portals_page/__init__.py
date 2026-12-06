from ....context import UiContext
from ....widgets import ChoiceCombo, FormSection, PageScaffold


class PortalsPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Dialogs",
            "Choose which desktop draws file pickers, app choosers, screenshots and other system dialogs, for sandboxed and portal-aware apps.",
        )
        self.context = context
        backends = context.catalog.portal_backends
        default_section = FormSection("Dialogs", "Used for every kind of dialog not set below.")
        self.default = ChoiceCombo()
        default_label = backends.system_default_label(context.desktop)
        self.default.set_choices([(f"Default — {default_label}", "")] + [(backends.label(backend.name), backend.name) for backend in backends.dialog_providers()])
        self.default.value_changed.connect(self.update_default)
        default_section.add_row("Style", self.default)
        self.add(default_section)

        interface_section = FormSection("Per dialog", "Only desktops that provide each kind of dialog are listed.")
        self.interfaces: dict[str, ChoiceCombo] = {}
        for interface in backends.interfaces():
            combo = ChoiceCombo()
            offering = [backend.name for backend in backends.available() if interface in backend.interfaces]
            combo.set_choices([("Same as above", "")] + [(backends.label(name), name) for name in offering])
            combo.value_changed.connect(lambda value, chosen=interface: self.update_interface(chosen, value))
            self.interfaces[interface] = combo
            interface_section.add_row(self.interface_label(interface), combo)
        self.add(interface_section)
        self.finish()
        self.refresh()

    def interface_label(self, interface: str) -> str:
        short = interface.rsplit(".", 1)[-1]
        readable = "".join(f" {character}" if character.isupper() and index else character for index, character in enumerate(short))
        return readable.replace("Chooser", "chooser").replace("Cast", "cast")

    def refresh(self) -> None:
        portals = self.context.draft.appearance.portals
        self.default.set_value(portals.default)
        for interface, combo in self.interfaces.items():
            combo.set_value(portals.interfaces.get(interface, ""))

    def update_default(self, value: str) -> None:
        self.context.draft.appearance.portals.default = value
        self.context.draft.mark_changed()

    def update_interface(self, interface: str, value: str) -> None:
        interfaces = self.context.draft.appearance.portals.interfaces
        if value:
            interfaces[interface] = value
        else:
            interfaces.pop(interface, None)
        self.context.draft.mark_changed()
