# Solus (.eopkg) format handler.

from __future__ import annotations

import os
import platform
import re
import xml.etree.ElementTree as ET
import zipfile

from ..i18n import _
from ..system import PM_DISPLAY, is_arch_compatible
from .base import FormatResult, NativeFormatHandler, StatusInfo, escape_markup, prettify_package_name


class EopkgHandler(NativeFormatHandler):
    mime_types = (
        "application/x-eopkg",
        "application/x-eopkg-package",
    )
    display_name = "Solus (.eopkg)"
    required_pm = "eopkg"
    compatible_pms = ("eopkg",)

    def _read_eopkg_meta(self, filepath: str) -> tuple[str | None, str | None]:
        """Read package name and architecture from metadata.xml inside the .eopkg archive."""
        pkg_name = None
        pkg_arch = None

        if os.path.isfile(filepath) and zipfile.is_zipfile(filepath):
            try:
                with zipfile.ZipFile(filepath, "r") as zf:
                    meta_member = next(
                        (m for m in zf.namelist() if m.lstrip("./").lower() == "metadata.xml"),
                        None,
                    )
                    if meta_member:
                        with zf.open(meta_member, "r") as mf:
                            raw_xml = mf.read(2 * 1024 * 1024)
                        root = ET.fromstring(raw_xml)
                        pkg_el = root.find("Package")
                        src_el = root.find("Source")

                        if pkg_el is not None:
                            pkg_name = (pkg_el.findtext("Name") or "").strip() or None
                            pkg_arch = (pkg_el.findtext("Architecture") or "").strip() or None

                        if src_el is not None and not pkg_name:
                            pkg_name = (src_el.findtext("Name") or "").strip() or None
            except (OSError, zipfile.BadZipFile, ET.ParseError):
                pass

        return pkg_name, pkg_arch

    @staticmethod
    def _extract_name_from_filename(filepath: str) -> str:
        base = os.path.basename(filepath)
        name = re.sub(r"\.eopkg$", "", base, flags=re.I)
        name = re.sub(
            r"-(x86_64|aarch64|armv7hl|armv7h|i686|noarch|all|any)$",
            "",
            name,
            flags=re.I,
        )
        parts = re.split(r"-(?=\d)", name)
        return parts[0] or base

    def extract_name(self, filepath: str) -> str:
        pkg_name, _arch = self._read_eopkg_meta(filepath)
        return pkg_name or self._extract_name_from_filename(filepath)

    def extract_arch(self, filepath: str) -> str | None:
        _name, pkg_arch = self._read_eopkg_meta(filepath)
        if pkg_arch:
            return pkg_arch
        return super().extract_arch(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        meta_name, meta_arch = self._read_eopkg_meta(filepath)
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
            "<b>{name}</b> is a <b>Solus</b> package (.eopkg), but your system speaks <b>{native}</b>.\n"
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
