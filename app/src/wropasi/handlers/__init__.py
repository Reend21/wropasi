# Format handler registry.
#
# Handlers are selected by MIME type. Filename checks are only kept where a
# format has no reliable MIME type (PKGBUILD) or to reject formats that share
# a MIME type with a supported handler (udeb, source RPM).

from __future__ import annotations

import os
import re
import subprocess

from ..i18n import _, _resolve_domain_fallback
from .base import BaseFormatHandler, FormatResult, StatusInfo, Action, escape_markup  # noqa: F401
from .deb import DebHandler
from .rpm import RpmHandler
from .flatpak import FlatpakBundleHandler, FlatpakRefHandler
from .snap import SnapHandler
from .appimage import AppImageHandler
from .pacman import PkgTarHandler, PKGBUILDHandler
from .pisi import PisiHandler
from .xbps import XbpsHandler
from .eopkg import EopkgHandler
from .apk import AlpineApkHandler, is_android_apk
from .nix import NixHandler
from .desktop import DesktopEntryHandler
from .script import ShellScriptHandler
from .gentoo import GentooHandler
from .flatpakrepo import FlatpakRepoHandler
from .srcrpm import SrcRpmHandler
from .udeb import UdebHandler
from .appstream import AppStreamHandler
from .pgp import PgpKeyHandler
from .debsrc import DebSourceHandler

_HANDLERS: list[BaseFormatHandler] = [
    DebHandler(),
    RpmHandler(),
    FlatpakBundleHandler(),
    FlatpakRefHandler(),
    SnapHandler(),
    AppImageHandler(),
    PkgTarHandler(),
    PKGBUILDHandler(),
    PisiHandler(),
    XbpsHandler(),
    EopkgHandler(),
    AlpineApkHandler(),
    NixHandler(),
    DesktopEntryHandler(),
    ShellScriptHandler(),
    GentooHandler(),
    FlatpakRepoHandler(),
    SrcRpmHandler(),
    UdebHandler(),
    AppStreamHandler(),
    PgpKeyHandler(),
    DebSourceHandler(),
]

_PKGBUILD_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, PKGBUILDHandler)
)

_PKGTAR_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, PkgTarHandler)
)

_PISI_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, PisiHandler)
)

_XBPS_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, XbpsHandler)
)

_EOPKG_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, EopkgHandler)
)

_APK_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, AlpineApkHandler)
)

_NIX_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, NixHandler)
)

_DESKTOP_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, DesktopEntryHandler)
)

_SCRIPT_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, ShellScriptHandler)
)

_GENTOO_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, GentooHandler)
)

_FLATPAKREPO_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, FlatpakRepoHandler)
)

_SRCRPM_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, SrcRpmHandler)
)

_UDEB_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, UdebHandler)
)

_APPSTREAM_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, AppStreamHandler)
)

_PGP_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, PgpKeyHandler)
)

_DEBSRC_HANDLER = next(
    handler for handler in _HANDLERS if isinstance(handler, DebSourceHandler)
)

_ARCH_PKG_PATTERN = re.compile(r"\.pkg\.tar(\.[a-z0-9]+)?$", re.I)
_GENTOO_GPKG_RE = re.compile(r"\.gpkg\.tar(\.[a-z0-9]+)?$")

_REGISTRY: dict[str, BaseFormatHandler] = {}
for _handler in _HANDLERS:
    for _mime_type in _handler.mime_types:
        _REGISTRY[_mime_type.lower()] = _handler

# Content sniffing reports these types for tar archives and for files it cannot
# identify. When that happens we ask again using the filename / glob database,
# which can surface types such as application/vnd.flatpakref or our custom Arch
# package MIME type.
_FILENAME_FALLBACK_TYPES = frozenset({
    "application/x-tar",
    "application/x-compressed-tar",
    "application/x-bzip-compressed-tar",
    "application/x-bzip2-compressed-tar",
    "application/x-xz-compressed-tar",
    "application/x-zstd-compressed-tar",
    "application/x-lz4-compressed-tar",
    "application/x-lzip-compressed-tar",
    "application/x-lzma-compressed-tar",
    "application/x-tzo",
    "application/x-brotli-compressed-tar",
    "application/zstd",
    "application/gzip",
    "application/x-xz",
    "application/x-bzip2",
    "application/x-compress",
    "application/zip",
    "application/x-archive",
    "application/vnd.squashfs",
    "application/vnd.efi.img",
    "application/x-executable",
    "application/x-sharedlib",
    "application/x-iso9660-image",
    "application/octet-stream",
    "application/x-zerosize",
    "text/plain",
})


def _read_head(filepath: str) -> bytes | None:
    if not os.path.isfile(filepath):
        return None
    try:
        if os.path.getsize(filepath) == 0:
            return b""
        with open(filepath, "rb") as fh:
            return fh.read(4096)
    except OSError:
        return None


