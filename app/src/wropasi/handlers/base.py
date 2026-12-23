# Base classes and data structures for package format handlers.

from __future__ import annotations

import html
import os
import platform
import re
import shlex
import urllib.parse
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from ..i18n import _
from ..system import PM_DISPLAY, get_native_search_cmd, is_arch_compatible, is_package_installed


def escape_markup(text: str) -> str:
    """Escape dynamic text for safe interpolation inside Pango markup templates."""
    return html.escape(text, quote=False)


# Status information displayed to the user (icon + CSS class + title + body)
@dataclass
class StatusInfo:
    icon_name: str
    css_class: str   # "success", "warning", "error"
    title: str
    body: str
    alt_icon_names: tuple[str, ...] = ()
    fallback_icon_path: str = ""
    badge_icon_name: str = ""


# A single action presented to the user
# Action types:
# "url"                 – Open payload URL with xdg-open.
# "command"             – Show a dialog with the command to copy/run.
# "packagekit_file"     – Try to open file with PackageKit or App Center; fallback to command dialog.
# "packagekit_install"  – Try to install package name via PackageKit or App Center; fallback to command dialog.
# "alien"               – Show alien package conversion dialog.
@dataclass
class Action:
    title: str
    subtitle: str
    icon_name: str
    action_type: str
    payload: str = ""
    dialog_heading: str = ""
    dialog_body: str = ""
    fallback_command: str = ""
    danger: bool = False   # marks action as risky / not recommended
    matched_arch: str = "" # set on arch-mismatch repo searches


# Analysis result of a format handler
@dataclass
class FormatResult:
    status: StatusInfo
    actions: list[Action] = field(default_factory=list)
    close_label: str = ""
    close_suggested: bool = False
    pkg_arch: str | None = None


_REVERSE_DNS_RE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+){2,}$", re.I)
_REVERSE_DNS_TLDS = frozenset({
    "com", "org", "net", "io", "dev", "app", "me", "co", "de", "fr", "uk", "ru",
    "jp", "nl", "ch", "se", "no", "fi", "it", "es", "pl", "be", "at", "eu", "info",
    "edu", "gov", "xyz", "tv", "cc", "im", "sh", "page", "site", "tech", "online",
})
_TRAILING_HASH_RE = re.compile(r"[-._](?:[0-9a-f]{7,40}|git[0-9a-f]*|r\d+)$", re.I)
_TRAILING_PLATFORM_RE = re.compile(
    r"[-._](?:linux|gnu|desktop|portable|appimage|bin|release|stable|nightly|beta|alpha|setup|installer)$",
    re.I,
)


def prettify_package_name(raw_name: str) -> str:
    """Return a clean human-readable display name for a package dialog.

    For reverse-DNS identifiers (e.g. ``com.spotify.Client`` or
    ``io.github.wropasi.App``), drops the leading TLD, replaces dots with
    spaces, and capitalizes each word while preserving intentional casing
    like ``VSCodium`` or ``VLC``. Also strips trailing random hex/build hashes.
    """
    text = (raw_name or "").strip()
    if not text:
        return text

    def _cap(word: str) -> str:
        # Preserve mixed-case / uppercase tokens like VSCodium, VLC, AppImage
        if word.islower():
            return word[0].upper() + word[1:]
        return word

    # Reverse-DNS identifiers: com.spotify.Client -> Spotify Client
    if _REVERSE_DNS_RE.match(text):
        segments = text.split(".")
        if segments[0].lower() in _REVERSE_DNS_TLDS and len(segments) > 1:
            segments = segments[1:]
        words: list[str] = []
        for seg in segments:
            words.extend(p for p in re.split(r"[-_]+", seg) if p)
        if words:
            return " ".join(_cap(w) for w in words)

    # Strip repeated trailing random hashes / build tags / platform markers
    for _ in range(3):
        cleaned = _TRAILING_HASH_RE.sub("", text)
        cleaned = _TRAILING_PLATFORM_RE.sub("", cleaned)
        if cleaned == text or not cleaned:
            break
        text = cleaned

    # Replace underscores / hyphens with spaces for cleaner display
    parts = [p for p in re.split(r"[-_]+", text) if p]
    if not parts:
        return raw_name.strip()

    return " ".join(_cap(p) for p in parts)


