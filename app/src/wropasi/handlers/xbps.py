# Void Linux (.xbps) format handler.

from __future__ import annotations

import os
import platform
import plistlib
import re
import subprocess
import tarfile

from ..i18n import _
from ..system import PM_DISPLAY, is_arch_compatible
from .base import FormatResult, NativeFormatHandler, StatusInfo, escape_markup, prettify_package_name

_XBPS_MUSL_ARCH_RE = re.compile(r"\.([a-z0-9_]+-musl)\.xbps$", re.I)


class XbpsHandler(NativeFormatHandler):
    mime_types = (
        "application/x-xbps",
        "application/x-xbps-package",
    )
    display_name = "Void Linux (.xbps)"
    required_pm = "xbps"
    compatible_pms = ("xbps",)

    @staticmethod
    def _parse_props_plist(raw: bytes) -> tuple[str | None, str | None]:
        try:
            data = plistlib.loads(raw)
            if isinstance(data, dict):
                pkgname = str(data.get("pkgname") or "").strip() or None
                arch = str(data.get("architecture") or "").strip() or None
                return pkgname, arch
        except Exception:
            pass
        return None, None

    def _read_xbps_meta(self, filepath: str) -> tuple[str | None, str | None]:
        """Attempt to read pkgname and architecture from props.plist inside the .xbps archive."""
        if not os.path.isfile(filepath):
            return None, None

        abs_path = os.path.abspath(filepath)

        # 1. Try Python tarfile (handles gz, bz2, xz; and zstd on Python 3.14+)
        try:
            with tarfile.open(abs_path, "r:*") as tf:
                for member_name in ("props.plist", "./props.plist"):
                    try:
                        f = tf.extractfile(member_name)
                        if f:
                            return self._parse_props_plist(f.read(1024 * 1024))
                    except KeyError:
                        continue
        except Exception:
            pass

        # 2. Fallback: system tar (handles zstd on Python < 3.14)
        for member_name in ("props.plist", "./props.plist"):
            try:
                proc = subprocess.run(
                    ["tar", "-xOf", abs_path, member_name],
                    capture_output=True,
                    timeout=5,
                )
                if proc.returncode == 0 and proc.stdout:
                    return self._parse_props_plist(proc.stdout[: 1024 * 1024])
            except Exception:
                continue

        return None, None

    @staticmethod
    def _extract_name_from_filename(filepath: str) -> str:
        # Void naming convention: <pkgname>-<version>_<revision>.<arch>.xbps
        base = os.path.basename(filepath)
        name = re.sub(r"\.xbps$", "", base, flags=re.I)
        name = re.sub(
            r"\.(?:x86_64|i686|aarch64|armv[67]l|noarch|[a-z0-9_]+-musl)$",
            "",
            name,
            flags=re.I,
        )
        # Strip -<version>_<revision> suffix
        name = re.sub(r"-[^-_]+_\d+$", "", name)
        return name or base

    def _extract_arch_from_filename(self, filepath: str) -> str | None:
        base = os.path.basename(filepath)
        m_musl = _XBPS_MUSL_ARCH_RE.search(base)
        if m_musl:
            return m_musl.group(1)
        return super().extract_arch(filepath)

    def extract_name(self, filepath: str) -> str:
        pkgname, _arch = self._read_xbps_meta(filepath)
        return pkgname or self._extract_name_from_filename(filepath)

    def extract_arch(self, filepath: str) -> str | None:
        _name, arch = self._read_xbps_meta(filepath)
        return arch or self._extract_arch_from_filename(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        meta_name, meta_arch = self._read_xbps_meta(filepath)
        name = meta_name or self._extract_name_from_filename(filepath)
        pkg_arch = meta_arch or self._extract_arch_from_filename(filepath)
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
            "<b>{name}</b> is a <b>Void Linux</b> package (.xbps), but your system speaks <b>{native}</b>.\n"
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
                _("You're swimming in dark waters!"),
                body,
            ),
            actions=actions,
            close_label=_("OK"),
            pkg_arch=pkg_arch,
        )
