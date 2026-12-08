from __future__ import annotations

import logging

from jeepney import (  # type: ignore[import-untyped]
    DBusAddress,
    HeaderFields,
    Message,
    MessageFlag,
    MessageType,
    new_error,
    new_method_call,
    new_method_return,
    new_signal,
)
from jeepney.io.blocking import DBusConnection, open_dbus_connection  # type: ignore[import-untyped]
from PySide6.QtCore import QObject, QPoint, QSocketNotifier
from PySide6.QtDBus import QDBusConnection, QDBusServiceWatcher
from PySide6.QtGui import QIcon, QImage
from PySide6.QtWidgets import QMenu

WATCHER_NAME = "org.kde.StatusNotifierWatcher"
WATCHER = DBusAddress("/StatusNotifierWatcher", WATCHER_NAME, WATCHER_NAME)
ITEM_PATH = "/StatusNotifierItem"
ITEM_INTERFACE = "org.kde.StatusNotifierItem"
MENU_PATH = "/MenuBar"
MENU_INTERFACE = "com.canonical.dbusmenu"
PROPERTIES_INTERFACE = "org.freedesktop.DBus.Properties"
INTROSPECT_INTERFACE = "org.freedesktop.DBus.Introspectable"
DBUS_ERROR = "org.freedesktop.DBus.Error"

logger = logging.getLogger(__name__)

Property = tuple[str, object]
Properties = dict[str, Property]
MethodSignatures = dict[str, tuple[str, ...]]

ITEM_METHODS: MethodSignatures = {"ContextMenu": ("i", "i")}
MENU_METHODS: MethodSignatures = {
    "GetLayout": ("i", "i", "as"),
    "GetGroupProperties": ("ai", "as"),
    "GetProperty": ("i", "s"),
    "AboutToShow": ("i",),
    "AboutToShowGroup": ("ai",),
    "Event": ("i", "s", "v", "u"),
    "EventGroup": ("a(isvu)",),
}
MENU_RESULTS: MethodSignatures = {
    "GetLayout": ("u", "(ia{sv}av)"),
    "GetGroupProperties": ("a(ia{sv})",),
    "GetProperty": ("v",),
    "AboutToShow": ("b",),
    "AboutToShowGroup": ("ai", "ai"),
    "EventGroup": ("ai",),
}
MENU_PROPERTIES: Properties = {"Version": ("u", 3), "Status": ("s", "normal"), "TextDirection": ("s", "ltr")}


