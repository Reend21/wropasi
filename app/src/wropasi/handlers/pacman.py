# Pacman / AUR format handlers.
#
# PkgTarHandler   – Arch Linux binary packages (.pkg.tar.zst / .pkg.tar.xz / …)
# PKGBUILDHandler – Arch / AUR source-build recipes (bare filename "PKGBUILD").

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tarfile

from ..i18n import _
from .base import (
    NativeFormatHandler,
    BaseFormatHandler,
    Action,
    FormatResult,
    StatusInfo,
    build_store_search_actions,
    escape_markup,
    prettify_package_name,
)


# ---------------------------------------------------------------------------
# Arch Linux binary package handler
# ---------------------------------------------------------------------------

class PkgTarHandler(NativeFormatHandler):
    mime_types = ("application/x-archlinux-package",)
    display_name  = "Arch Linux Package (.pkg.tar)"
    compatible_pms = ("pacman",)

    @staticmethod
    def _parse_pkginfo(lines) -> tuple[str | None, str | None]:
        pkgname = None
        arch = None
        for raw_line in lines:
            s = raw_line.decode("utf-8", "ignore").strip() if isinstance(raw_line, bytes) else raw_line.strip()
            if pkgname is None:
                m_name = re.match(r"^pkgname\s*=\s*(.+)$", s)
                if m_name:
                    pkgname = m_name.group(1).strip()
                    continue
            if arch is None:
                m_arch = re.match(r"^arch\s*=\s*(.+)$", s)
                if m_arch:
                    arch = m_arch.group(1).strip()
            if pkgname is not None and arch is not None:
                break
        return pkgname, arch

    def _read_pkginfo_meta(self, filepath: str) -> tuple[str | None, str | None]:
        """Attempt to read pkgname and arch from .PKGINFO inside the archive."""
        if not os.path.isfile(filepath):
            return None, None

        abs_path = os.path.abspath(filepath)

        # 1. Try python tarfile (works natively for gz, bz2, xz; and zstd on Python 3.14+)
        try:
            with tarfile.open(abs_path, "r:*") as tf:
                for member_name in (".PKGINFO", "./.PKGINFO"):
                    try:
                        f = tf.extractfile(member_name)
                        if f:
                            raw = f.read(1024 * 1024).decode("utf-8", "ignore").splitlines()
                            return self._parse_pkginfo(raw)
                    except Exception:
                        continue
        except Exception:
            pass

        # 2. Try fast tar extraction of .PKGINFO only
        for member_name in (".PKGINFO", "./.PKGINFO"):
            try:
                proc = subprocess.run(
                    ["tar", "-xOf", abs_path, member_name],
                    capture_output=True, text=True, timeout=5,
                )
                if proc.returncode == 0 and proc.stdout:
                    return self._parse_pkginfo(proc.stdout.splitlines())
            except Exception:
                continue
        return None, None

    def _extract_meta(self, filepath: str) -> tuple[str | None, str | None]:
        return self._read_pkginfo_meta(filepath)

    def extract_name(self, filepath: str) -> str:
        if os.path.exists(filepath):
            exact, _arch = self._read_pkginfo_meta(filepath)
            if exact:
                return exact

        basename = os.path.basename(filepath)
        # Strip compound suffix: foo-1.0-1-x86_64.pkg.tar.zst → foo-1.0-1-x86_64
        name = re.sub(
            r"\.pkg\.tar(\.(zst|xz|gz|bz2|lz4|lzop|lzo|lz|sz|Z))?$",
            "",
            basename,
            flags=re.I,
        )
        # Arch package format specification: <pkgname>-<pkgver>-<pkgrel>-<arch>
        # The last three hyphen-delimited fields are arch, pkgrel, and pkgver.
        parts = name.rsplit("-", 3)
        if len(parts) == 4 and parts[0]:
            return parts[0]

        # Fallback: strip version-pkgrel-arch if standard split didn't match 4 parts
        name = re.sub(r"-\d.*$", "", name)
        return name or basename

    def extract_arch(self, filepath: str) -> str | None:
        if os.path.exists(filepath):
            _name, arch = self._read_pkginfo_meta(filepath)
            if arch:
                return arch
        return super().extract_arch(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        return super().analyze(filepath, system_info)


# ---------------------------------------------------------------------------
# PKGBUILD source-recipe handler
# ---------------------------------------------------------------------------

class PKGBUILDHandler(BaseFormatHandler):
    # Most systems only report text/plain. The exact filename is the reliable
    # marker; the custom MIME type is used when the desktop database knows it.
    mime_types = ("application/x-archlinux-pkgbuild",)
    display_name = "PKGBUILD (Arch / AUR)"

    def extract_name(self, filepath: str) -> str:
        """Extract pkgname (or pkgbase) from a PKGBUILD file."""
        if os.path.isfile(filepath):
            try:
                pkgbase = None
                pkgname = None
                in_pkgname_array = False
                array_items: list[str] = []

                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue

                        # Check for pkgbase
                        m_base = re.match(r"^pkgbase\s*=\s*['\"]?([a-zA-Z0-9@+._-]+)['\"]?", line)
                        if m_base and not pkgbase:
                            pkgbase = m_base.group(1)

                        # Check for pkgname=
                        if in_pkgname_array:
                            if ")" in line:
                                before_paren = line.split(")", 1)[0]
                                tokens = re.findall(r"['\"]?([a-zA-Z0-9@+._-]+)['\"]?", before_paren)
                                array_items.extend(t for t in tokens if t)
                                in_pkgname_array = False
                                if array_items and not pkgname:
                                    pkgname = array_items[0]
                            else:
                                tokens = re.findall(r"['\"]?([a-zA-Z0-9@+._-]+)['\"]?", line)
                                array_items.extend(t for t in tokens if t)
                            continue

                        m_pkg = re.match(r"^pkgname\s*=\s*(.*)$", line)
                        if m_pkg:
                            raw_val = m_pkg.group(1).strip()
                            if raw_val.startswith("("):
                                if ")" in raw_val:
                                    inner = raw_val.strip("()")
                                    tokens = re.findall(r"['\"]?([a-zA-Z0-9@+._-]+)['\"]?", inner)
                                    if tokens:
                                        pkgname = tokens[0]
                                else:
                                    in_pkgname_array = True
                                    tokens = re.findall(r"['\"]?([a-zA-Z0-9@+._-]+)['\"]?", raw_val.lstrip("("))
                                    array_items.extend(t for t in tokens if t)
                            else:
                                m_val = re.match(r"^['\"]?([a-zA-Z0-9@+._-]+)['\"]?", raw_val)
                                if m_val:
                                    pkgname = m_val.group(1)

                if pkgbase:
                    return pkgbase
                if pkgname:
                    return pkgname
            except Exception:
                pass

        parent = os.path.basename(os.path.dirname(os.path.abspath(filepath)))
        if parent and parent != "/":
            return parent
        return "package"

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name      = self.extract_name(filepath)
        native_pm = system_info.get("native_pm")
        # Treat the system as makepkg-capable when native_pm is pacman or
        # system_info reports makepkg; only probe PATH if key is absent.
        has_makepkg = (
            native_pm == "pacman"
            or (
                system_info["has_makepkg"]
                if "has_makepkg" in system_info
                else (shutil.which("makepkg") is not None and native_pm is None)
            )
        )

        if has_makepkg:
            return self._build_compatible(name, filepath)
        return self._build_incompatible(name, filepath, native_pm, system_info)

    # -- compatible path -------------------------------------------------

    def _build_compatible(self, name: str, filepath: str) -> FormatResult:
        pkg_dir   = os.path.dirname(os.path.abspath(filepath))
        build_cmd = f"cd {shlex.quote(pkg_dir)} && makepkg -si"

        return FormatResult(
            status=StatusInfo(
                "emblem-ok-symbolic",
                "success",
                _("PKGBUILD Detected — Arch Territory"),
                _(
                    "<b>{name}</b> is an Arch Linux PKGBUILD source recipe.\n"
                    "makepkg is available on your system, so you can build and "
                    "install it right here."
                ).format(name=escape_markup(prettify_package_name(name))),
            ),
            actions=[
                Action(
                    title=_("Build & Install via Terminal (makepkg -si)"),
                    subtitle="makepkg -si",
                    icon_name="utilities-terminal-symbolic",
                    action_type="command",
                    payload=build_cmd,
                    dialog_heading=_("Build & Install"),
                    dialog_body=_(
                        "Run this command in your terminal to build and install the package:"
                    ),
                ),
            ],
            close_label=_("OK"),
            close_suggested=False,
        )

    # -- incompatible path -----------------------------------------------

    def _build_incompatible(
        self,
        name: str,
        filepath: str,
        native_pm: str | None,
        system_info: dict,
    ) -> FormatResult:
        actions = build_store_search_actions(name, native_pm, system_info)

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Wrong Package, Silly!"),
                _(
                    "<b>{name}</b> is an Arch Linux PKGBUILD source recipe, "
                    "but your system does not use Pacman or makepkg.\n"
                    "This can only be built on an Arch-based system."
                ).format(name=escape_markup(prettify_package_name(name))),
            ),
            actions=actions,
            close_label=_("OK"),
        )
