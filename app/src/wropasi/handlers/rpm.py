# RPM (.rpm) format handler.

from __future__ import annotations

import os
import shutil
import subprocess

from .base import NativeFormatHandler


class RpmHandler(NativeFormatHandler):
    mime_types = ("application/x-rpm",)
    display_name = "RPM (.rpm)"
    required_pm = "rpm"
    compatible_pms = ("rpm", "dnf", "zypper")

    def _extract_meta(self, filepath: str) -> tuple[str | None, str | None]:
        if os.path.isfile(filepath) and shutil.which("rpm"):
            try:
                proc = subprocess.run(
                    [
                        "rpm",
                        "-qp",
                        "--nosignature",
                        "--qf",
                        "%{NAME}\n%{ARCH}",
                        "--",
                        os.path.abspath(filepath),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0:
                    lines = proc.stdout.splitlines()
                    raw_pkg = lines[0].strip() if len(lines) >= 1 else ""
                    raw_arch = lines[1].strip() if len(lines) >= 2 else ""
                    pkg = raw_pkg if raw_pkg and raw_pkg != "(none)" else None
                    arch = raw_arch if raw_arch and raw_arch != "(none)" else None
                    return pkg, arch
            except (OSError, subprocess.SubprocessError):
                pass
        return None, None

    def extract_name(self, filepath: str) -> str:
        pkg, _arch = self._extract_meta(filepath)
        if pkg:
            return pkg
        return super().extract_name(filepath)

    def extract_arch(self, filepath: str) -> str | None:
        _pkg, arch = self._extract_meta(filepath)
        if arch:
            return arch
        return super().extract_arch(filepath)