class StatusNotifier(QObject):
    """Exports the tray menu to the panel, which can position it on Wayland."""

    def __init__(self, menu: QMenu, parent: QObject) -> None:
        super().__init__(parent)
        self.menu = menu
        self.actions = dict(enumerate(menu.actions(), start=1))
        self.connection: DBusConnection | None = None
        self.socket_notifier: QSocketNotifier | None = None
        self.item_properties: Properties = {
            "Category": ("s", "ApplicationStatus"),
            "Id": ("s", "Chameleon"),
            "Title": ("s", "Chameleon"),
            "Status": ("s", "Active"),
            "WindowId": ("i", 0),
            "ItemIsMenu": ("b", True),
            "Menu": ("o", MENU_PATH),
            "IconName": ("s", ""),
            "IconPixmap": ("a(iiay)", []),
            "ToolTip": ("(sa(iiay)ss)", ("", [], "Chameleon", "")),
        }

    def register(self) -> bool:
        bus = QDBusConnection.sessionBus()
        interface = bus.interface()
        if interface is None or not interface.isServiceRegistered(WATCHER_NAME).value():
            return False
        try:
            self.connection = open_dbus_connection()
        except (OSError, RuntimeError, KeyError) as error:
            logger.warning("Could not connect the tray menu to D-Bus: %s", error)
            return False

        self.socket_notifier = QSocketNotifier(self.connection.sock.fileno(), QSocketNotifier.Type.Read, self)
        self.socket_notifier.activated.connect(self.read_messages)
        self.watcher = QDBusServiceWatcher(WATCHER_NAME, bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self)
        self.watcher.serviceRegistered.connect(self.register_item)
        self.register_item()
        return self.connection is not None

    def register_item(self) -> None:
        if self.connection is not None:
            self.send(new_method_call(WATCHER, "RegisterStatusNotifierItem", "s", (self.connection.unique_name,)))

    def set_icon(self, icon: QIcon) -> None:
        pixmaps = []
        for size in icon.availableSizes():
            image = icon.pixmap(size).toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            rgba = bytes(image.constBits())
            # StatusNotifierItem uses network byte order for each ARGB pixel.
            argb = bytearray(len(rgba))
            argb[0::4], argb[1::4], argb[2::4], argb[3::4] = rgba[3::4], rgba[0::4], rgba[1::4], rgba[2::4]
            pixmaps.append((image.width(), image.height(), bytes(argb)))
        self.item_properties["IconPixmap"] = ("a(iiay)", pixmaps)
        self.send(new_signal(DBusAddress(ITEM_PATH, interface=ITEM_INTERFACE), "NewIcon"))

    def send(self, message: Message) -> None:
        if self.connection is not None:
            try:
                self.connection.send(message)
            except OSError as error:
                self.close_connection(error)

    def close_connection(self, error: OSError) -> None:
        logger.warning("Tray menu disconnected from D-Bus: %s", error)
        if self.socket_notifier is not None:
            self.socket_notifier.setEnabled(False)
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def read_messages(self) -> None:
        while self.connection is not None:
            try:
                message = self.connection.receive(timeout=0)
            except TimeoutError:
                return
            except OSError as error:
                self.close_connection(error)
                return
            if message.header.message_type == MessageType.method_call:
                reply = self.handle_call(message)
                if not message.header.flags & MessageFlag.no_reply_expected:
                    self.send(reply)

    def handle_call(self, message: Message) -> Message:
        fields = message.header.fields
        path = fields.get(HeaderFields.path)
        interface = fields.get(HeaderFields.interface)
        member = fields.get(HeaderFields.member)
        signature = fields.get(HeaderFields.signature, "")
        if path == ITEM_PATH:
            exported_interface, properties, methods, results = ITEM_INTERFACE, self.item_properties, ITEM_METHODS, {}
        elif path == MENU_PATH:
            exported_interface, properties, methods, results = MENU_INTERFACE, MENU_PROPERTIES, MENU_METHODS, MENU_RESULTS
        else:
            return new_error(message, f"{DBUS_ERROR}.UnknownObject")

        if interface == INTROSPECT_INTERFACE and member == "Introspect":
            xml = introspection(exported_interface, properties, methods, results)
            return new_method_return(message, "s", (xml,))
        if interface == PROPERTIES_INTERFACE:
            if member == "GetAll" and signature == "s":
                return new_method_return(message, "a{sv}", (properties if message.body[0] == exported_interface else {},))
            if member == "Get" and signature == "ss":
                requested_interface, name = message.body
                if requested_interface == exported_interface and name in properties:
                    return new_method_return(message, "v", (properties[name],))
                return new_error(message, f"{DBUS_ERROR}.UnknownProperty")
        if interface != exported_interface or member not in methods or signature != "".join(methods[member]):
            return new_error(message, f"{DBUS_ERROR}.UnknownMethod")

        if member == "ContextMenu":
            self.menu.popup(QPoint(*message.body))
            return new_method_return(message)
        return self.handle_menu(message, member, "".join(results.get(member, ())))

    def handle_menu(self, message: Message, member: str, signature: str) -> Message:
        args = message.body
        body: tuple[object, ...] = ()
        match member:
            case "GetLayout":
                item_id, depth, names = args
                props = self.menu_properties(item_id, names)
                if props is None:
                    return new_error(message, f"{DBUS_ERROR}.InvalidArgs")
                children: list[Property] = []
                if item_id == 0 and depth != 0:
                    children = [("(ia{sv}av)", (key, self.menu_properties(key, names), [])) for key in self.actions]
                body = (1, (item_id, props, children))
            case "GetGroupProperties":
                item_ids, names = args
                items = [
                    (key, props) for key in item_ids or (0, *self.actions)
                    if (props := self.menu_properties(key, names)) is not None
                ]
                body = (items,)
            case "GetProperty":
                item_id, name = args
                props = self.menu_properties(item_id, (name,))
                if not props:
                    return new_error(message, f"{DBUS_ERROR}.InvalidArgs")
                body = (props[name],)
            case "AboutToShow":
                body = (False,)
            case "AboutToShowGroup":
                body = ([], [key for key in args[0] if key != 0 and key not in self.actions])
            case "Event":
                self.menu_event(args[0], args[1])
            case "EventGroup":
                body = ([item_id for item_id, event, _, _ in args[0] if not self.menu_event(item_id, event)],)
        return new_method_return(message, signature or None, body)

    def menu_properties(self, item_id: int, names: tuple[str, ...]) -> Properties | None:
        if item_id == 0:
            properties: Properties = {"children-display": ("s", "submenu")}
        elif (action := self.actions.get(item_id)) is not None:
            properties = {
                "type": ("s", "separator" if action.isSeparator() else "standard"),
                "label": ("s", action.text()),
                "enabled": ("b", action.isEnabled()),
                "visible": ("b", action.isVisible()),
            }
        else:
            return None
        return {name: value for name, value in properties.items() if not names or name in names}

    def menu_event(self, item_id: int, event: str) -> bool:
        if (action := self.actions.get(item_id)) is not None:
            if event == "clicked" and not action.isSeparator() and action.isEnabled() and action.isVisible():
                action.trigger()
            return True
        return item_id == 0


def introspection(interface: str, properties: Properties, methods: MethodSignatures, results: MethodSignatures) -> str:
    xml = [f'<node><interface name="{interface}">']
    for member, args in methods.items():
        xml.append(f'<method name="{member}">')
        xml.extend(f'<arg type="{arg}" direction="in"/>' for arg in args)
        xml.extend(f'<arg type="{arg}" direction="out"/>' for arg in results.get(member, ()))
        xml.append('</method>')
    xml.extend(f'<property name="{name}" type="{sig}" access="read"/>' for name, (sig, _) in properties.items())
    xml.append('</interface></node>')
    return ''.join(xml)
