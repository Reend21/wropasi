# Pure Gio.DBus StatusNotifierItem (SNI) + DBusMenu system tray integration for GTK4.

from __future__ import annotations

import os
from typing import Callable

from gi.repository import Gio, GLib

from .constants import APP_ID, APP_NAME
from .i18n import _

_SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
    <signal name="NewToolTip"/>
  </interface>
</node>
"""

_DBUSMENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg name="events" type="a(isvu)" direction="in"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="updatesNeeded" type="ai" direction="out"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
  </interface>
</node>
"""

_MENU_OPEN = 1
_MENU_INFO = 2
_MENU_TOOLS = 3
_MENU_SETTINGS = 4
_MENU_ABOUT = 5
_MENU_SEP = 6
_MENU_QUIT = 7


class StatusNotifierTray:
    """Exports a StatusNotifierItem + DBusMenu tray icon without requiring GTK3/AppIndicator."""

    def __init__(
        self,
        *,
        on_open: Callable[[str | None], None],
        on_quit: Callable[[], None],
    ):
        self._on_open = on_open
        self._on_quit = on_quit
        self._bus: Gio.DBusConnection | None = None
        self._bus_name: str | None = None
        self._owner_id: int = 0
        self._sni_reg_id: int = 0
        self._menu_reg_id: int = 0
        self._registered = False
        self._revision = 1

    @property
    def is_registered(self) -> bool:
        return self._registered

    def _menu_items(self) -> list[tuple[int, dict[str, GLib.Variant]]]:
        return [
            (
                _MENU_OPEN,
                {
                    "label": GLib.Variant("s", _("Open wropasi")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", APP_ID),
                },
            ),
            (
                _MENU_INFO,
                {
                    "label": GLib.Variant("s", _("System & Supported Formats")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", "computer-symbolic"),
                },
            ),
            (
                _MENU_TOOLS,
                {
                    "label": GLib.Variant("s", _("Package Management Tools")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", "system-software-install-symbolic"),
                },
            ),
            (
                _MENU_SETTINGS,
                {
                    "label": GLib.Variant("s", _("Settings")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", "emblem-system-symbolic"),
                },
            ),
            (
                _MENU_ABOUT,
                {
                    "label": GLib.Variant("s", _("About wropasi")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", "help-about-symbolic"),
                },
            ),
            (
                _MENU_SEP,
                {
                    "type": GLib.Variant("s", "separator"),
                    "visible": GLib.Variant("b", True),
                },
            ),
            (
                _MENU_QUIT,
                {
                    "label": GLib.Variant("s", _("Quit wropasi")),
                    "enabled": GLib.Variant("b", True),
                    "visible": GLib.Variant("b", True),
                    "icon-name": GLib.Variant("s", "application-exit-symbolic"),
                },
            ),
        ]

    def _build_layout_node(self) -> tuple[int, dict[str, GLib.Variant], list[GLib.Variant]]:
        children: list[GLib.Variant] = []
        for item_id, props in self._menu_items():
            children.append(GLib.Variant("(ia{sv}av)", (item_id, props, [])))
        root_props = {"children-display": GLib.Variant("s", "submenu")}
        return (0, root_props, children)

    def start(self, on_ready: Callable[[bool], None] | None = None) -> bool:
        try:
            self._bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            if on_ready:
                on_ready(False)
            return False

        self._bus_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        sni_info = Gio.DBusNodeInfo.new_for_xml(_SNI_XML)
        menu_info = Gio.DBusNodeInfo.new_for_xml(_DBUSMENU_XML)

        try:
            self._sni_reg_id = self._bus.register_object(
                "/StatusNotifierItem",
                sni_info.interfaces[0],
                self._handle_sni_method,
                self._handle_sni_get_prop,
                None,
            )
            self._menu_reg_id = self._bus.register_object(
                "/MenuBar",
                menu_info.interfaces[0],
                self._handle_menu_method,
                self._handle_menu_get_prop,
                None,
            )
        except GLib.Error:
            self.stop()
            if on_ready:
                on_ready(False)
            return False

        def on_name_acquired(conn, name):
            def on_register_done(c, res):
                try:
                    c.call_finish(res)
                    self._registered = True
                    if on_ready:
                        on_ready(True)
                except GLib.Error:
                    self._registered = False
                    if on_ready:
                        on_ready(False)

            conn.call(
                "org.kde.StatusNotifierWatcher",
                "/StatusNotifierWatcher",
                "org.kde.StatusNotifierWatcher",
                "RegisterStatusNotifierItem",
                GLib.Variant("(s)", (name,)),
                None,
                Gio.DBusCallFlags.NONE,
                3000,
                None,
                on_register_done,
            )

        def on_name_lost(_conn, _name):
            self._registered = False

        self._owner_id = Gio.bus_own_name_on_connection(
            self._bus,
            self._bus_name,
            Gio.BusNameOwnerFlags.NONE,
            on_name_acquired,
            on_name_lost,
        )
        return True

    def stop(self) -> None:
        if self._owner_id:
            Gio.bus_unown_name(self._owner_id)
            self._owner_id = 0
        if self._bus:
            if self._sni_reg_id:
                self._bus.unregister_object(self._sni_reg_id)
                self._sni_reg_id = 0
            if self._menu_reg_id:
                self._bus.unregister_object(self._menu_reg_id)
                self._menu_reg_id = 0
        self._registered = False

    def _handle_sni_get_prop(self, _conn, _sender, _path, _iface, prop_name):
        if prop_name == "Category":
            return GLib.Variant("s", "SystemServices")
        if prop_name == "Id":
            return GLib.Variant("s", APP_ID)
        if prop_name == "Title":
            return GLib.Variant("s", APP_NAME)
        if prop_name == "Status":
            return GLib.Variant("s", "Active")
        if prop_name == "IconName":
            return GLib.Variant("s", APP_ID)
        if prop_name == "ItemIsMenu":
            return GLib.Variant("b", False)
        if prop_name == "Menu":
            return GLib.Variant("o", "/MenuBar")
        if prop_name == "ToolTip":
            return GLib.Variant(
                "(sa(iiay)ss)",
                (
                    APP_ID,
                    [],
                    "wropasi",
                    _("Linux package compatibility assistant — click to open"),
                ),
            )
        return None

    def _handle_sni_method(self, _conn, _sender, _path, _iface, method, _params, invocation):
        if method in ("Activate", "SecondaryActivate"):
            GLib.idle_add(self._on_open, None)
        invocation.return_value(None)

    def _handle_menu_get_prop(self, _conn, _sender, _path, _iface, prop_name):
        if prop_name == "Version":
            return GLib.Variant("u", 3)
        if prop_name == "TextDirection":
            return GLib.Variant("s", "ltr")
        if prop_name == "Status":
            return GLib.Variant("s", "normal")
        return None

    def _dispatch_menu_id(self, item_id: int) -> None:
        if item_id == _MENU_OPEN:
            self._on_open(None)
        elif item_id == _MENU_INFO:
            self._on_open("info")
        elif item_id == _MENU_TOOLS:
            self._on_open("tools")
        elif item_id == _MENU_SETTINGS:
            self._on_open("settings")
        elif item_id == _MENU_ABOUT:
            self._on_open("about")
        elif item_id == _MENU_QUIT:
            self._on_quit()

    def _handle_menu_method(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            _parent_id, _depth, _props = params.unpack()
            layout = self._build_layout_node()
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self._revision, layout)))
            return
        if method == "GetGroupProperties":
            ids, _prop_names = params.unpack()
            wanted = set(ids)
            out = [
                (item_id, props)
                for item_id, props in self._menu_items()
                if not wanted or item_id in wanted
            ]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (out,)))
            return
        if method == "GetProperty":
            item_id, name = params.unpack()
            for mid, props in self._menu_items():
                if mid == item_id and name in props:
                    invocation.return_value(GLib.Variant("(v)", (props[name],)))
                    return
            invocation.return_value(GLib.Variant("(v)", (GLib.Variant("s", ""),)))
            return
        if method == "Event":
            item_id, event_id, _data, _ts = params.unpack()
            if event_id == "clicked":
                GLib.idle_add(self._dispatch_menu_id, item_id)
            invocation.return_value(None)
            return
        if method == "EventGroup":
            events = params.unpack()[0]
            for item_id, event_id, _data, _ts in events:
                if event_id == "clicked":
                    GLib.idle_add(self._dispatch_menu_id, item_id)
            invocation.return_value(GLib.Variant("(ai)", ([],)))
            return
        if method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
            return
        if method == "AboutToShowGroup":
            invocation.return_value(GLib.Variant("(aiai)", ([], [])))
            return
        invocation.return_value(None)
