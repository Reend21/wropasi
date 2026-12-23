# PiSi (.pisi) format handler for Pisi Linux and legacy Solus packages.

from __future__ import annotations

import os
import platform
import re
import xml.etree.ElementTree as ET
import zipfile

from ..i18n import _
from ..system import PM_DISPLAY, is_arch_compatible
from .base import FormatResult, NativeFormatHandler, StatusInfo, escape_markup, prettify_package_name


class PisiHandler(NativeFormatHandler):
    mime_types = (
        "application/x-pisi",
        "application/x-pisi-package",
    )
    display_name = "PiSi (.pisi)"
    required_pm = "pisi"
    compatible_pms = ("pisi", "eopkg")

    @staticmethod
    def _detect_origin_from_strings(
        distro: str, email: str, filepath: str
    ) -> str:
        d = distro.lower()
        e = email.lower()
        fname = os.path.basename(filepath).lower()

        if (
            "solus" in d
            or "evolve" in d
            or any(dom in e for dom in ("getsol.us", "solus-project.com", "evolve-os.com"))
        ):
            return "solus"
        if "pisi" in d or "pardus" in d or "pisilinux" in e:
            return "pisi"

        if "solus" in fname or fname.endswith(".eopkg"):
            return "solus"
        return "pisi"

    def _read_pisi_meta(self, filepath: str) -> tuple[str | None, str | None, str]:
        """Read package name, architecture, and distro origin ('pisi' or 'solus') from metadata.xml."""
        pkg_name = None
        pkg_arch = None
        distro = ""
        email = ""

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
                            distro = (pkg_el.findtext("Distribution") or "").strip()

                        if src_el is not None:
                            if not pkg_name:
                                pkg_name = (src_el.findtext("Name") or "").strip() or None
                            if not distro:
                                distro = (src_el.findtext("Distribution") or "").strip()
                            packager = src_el.find("Packager")
                            if packager is not None:
                                email = (packager.findtext("Email") or "").strip()
            except (OSError, zipfile.BadZipFile, ET.ParseError):
                pass

        origin = self._detect_origin_from_strings(distro, email, filepath)
        return pkg_name, pkg_arch, origin

    @staticmethod
    def _extract_name_from_filename(filepath: str) -> str:
        base = os.path.basename(filepath)
        name = re.sub(r"\.(pisi|eopkg)$", "", base, flags=re.I)
        name = re.sub(
            r"-(x86_64|aarch64|armv7hl|armv7h|i686|noarch|all|any)$",
            "",
            name,
            flags=re.I,
        )
        parts = re.split(r"-(?=\d)", name)
        return parts[0] or base

    def extract_name(self, filepath: str) -> str:
        pkg_name, _arch, _origin = self._read_pisi_meta(filepath)
        return pkg_name or self._extract_name_from_filename(filepath)

    def extract_arch(self, filepath: str) -> str | None:
        _name, pkg_arch, _origin = self._read_pisi_meta(filepath)
        if pkg_arch:
            return pkg_arch
        return super().extract_arch(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        meta_name, meta_arch, origin = self._read_pisi_meta(filepath)
        name = meta_name or self._extract_name_from_filename(filepath)
        pkg_arch = meta_arch or super().extract_arch(filepath)
        sys_arch = system_info.get("arch") or platform.machine()
        arch_ok = is_arch_compatible(pkg_arch, sys_arch)
        native_pm = system_info.get("native_pm")

        is_compat = (
            (origin == "solus" and native_pm == "eopkg")
            or (origin == "pisi" and native_pm == "pisi")
        )

        if is_compat:
            if not arch_ok and pkg_arch:
                return self._build_arch_mismatch(
                    name, pkg_arch, sys_arch, native_pm, system_info
                )
            return self._build_compatible(
                name, filepath, native_pm, system_info, pkg_arch=pkg_arch
            )

        native_str = PM_DISPLAY.get(native_pm, native_pm or _("unknown"))
        actions = self._build_alternative_actions(name, native_pm, system_info)

        if origin == "solus":
            body = _(
                "<b>{name}</b> is a <b>Solus</b> package (.pisi), but your system speaks <b>{native}</b>.\n"
                "Trying to force this onto your system won't end well."
            )
        else:
            body = _(
                "<b>{name}</b> is a <b>Pisi Linux</b> package (.pisi), but your system speaks <b>{native}</b>.\n"
                "Trying to force this onto your system won't end well."
            )

        body = body.format(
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
                _('You don\'t go "pspsps" at a black cat.'),
                body,
            ),
            actions=actions,
            close_label=_("OK"),
            pkg_arch=pkg_arch,
        )
