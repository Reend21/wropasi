# Main GTK4 / Libadwaita user interface.

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402

from .constants import APP_ID, APP_VERSION
from .i18n import _
from .system import (
    PM_DISPLAY,
    SEARCH_ENGINE_URLS,
    get_system_info,
    desktop_install,
    desktop_uninstall,
    diagnose_mime_integration,
    detect_gearlever_cmd,
    get_native_install_cmd,
    get_native_search_cmd,
    is_appimage_remembered,
    launch_in_terminal,
    load_settings,
    remember_appimage,
    launch_appimage,
    search_local_repo,
    write_log,
)
from .dashboard import WropasiDashboardWindow
from .tray import StatusNotifierTray
from .handlers import get_handler, get_unknown_result, get_unsupported_result
from .handlers.base import Action, FormatResult, NativeFormatHandler, StatusInfo


def _format_file_size(size_bytes: int) -> str:
    value = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{size_bytes} B"


# Application class managing lifecycle and single/multi instance behavior
class WropasiApp(Adw.Application):
    def __init__(self, filepath: str, test_system_info: dict | None = None):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.filepath = filepath
        self.test_system_info = test_system_info
        self.connect("activate", self._on_activate)

    def _on_activate(self, _app):
        win = WropasiWindow(
            application=self,
            filepath=self.filepath,
            override_system_info=self.test_system_info,
        )
        if win.result is None:
            win.destroy()
            self.quit()
            return

        # Silent compatible mode: hand off directly to Software Center / PackageKit
        if (
            self.test_system_info is None
            and win.settings.get("silent_compatible_mode", False)
            and win.result.status.css_class == "success"
        ):
            pk_action = next(
                (a for a in win.result.actions if a.action_type == "packagekit_file"),
                None,
            )
            if pk_action is not None:
                win.present()
                win._exec_packagekit_file(pk_action)
                return

        win.present()


