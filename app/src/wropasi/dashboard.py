# Main Libadwaita dashboard window with System/Formats, Tools, Settings, and About pages.

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .constants import APP_ID, APP_VERSION
from .i18n import _
from .system import (
    PM_DISPLAY,
    clear_log_file,
    clear_trusted_appimages,
    count_trusted_appimages,
    desktop_install,
    diagnose_mime_integration,
    get_log_path,
    get_native_install_cmd,
    get_package_tools_info,
    get_system_info,
    launch_in_terminal,
    load_settings,
    save_settings,
    write_log,
)


def _resolve_icon_name(candidates: tuple[str, ...], fallback: str = "package-x-generic-symbolic") -> str:
    """Return the first icon name available in the active GTK icon theme."""
    display = Gdk.Display.get_default()
    if display is not None:
        theme = Gtk.IconTheme.get_for_display(display)
        for name in candidates:
            if theme.has_icon(name):
                return name
    return fallback


def _format_pm_descriptions() -> list[dict]:
    """Return all supported package managers/formats with long explanatory descriptions."""
    return [
        {
            "id": "deb",
            "title": "Debian / Ubuntu (.deb)",
            "subtitle": "APT / dpkg",
            "pms": ("apt", "dpkg"),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-debian", "debian-logo", "application-vnd.debian.binary-package", "application-x-deb", "drive-harddisk-symbolic")
            ),
            "description": _(
                "The .deb format is the native binary package format of Debian and its many derivatives, "
                "including Ubuntu, Linux Mint, Pop!_OS, elementary OS, Zorin OS, Kali Linux, and Raspberry Pi OS. "
                "Inside a .deb archive are control metadata (dependencies, maintainer scripts, architecture) and "
                "the filesystem payload installed via dpkg and managed through APT. "
                "On compatible systems, wropasi hands the package directly to your software center or gives you "
                "the exact apt command. On non-Debian distributions, wropasi checks CPU architecture, warns you "
                "before anything breaks, and guides you toward Flathub, Snap Store, or alien conversion when available."
            ),
        },
        {
            "id": "rpm",
            "title": "Fedora / RHEL / openSUSE (.rpm)",
            "subtitle": "DNF / Zypper / RPM",
            "pms": ("dnf", "zypper", "rpm"),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-fedora", "fedora-logo-icon", "application-x-rpm", "system-software-install-symbolic")
            ),
            "description": _(
                "RPM (RPM Package Manager) is the native package format used across Fedora, Red Hat Enterprise Linux, "
                "CentOS Stream, Rocky Linux, AlmaLinux, Nobara, and the openSUSE family (Tumbleweed, Leap, Slowroll). "
                "RPM packages embed cryptographic headers, dependency specs, and architecture metadata that DNF or Zypper "
                "resolves against system repositories. When opened on a matching system, wropasi offers GUI or terminal "
                "installation; on incompatible systems it explains the mismatch, guards against source RPM (.src.rpm) "
                "confusion, and suggests universal alternatives or alien conversion."
            ),
        },
        {
            "id": "flatpak",
            "title": "Flatpak (.flatpak / .flatpakref)",
            "subtitle": "Flathub / Flatpak",
            "pms": (),
            "universal": True,
            "flag": "has_flatpak",
            "icon": _resolve_icon_name(
                ("application-vnd.flatpak", "flatpak", "org.gnome.Software-symbolic", "application-x-addon-symbolic")
            ),
            "description": _(
                "Flatpak is a distribution-independent sandboxing framework designed to run the same desktop application "
                "on almost any Linux system with consistent runtimes and permission isolation. "
                "wropasi handles both offline bundles (.flatpak) and remote installation references (.flatpakref). "
                "If Flatpak is already installed, it opens your software center or provides the exact flatpak install command. "
                "If Flatpak is missing, wropasi offers to install it for you via PackageKit or your native package manager."
            ),
        },
        {
            "id": "snap",
            "title": "Snap (.snap)",
            "subtitle": "Snapd / Snap Store",
            "pms": (),
            "universal": True,
            "flag": "has_snap",
            "icon": _resolve_icon_name(
                ("distributor-logo-ubuntu", "application-vnd.snap", "snap-store", "folder-download-symbolic")
            ),
            "description": _(
                "Snap is Canonical's universal self-contained package format backed by the snapd daemon. "
                "Each .snap file is a read-only SquashFS image bundled with its dependencies and confinement policy, "
                "allowing it to work across Ubuntu and other distributions where snapd is enabled. "
                "wropasi detects whether snapd is present on your device: when available, it guides you to install the "
                "local snap with the appropriate flags; when missing, it explains how to enable snapd or find the app elsewhere."
            ),
        },
        {
            "id": "appimage",
            "title": "AppImage (.AppImage)",
            "subtitle": "Portable Executable",
            "pms": (),
            "universal": True,
            "flag": None,
            "icon": _resolve_icon_name(
                ("application-vnd.appimage", "application-x-iso9660-appimage", "application-x-executable-symbolic")
            ),
            "description": _(
                "AppImage is a portable single-file application format that requires no root permissions or system-wide "
                "installation—you simply mark the file executable and run it. "
                "Because new users often double-click an AppImage expecting a wizard, wropasi explains what it is, "
                "lets you launch it directly (setting only the safe user execute bit), optionally remembers trusted files "
                "using SHA-256 tamper verification, and integrates smoothly with Gear Lever for desktop menu management."
            ),
        },
        {
            "id": "pacman",
            "title": "Arch Linux (.pkg.tar.*)",
            "subtitle": "Pacman",
            "pms": ("pacman",),
            "universal": False,
            "icon": _resolve_icon_name(
                ("text-x-script-symbolic", "text-x-generic-symbolic")
            ),
            "description": _(
                "Arch Linux and its derivatives—Manjaro, EndeavourOS, CachyOS, Garuda, Artix, and BlackArch—use "
                "compressed tar archives ending in .pkg.tar.zst (or legacy .xz/.gz/.bz2) containing a .PKGINFO manifest. "
                "Pacman manages these packages directly with rolling-release dependencies. "
                "wropasi inspects the package metadata (even inside zstd archives), validates CPU architecture, "
                "and offers sudo pacman -U on Arch-based systems or clear alternatives everywhere else."
            ),
        },
        {
            "id": "pkgbuild",
            "title": "Arch / AUR (PKGBUILD)",
            "subtitle": "makepkg / AUR",
            "pms": ("pacman",),
            "universal": False,
            "icon": _resolve_icon_name(("text-x-script-symbolic", "text-x-generic-symbolic")),
            "description": _(
                "A PKGBUILD is not a precompiled binary package—it is a shell build recipe used by makepkg and the "
                "Arch User Repository (AUR) to download source code, verify checksums, compile software, and produce "
                "a pacman-installable archive. wropasi warns users to always inspect PKGBUILD files before running them, "
                "shows the makepkg -si workflow on Arch systems, and explains why these scripts cannot be installed on other distros."
            ),
        },
        {
            "id": "pisi",
            "title": "PiSi Linux & Legacy Solus (.pisi)",
            "subtitle": "PiSi / eopkg",
            "pms": ("pisi", "eopkg"),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-pisilinux", "pisilinux", "application-x-pisi", "applications-other-symbolic")
            ),
            "description": _(
                "The .pisi format is a ZIP-based package containing a metadata.xml descriptor and payload files, "
                "originally created for Pardus and actively used by Pisi Linux as well as older Solus releases. "
                "wropasi reads metadata.xml to distinguish whether a .pisi archive belongs to Pisi Linux or Solus, "
                "ensuring you never accidentally receive a compatible badge for the wrong ecosystem."
            ),
        },
        {
            "id": "eopkg",
            "title": "Solus (.eopkg)",
            "subtitle": "eopkg",
            "pms": ("eopkg",),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-solus", "solus", "application-x-eopkg", "emblem-system-symbolic")
            ),
            "description": _(
                "eopkg is the modern evolution of the PiSi package format used exclusively by Solus Linux. "
                "Like .pisi, an .eopkg file is a structured archive containing XML metadata (name, release, architecture, "
                "and dependencies). On Solus, wropasi provides the sudo eopkg it installation path and software center handoff; "
                "on other systems it clearly explains the incompatibility and points to universal alternatives."
            ),
        },
        {
            "id": "xbps",
            "title": "Void Linux (.xbps)",
            "subtitle": "XBPS",
            "pms": ("xbps",),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-void", "void-logo", "application-x-xbps", "computer-symbolic")
            ),
            "description": _(
                "XBPS (X Binary Package System) is the fast, independent package manager designed for Void Linux "
                "on both glibc and musl architectures. An .xbps file is a compressed tar archive containing a "
                "props.plist metadata file. wropasi parses props.plist (supporting zstd archives as well), handles "
                "musl architecture tokens, and prepares the proper local-repository xbps-install -R command on Void."
            ),
        },
        {
            "id": "apk",
            "title": "Alpine Linux (.apk)",
            "subtitle": "APK",
            "pms": ("apk",),
            "universal": False,
            "icon": _resolve_icon_name(
                ("distributor-logo-alpine", "alpine-logo", "application-x-alpine-apk", "security-high-symbolic")
            ),
            "description": _(
                "Alpine Linux uses lightweight .apk archives (concatenated gzip/tar streams with a .PKGINFO manifest) "
                "tailored for minimal, security-oriented, and container-based systems powered by musl libc and BusyBox. "
                "Because Android also uses the .apk extension, wropasi inspects the archive contents to reliably separate "
                "Alpine packages from Android APKs (ZIP archives containing AndroidManifest.xml)."
            ),
        },
    ]