# Detect a file's MIME type using the freedesktop shared-mime-info database.
# Content detection wins for real package files; the filename database is used
# as a second pass for archives and ambiguous/empty files.
def _detect_mime_type(filepath: str) -> str | None:
    data = _read_head(filepath)
    content_type = None

    try:
        from gi.repository import Gio

        content_type, _uncertain = Gio.content_type_guess(filepath, data)
        if content_type and content_type.lower() not in _FILENAME_FALLBACK_TYPES:
            return content_type

        if data is not None:
            filename_type, _uncertain = Gio.content_type_guess(filepath, None)
            if filename_type and filename_type.lower() not in _FILENAME_FALLBACK_TYPES:
                return filename_type
    except Exception:
        pass

    if content_type:
        return content_type

    try:
        proc = subprocess.run(
            ["xdg-mime", "query", "filetype", os.path.abspath(filepath)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            detected = proc.stdout.strip()
            if detected:
                return detected
    except (OSError, subprocess.SubprocessError):
        pass

    return None


def get_handler(filepath_or_mime: str) -> BaseFormatHandler | None:
    # Allow callers that already know the MIME type (useful for tests and APIs).
    mime_key = filepath_or_mime.lower()
    if "/" in mime_key and mime_key in _REGISTRY:
        return _REGISTRY[mime_key]

    basename = os.path.basename(filepath_or_mime)

    # PKGBUILD has no reliable MIME type; its exact filename is the marker.
    if basename.upper() == "PKGBUILD":
        return _PKGBUILD_HANDLER

    # Arch Linux packages use the standard compound extension .pkg.tar.*
    if _ARCH_PKG_PATTERN.search(basename):
        return _PKGTAR_HANDLER

    # PiSi packages (.pisi) are ZIP archives whose MIME type may not be registered yet
    if basename.lower().endswith(".pisi"):
        return _PISI_HANDLER

    # Void Linux packages (.xbps) are compressed tar archives
    if basename.lower().endswith(".xbps"):
        return _XBPS_HANDLER

    # Solus packages (.eopkg) are ZIP archives whose MIME type may not be registered yet
    if basename.lower().endswith(".eopkg"):
        return _EOPKG_HANDLER

    # Alpine Linux packages (.apk) are gzip/tar archives; reject Android APKs (ZIP + AndroidManifest.xml)
    if basename.lower().endswith(".apk"):
        if is_android_apk(filepath_or_mime):
            return None
        return _APK_HANDLER

    # Nix expressions (.nix) and derivations (.drv)
    if basename.lower().endswith((".nix", ".drv")):
        return _NIX_HANDLER

    lower_name = basename.lower()

    # Extension routing takes priority over generic MIME fallback so formats
    # that share MIME types with other handlers are not misrouted.
    if lower_name.endswith(".desktop"):
        return _DESKTOP_HANDLER
    if lower_name.endswith((".sh",)):
        return _SCRIPT_HANDLER
    if lower_name.endswith((".ebuild", ".gpkg.tar")) or _GENTOO_GPKG_RE.search(lower_name) or lower_name.endswith(".tbz2"):
        return _GENTOO_HANDLER
    if lower_name.endswith(".flatpakrepo"):
        return _FLATPAKREPO_HANDLER
    if lower_name.endswith((".src.rpm", ".nosrc.rpm", ".spm")):
        return _SRCRPM_HANDLER
    if lower_name.endswith(".udeb"):
        return _UDEB_HANDLER
    if lower_name.endswith((".metainfo.xml", ".appdata.xml")):
        return _APPSTREAM_HANDLER
    if lower_name.endswith((".asc", ".gpg", ".pgp", ".key")):
        return _PGP_HANDLER
    if lower_name.endswith((".dsc", ".changes")):
        return _DEBSRC_HANDLER

    mime_type = _detect_mime_type(filepath_or_mime)
    if mime_type is None:
        return None

    return _REGISTRY.get(mime_type.lower())


_WINDOWS_EXTS = (".exe", ".msi", ".msix", ".appx", ".msu", ".cab", ".dll")


# Generate fallback result for recognized formats not yet supported (e.g. .udeb, .src.rpm, .flatpakrepo, Windows).
def get_unsupported_result(filepath: str) -> FormatResult | None:
    lower_name = os.path.basename(filepath).lower()
    if lower_name.endswith(_WINDOWS_EXTS):
        ext = os.path.splitext(lower_name)[1] or ".exe"
        return FormatResult(
            status=StatusInfo(
                "dialog-information-symbolic",
                "warning",
                _("Windows Package Support In Development"),
                _(
                    "<b>{ext}</b> is a Windows file or installer, not a native Linux package.\n"
                    "Dedicated dialogs and compatibility guidance for Windows packages are currently "
                    "in development and will arrive in a future release."
                ).format(ext=escape_markup(ext)),
            ),
            close_label=_("OK"),
            close_suggested=True,
        )
    if lower_name.endswith(".apk") and is_android_apk(filepath):
        fmt_label = ".apk (Android)"
        detail = _(
            "<b>{ext}</b> is an Android application package, not a native Linux package. "
            "Support for Android APKs is planned for a future release."
        )
    else:
        return None

    return FormatResult(
        status=StatusInfo(
            "dialog-information-symbolic",
            "warning",
            _("Unsupported Package Variant"),
            detail.format(ext=escape_markup(fmt_label)),
        ),
        close_label=_("OK"),
        close_suggested=True,
    )


# Generate fallback result for unknown / unsupported formats.
def get_unknown_result(ext: str) -> FormatResult:
    extra = _resolve_domain_fallback(ext)
    if extra is not None:
        return FormatResult(
            status=StatusInfo(extra[0], extra[1], extra[2], extra[3]),
            actions=[Action(extra[4], "", extra[5], "url", extra[6])],
            close_label=_("OK"),
        )
    ext_label = ext or _("(no extension)")
    return FormatResult(
        status=StatusInfo(
            "dialog-error-symbolic",
            "error",
            _("What on earth is this?"),
            _(
                "We don't recognize the <b>{ext}</b> format. If this is our blunder, "
                "our apologies. But this packaging system is either wildly niche or straight up made up."
            ).format(ext=escape_markup(ext_label)),
        ),
        close_label=_("OK"),
        close_suggested=True,
    )