# Main dialog window presenting package analysis and available actions
class WropasiWindow(Adw.ApplicationWindow):
    _css_loaded = False

    def __init__(self, filepath: str, override_system_info: dict | None = None, **kwargs):
        super().__init__(**kwargs)
        self.filepath = filepath
        self.system_info = override_system_info if override_system_info is not None else get_system_info()
        self.settings = load_settings()
        self.handler = get_handler(filepath)
        self._closed = False
        self.connect("close-request", self._on_window_closed)
        self.connect("destroy", self._on_window_closed)

        # Resolve format handler for this filepath / extension
        if self.handler is not None:
            self.result = self.handler.analyze(filepath, self.system_info)
        else:
            unsupported = get_unsupported_result(filepath)
            if unsupported is not None:
                self.result = unsupported
            else:
                self.ext = os.path.splitext(filepath)[1].lower()
                # Do not trigger a dialog for standard archive files that aren't packages
                if self.ext in (
                    ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z",
                    ".rar", ".zst", ".tgz", ".txz", ".lz4", ".lzma", ".lz", ".tbz2",
                ):
                    self.result = None
                else:
                    self.result = get_unknown_result(self.ext)

        # Silent exit if format was ignored (e.g. standard archive files)
        if self.result is None:
            return

        write_log(
            f"Analyze file='{self.filepath}' handler={type(self.handler).__name__ if self.handler else 'None'} "
            f"pm={self.system_info.get('native_pm')} status={self.result.status.css_class}"
        )

        self.set_title("wropasi")
        self.set_icon_name(APP_ID)
        self.set_default_size(520, -1)
        self.set_size_request(360, -1)
        self.set_resizable(True)
        self._setup_actions()
        self._build_ui()

    def _setup_actions(self):
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

    def _open_bug_report(self) -> None:
        ext = os.path.splitext(self.filepath)[1].lower() or os.path.basename(self.filepath)
        handler_name = type(self.handler).__name__ if self.handler else "None"
        os_name = self.system_info.get("os_name") or "Linux"
        native_pm = self.system_info.get("native_pm") or "unknown"
        arch = self.system_info.get("arch") or "unknown"
        status = self.result.status.css_class if self.result else "none"

        title = f"Bug report: {ext} on {native_pm} ({arch})"
        body = (
            "### Environment\n"
            f"- wropasi version: `{APP_VERSION}`\n"
            f"- OS: `{os_name}`\n"
            f"- Native PM: `{native_pm}`\n"
            f"- Architecture: `{arch}`\n"
            f"- File type: `{ext}`\n"
            f"- Handler: `{handler_name}`\n"
            f"- Dialog status: `{status}`\n\n"
            "### What happened?\n"
            "Describe the issue here.\n"
        )
        url = (
            "https://github.com/Reend21/wropasi/issues/new?"
            + urllib.parse.urlencode({"title": title, "body": body})
        )
        self._xdg_open(url)

    def _on_window_closed(self, *_args) -> bool:
        self._closed = True
        return False

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def _build_ui(self):
        self._ensure_css()

        header = Adw.HeaderBar()
        bug_btn = Gtk.Button(
            icon_name="flag-outline-symbolic",
            tooltip_text=_("Report a Bug"),
        )
        bug_btn.connect("clicked", lambda *_: self._open_bug_report())
        header.pack_end(bug_btn)

        tv = Adw.ToolbarView()
        tv.add_top_bar(header)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        root.set_margin_top(12)
        root.set_margin_bottom(28)
        root.set_margin_start(20)
        root.set_margin_end(20)

        self._render_result(root, self.result)

        clamp = Adw.Clamp(
            maximum_size=520,
            tightening_threshold=400,
            child=root,
        )

        scroll = Gtk.ScrolledWindow(
            child=clamp,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            propagate_natural_height=True,
        )
        tv.set_content(scroll)

        self.toast_overlay = Adw.ToastOverlay(child=tv)
        self.set_content(self.toast_overlay)

    def _ensure_css(self):
        if WropasiWindow._css_loaded:
            return
        display = Gdk.Display.get_default()
        if display is None:
            return
        provider = Gtk.CssProvider()
        provider.load_from_string(
            """
            .wropasi-status-badge {
                background-color: var(--window-bg-color);
                border-radius: 999px;
                padding: 3px;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);
            }
            .wropasi-chip {
                background-color: color-mix(in srgb, currentColor 8%, transparent);
                border-radius: 999px;
                padding: 4px 10px;
                font-size: 0.85em;
                font-weight: 600;
            }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            display,
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        WropasiWindow._css_loaded = True

    def _show_toast(self, message: str):
        if hasattr(self, "toast_overlay") and self.toast_overlay is not None:
            self.toast_overlay.add_toast(Adw.Toast.new(message))

    def _copy_to_clipboard(self, text: str):
        display = Gdk.Display.get_default()
        if display is None:
            return
        display.get_clipboard().set(text)
        self._show_toast(_("Command copied to clipboard"))

    def _build_context_chips(self) -> Gtk.Widget | None:
        chips: list[str] = []
        basename = os.path.basename(self.filepath)
        lower_name = basename.lower()

        if basename.upper() == "PKGBUILD":
            chips.append("PKGBUILD")
        elif ".pkg.tar" in lower_name:
            idx = lower_name.find(".pkg.tar")
            chips.append(basename[idx:])
        else:
            ext = os.path.splitext(basename)[1]
            if ext:
                chips.append(ext)

        if isinstance(self.handler, NativeFormatHandler):
            pkg_arch = (
                self.result.pkg_arch
                if self.result is not None and self.result.pkg_arch is not None
                else self.handler.extract_arch(self.filepath)
            )
            if pkg_arch:
                chips.append(pkg_arch)

        if os.path.isfile(self.filepath):
            try:
                chips.append(_format_file_size(os.path.getsize(self.filepath)))
            except OSError:
                pass

        native_pm = self.system_info.get("native_pm")
        sys_arch = self.system_info.get("arch")
        if native_pm or sys_arch:
            pm_label = PM_DISPLAY.get(native_pm, native_pm or _("Unknown"))
            if sys_arch:
                chips.append(f"{pm_label} · {sys_arch}")
            else:
                chips.append(pm_label)

        if not chips:
            return None

        flow = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            homogeneous=False,
            row_spacing=6,
            column_spacing=6,
            max_children_per_line=6,
            halign=Gtk.Align.CENTER,
        )
        flow.set_margin_top(2)
        for text in chips:
            lbl = Gtk.Label(label=text)
            lbl.add_css_class("wropasi-chip")
            lbl.add_css_class("dim-label")
            child = Gtk.FlowBoxChild(child=lbl, focusable=False, can_focus=False)
            flow.append(child)
        return flow

    def _neutralize_title(self, title: str) -> str:
        """Map playful status titles to straightforward wording in serious mode."""
        mapping = {
            _("Wrong Package, Silly!"): _("Incompatible Package"),
            _("Miracle! This package actually works on your system."): _("Compatible Package"),
            _("Surprise! This actually runs everywhere."): _("Portable Application (AppImage)"),
            _("You don't go \"pspsps\" at a black cat."): _("Incompatible Package"),
            _("You're swimming in dark waters!"): _("Incompatible Package"),
            _("What on earth is this?"): _("Unrecognized Format"),
            _("PKGBUILD Detected — Arch Territory"): _("PKGBUILD Detected"),
            _("Flatpak Bundle Ready to Deploy"): _("Flatpak Bundle Ready"),
        }
        return mapping.get(title, title)

    def _apply_search_preferences(self, actions: list[Action]) -> list[Action]:
        """Reorder store actions by store_priority and rewrite web search URL."""
        result = list(actions)

        # Rewrite manual web search URL according to selected search engine
        engine = self.settings.get("search_engine", "duckduckgo")
        template = SEARCH_ENGINE_URLS.get(engine, SEARCH_ENGINE_URLS["duckduckgo"])
        rewritten: list[Action] = []
        for action in result:
            if action.action_type == "url" and "duckduckgo.com/?q=" in action.payload:
                parsed = urllib.parse.urlparse(action.payload)
                params = urllib.parse.parse_qs(parsed.query)
                query = params.get("q", [""])[0]
                if query:
                    new_url = template.format(q=urllib.parse.quote(query))
                    action = Action(
                        title=action.title,
                        subtitle=action.subtitle,
                        icon_name=action.icon_name,
                        action_type=action.action_type,
                        payload=new_url,
                        dialog_heading=action.dialog_heading,
                        dialog_body=action.dialog_body,
                        fallback_command=action.fallback_command,
                        danger=action.danger,
                        matched_arch=action.matched_arch,
                    )
            rewritten.append(action)

        # Reorder Flathub / Snap Store if Snap is preferred
        if self.settings.get("store_priority", "flatpak") == "snap":
            flathub_idx = next(
                (i for i, a in enumerate(rewritten) if "flathub.org/apps/search" in a.payload),
                None,
            )
            snap_idx = next(
                (i for i, a in enumerate(rewritten) if "snapcraft.io/search" in a.payload),
                None,
            )
            if flathub_idx is not None and snap_idx is not None and flathub_idx < snap_idx:
                rewritten[flathub_idx], rewritten[snap_idx] = (
                    rewritten[snap_idx],
                    rewritten[flathub_idx],
                )

        return rewritten

    def _render_result(self, box: Gtk.Box, result: FormatResult):
        # Header banner with icon, title, body description, and context chips
        status = result.status
        if self.settings.get("serious_mode", False):
            status = StatusInfo(
                icon_name=status.icon_name,
                css_class=status.css_class,
                title=self._neutralize_title(status.title),
                body=status.body,
                alt_icon_names=status.alt_icon_names,
                fallback_icon_path=status.fallback_icon_path,
                badge_icon_name=status.badge_icon_name,
            )
        self._status(box, status)

        if self.settings.get("show_context_chips", True):
            chips = self._build_context_chips()
            if chips is not None:
                box.append(chips)

        # Action list guiding the user via Adw.PreferencesGroup
        visible_actions = [
            a
            for a in result.actions
            if not (a.action_type == "alien" and not self.settings.get("allow_alien_suggestions", True))
        ]
        visible_actions = self._apply_search_preferences(visible_actions)
        if visible_actions:
            group = Adw.PreferencesGroup(title=_("What can you do?"))
            for action in visible_actions:
                group.add(self._action_row(action))
            box.append(group)

        close_text = result.close_label or _("Close")
        should_suggest = result.close_suggested or not visible_actions
        self._close_btn(box, close_text, suggested=should_suggest)

    def _build_status_icon(self, status: StatusInfo) -> Gtk.Widget:
        display = Gdk.Display.get_default()
        icon_theme = Gtk.IconTheme.get_for_display(display) if display else None

        icon: Gtk.Image | None = None
        if status.alt_icon_names:
            if icon_theme is not None:
                for candidate in status.alt_icon_names:
                    if icon_theme.has_icon(candidate):
                        icon = Gtk.Image.new_from_icon_name(candidate)
                        break
            if icon is None and status.fallback_icon_path and os.path.isfile(status.fallback_icon_path):
                icon = Gtk.Image.new_from_file(status.fallback_icon_path)

        if icon is None:
            icon = Gtk.Image.new_from_icon_name(status.icon_name)
            if not status.badge_icon_name:
                icon.add_css_class(status.css_class)

        icon.set_pixel_size(72)

        if not status.badge_icon_name:
            return icon

        self._ensure_css()
        badge_box = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.END)
        badge_box.add_css_class("wropasi-status-badge")
        badge = Gtk.Image.new_from_icon_name(status.badge_icon_name)
        badge.set_pixel_size(24)
        badge.add_css_class(status.css_class)
        badge_box.append(badge)

        overlay = Gtk.Overlay(child=icon, halign=Gtk.Align.CENTER)
        overlay.add_overlay(badge_box)
        return overlay

    def _status(self, box: Gtk.Box, status: StatusInfo):
        box.append(self._build_status_icon(status))

        lbl_title = Gtk.Label(label=status.title)
        lbl_title.add_css_class("title-1")
        lbl_title.set_wrap(True)
        lbl_title.set_justify(Gtk.Justification.CENTER)
        box.append(lbl_title)

        lbl_body = Gtk.Label(label=status.body)
        lbl_body.set_use_markup(True)
        lbl_body.add_css_class("body")
        lbl_body.set_wrap(True)
        lbl_body.set_justify(Gtk.Justification.CENTER)
        lbl_body.set_xalign(0.5)
        box.append(lbl_body)

    def _close_btn(self, box, label, suggested=False):
        btn = Gtk.Button(label=label)
        btn.add_css_class("pill")
        if suggested:
            btn.add_css_class("suggested-action")
        btn.set_halign(Gtk.Align.CENTER)
        btn.set_margin_top(4)
        btn.connect("clicked", lambda _: self.close())
        box.append(btn)

    def _action_row(self, action: Action) -> Adw.ActionRow:
        if action.action_type == "repo_search":
            return self._build_repo_search_row(action)

        row = Adw.ActionRow(
            title=action.title,
            subtitle=action.subtitle,
            activatable=True,
            use_markup=False,
        )

        prefix = Gtk.Image.new_from_icon_name(action.icon_name)
        prefix.set_pixel_size(24)
        if action.danger:
            prefix.add_css_class("warning")
        row.add_prefix(prefix)

        if action.danger:
            badge = Gtk.Label(label=_("⚠ Not recommended"))
            badge.add_css_class("caption")
            badge.add_css_class("warning")
            badge.set_valign(Gtk.Align.CENTER)
            row.add_suffix(badge)
        else:
            copy_cmd = (
                action.payload
                if action.action_type == "command"
                else action.fallback_command
            )
            if copy_cmd:
                copy_btn = Gtk.Button(
                    icon_name="edit-copy-symbolic",
                    valign=Gtk.Align.CENTER,
                    tooltip_text=_("Copy Command"),
                )
                copy_btn.add_css_class("flat")
                copy_btn.connect("clicked", lambda _, c=copy_cmd: self._copy_to_clipboard(c))
                row.add_suffix(copy_btn)

            chevron = Gtk.Image.new_from_icon_name("go-next-symbolic")
            chevron.add_css_class("dim-label")
            row.add_suffix(chevron)

        row.connect("activated", lambda _: self._execute_action(action))
        return row

    def _build_repo_search_row(self, action: Action) -> Adw.ActionRow:
        pkg_name = action.payload
        matched_arch = action.matched_arch
        auto_search = bool(self.settings.get("auto_repo_search", True))

        row = Adw.ActionRow(
            title=_("Searching local repositories…") if auto_search else _("Search in Software Center"),
            subtitle=(
                _("Checking if {name} is available in your system repositories").format(name=pkg_name)
                if auto_search
                else _("Search for {name} in your graphical software center").format(name=pkg_name)
            ),
            activatable=not auto_search,
            use_markup=False,
        )

        # Animated prefix icon stack
        icon_stack = Gtk.Stack(
            transition_type=Gtk.StackTransitionType.CROSSFADE,
            transition_duration=280,
            valign=Gtk.Align.CENTER,
        )

        spinner = Gtk.Spinner(spinning=auto_search)
        spinner.set_size_request(24, 24)
        icon_stack.add_named(spinner, "loading")

        ico_found = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
        ico_found.set_pixel_size(24)
        ico_found.add_css_class("success")
        icon_stack.add_named(ico_found, "found")

        ico_install = Gtk.Image.new_from_icon_name("system-software-install-symbolic")
        ico_install.set_pixel_size(24)
        ico_install.add_css_class("success")
        icon_stack.add_named(ico_install, "install")

        ico_search = Gtk.Image.new_from_icon_name("system-search-symbolic")
        ico_search.set_pixel_size(24)
        icon_stack.add_named(ico_search, "search")

        row.add_prefix(icon_stack)

        # Animated suffix stack
        suffix_stack = Gtk.Stack(
            transition_type=Gtk.StackTransitionType.CROSSFADE,
            transition_duration=280,
            valign=Gtk.Align.CENTER,
        )
        suffix_stack.add_named(Gtk.Box(), "empty")

        chevron_search = Gtk.Image.new_from_icon_name("go-next-symbolic")
        chevron_search.add_css_class("dim-label")
        suffix_stack.add_named(chevron_search, "chevron")

        install_cmd = get_native_install_cmd(pkg_name, system_info=self.system_info)
        install_suffix = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        copy_btn = Gtk.Button(
            icon_name="edit-copy-symbolic",
            valign=Gtk.Align.CENTER,
            tooltip_text=_("Copy Command"),
        )
        copy_btn.add_css_class("flat")
        copy_btn.connect("clicked", lambda _, c=install_cmd: self._copy_to_clipboard(c))
        install_suffix.append(copy_btn)
        chevron_install = Gtk.Image.new_from_icon_name("go-next-symbolic")
        chevron_install.add_css_class("dim-label")
        install_suffix.append(chevron_install)
        suffix_stack.add_named(install_suffix, "install")

        row.add_suffix(suffix_stack)

        state: dict[str, str | None] = {
            "mode": "loading" if auto_search else "search",
            "found_pkg": None,
        }

        if auto_search:
            icon_stack.set_visible_child_name("loading")
            suffix_stack.set_visible_child_name("empty")
        else:
            icon_stack.set_visible_child_name("search")
            suffix_stack.set_visible_child_name("chevron")

        def on_activated(_row):
            mode = state["mode"]
            if mode == "install" and state["found_pkg"]:
                found = state["found_pkg"]
                self._exec_packagekit_install(
                    Action(
                        title=_("Download Package from Repository"),
                        subtitle=install_cmd,
                        icon_name="system-software-install-symbolic",
                        action_type="packagekit_install",
                        payload=found,
                        dialog_heading=_("Repository Installation"),
                        dialog_body=_(
                            "No graphical software store or PackageKit service was found.\n"
                            "You can install this package via terminal:"
                        ),
                        fallback_command=install_cmd,
                    )
                )
            elif mode == "search":
                self._exec_store_search(
                    pkg_name,
                    action.fallback_command or get_native_search_cmd(pkg_name, system_info=self.system_info),
                )

        row.connect("activated", on_activated)

        if auto_search:
            def transition_to_install(found_pkg: str) -> bool:
                if self._closed:
                    return GLib.SOURCE_REMOVE
                state["mode"] = "install"
                state["found_pkg"] = found_pkg
                icon_stack.set_visible_child_name("install")
                suffix_stack.set_visible_child_name("install")
                row.set_title(_("Download Package from Repository"))
                if matched_arch:
                    row.set_subtitle(
                        _("{name} ({arch}) matches your system architecture — click to install").format(
                            name=found_pkg, arch=matched_arch
                        )
                    )
                else:
                    row.set_subtitle(
                        _("{name} is available — click to install").format(name=found_pkg)
                    )
                row.set_activatable(True)
                return GLib.SOURCE_REMOVE

            def on_result(found_pkg: str | None) -> bool:
                if self._closed:
                    return GLib.SOURCE_REMOVE
                spinner.set_spinning(False)
                if found_pkg:
                    state["mode"] = "found"
                    state["found_pkg"] = found_pkg
                    icon_stack.set_visible_child_name("found")
                    row.set_title(_("Found in local repository!"))
                    if matched_arch:
                        row.set_subtitle(
                            _("{name} matches your {arch} architecture — preparing install option…").format(
                                name=found_pkg, arch=matched_arch
                            )
                        )
                    else:
                        row.set_subtitle(
                            _("Preparing install option for {name}…").format(name=found_pkg)
                        )
                    GLib.timeout_add(650, transition_to_install, found_pkg)
                else:
                    state["mode"] = "search"
                    icon_stack.set_visible_child_name("search")
                    suffix_stack.set_visible_child_name("chevron")
                    row.set_title(_("Search in Software Center"))
                    row.set_subtitle(
                        _("Not found by exact name in local repos — search graphically")
                    )
                    row.set_activatable(True)
                return GLib.SOURCE_REMOVE

            def worker() -> None:
                timeout_s = float(self.settings.get("repo_search_timeout", 3))
                found = search_local_repo(
                    pkg_name,
                    system_info=self.system_info,
                    timeout=timeout_s,
                )
                GLib.idle_add(on_result, found)

            threading.Thread(target=worker, daemon=True).start()

        return row

    def _exec_store_search(self, pkg_name: str, fallback_cmd: str) -> None:
        stores: list[tuple[str, list[str]]] = [
            ("gnome-software", ["gnome-software", f"--search={pkg_name}"]),
            ("plasma-discover", ["plasma-discover", "--mode", "search", pkg_name]),
            ("io.elementary.appcenter", ["io.elementary.appcenter", "--search", pkg_name]),
            ("pamac-manager", ["pamac-manager", "--search", pkg_name]),
            ("bauh", ["bauh", pkg_name]),
        ]
        if self._launch_first_available_store(stores):
            return

        try:
            subprocess.Popen(["xdg-open", f"appstream://{pkg_name}"], start_new_session=True)
            return
        except OSError:
            pass

        self._show_command_dialog(
            _("Search in System Repositories"),
            _("No graphical software store was found. You can search via terminal:"),
            fallback_cmd,
        )

    def _execute_action(self, action: Action):
        write_log(f"Action type={action.action_type} payload={action.payload!r}")
        match action.action_type:
            case "url":
                self._xdg_open(action.payload)
            case "command":
                self._exec_in_terminal(
                    action.payload,
                    fallback_heading=action.dialog_heading or _("No Terminal Found"),
                    fallback_body=action.dialog_body or _("Could not find a terminal emulator. Run this command manually:"),
                )
            case "packagekit_file":
                self._exec_packagekit_file(action)
            case "packagekit_install":
                self._exec_packagekit_install(action)
            case "alien":
                self._exec_alien(action)
            case "appimage_run":
                self._exec_appimage_run(action)
            case "appimage_gearlever":
                self._exec_appimage_gearlever(action)

    def _call_packagekit_async(self, method: str, arg: str, on_fallback):
        """Invoke PackageKit session DBus asynchronously without blocking the UI."""
        def on_call_done(bus, res):
            try:
                bus.call_finish(res)
            except Exception:
                on_fallback()

        def on_bus_ready(_src, res):
            try:
                bus = Gio.bus_get_finish(res)
                bus.call(
                    "org.freedesktop.PackageKit",
                    "/org/freedesktop/PackageKit",
                    "org.freedesktop.PackageKit.Modify",
                    method,
                    GLib.Variant("(uass)", (0, [arg], "")),
                    None,
                    Gio.DBusCallFlags.NONE,
                    1500,
                    None,
                    on_call_done,
                )
            except Exception:
                on_fallback()

        Gio.bus_get(Gio.BusType.SESSION, None, on_bus_ready)

    @staticmethod
    def _find_store_executable(name: str) -> str | None:
        found = shutil.which(name)
        if found:
            return found
        # Desktop sessions may omit /snap/bin from PATH even when snap-store is installed.
        if name.startswith("snap-store"):
            snap_bin = os.path.join("/snap/bin", name)
            if os.path.isfile(snap_bin) and os.access(snap_bin, os.X_OK):
                return snap_bin
        return None

    def _launch_first_available_store(self, stores: list[tuple[str, list[str]]]) -> bool:
        for store, args in stores:
            exe = self._find_store_executable(store)
            if exe:
                try:
                    subprocess.Popen([exe, *args[1:]], start_new_session=True)
                    return True
                except OSError:
                    continue
        return False

    # Attempt to open package file via PackageKit session bus or GUI software store
    def _exec_packagekit_file(self, action: Action):
        abs_path = os.path.abspath(action.payload)

        def fallback():
            stores: list[tuple[str, list[str]]] = [
                ("gnome-software", ["gnome-software", f"--local-filename={abs_path}"]),
                ("plasma-discover", ["plasma-discover", abs_path]),
                ("io.elementary.appcenter", ["io.elementary.appcenter", abs_path]),
                ("pamac-installer", ["pamac-installer", abs_path]),
                ("pamac-manager", ["pamac-manager", abs_path]),
                ("gpk-install-local-file", ["gpk-install-local-file", abs_path]),
                ("bauh", ["bauh", abs_path]),
            ]
            if abs_path.lower().endswith(".deb"):
                stores.extend([
                    ("snap-store.ubuntu-software-local-file", ["snap-store.ubuntu-software-local-file", abs_path]),
                    ("snap-store", ["snap-store", abs_path]),
                    ("gdebi-gtk", ["gdebi-gtk", abs_path]),
                ])

            if self._launch_first_available_store(stores):
                return

            self._show_command_dialog(
                action.dialog_heading or _("Package Manager Not Found"),
                action.dialog_body or _("You can install the package manually via terminal:"),
                action.fallback_command,
            )

        self._call_packagekit_async("InstallPackageFiles", abs_path, fallback)

    # Attempt to install package by name via PackageKit session bus or GUI software store
    def _exec_packagekit_install(self, action: Action):
        pkg_name = action.payload

        def fallback():
            stores: list[tuple[str, list[str]]] = [
                ("gnome-software", ["gnome-software", f"--search={pkg_name}"]),
                ("plasma-discover", ["plasma-discover", "--mode", "search", pkg_name]),
                ("io.elementary.appcenter", ["io.elementary.appcenter", "--search", pkg_name]),
                ("pamac-manager", ["pamac-manager", "--search", pkg_name]),
                ("bauh", ["bauh", pkg_name]),
            ]
            if self._launch_first_available_store(stores):
                return

            try:
                subprocess.Popen(["xdg-open", f"appstream://{pkg_name}"], start_new_session=True)
                return
            except OSError:
                pass

            self._show_command_dialog(
                action.dialog_heading or _("Installation"),
                action.dialog_body or _("You can install this package via terminal:"),
                action.fallback_command,
            )

        self._call_packagekit_async("InstallPackageNames", pkg_name, fallback)

    # Show alien package conversion dialog
    def _exec_alien(self, action: Action):
        native_pm = self.system_info.get("native_pm")
        target = "deb" if native_pm in ("dpkg", "apt") else "rpm"
        abs_path = os.path.abspath(action.payload)
        pkg_dir = os.path.dirname(abs_path)
        fname = os.path.basename(abs_path)
        cmd = f"cd {shlex.quote(pkg_dir)} && sudo alien --to-{target} {shlex.quote(fname)}"

        self._show_command_dialog(
            action.dialog_heading or _("Alien Package Converter"),
            action.dialog_body or _("Run this in your terminal and pray to the package gods:"),
            cmd,
        )

    def _show_error_dialog(self, heading: str, body_text: str):
        d = Adw.AlertDialog(heading=heading, body=body_text)
        d.add_response("ok", _("OK"))
        d.set_default_response("ok")
        d.present(self)

    def _exec_appimage_run(self, action: Action):
        filepath = action.payload
        fname = GLib.markup_escape_text(os.path.basename(filepath), -1)

        d = Adw.AlertDialog(
            heading=_("Run AppImage?"),
            body=_(
                "wropasi will grant executable permission to <b>{name}</b> (if needed) "
                "and launch it directly."
            ).format(name=fname),
        )
        d.set_body_use_markup(True)

        extra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        extra.set_margin_top(6)

        chk_remember = Gtk.CheckButton(
            label=_("Remember my choice for this AppImage"),
        )
        extra.append(chk_remember)

        hint = Gtk.Label(
            label=_(
                "Next time you open this file, it will launch directly without showing wropasi."
            ),
        )
        hint.add_css_class("dim-label")
        hint.add_css_class("caption")
        hint.set_wrap(True)
        hint.set_xalign(0)
        hint.set_margin_start(26)
        extra.append(hint)

        d.set_extra_child(extra)
        d.add_response("cancel", _("Cancel"))
        d.add_response("run", _("Run"))
        d.set_response_appearance("run", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("run")
        d.set_close_response("cancel")

        def on_response(_dialog, response_id):
            if response_id != "run":
                return
            if not os.path.isfile(filepath):
                self._show_error_dialog(
                    _("File Not Found"),
                    _("The AppImage file could not be found on disk."),
                )
                return
            try:
                launch_appimage(filepath)
                if chk_remember.get_active():
                    remember_appimage(filepath)
                self.close()
            except OSError as exc:
                self._show_error_dialog(
                    _("Launch Failed"),
                    _("Could not run the AppImage: {error}").format(error=str(exc)),
                )

        d.connect("response", on_response)
        d.present(self)

    def _exec_appimage_gearlever(self, action: Action):
        abs_path = os.path.abspath(action.payload)
        has_gearlever = self.system_info.get("has_gearlever", False)
        gearlever_cmd = (
            self.system_info.get("gearlever_cmd") or detect_gearlever_cmd()
            if has_gearlever
            else None
        )

        if gearlever_cmd:
            if not os.path.isfile(abs_path):
                self._show_error_dialog(
                    _("File Not Found"),
                    _("The AppImage file could not be found on disk."),
                )
                return
            try:
                subprocess.Popen(
                    [*gearlever_cmd, abs_path],
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.close()
                return
            except OSError:
                pass

        # Gear Lever is not installed — show a separate dialog with Flatpak install option
        has_flatpak = self.system_info.get("has_flatpak", False)
        if has_flatpak:
            body = _(
                "<b>Gear Lever</b> integrates AppImages into your application menu so you "
                "can use them like regular installed apps.\n\n"
                "It is not installed on your system, but you can download and install it "
                "via Flatpak from Flathub."
            )
        else:
            body = _(
                "<b>Gear Lever</b> integrates AppImages into your application menu so you "
                "can use them like regular installed apps.\n\n"
                "It can be installed via Flatpak from Flathub, but Flatpak is not "
                "installed on your system yet."
            )

        d = Adw.AlertDialog(
            heading=_("Gear Lever is Not Installed"),
            body=body,
        )
        d.set_body_use_markup(True)
        d.add_response("close", _("Cancel"))
        d.add_response("flathub", _("View on Flathub"))
        if has_flatpak:
            d.add_response("install", _("Install via Flatpak"))
            d.set_response_appearance("install", Adw.ResponseAppearance.SUGGESTED)
            d.set_default_response("install")
        else:
            d.add_response("install_flatpak", _("Install Flatpak"))
            d.set_response_appearance("install_flatpak", Adw.ResponseAppearance.SUGGESTED)
            d.set_default_response("install_flatpak")
        d.set_close_response("close")

        def on_response(_dialog, response_id):
            if response_id == "install":
                self._exec_in_terminal(
                    "flatpak install flathub it.mijorus.gearlever",
                    fallback_heading=_("Install Gear Lever via Flatpak"),
                    fallback_body=_("Run this command in your terminal to install Gear Lever:"),
                )
            elif response_id == "install_flatpak":
                self._exec_packagekit_install(
                    Action(
                        title=_("Install Flatpak"),
                        subtitle="",
                        icon_name="folder-download-symbolic",
                        action_type="packagekit_install",
                        payload="flatpak",
                        dialog_heading=_("Flatpak Installation"),
                        dialog_body=_(
                            "No graphical software store or PackageKit service was found.\n"
                            "You can install Flatpak via terminal with this command:"
                        ),
                        fallback_command=get_native_install_cmd(
                            "flatpak", system_info=self.system_info
                        ),
                    )
                )
            elif response_id == "flathub":
                self._xdg_open("https://flathub.org/apps/it.mijorus.gearlever")

        d.connect("response", on_response)
        d.present(self)

    # Try to open a terminal emulator and run the command inside it.
    # Falls back to a copy-command dialog if no terminal is found.
    def _exec_in_terminal(self, command: str, fallback_heading: str = "", fallback_body: str = ""):
        preferred = str(self.settings.get("preferred_terminal", "") or "")
        if launch_in_terminal(
            command,
            _("Press Enter to close..."),
            preferred_terminal=preferred,
        ):
            return

        # No terminal found — fall back to copy dialog
        self._show_command_dialog(
            fallback_heading or _("No Terminal Found"),
            fallback_body or _("Could not find a terminal emulator. Run this command manually:"),
            command,
        )

    def _show_command_dialog(self, heading: str, body_text: str, command: str):
        esc_body = GLib.markup_escape_text(body_text, -1)
        esc_cmd = GLib.markup_escape_text(command, -1)
        d = Adw.AlertDialog(
            heading=heading,
            body=f"{esc_body}\n\n<b>{esc_cmd}</b>",
        )
        d.set_body_use_markup(True)
        d.add_response("copy", _("Copy Command"))
        d.add_response("ok", _("Got it"))
        d.set_response_appearance("copy", Adw.ResponseAppearance.SUGGESTED)

        def on_response(_dialog, response_id):
            if response_id == "copy":
                self._copy_to_clipboard(command)

        d.connect("response", on_response)
        d.present(self)

    @staticmethod
    def _xdg_open(url: str):
        try:
            subprocess.Popen(["xdg-open", url], start_new_session=True)
        except OSError:
            pass


# Test scenarios for --test CLI flag.
# Each entry: scenario_id -> (fake_filepath, system_info_dict)
_TEST_SCENARIOS: dict[str, tuple[str, dict]] = {
    # .deb – native APT/dpkg system → compatible ✅
    "deb-compatible": (
        "/tmp/test-pkg_1.0_amd64.deb",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .deb – native APT/dpkg system, wrong CPU architecture ⚠️
    "deb-arch-mismatch": (
        "/tmp/test-pkg_1.0_arm64.deb",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .deb – DNF system, no alien → incompatible ⚠️
    "deb-incompatible": (
        "/tmp/test-pkg_1.0_amd64.deb",
        {"native_pm": "dnf", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
    # .deb – DNF system WITH alien → incompatible + alien button ⚠️
    "deb-incompatible-alien": (
        "/tmp/test-pkg_1.0_amd64.deb",
        {"native_pm": "dnf", "has_flatpak": True,  "has_snap": False, "has_alien": True},
    ),
    # .rpm – native DNF system → compatible ✅
    "rpm-compatible": (
        "/tmp/test-pkg-1.0.x86_64.rpm",
        {"native_pm": "dnf", "arch": "x86_64", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .rpm – native DNF system, wrong CPU architecture ⚠️
    "rpm-arch-mismatch": (
        "/tmp/test-pkg-1.0.aarch64.rpm",
        {"native_pm": "dnf", "arch": "x86_64", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .rpm – APT system, no alien → incompatible ⚠️
    "rpm-incompatible": (
        "/tmp/test-pkg-1.0.x86_64.rpm",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
    # .rpm – APT system WITH alien → incompatible + alien button ⚠️
    "rpm-incompatible-alien": (
        "/tmp/test-pkg-1.0.x86_64.rpm",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": True},
    ),
    # .flatpak bundle – flatpak installed → install dialog ✅
    "flatpak-has": (
        "/tmp/test-pkg.flatpak",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .flatpak bundle – flatpak missing ⚠️
    "flatpak-no": (
        "/tmp/test-pkg.flatpak",
        {"native_pm": "apt", "has_flatpak": False, "has_snap": True,  "has_alien": False},
    ),
    # .flatpakref – flatpak installed (MIME-route dialog) ⚠️
    "flatpakref-has": (
        "/tmp/test-pkg.flatpakref",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .flatpakref – flatpak missing ⚠️
    "flatpakref-no": (
        "/tmp/test-pkg.flatpakref",
        {"native_pm": "apt", "has_flatpak": False, "has_snap": True,  "has_alien": False},
    ),
    # .snap – snapd installed ✅
    "snap-has": (
        "/tmp/test-pkg_1.0_amd64.snap",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
    # .snap – snapd missing ⚠️
    "snap-no": (
        "/tmp/test-pkg_1.0_amd64.snap",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # .AppImage – portable (Gear Lever missing) ✅
    "appimage": (
        "/tmp/TestApp-1.0-x86_64.AppImage",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": False, "has_gearlever": False},
    ),
    # .AppImage – portable (Gear Lever installed) ✅
    "appimage-gearlever": (
        "/tmp/TestApp-1.0-x86_64.AppImage",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": False, "has_alien": False, "has_gearlever": True},
    ),
    # Arch Linux (.pkg.tar.zst) – Pacman system → compatible ✅
    "pacman-compatible": (
        "/tmp/test-pkg-1.0-1-x86_64.pkg.tar.zst",
        {"native_pm": "pacman", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # Arch Linux (.pkg.tar.zst) – APT system → incompatible ⚠️
    "pacman-incompatible": (
        "/tmp/test-pkg-1.0-1-x86_64.pkg.tar.zst",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
    # PKGBUILD – Pacman / makepkg system → compatible ✅
    "pkgbuild-compatible": (
        "/tmp/PKGBUILD",
        {"native_pm": "pacman", "has_flatpak": True,  "has_snap": False, "has_alien": False},
    ),
    # PKGBUILD – DNF system → incompatible ⚠️
    "pkgbuild-incompatible": (
        "/tmp/PKGBUILD",
        {"native_pm": "dnf", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
    # .pisi (Pisi Linux) – PiSi system → compatible ✅
    "pisi-compatible": (
        "/tmp/test-pkg-1.0-1-x86_64.pisi",
        {"native_pm": "pisi", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .pisi (Pisi Linux) – APT system → incompatible ⚠️
    "pisi-incompatible": (
        "/tmp/test-pkg-1.0-1-x86_64.pisi",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .pisi (Solus) – DNF system → incompatible ⚠️
    "pisi-solus": (
        "/tmp/solus-app-1.0-1-x86_64.pisi",
        {"native_pm": "dnf", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .xbps (Void Linux) – XBPS system → compatible ✅
    "xbps-compatible": (
        "/tmp/test-pkg-1.0_1.x86_64.xbps",
        {"native_pm": "xbps", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .xbps (Void Linux) – APT system → incompatible ⚠️
    "xbps-incompatible": (
        "/tmp/test-pkg-1.0_1.x86_64.xbps",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .eopkg (Solus) – eopkg system → compatible ✅
    "eopkg-compatible": (
        "/tmp/test-pkg-1.0-1-x86_64.eopkg",
        {"native_pm": "eopkg", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .eopkg (Solus) – APT system → incompatible ⚠️
    "eopkg-incompatible": (
        "/tmp/test-pkg-1.0-1-x86_64.eopkg",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .apk (Alpine Linux) – APK system → compatible ✅
    "apk-compatible": (
        "/tmp/test-pkg-1.0.0-r0.apk",
        {"native_pm": "apk", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .apk (Alpine Linux) – APT system → incompatible ⚠️
    "apk-incompatible": (
        "/tmp/test-pkg-1.0.0-r0.apk",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .nix expression – Nix system → compatible ✅
    "nix-compatible": (
        "/nix/store/0123456789abcdefghijklmnopqrstuv-hello-2.12.nix",
        {"native_pm": "nix", "arch": "x86_64", "has_nix": True, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .drv derivation – Nix system → compatible ✅
    "nix-drv-compatible": (
        "/nix/store/0123456789abcdefghijklmnopqrstuv-hello-2.12.drv",
        {"native_pm": "nix", "arch": "x86_64", "has_nix": True, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .nix expression – Nix missing on APT system → warning ⚠️
    "nix-missing": (
        "/tmp/configuration.nix",
        {"native_pm": "apt", "arch": "x86_64", "has_nix": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .desktop – desktop entry warning + actions ⚠️
    "desktop-entry": (
        "/tmp/test-app.desktop",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .sh – shell script warning-first ⚠️
    "script-warning": (
        "/tmp/install.sh",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # Gentoo – Portage available ✅
    "gentoo-compatible": (
        "/tmp/test-pkg-1.0.gpkg.tar",
        {"native_pm": "portage", "arch": "x86_64", "has_portage": True, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # Gentoo – Portage missing ⚠️
    "gentoo-missing": (
        "/tmp/test-pkg-1.0.ebuild",
        {"native_pm": "apt", "arch": "x86_64", "has_portage": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .flatpakrepo – Flatpak installed ✅
    "flatpakrepo-has": (
        "/tmp/flathub.flatpakrepo",
        {"native_pm": "apt", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .flatpakrepo – Flatpak missing ⚠️
    "flatpakrepo-no": (
        "/tmp/flathub.flatpakrepo",
        {"native_pm": "apt", "has_flatpak": False, "has_snap": True, "has_alien": False},
    ),
    # .src.rpm – rpmbuild/mock available ✅
    "srcrpm-ready": (
        "/tmp/test-pkg-1.0.src.rpm",
        {"native_pm": "dnf", "arch": "x86_64", "has_rpmbuild": True, "has_mock": False, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # .src.rpm – build tools missing ⚠️
    "srcrpm-missing": (
        "/tmp/test-pkg-1.0.src.rpm",
        {"native_pm": "apt", "arch": "x86_64", "has_rpmbuild": False, "has_mock": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # .udeb – Debian installer micro-package warning ⚠️
    "udeb-inspect": (
        "/tmp/installer.udeb",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # AppStream metadata – appstreamcli available ✅
    "appstream-ready": (
        "/tmp/org.example.App.metainfo.xml",
        {"native_pm": "apt", "arch": "x86_64", "has_appstreamcli": True, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # AppStream metadata – appstreamcli missing ⚠️
    "appstream-missing": (
        "/tmp/org.example.App.metainfo.xml",
        {"native_pm": "apt", "arch": "x86_64", "has_appstreamcli": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # PGP key – gpg available ✅
    "pgp-ready": (
        "/tmp/release-key.asc",
        {"native_pm": "apt", "arch": "x86_64", "has_gpg": True, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # PGP key – gpg missing ⚠️
    "pgp-missing": (
        "/tmp/release-key.asc",
        {"native_pm": "apt", "arch": "x86_64", "has_gpg": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # Debian source package – build tools available ✅
    "debsrc-ready": (
        "/tmp/test-pkg_1.0.dsc",
        {"native_pm": "apt", "arch": "x86_64", "has_dpkg_source": True, "has_debuild": True, "has_sbuild": False, "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # Debian source package – build tools missing ⚠️
    "debsrc-missing": (
        "/tmp/test-pkg_1.0.dsc",
        {"native_pm": "apt", "arch": "x86_64", "has_dpkg_source": False, "has_debuild": False, "has_sbuild": False, "has_flatpak": True, "has_snap": True, "has_alien": False},
    ),
    # Windows installer (in development)
    "windows-exe": (
        "/tmp/installer-setup.exe",
        {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
    ),
    # unknown
    "unknown": (
        "/tmp/test-pkg.xyz",
        {"native_pm": "apt", "has_flatpak": True,  "has_snap": True,  "has_alien": False},
    ),
}


def _resolve_cli_target(arg: str) -> str:
    """Resolve a CLI path argument, decoding file:// URIs when provided."""
    if arg.startswith("file://"):
        parsed = urllib.parse.urlparse(arg)
        if parsed.netloc in ("", "localhost"):
            return urllib.request.url2pathname(parsed.path)
    return arg


def _print_diagnostics() -> None:
    diag = diagnose_mime_integration()
    print(f"wropasi {APP_VERSION} diagnostics")
    print(f"  desktop:      {diag['desktop_env']} ({diag['session_type']})")
    print(f"  native PM:       {diag.get('native_pm') or 'unknown'}")
    print(f"  XDG_DATA_HOME:   {diag['xdg_data_home']}")
    print(f"  XDG_CONFIG_HOME: {diag['xdg_config_home']}")
    print(f"  desktop entry:   {'installed' if diag['desktop_file_installed'] else 'missing'} ({diag['desktop_file_path']})")
    print(f"  mime xml:        {'installed' if diag['mime_xml_installed'] else 'missing'} ({diag['mime_xml_path']})")
    print(f"  mime backup:     {'present' if diag['has_backup'] else 'none'}")
    tools = ", ".join(
        f"{name}={'ok' if avail else 'missing'}"
        for name, avail in diag["tools"].items()
    )
    print(f"  tools:           {tools}")
    print("  MIME associations:")
    for mime, info in diag["associations"].items():
        if info.get("skipped_native"):
            current = info["default"] or "(none)"
            print(f"    - {mime:<40} -> {current} (native, skipped)")
            continue
        status = "wropasi" if info["is_wropasi"] else (info["default"] or "(none)")
        mark = "✓" if info["is_wropasi"] else "!"
        print(f"    {mark} {mime:<40} -> {status}")
    if diag["conflicts"]:
        print(f"  conflicts detected: {len(diag['conflicts'])}")


# Persistent dashboard + system tray application
class WropasiDashboardApp(Adw.Application):
    def __init__(self, *, start_hidden: bool = False, initial_page: str = "info"):
        super().__init__(
            application_id=f"{APP_ID}.dashboard",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self._start_hidden = start_hidden
        self._initial_page = initial_page
        self._window: WropasiDashboardWindow | None = None
        self._tray: StatusNotifierTray | None = None
        self._quitting = False
        self._tray_active = False
        self._held = False
        self.connect("activate", self._on_activate)
        self.connect("shutdown", self._on_shutdown)

    def _ensure_window(self) -> WropasiDashboardWindow:
        if self._window is None:
            self._window = WropasiDashboardWindow(
                application=self,
                initial_page=self._initial_page,
                on_tray_toggled=self._on_tray_toggled,
                on_quit_requested=self._quit_completely,
            )
            self._window.connect("close-request", self._on_window_close_request)
        return self._window

    def _open_page(self, page_name: str | None = None) -> bool:
        win = self._ensure_window()
        if page_name:
            win.select_page(page_name)
        win.present()
        return GLib.SOURCE_REMOVE

    def _start_tray(self) -> None:
        if self._tray is not None:
            return
        self._tray = StatusNotifierTray(
            on_open=self._open_page,
            on_quit=self._quit_completely,
        )

        def on_ready(ok: bool):
            self._tray_active = ok
            # If started with --tray but no tray watcher exists, reveal the window
            if self._start_hidden and not ok and not self._quitting:
                self._start_hidden = False
                self._open_page(self._initial_page)

        self._tray.start(on_ready=on_ready)

    def _stop_tray(self) -> None:
        if self._tray is not None:
            self._tray.stop()
            self._tray = None
        self._tray_active = False

    def _on_tray_toggled(self, enabled: bool) -> None:
        if enabled:
            self._start_tray()
        else:
            self._stop_tray()

    def _on_window_close_request(self, _win) -> bool:
        if not self._quitting and self._tray_active:
            _win.set_visible(False)
            return True  # keep running only when explicitly started with --tray
        self._quit_completely()
        return False

    def _quit_completely(self) -> None:
        self._quitting = True
        self._stop_tray()
        if self._held:
            self._held = False
            self.release()
        self.quit()

    def _on_activate(self, _app) -> None:
        if self._start_hidden:
            self._start_tray()
            if not self._held:
                self._held = True
                self.hold()
            return

        win = self._ensure_window()
        win.present()

    def _on_shutdown(self, _app) -> None:
        self._stop_tray()


# CLI entry point
def main():
    if len(sys.argv) >= 2 and sys.argv[1] in ("--help", "-h"):
        print(
            "usage: wropasi [options] [app-path]\n"
            "       wropasi                    (open dashboard & system tray)\n"
            "       wropasi --dashboard        (open dashboard window)\n"
            "       wropasi --tray             (start minimized in system tray)\n"
            "       wropasi <app-path>         (analyze a package file)\n"
            "       wropasi --install  |  wropasi --uninstall\n"
            "       wropasi --diagnose |  wropasi --version\n"
            "       wropasi --test <scenario-id>  |  wropasi --test list"
        )
        sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] in ("--version", "-v"):
        print(f"wropasi {APP_VERSION}")
        sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] == "--install":
        print("> installing wropasi")
        desktop_install()
        sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] == "--uninstall":
        print("> removing wropasi")
        desktop_uninstall()
        sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] == "--diagnose":
        _print_diagnostics()
        sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] == "--test":
        if len(sys.argv) < 3 or sys.argv[2] == "list":
            print("Available test scenarios:\n")
            for sid, (fpath, sinfo) in _TEST_SCENARIOS.items():
                pm   = sinfo.get("native_pm") or "none"
                fp   = "flatpak" if sinfo.get("has_flatpak") else "no-flatpak"
                sn   = "snap"    if sinfo.get("has_snap")    else "no-snap"
                al   = "alien"   if sinfo.get("has_alien")   else "no-alien"
                print(f"  {sid:<26}  ({pm}, {fp}, {sn}, {al})")
            sys.exit(0)

        scenario_id = sys.argv[2]
        if scenario_id not in _TEST_SCENARIOS:
            print(
                f"error: unknown scenario '{scenario_id}'\n"
                "run 'wropasi --test list' to see available scenarios.",
                file=sys.stderr,
            )
            sys.exit(1)

        fake_path, fake_sinfo = _TEST_SCENARIOS[scenario_id]
        app = WropasiApp(filepath=fake_path, test_system_info=fake_sinfo)
        sys.exit(app.run(sys.argv[:1]))

    if len(sys.argv) < 2 or sys.argv[1] == "--dashboard":
        app = WropasiDashboardApp(start_hidden=False)
        sys.exit(app.run(sys.argv[:1]))

    if sys.argv[1] == "--tray":
        app = WropasiDashboardApp(start_hidden=True)
        sys.exit(app.run(sys.argv[:1]))

    if sys.argv[1] == "--":
        if len(sys.argv) < 3:
            print("error: missing file path after '--'", file=sys.stderr)
            sys.exit(1)
        raw_target = sys.argv[2]
    else:
        raw_target = sys.argv[1]
        if raw_target.startswith("-"):
            print(
                f"error: unrecognized option '{raw_target}'\n"
                "run 'wropasi --help' for usage.",
                file=sys.stderr,
            )
            sys.exit(1)

    target_path = _resolve_cli_target(raw_target)

    if not os.path.exists(target_path):
        print(f"error: file not found '{target_path}'", file=sys.stderr)
        sys.exit(1)

    if os.path.isdir(target_path):
        print(
            f"error: '{target_path}' is a directory, not a package file",
            file=sys.stderr,
        )
        sys.exit(1)

    if is_appimage_remembered(target_path):
        try:
            launch_appimage(target_path)
            sys.exit(0)
        except OSError:
            pass

    app = WropasiApp(filepath=target_path)
    sys.exit(app.run(sys.argv[:1]))
