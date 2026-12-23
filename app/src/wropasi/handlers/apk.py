# Alpine Linux (.apk) format handler.

from __future__ import annotations

import os
import platform
import re
import tarfile
import zipfile

from ..i18n import _
from ..system import PM_DISPLAY, is_arch_compatible
from .base import FormatResult, NativeFormatHandler, StatusInfo, escape_markup, prettify_package_name


def is_android_apk(filepath: str) -> bool:
    """Return True if *filepath* looks like an Android APK (ZIP archive with AndroidManifest.xml)."""
    if not os.path.isfile(filepath):
        return False
    try:
        if not zipfile.is_zipfile(filepath):
            return False
        with zipfile.ZipFile(filepath, "r") as zf:
            names = zf.namelist()
            return "AndroidManifest.xml" in names or "classes.dex" in names
    except (OSError, zipfile.BadZipFile):
        return False


class AlpineApkHandler(NativeFormatHandler):
    mime_types = (
        "application/x-alpine-apk",
    )
    display_name = "Alpine Linux (.apk)"
    required_pm = "apk"
    compatible_pms = ("apk",)

    @staticmethod
    def _parse_pkginfo(raw: bytes) -> tuple[str | None, str | None]:
        pkgname = None
        arch = None
        try:
            text = raw.decode("utf-8", errors="replace")
            for line in text.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k == "pkgname" and v:
                    pkgname = v
                elif k == "arch" and v:
                    arch = v
        except Exception:
            pass
        return pkgname, arch

    def _read_apk_meta(self, filepath: str) -> tuple[str | None, str | None]:
        """Read pkgname and arch from .PKGINFO inside an Alpine .apk archive."""
        if not os.path.isfile(filepath):
            return None, None

        abs_path = os.path.abspath(filepath)
        try:
            with tarfile.open(abs_path, "r:*") as tf:
                for member_name in (".PKGINFO", "./.PKGINFO"):
                    try:
                        f = tf.extractfile(member_name)
                        if f:
                            return self._parse_pkginfo(f.read(512 * 1024))
                    except KeyError:
                        continue
        except (OSError, tarfile.TarError):
            pass

        return None, None

    @staticmethod
    def _extract_name_from_filename(filepath: str) -> str:
        # Alpine naming convention: <pkgname>-<version>-r<rel>.apk
        base = os.path.basename(filepath)
        name = re.sub(r"\.apk$", "", base, flags=re.I)
        name = re.sub(r"-\d[^-]*-r\d+$", "", name)
        parts = re.split(r"-(?=\d)", name)
        return parts[0] or base

    def extract_name(self, filepath: str) -> str:
        pkgname, _arch = self._read_apk_meta(filepath)
        return pkgname or self._extract_name_from_filename(filepath)

    def extract_arch(self, filepath: str) -> str | None:
        _name, arch = self._read_apk_meta(filepath)
        if arch:
            return arch
        return super().extract_arch(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        meta_name, meta_arch = self._read_apk_meta(filepath)
        name = meta_name or self._extract_name_from_filename(filepath)
        pkg_arch = meta_arch or super().extract_arch(filepath)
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

        native_str = PM_DISPLAY.get(native_pm, native_pm or _("unknown"))
        actions = self._build_alternative_actions(name, native_pm, system_info)

        body = _(
            "<b>{name}</b> is an <b>Alpine Linux</b> package (.apk), but your system speaks <b>{native}</b>.\n"
            "Trying to force this onto your system won't end well."
        ).format(
            name=escape_markup(prettify_package_name(name)),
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