def _tool_descriptions() -> dict[str, str]:
    """Long explanatory descriptions for companion package-management tools."""
    return {
        "flatpak": _(
            "Flatpak is the most widely adopted universal desktop packaging system on Linux. "
            "Installing Flatpak enables access to Flathub, where thousands of modern apps are shipped in "
            "isolated sandboxes with up-to-date dependencies. Whenever a downloaded .deb, .rpm, or other "
            "native package does not match your distribution, Flatpak is usually the safest and easiest alternative."
        ),
        "snapd": _(
            "Snapd is the background service required to install and run Snap packages from the Snap Store. "
            "Many commercial and open-source Linux applications publish official Snap builds that auto-update "
            "in the background across distributions. Installing snapd lets you handle .snap files and search "
            "the Snap Store directly when no native or Flatpak build is available."
        ),
        "alien": _(
            "Alien is a command-line converter that attempts to translate binary packages between .deb and .rpm formats. "
            "It is intended as a last-resort fallback when neither a native package, Flatpak, Snap, nor AppImage exists. "
            "Because library names and maintainer scripts differ across distributions, converted packages may need "
            "manual adjustments and should always be used with caution."
        ),
        "distrobox": _(
            "Distrobox lets you run almost any Linux distribution inside a tightly integrated container using Podman or Docker. "
            "Unlike isolated VMs, apps installed inside a Distrobox container can share your home directory, display, audio, "
            "and even export launchers straight to your desktop menu. It is the cleanest way to run an incompatible .deb, "
            ".rpm, or Arch package without modifying your host system."
        ),
        "toolbox": _(
            "Toolbx creates interactive container environments designed especially for Fedora Silverblue and other "
            "immutable Linux desktops, though it works on traditional distributions too. It lets you install CLI tools "
            "and development packages in a separate user-space container while keeping your base operating system clean and reproducible."
        ),
        "packagekit": _(
            "PackageKit provides a unified D-Bus service and the pkcon command-line utility that sit on top of your "
            "distribution's native package manager (APT, DNF, Zypper, Pacman, and more). Graphical software centers "
            "and wropasi itself rely on PackageKit to query, install, and manage packages consistently without needing "
            "distribution-specific GUI frontends."
        ),
        "gnome-software": _(
            "GNOME Software is a user-friendly graphical app store that supports PackageKit native repositories, "
            "local .deb/.rpm files, Flatpak, and (with plugins) Snap. Installing it gives you a complete visual "
            "interface that wropasi can hand compatible packages and companion tool installations over to."
        ),
        "gearlever": _(
            "Gear Lever is a dedicated utility for managing AppImage files. It moves AppImages into a single folder, "
            "sets executable permissions safely, extracts icons, creates desktop menu entries, and supports in-place "
            "updates. It is installed from Flathub via Flatpak and integrates directly with wropasi's AppImage dialog."
        ),
    }


