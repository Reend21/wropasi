# Debian (.deb) format handler.

from __future__ import annotations

import os
import shutil
import subprocess

from .base import NativeFormatHandler


class DebHandler(NativeFormatHandler):
    mime_types = (
        "application/vnd.debian.binary-package",
        "application/x-deb",
        "application/x-debian-package",
    )
    display_name = "Debian (.deb)"
    required_pm = "dpkg"
    compatible_pms = ("dpkg", "apt")
    split_underscore_name = True

    def _extract_meta(self, filepath: str) -> tuple[str | None, str | None]:
        if os.path.isfile(filepath) and shutil.which("dpkg-deb"):
            try:
                proc = subprocess.run(
                    [
                        "dpkg-deb",
                        "-W",
                        "--showformat=${Package}\n${Architecture}",
                        "--",
                        os.path.abspath(filepath),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0:
                    lines = proc.stdout.splitlines()
                    pkg = lines[0].strip() if len(lines) >= 1 and lines[0].strip() else None
                    arch = lines[1].strip() if len(lines) >= 2 and lines[1].strip() else None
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