def clean_package_name(filepath: str, *, split_underscore: bool = False) -> str:
    """Extract a clean package/app name from a package filename."""
    base = os.path.basename(filepath)
    name, _ = os.path.splitext(base)
    cleaned = re.sub(
        r"[-._](x86_64|amd64|aarch64|arm64|armv7hl|armv7h|armhf|i[3-6]86|noarch|all|any|ppc64le|ppc64el|s390x|riscv64|x64)$",
        "",
        name,
        flags=re.I,
    )
    if split_underscore and "_" in cleaned:
        return cleaned.split("_", 1)[0] or base
    parts = re.split(r"-(?=\d)", cleaned)
    return parts[0] or base


def build_store_search_actions(
    name: str,
    native_pm: str | None,
    system_info: dict,
    *,
    include_repo_search: bool = True,
    include_flatpak: bool = True,
    include_snap: bool = True,
    search_arch: str | None = None,
    matched_arch: str = "",
) -> list[Action]:
    """Build standard local repo search, Flathub, Snap Store, and web search actions."""
    actions: list[Action] = []

    if include_repo_search and native_pm:
        actions.append(
            Action(
                title=_("Search in System Repositories"),
                subtitle=_("Look up this package in your distribution's local repositories"),
                icon_name="system-search-symbolic",
                action_type="repo_search",
                payload=name,
                fallback_command=get_native_search_cmd(name, system_info=system_info),
                matched_arch=matched_arch,
            )
        )

    if include_flatpak and system_info.get("has_flatpak"):
        actions.append(
            Action(
                title=_("Search on Flathub"),
                subtitle=_("Check the universal sandbox emporium for this app"),
                icon_name="edit-find-symbolic",
                action_type="url",
                payload=f"https://flathub.org/apps/search?q={urllib.parse.quote(name)}",
            )
        )

    if include_snap and system_info.get("has_snap"):
        actions.append(
            Action(
                title=_("Search on Snap Store"),
                subtitle=_("Search Canonical's walled-ish garden for this app"),
                icon_name="edit-find-symbolic",
                action_type="url",
                payload=f"https://snapcraft.io/search?q={urllib.parse.quote(name)}",
            )
        )

    query_parts = [name]
    if search_arch:
        query_parts.append(search_arch)
    query_parts.append(native_pm or "linux")
    query_parts.append("download")

    actions.append(
        Action(
            title=_("Search the Web Manually"),
            subtitle=_("Hunt for a compatible installer across the wild internet"),
            icon_name="web-browser-symbolic",
            action_type="url",
            payload=(
                "https://duckduckgo.com/?q="
                + urllib.parse.quote(" ".join(query_parts))
            ),
        )
    )

    return actions


# Abstract base class that all format handlers must implement
class BaseFormatHandler(ABC):
    mime_types: tuple[str, ...] = ()
    display_name: str = ""
    required_pm: str | None = None
    # When analyze() rejects a file, hand it to the user's normal archive
    # manager instead of silently exiting.
    archive_fallback: bool = False

    # Extract the application / package name from a filepath
    @abstractmethod
    def extract_name(self, filepath: str) -> str:
        ...

    # Analyze the package file in the context of the user's system
    @abstractmethod
    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        ...


_ARCH_TOKEN_RE = re.compile(
    r"(?:^|[._-])("
    r"x86_64|amd64|x64|aarch64|arm64|"
    r"armv7hl|armv7h|armv7l|armhf|"
    r"i[3-6]86|noarch|all|any|"
    r"ppc64le|ppc64el|s390x|riscv64"
    r")(?:\.[a-z0-9.]+)?$",
    re.I,
)