class WropasiDashboardWindow(Adw.ApplicationWindow):
    """Persistent dashboard window with System/Formats, Tools, Settings, and About pages."""

    _css_loaded = False

    def __init__(
        self,
        *,
        initial_page: str = "info",
        on_tray_toggled: Callable[[bool], None] | None = None,
        on_quit_requested: Callable[[], None] | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.system_info = get_system_info()
        self.settings = load_settings()
        self._on_tray_toggled = on_tray_toggled
        self._on_quit_requested = on_quit_requested

        self.set_title("wropasi")
        self.set_icon_name(APP_ID)
        self.set_default_size(760, 620)
        self.set_size_request(380, 420)

        self._ensure_css()
        self._build_ui()
        self.select_page(initial_page)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

    @classmethod
    def _ensure_css(cls):
        if cls._css_loaded:
            return
        css = Gtk.CssProvider()
        css.load_from_string("""
            .badge-ok {
                background-color: alpha(@success_color, 0.16);
                color: @success_color;
                border-radius: 999px;
                padding: 2px 10px;
                font-size: 0.8em;
                font-weight: 700;
            }
            .badge-universal {
                background-color: alpha(@accent_color, 0.15);
                color: @accent_color;
                border-radius: 999px;
                padding: 2px 10px;
                font-size: 0.8em;
                font-weight: 700;
            }
            .badge-warn {
                background-color: alpha(@warning_color, 0.16);
                color: @warning_color;
                border-radius: 999px;
                padding: 2px 10px;
                font-size: 0.8em;
                font-weight: 700;
            }
            .detail-text {
                font-size: 0.92em;
                opacity: 0.88;
                line-height: 1.45;
            }
            .hero-card {
                background-color: alpha(@view_fg_color, 0.04);
                border-radius: 14px;
                padding: 20px;
            }
        """)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        cls._css_loaded = True

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def select_page(self, page_name: str) -> None:
        if page_name in ("info", "tools", "settings", "about"):
            self._stack.set_visible_child_name(page_name)

    def _show_toast(self, message: str) -> None:
        toast = Adw.Toast(title=message, timeout=3)
        self._toast_overlay.add_toast(toast)

    def _build_ui(self) -> None:
        header = Adw.HeaderBar()
        self._stack = Adw.ViewStack()

        switcher_title = Adw.ViewSwitcherTitle(
            stack=self._stack,
            title="wropasi",
        )
        header.set_title_widget(switcher_title)

        refresh_btn = Gtk.Button(
            icon_name="view-refresh-symbolic",
            tooltip_text=_("Refresh System Information"),
        )
        refresh_btn.connect("clicked", lambda *_: self._refresh_pages())
        header.pack_start(refresh_btn)

        quit_btn = Gtk.Button(
            icon_name="application-exit-symbolic",
            tooltip_text=_("Quit wropasi"),
        )
        quit_btn.connect("clicked", lambda *_: self._quit_app())
        header.pack_end(quit_btn)

        # Build the 4 pages
        self._info_container = self._build_info_page()
        self._tools_container = self._build_tools_page()
        self._settings_container = self._build_settings_page()
        self._about_container = self._build_about_page()

        self._stack.add_titled_with_icon(
            self._info_container,
            "info",
            _("System"),
            "computer-symbolic",
        )
        self._stack.add_titled_with_icon(
            self._tools_container,
            "tools",
            _("Tools"),
            "system-software-install-symbolic",
        )
        self._stack.add_titled_with_icon(
            self._settings_container,
            "settings",
            _("Settings"),
            "emblem-system-symbolic",
        )
        self._stack.add_titled_with_icon(
            self._about_container,
            "about",
            _("About"),
            "help-about-symbolic",
        )

        switcher_bar = Adw.ViewSwitcherBar(stack=self._stack)
        switcher_title.bind_property(
            "title-visible",
            switcher_bar,
            "reveal",
            0,
        )

        self._toast_overlay = Adw.ToastOverlay(child=self._stack)

        toolbar_view = Adw.ToolbarView()
        toolbar_view.add_top_bar(header)
        toolbar_view.set_content(self._toast_overlay)
        toolbar_view.add_bottom_bar(switcher_bar)
        self.set_content(toolbar_view)

    def _wrap_page(self, content: Gtk.Widget) -> Gtk.ScrolledWindow:
        clamp = Adw.Clamp(
            maximum_size=760,
            tightening_threshold=560,
            margin_top=20,
            margin_bottom=28,
            margin_start=18,
            margin_end=18,
            child=content,
        )
        return Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vexpand=True,
            child=clamp,
        )

    def _refresh_pages(self) -> None:
        self.system_info = get_system_info()
        self.settings = load_settings()

        current = self._stack.get_visible_child_name() or "info"
        for page_name in ("info", "tools", "settings", "about"):
            old_child = self._stack.get_child_by_name(page_name)
            if old_child is not None:
                self._stack.remove(old_child)

        self._info_container = self._build_info_page()
        self._tools_container = self._build_tools_page()
        self._settings_container = self._build_settings_page()
        self._about_container = self._build_about_page()

        self._stack.add_titled_with_icon(self._info_container, "info", _("System"), "computer-symbolic")
        self._stack.add_titled_with_icon(self._tools_container, "tools", _("Tools"), "system-software-install-symbolic")
        self._stack.add_titled_with_icon(self._settings_container, "settings", _("Settings"), "emblem-system-symbolic")
        self._stack.add_titled_with_icon(self._about_container, "about", _("About"), "help-about-symbolic")
        self._stack.set_visible_child_name(current)
        self._show_toast(_("System information refreshed"))

    def _make_badge(self, text: str, css_class: str) -> Gtk.Label:
        lbl = Gtk.Label(label=text, valign=Gtk.Align.CENTER)
        lbl.add_css_class(css_class)
        return lbl

    # ------------------------------------------------------------------
    # Page 1: System Information & Supported Package Managers
    # ------------------------------------------------------------------
    def _build_info_page(self) -> Gtk.ScrolledWindow:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

        # Overview banner
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hero.add_css_class("hero-card")
        hero_title = Gtk.Label(
            label=_("Your System & Supported Package Formats"),
            xalign=0,
            wrap=True,
        )
        hero_title.add_css_class("title-3")
        hero_desc = Gtk.Label(
            label=_(
                "wropasi inspects your Linux environment in real time without relying on stale caches. "
                "Below you can see the native package manager detected on this device, available universal "
                "ecosystems, and a complete breakdown of every package format wropasi understands—along with "
                "how each one interacts with your system."
            ),
            xalign=0,
            wrap=True,
        )
        hero_desc.add_css_class("detail-text")
        hero.append(hero_title)
        hero.append(hero_desc)
        box.append(hero)

        # Detected environment group
        sys_group = Adw.PreferencesGroup(
            title=_("Detected System Environment"),
            description=_(
                "These values are probed dynamically each time you open wropasi so that newly installed "
                "tools like Flatpak, Snap, Alien, or Gear Lever are recognized immediately."
            ),
        )
        native_pm = self.system_info.get("native_pm")
        native_label = PM_DISPLAY.get(native_pm, native_pm or _("Unknown"))
        arch_label = self.system_info.get("arch") or _("Unknown")
        has_pkcon = shutil.which("pkcon") is not None

        env_rows = [
            (
                _("Native Package Manager"),
                _(
                    "Primary package management system detected from /etc/os-release and available binaries."
                ),
                native_label,
                "badge-ok" if native_pm else "badge-warn",
            ),
            (
                _("CPU Architecture"),
                _(
                    "Used to verify that downloaded .deb, .rpm, .pkg.tar.*, .xbps, .pisi, .eopkg, and .apk "
                    "packages match your processor before installation."
                ),
                arch_label,
                "badge-universal",
            ),
            (
                _("PackageKit Service"),
                _(
                    "Allows wropasi and graphical app stores to install packages and companion tools cleanly "
                    "over D-Bus without hardcoding a single distribution frontend."
                ),
                _("Available") if has_pkcon else _("Not detected"),
                "badge-ok" if has_pkcon else "badge-warn",
            ),
            (
                _("Flatpak Support"),
                _("Enables installing sandboxed desktop applications from Flathub and .flatpak/.flatpakref files."),
                _("Installed") if self.system_info.get("has_flatpak") else _("Missing"),
                "badge-ok" if self.system_info.get("has_flatpak") else "badge-warn",
            ),
            (
                _("Snap Support"),
                _("Enables opening local .snap images and searching the Snap Store when snapd is installed."),
                _("Installed") if self.system_info.get("has_snap") else _("Missing"),
                "badge-ok" if self.system_info.get("has_snap") else "badge-warn",
            ),
            (
                _("Alien Converter"),
                _("Optional command-line utility for converting between .deb and .rpm packages in desperate situations."),
                _("Installed") if self.system_info.get("has_alien") else _("Missing"),
                "badge-ok" if self.system_info.get("has_alien") else "badge-warn",
            ),
        ]

        for title, subtitle, badge_text, badge_cls in env_rows:
            row = Adw.ActionRow(title=title, subtitle=subtitle)
            row.set_subtitle_lines(3)
            row.add_suffix(self._make_badge(badge_text, badge_cls))
            sys_group.add(row)

        box.append(sys_group)

        # Supported formats & package managers group
        fmt_group = Adw.PreferencesGroup(
            title=_("Supported Package Managers & Formats"),
            description=_(
                "Click any format below to read a detailed explanation of which Linux distributions use it, "
                "what is inside the package file, and how wropasi handles it on your system."
            ),
        )

        for fmt in _format_pm_descriptions():
            if fmt["universal"]:
                flag = fmt.get("flag")
                if flag is None or self.system_info.get(flag):
                    badge_text = _("Universal")
                    badge_cls = "badge-universal"
                else:
                    badge_text = _("Tool Missing")
                    badge_cls = "badge-warn"
            elif native_pm in fmt["pms"]:
                badge_text = _("Compatible")
                badge_cls = "badge-ok"
            else:
                badge_text = _("Foreign Format")
                badge_cls = "badge-warn"

            exp_row = Adw.ExpanderRow(
                title=fmt["title"],
                subtitle=fmt["subtitle"],
            )
            exp_row.add_prefix(Gtk.Image.new_from_icon_name(fmt["icon"]))
            exp_row.add_suffix(self._make_badge(badge_text, badge_cls))

            detail_box = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                margin_top=10,
                margin_bottom=12,
                margin_start=16,
                margin_end=16,
            )
            detail_lbl = Gtk.Label(
                label=fmt["description"],
                xalign=0,
                wrap=True,
                selectable=True,
            )
            detail_lbl.add_css_class("detail-text")
            detail_box.append(detail_lbl)
            exp_row.add_row(detail_box)
            fmt_group.add(exp_row)

        box.append(fmt_group)
        return self._wrap_page(box)

    # ------------------------------------------------------------------
    # Page 2: Package Management Tools (PackageKit Installer)
    # ------------------------------------------------------------------
    def _build_tools_page(self) -> Gtk.ScrolledWindow:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        tools = get_package_tools_info(self.system_info)
        descs = _tool_descriptions()
        missing_pk_tools = [t for t in tools if t["install_via_pk"] and not t["installed"]]

        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        hero.add_css_class("hero-card")
        hero_title = Gtk.Label(
            label=_("Companion Package Management Tools"),
            xalign=0,
            wrap=True,
        )
        hero_title.add_css_class("title-3")
        hero_desc = Gtk.Label(
            label=_(
                "Linux offers several complementary ecosystems beyond your distribution's default package manager. "
                "When you download a package built for another distro, having tools like Flatpak, Snapd, Distrobox, "
                "Toolbx, Alien, or PackageKit ready allows wropasi to guide you to a working solution immediately.\n\n"
                "Use the buttons below to download and install these tools through PackageKit (with automatic fallback "
                "to your graphical software center or terminal if PackageKit is not currently running)."
            ),
            xalign=0,
            wrap=True,
        )
        hero_desc.add_css_class("detail-text")
        hero.append(hero_title)
        hero.append(hero_desc)

        if missing_pk_tools:
            install_all_btn = Gtk.Button(
                label=_("Install Missing Tools via PackageKit ({count})").format(
                    count=len(missing_pk_tools)
                ),
                halign=Gtk.Align.START,
            )
            install_all_btn.add_css_class("suggested-action")
            install_all_btn.add_css_class("pill")
            install_all_btn.connect(
                "clicked",
                lambda *_: self._install_packages_via_packagekit(
                    [t["pkg_name"] for t in missing_pk_tools],
                    _("Install Companion Tools"),
                ),
            )
            hero.append(install_all_btn)
        else:
            all_ok = Gtk.Label(
                label=_("All recommended PackageKit companion tools are already installed on your system."),
                xalign=0,
                wrap=True,
            )
            all_ok.add_css_class("badge-ok")
            hero.append(all_ok)

        box.append(hero)

        tools_group = Adw.PreferencesGroup(
            title=_("Available Tools"),
            description=_(
                "Each entry explains what the tool does, why it matters for cross-distro package compatibility, "
                "and lets you install it directly with PackageKit."
            ),
        )

        for tool in tools:
            exp_row = Adw.ExpanderRow(
                title=tool["name"],
                subtitle=_("Package: {pkg}").format(pkg=tool["pkg_name"]),
            )
            exp_row.add_prefix(Gtk.Image.new_from_icon_name(tool["icon_name"]))

            if tool["installed"]:
                exp_row.add_suffix(self._make_badge(_("Installed"), "badge-ok"))
            else:
                btn_label = _("Install") if tool["install_via_pk"] else _("Install (Flatpak)")
                btn = Gtk.Button(label=btn_label, valign=Gtk.Align.CENTER)
                btn.add_css_class("suggested-action")
                if tool["install_via_pk"]:
                    btn.connect(
                        "clicked",
                        lambda _b, t=tool: self._install_packages_via_packagekit(
                            [t["pkg_name"]],
                            _("Install {name}").format(name=t["name"]),
                        ),
                    )
                else:
                    btn.connect(
                        "clicked",
                        lambda _b, t=tool: self._run_command_or_copy(
                            t["install_cmd"],
                            _("Install {name}").format(name=t["name"]),
                            _(
                                "Gear Lever is installed from Flathub via Flatpak. "
                                "Run this command in your terminal to install it:"
                            ),
                        ),
                    )
                exp_row.add_suffix(btn)

            detail_box = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=8,
                margin_top=10,
                margin_bottom=12,
                margin_start=16,
                margin_end=16,
            )
            detail_lbl = Gtk.Label(
                label=descs.get(tool["id"], ""),
                xalign=0,
                wrap=True,
                selectable=True,
            )
            detail_lbl.add_css_class("detail-text")
            detail_box.append(detail_lbl)

            cmd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            cmd_lbl = Gtk.Label(
                label=tool["install_cmd"],
                xalign=0,
                hexpand=True,
                selectable=True,
                wrap=True,
            )
            cmd_lbl.add_css_class("monospace")
            cmd_lbl.add_css_class("dim-label")
            copy_btn = Gtk.Button(
                icon_name="edit-copy-symbolic",
                tooltip_text=_("Copy terminal command"),
                valign=Gtk.Align.CENTER,
            )
            copy_btn.add_css_class("flat")
            copy_btn.connect(
                "clicked",
                lambda _b, cmd=tool["install_cmd"]: self._copy_text(cmd),
            )
            cmd_row.append(cmd_lbl)
            cmd_row.append(copy_btn)
            detail_box.append(cmd_row)

            exp_row.add_row(detail_box)
            tools_group.add(exp_row)

        box.append(tools_group)
        return self._wrap_page(box)

    # ------------------------------------------------------------------
    # Page 3: Settings
    # ------------------------------------------------------------------
    def _build_settings_page(self) -> Gtk.ScrolledWindow:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

        search_group = Adw.PreferencesGroup(
            title=_("Package Compatibility Dialog"),
            description=_(
                "Control automatic checks and details shown when you open a package file."
            ),
        )
        repo_search_row = Adw.SwitchRow(
            title=_("Automatically search local repositories"),
            subtitle=_(
                "When opening an incompatible package, check your distribution's local repository cache "
                "(3-second timeout, no network refresh) and offer direct installation if an exact match exists."
            ),
            active=bool(self.settings.get("auto_repo_search", True)),
        )
        repo_search_row.set_subtitle_lines(4)
        repo_search_row.connect("notify::active", self._on_auto_repo_search_changed)
        search_group.add(repo_search_row)

        timeout_row = Adw.SpinRow.new_with_range(1, 10, 1)
        timeout_row.set_title(_("Local repository search timeout"))
        timeout_row.set_subtitle(
            _("Maximum time (in seconds) to wait for local repository cache lookup before falling back.")
        )
        timeout_row.set_value(float(self.settings.get("repo_search_timeout", 3)))
        timeout_row.set_sensitive(bool(self.settings.get("auto_repo_search", True)))
        timeout_row.connect("notify::value", self._on_repo_timeout_changed)
        self._timeout_row = timeout_row
        search_group.add(timeout_row)

        silent_row = Adw.SwitchRow(
            title=_("Silent compatible mode"),
            subtitle=_(
                "When opening a package that matches your system, skip the confirmation dialog and hand it "
                "straight to your software center or PackageKit."
            ),
            active=bool(self.settings.get("silent_compatible_mode", False)),
        )
        silent_row.set_subtitle_lines(3)
        silent_row.connect("notify::active", self._on_silent_compatible_changed)
        search_group.add(silent_row)

        chips_row = Adw.SwitchRow(
            title=_("Show package details chips"),
            subtitle=_(
                "Display compact badges for file extension, CPU architecture, file size, and detected "
                "package manager under the dialog message."
            ),
            active=bool(self.settings.get("show_context_chips", True)),
        )
        chips_row.set_subtitle_lines(3)
        chips_row.connect("notify::active", self._on_context_chips_changed)
        search_group.add(chips_row)
        box.append(search_group)

        search_prefs_group = Adw.PreferencesGroup(
            title=_("Search & Alternatives"),
            description=_(
                "Customize which store appears first and which search engine is used for manual lookups."
            ),
        )
        store_ids = ["flatpak", "snap"]
        store_model = Gtk.StringList.new([_("Flathub (Flatpak) first"), _("Snap Store first")])
        store_row = Adw.ComboRow(
            title=_("Preferred alternative store"),
            subtitle=_("Determines the order of Flathub and Snap Store actions when both are installed."),
            model=store_model,
        )
        current_store = self.settings.get("store_priority", "flatpak")
        store_row.set_selected(store_ids.index(current_store) if current_store in store_ids else 0)
        store_row.connect("notify::selected", self._on_store_priority_changed)
        search_prefs_group.add(store_row)

        engine_ids = ["duckduckgo", "startpage", "brave", "google"]
        engine_model = Gtk.StringList.new(["DuckDuckGo", "Startpage", "Brave Search", "Google"])
        engine_row = Adw.ComboRow(
            title=_("Default web search engine"),
            subtitle=_("Used when clicking 'Search the Web Manually' in a package dialog."),
            model=engine_model,
        )
        current_engine = self.settings.get("search_engine", "duckduckgo")
        engine_row.set_selected(engine_ids.index(current_engine) if current_engine in engine_ids else 0)
        engine_row.connect("notify::selected", self._on_search_engine_changed)
        search_prefs_group.add(engine_row)
        box.append(search_prefs_group)

        tone_group = Adw.PreferencesGroup(
            title=_("Tone & Style"),
            description=_(
                "Choose how wropasi speaks to you when reporting compatible or incompatible packages."
            ),
        )
        serious_row = Adw.SwitchRow(
            title=_("Serious mode"),
            subtitle=_(
                "Replace playful and sarcastic headlines (like 'Wrong Package, Silly!') with plain, "
                "straightforward status messages."
            ),
            active=bool(self.settings.get("serious_mode", False)),
        )
        serious_row.set_subtitle_lines(3)
        serious_row.connect("notify::active", self._on_serious_mode_changed)
        tone_group.add(serious_row)
        box.append(tone_group)

        adv_group = Adw.PreferencesGroup(
            title=_("Advanced Options"),
            description=_(
                "Power-user controls for risky or experimental package actions."
            ),
        )
        alien_row = Adw.SwitchRow(
            title=_("Suggest Alien package conversion"),
            subtitle=_(
                "Show the optional 'Convert with alien' action when opening .deb or .rpm packages on "
                "the opposite family (requires alien to be installed)."
            ),
            active=bool(self.settings.get("allow_alien_suggestions", True)),
        )
        alien_row.set_subtitle_lines(3)
        alien_row.connect("notify::active", self._on_alien_suggestions_changed)
        adv_group.add(alien_row)

        term_row = Adw.EntryRow(
            title=_("Preferred terminal emulator (empty = Auto)"),
        )
        term_row.set_text(str(self.settings.get("preferred_terminal", "") or ""))
        term_row.connect("changed", self._on_preferred_terminal_changed)
        adv_group.add(term_row)

        log_row = Adw.SwitchRow(
            title=_("Save diagnostic logs"),
            subtitle=_("Write timestamped analysis and action events to {path}.").format(
                path=get_log_path()
            ),
            active=bool(self.settings.get("enable_logging", False)),
        )
        log_row.set_subtitle_lines(3)
        log_row.connect("notify::active", self._on_logging_changed)
        adv_group.add(log_row)

        log_actions_row = Adw.ActionRow(
            title=_("Log file"),
            subtitle=str(get_log_path()),
        )
        open_log_btn = Gtk.Button(
            label=_("Open"),
            valign=Gtk.Align.CENTER,
            sensitive=get_log_path().is_file(),
        )
        open_log_btn.connect("clicked", lambda *_: self._open_log_file())
        log_actions_row.add_suffix(open_log_btn)

        clear_log_btn = Gtk.Button(
            label=_("Clear"),
            valign=Gtk.Align.CENTER,
            sensitive=get_log_path().is_file(),
        )
        clear_log_btn.add_css_class("destructive-action")
        clear_log_btn.connect("clicked", lambda *_: self._on_clear_log_file())
        log_actions_row.add_suffix(clear_log_btn)
        adv_group.add(log_actions_row)
        box.append(adv_group)

        # UI Test Scenarios group
        test_group = Adw.PreferencesGroup(
            title=_("Test Scenarios"),
            description=_(
                "Preview package dialogs for different formats and compatibility states "
                "without installing or modifying real packages."
            ),
        )
        test_expander = Adw.ExpanderRow(
            title=_("Launch UI Test Dialogs"),
            subtitle=_("Select a scenario to open a simulated wropasi dialog window."),
        )
        test_expander.add_prefix(Gtk.Image.new_from_icon_name("applications-engineering-symbolic"))

        from .app import _TEST_SCENARIOS

        for sid, (_fpath, sinfo) in _TEST_SCENARIOS.items():
            pm = sinfo.get("native_pm") or "none"
            s_row = Adw.ActionRow(
                title=sid,
                subtitle=_("Simulated PM: {pm}").format(pm=PM_DISPLAY.get(pm, pm)),
            )
            run_btn = Gtk.Button(
                label=_("Preview"),
                valign=Gtk.Align.CENTER,
            )
            run_btn.connect("clicked", lambda _b, s=sid: self._launch_test_scenario(s))
            s_row.add_suffix(run_btn)
            test_expander.add_row(s_row)

        test_group.add(test_expander)
        box.append(test_group)

        # Desktop / MIME integration status
        diag = diagnose_mime_integration()
        assoc_total = len(diag["associations"])
        assoc_ok = sum(1 for a in diag["associations"].values() if a["is_wropasi"])

        integ_group = Adw.PreferencesGroup(
            title=_("Desktop & MIME Type Integration"),
            description=_(
                "wropasi registers custom MIME types and default handlers so double-clicking .deb, .rpm, "
                ".flatpak, .snap, .AppImage, .pkg.tar.*, PKGBUILD, .pisi, .eopkg, .xbps, and .apk files "
                "in your file manager opens wropasi automatically."
            ),
        )

        status_row = Adw.ActionRow(
            title=_("Registered Package Associations"),
            subtitle=_(
                "{ok} of {total} supported MIME types currently point to wropasi. "
                "Desktop entry: {desktop}. MIME database XML: {mime}."
            ).format(
                ok=assoc_ok,
                total=assoc_total,
                desktop=_("installed") if diag["desktop_file_installed"] else _("missing"),
                mime=_("installed") if diag["mime_xml_installed"] else _("missing"),
            ),
        )
        status_row.set_subtitle_lines(4)
        repair_btn = Gtk.Button(
            label=_("Register / Repair"),
            valign=Gtk.Align.CENTER,
        )
        repair_btn.connect("clicked", self._on_repair_integration)
        status_row.add_suffix(repair_btn)
        integ_group.add(status_row)
        box.append(integ_group)

        # Trusted AppImages
        trusted_count = count_trusted_appimages()
        trust_group = Adw.PreferencesGroup(
            title=_("Trusted AppImage Files"),
            description=_(
                "When you choose 'Remember my choice' for an AppImage, wropasi stores both its path and "
                "its SHA-256 checksum. If the file is ever modified or replaced, trust is automatically revoked "
                "for your security."
            ),
        )
        trust_row = Adw.ActionRow(
            title=_("Remembered AppImages"),
            subtitle=_("Currently trusting {count} AppImage file(s).").format(count=trusted_count),
        )
        clear_btn = Gtk.Button(
            label=_("Clear List"),
            valign=Gtk.Align.CENTER,
            sensitive=trusted_count > 0,
        )
        clear_btn.add_css_class("destructive-action")
        clear_btn.connect("clicked", self._on_clear_trusted_appimages)
        trust_row.add_suffix(clear_btn)
        trust_group.add(trust_row)
        box.append(trust_group)

        return self._wrap_page(box)

    def _on_auto_repo_search_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["auto_repo_search"] = enabled
        save_settings(self.settings)
        if hasattr(self, "_timeout_row") and self._timeout_row is not None:
            self._timeout_row.set_sensitive(enabled)
        self._show_toast(
            _("Automatic local repo search enabled")
            if enabled
            else _("Automatic local repo search disabled")
        )

    def _on_context_chips_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["show_context_chips"] = enabled
        save_settings(self.settings)
        self._show_toast(
            _("Package details chips shown")
            if enabled
            else _("Package details chips hidden")
        )

    def _on_serious_mode_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["serious_mode"] = enabled
        save_settings(self.settings)
        self._show_toast(
            _("Serious mode enabled")
            if enabled
            else _("Playful mode restored")
        )

    def _on_alien_suggestions_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["allow_alien_suggestions"] = enabled
        save_settings(self.settings)
        self._show_toast(
            _("Alien conversion suggestions enabled")
            if enabled
            else _("Alien conversion suggestions hidden")
        )

    def _on_repo_timeout_changed(self, row: Adw.SpinRow, _pspec) -> None:
        val = int(round(row.get_value()))
        self.settings["repo_search_timeout"] = val
        save_settings(self.settings)

    def _on_silent_compatible_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["silent_compatible_mode"] = enabled
        save_settings(self.settings)
        self._show_toast(
            _("Silent compatible mode enabled")
            if enabled
            else _("Silent compatible mode disabled")
        )

    def _on_store_priority_changed(self, row: Adw.ComboRow, _pspec) -> None:
        store_ids = ["flatpak", "snap"]
        idx = int(row.get_selected())
        if 0 <= idx < len(store_ids):
            self.settings["store_priority"] = store_ids[idx]
            save_settings(self.settings)

    def _on_search_engine_changed(self, row: Adw.ComboRow, _pspec) -> None:
        engine_ids = ["duckduckgo", "startpage", "brave", "google"]
        idx = int(row.get_selected())
        if 0 <= idx < len(engine_ids):
            self.settings["search_engine"] = engine_ids[idx]
            save_settings(self.settings)

    def _on_preferred_terminal_changed(self, row: Adw.EntryRow) -> None:
        self.settings["preferred_terminal"] = row.get_text().strip()
        save_settings(self.settings)

    def _on_logging_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        enabled = bool(row.get_active())
        self.settings["enable_logging"] = enabled
        save_settings(self.settings)
        if enabled:
            write_log("Logging enabled from Settings", force=True)
        self._show_toast(
            _("Diagnostic logging enabled") if enabled else _("Diagnostic logging disabled")
        )
        self._refresh_pages()

    def _open_log_file(self) -> None:
        path = get_log_path()
        if not path.is_file():
            self._show_toast(_("No log file found yet"))
            return
        try:
            subprocess.Popen(["xdg-open", str(path)], start_new_session=True)
        except OSError:
            self._show_toast(_("Could not open log file"))

    def _on_clear_log_file(self) -> None:
        clear_log_file()
        self._refresh_pages()
        self._show_toast(_("Log file cleared"))

    def _launch_test_scenario(self, scenario_id: str) -> None:
        try:
            subprocess.Popen(
                [sys.executable, "-m", "wropasi", "--test", scenario_id],
                start_new_session=True,
                env={**os.environ, "PYTHONPATH": str(os.path.dirname(os.path.dirname(__file__)))},
            )
        except OSError as exc:
            self._show_toast(_("Failed to launch test scenario: {err}").format(err=exc))

    def _on_repair_integration(self, btn) -> None:
        btn.set_sensitive(False)

        def worker() -> None:
            try:
                desktop_install()
                error: Exception | None = None
            except Exception as exc:
                error = exc

            def finish() -> bool:
                btn.set_sensitive(True)
                if error is None:
                    self._refresh_pages()
                    self._show_toast(_("Desktop and MIME integration updated"))
                else:
                    self._show_toast(_("Integration update failed: {err}").format(err=error))
                return GLib.SOURCE_REMOVE

            GLib.idle_add(finish)

        threading.Thread(target=worker, daemon=True).start()

    def _on_clear_trusted_appimages(self, _btn) -> None:
        removed = clear_trusted_appimages()
        self._refresh_pages()
        self._show_toast(
            _("Cleared {count} trusted AppImage entry/entries").format(count=removed)
        )

    # ------------------------------------------------------------------
    # Page 4: About
    # ------------------------------------------------------------------
    def _build_about_page(self) -> Gtk.ScrolledWindow:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

        hero = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            halign=Gtk.Align.FILL,
        )
        hero.add_css_class("hero-card")

        icon = Gtk.Image.new_from_icon_name(APP_ID)
        icon.set_pixel_size(96)
        icon.set_halign(Gtk.Align.CENTER)
        hero.append(icon)

        title = Gtk.Label(label="wropasi — Wrong Package Silly!", wrap=True, justify=Gtk.Justification.CENTER)
        title.add_css_class("title-2")
        hero.append(title)

        version_lbl = Gtk.Label(
            label=_("Version {ver} • GPL-3.0 License").format(ver=APP_VERSION),
            justify=Gtk.Justification.CENTER,
        )
        version_lbl.add_css_class("dim-label")
        hero.append(version_lbl)

        desc = Gtk.Label(
            label=_(
                "wropasi solves one of the most confusing UX problems for modern Linux desktops: "
                "accidentally downloading a package built for a different distribution. Instead of silently "
                "opening an archive manager or a generic 'Open With' chooser, wropasi explains clearly what "
                "went wrong and guides you toward a real, working way to get the software you want."
            ),
            wrap=True,
            justify=Gtk.Justification.CENTER,
        )
        desc.add_css_class("detail-text")
        hero.append(desc)
        box.append(hero)

        philosophy_group = Adw.PreferencesGroup(
            title=_("How wropasi Works"),
        )
        step1 = Adw.ActionRow(
            title=_("1. Inform the User"),
            subtitle=_(
                "First, wropasi identifies the package format and checks both your native package manager "
                "and CPU architecture. If the file is incompatible, it explains the mismatch clearly with "
                "friendly language and visual indicators so you immediately understand why it cannot be installed directly."
            ),
            use_markup=False,
        )
        step1.set_subtitle_lines(5)
        step1.add_prefix(Gtk.Image.new_from_icon_name("dialog-information-symbolic"))
        philosophy_group.add(step1)

        step2 = Adw.ActionRow(
            title=_("2. Guide the User"),
            subtitle=_(
                "Next, instead of leaving you stranded, wropasi offers tailored next steps: searching Flathub "
                "or Snap Store, running compatible packages via PackageKit or your software center, converting "
                ".deb/.rpm files with alien when appropriate, safely launching AppImages (or Gear Lever), "
                "and searching the web for a matching installer."
            ),
            use_markup=False,
        )
        step2.set_subtitle_lines(5)
        step2.add_prefix(Gtk.Image.new_from_icon_name("compass-symbolic"))
        philosophy_group.add(step2)
        box.append(philosophy_group)

        links_group = Adw.PreferencesGroup(title=_("Project & Links"))
        repo_row = Adw.ActionRow(
            title=_("GitHub Repository"),
            subtitle="https://github.com/Reend21/wropasi",
            activatable=True,
        )
        repo_row.add_suffix(Gtk.Image.new_from_icon_name("external-link-symbolic"))
        repo_row.connect(
            "activated",
            lambda *_: self._open_url("https://github.com/Reend21/wropasi"),
        )
        links_group.add(repo_row)

        issues_row = Adw.ActionRow(
            title=_("Report a Bug or Suggest a Feature"),
            subtitle="https://github.com/Reend21/wropasi/issues",
            activatable=True,
        )
        issues_row.add_suffix(Gtk.Image.new_from_icon_name("external-link-symbolic"))
        issues_row.connect(
            "activated",
            lambda *_: self._open_url("https://github.com/Reend21/wropasi/issues"),
        )
        links_group.add(issues_row)

        credits_row = Adw.ActionRow(
            title=_("License & Full Credits"),
            subtitle=_("Open the standard Adwaita About dialog with version, license, and project details."),
            activatable=True,
        )
        credits_row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        credits_row.connect("activated", lambda *_: self._show_about_dialog())
        links_group.add(credits_row)
        box.append(links_group)

        return self._wrap_page(box)

    def _show_about_dialog(self) -> None:
        dlg = Adw.AboutDialog(
            application_name="wropasi",
            application_icon=APP_ID,
            version=APP_VERSION,
            developer_name="Reend (Akın Birdal)",
            website="https://github.com/Reend21/wropasi",
            issue_url="https://github.com/Reend21/wropasi/issues",
            license_type=Gtk.License.GPL_3_0,
            comments=_(
                "Wrong Package Silly! Solves a UX problem about package management "
                "on modern Linux distributions."
            ),
        )
        dlg.present(self)

    # ------------------------------------------------------------------
    # PackageKit & command execution helpers
    # ------------------------------------------------------------------
    def _install_packages_via_packagekit(self, pkg_names: list[str], heading: str) -> None:
        if not pkg_names:
            return
        fallback_cmd = " && ".join(
            get_native_install_cmd(pkg, system_info=self.system_info) for pkg in pkg_names
        )

        def fallback():
            if len(pkg_names) == 1:
                pkg = pkg_names[0]
                stores = [
                    ("gnome-software", ["gnome-software", f"--search={pkg}"]),
                    ("plasma-discover", ["plasma-discover", "--mode", "search", pkg]),
                    ("io.elementary.appcenter", ["io.elementary.appcenter", "--search", pkg]),
                    ("pamac-manager", ["pamac-manager", "--search", pkg]),
                ]
                for binary, args in stores:
                    if shutil.which(binary):
                        try:
                            subprocess.Popen(args, start_new_session=True)
                            self._show_toast(_("Opened software center for {pkg}").format(pkg=pkg))
                            return
                        except OSError:
                            continue

            self._run_command_or_copy(
                fallback_cmd,
                heading,
                _(
                    "PackageKit session bus did not respond. You can install the selected package(s) "
                    "using this command in your terminal:"
                ),
            )

        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            fallback()
            return

        def on_done(conn, result):
            try:
                conn.call_finish(result)
                self._show_toast(_("PackageKit installation request sent"))
            except GLib.Error as err:
                msg = (err.message or "").lower()
                if "cancelled" in msg or "canceled" in msg or "dismissed" in msg:
                    return
                fallback()

        bus.call(
            "org.freedesktop.PackageKit",
            "/org/freedesktop/PackageKit",
            "org.freedesktop.PackageKit.Modify",
            "InstallPackageNames",
            GLib.Variant("(uass)", (0, pkg_names, "show-confirm-install,hide-finished")),
            None,
            Gio.DBusCallFlags.NONE,
            120000,
            None,
            on_done,
        )

    def _run_command_or_copy(self, command: str, heading: str, body_text: str) -> None:
        preferred = str(self.settings.get("preferred_terminal", "") or "")
        if launch_in_terminal(
            command,
            _("Press Enter to close..."),
            preferred_terminal=preferred,
        ):
            return

        esc_body = GLib.markup_escape_text(body_text, -1)
        esc_cmd = GLib.markup_escape_text(command, -1)
        dlg = Adw.AlertDialog(
            heading=heading,
            body=f"{esc_body}\n\n<b>{esc_cmd}</b>",
        )
        dlg.set_body_use_markup(True)
        dlg.add_response("copy", _("Copy Command"))
        dlg.add_response("ok", _("OK"))
        dlg.set_response_appearance("copy", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda _d, r: self._copy_text(command) if r == "copy" else None)
        dlg.present(self)

    def _copy_text(self, text: str) -> None:
        display = Gdk.Display.get_default()
        if display:
            display.get_clipboard().set(text)
            self._show_toast(_("Copied to clipboard"))

    @staticmethod
    def _open_url(url: str) -> None:
        try:
            subprocess.Popen(["xdg-open", url], start_new_session=True)
        except OSError:
            pass

    def _quit_app(self) -> None:
        if self._on_quit_requested:
            self._on_quit_requested()
        else:
            app = self.get_application()
            if app:
                app.quit()