# Base handler for packages tied to a native package manager (deb, rpm, etc.)
class NativeFormatHandler(BaseFormatHandler):
    compatible_pms: tuple[str, ...] = ()
    split_underscore_name: bool = False

    def is_compatible(self, native_pm: str | None) -> bool:
        if not native_pm:
            return False
        if self.compatible_pms:
            return native_pm in self.compatible_pms
        return native_pm == self.required_pm

    def extract_name(self, filepath: str) -> str:
        return clean_package_name(
            filepath, split_underscore=self.split_underscore_name
        )

    def extract_arch(self, filepath: str) -> str | None:
        """Extract target CPU architecture from the package filename."""
        base = os.path.basename(filepath)
        match = _ARCH_TOKEN_RE.search(base)
        return match.group(1) if match else None

    def _extract_meta(self, filepath: str) -> tuple[str | None, str | None]:
        """Optional hook for subclasses to read (name, arch) in a single pass."""
        return None, None

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        meta_name, meta_arch = self._extract_meta(filepath)
        name = meta_name or self.extract_name(filepath)
        pkg_arch = meta_arch or self.extract_arch(filepath)
        sys_arch = system_info.get("arch") or platform.machine()
        arch_ok = is_arch_compatible(pkg_arch, sys_arch)
        native_pm = system_info.get("native_pm")

        if self.is_compatible(native_pm):
            if not arch_ok and pkg_arch:
                return self._build_arch_mismatch(
                    name, pkg_arch, sys_arch, native_pm, system_info
                )
            return self._build_compatible(
                name, filepath, native_pm, system_info, pkg_arch=pkg_arch
            )

        return self._build_incompatible(
            name,
            filepath,
            native_pm,
            system_info,
            pkg_arch=pkg_arch,
            sys_arch=sys_arch,
            arch_ok=arch_ok,
        )

    def _build_compatible(
        self,
        name: str,
        filepath: str,
        native_pm: str | None,
        system_info: dict,
        *,
        pkg_arch: str | None = None,
    ) -> FormatResult:
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        if native_pm in ("dpkg", "apt"):
            fallback_cmd = f"sudo apt install {q_path}"
        elif native_pm == "dnf":
            fallback_cmd = f"sudo dnf install {q_path}"
        elif native_pm == "zypper":
            fallback_cmd = f"sudo zypper install {q_path}"
        elif native_pm == "rpm":
            fallback_cmd = f"sudo rpm -i {q_path}"
        elif native_pm == "pacman":
            fallback_cmd = f"sudo pacman -U {q_path}"
        elif native_pm in ("pisi", "eopkg"):
            fallback_cmd = f"sudo {native_pm} it {q_path}"
        elif native_pm == "xbps":
            repo_dir = shlex.quote(os.path.dirname(abs_path))
            fallback_cmd = f"sudo xbps-install -R {repo_dir} {shlex.quote(name)}"
        elif native_pm == "apk":
            fallback_cmd = f"sudo apk add --allow-untrusted {q_path}"
        else:
            fallback_cmd = f"pkcon install-local {q_path}"

        actions: list[Action] = [
            Action(
                title=_("Open with Software Center"),
                subtitle=_("Hand the file over to your GUI software center or PackageKit"),
                icon_name="system-software-install-symbolic",
                action_type="packagekit_file",
                payload=abs_path,
                dialog_heading=_("Software Center Vanished"),
                dialog_body=_(
                    "Neither PackageKit session bus nor any graphical software store wanted to talk to us.\n"
                    "You can still install the package yourself via terminal:"
                ),
                fallback_command=fallback_cmd,
            ),
            Action(
                title=_("Install via Terminal"),
                subtitle=fallback_cmd,
                icon_name="utilities-terminal-symbolic",
                action_type="command",
                payload=fallback_cmd,
                dialog_heading=_("Terminal Installation"),
                dialog_body=_("Run this command in your terminal to install the package:"),
            ),
        ]

        already_installed = is_package_installed(name, system_info=system_info)
        body = _(
            "<b>{name}</b> is completely compatible with your system. "
            "Go ahead and install it before you change your mind."
        ).format(name=escape_markup(prettify_package_name(name)))
        if already_installed:
            body += "\n\n" + _(
                "Note: <b>{name}</b> appears to already be installed on your system. "
                "Installing it again may reinstall or update the existing package."
            ).format(name=escape_markup(prettify_package_name(name)))

        return FormatResult(
            status=StatusInfo(
                "dialog-information-symbolic" if already_installed else "emblem-ok-symbolic",
                "warning" if already_installed else "success",
                _("Already Installed on Your System") if already_installed else _("Miracle! This package actually works on your system."),
                body,
            ),
            actions=actions,
            close_label=_("OK"),
            close_suggested=False,
            pkg_arch=pkg_arch,
        )

    def _build_alternative_actions(
        self,
        name: str,
        native_pm: str | None,
        system_info: dict,
        *,
        alien_filepath: str | None = None,
        search_arch: str | None = None,
        matched_arch: str = "",
    ) -> list[Action]:
        actions = build_store_search_actions(
            name,
            native_pm,
            system_info,
            search_arch=search_arch,
            matched_arch=matched_arch,
        )

        if alien_filepath is not None:
            ext = os.path.splitext(alien_filepath)[1].lower()
            can_alien = (
                system_info.get("has_alien")
                and ext in (".deb", ".rpm")
                and native_pm in ("dpkg", "apt", "rpm", "dnf", "zypper")
            )
            if can_alien:
                target_str = "DEB" if native_pm in ("dpkg", "apt") else "RPM"
                # Insert alien action right before the final manual web search
                actions.insert(
                    max(0, len(actions) - 1),
                    Action(
                        title=_("Convert with alien (Desperate times only)"),
                        subtitle=_(
                            "Mutate the package to {target} format (May work, may summon demons)"
                        ).format(target=target_str),
                        icon_name="emblem-important-symbolic",
                        action_type="alien",
                        payload=alien_filepath,
                        danger=True,
                    ),
                )

        return actions

    def _build_arch_mismatch(
        self,
        name: str,
        pkg_arch: str,
        sys_arch: str,
        native_pm: str | None,
        system_info: dict,
    ) -> FormatResult:
        actions = self._build_alternative_actions(
            name,
            native_pm,
            system_info,
            search_arch=sys_arch,
            matched_arch=sys_arch,
        )
        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Wrong Architecture!"),
                _(
                    "<b>{name}</b> is built for <b>{pkg_arch}</b>, while your device uses <b>{sys_arch}</b>.\n"
                    "Although the package format matches your system, it cannot run natively on this CPU architecture."
                ).format(
                    name=escape_markup(prettify_package_name(name)),
                    pkg_arch=escape_markup(pkg_arch),
                    sys_arch=escape_markup(sys_arch),
                ),
            ),
            actions=actions,
            close_label=_("OK"),
            pkg_arch=pkg_arch,
        )

    def _build_incompatible(
        self,
        name: str,
        filepath: str,
        native_pm: str | None,
        system_info: dict,
        *,
        pkg_arch: str | None = None,
        sys_arch: str | None = None,
        arch_ok: bool = True,
    ) -> FormatResult:
        native_str = PM_DISPLAY.get(native_pm, native_pm or _("unknown"))
        actions = self._build_alternative_actions(
            name,
            native_pm,
            system_info,
            alien_filepath=filepath if arch_ok else None,
        )

        body = _(
            "<b>{name}</b> is packaged as <b>{format}</b>, but your system speaks <b>{native}</b>.\n"
            "Trying to shove this into your system won't end well."
        ).format(
            name=escape_markup(prettify_package_name(name)),
            format=escape_markup(self.display_name),
            native=escape_markup(native_str),
        )
        if not arch_ok and pkg_arch and sys_arch:
            body += "\n" + _(
                "Also, this package is built for <b>{pkg_arch}</b>, whereas your device uses <b>{sys_arch}</b>."
            ).format(
                pkg_arch=escape_markup(pkg_arch),
                sys_arch=escape_markup(sys_arch),
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Wrong Package, Silly!"),
                body,
            ),
            actions=actions,
            close_label=_("OK"),
            pkg_arch=pkg_arch,
        )
