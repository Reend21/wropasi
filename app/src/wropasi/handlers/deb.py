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

    def extract_arch(self, filepath: str) -> str | None:
        if os.path.isfile(filepath) and shutil.which("dpkg-deb"):
            try:
                proc = subprocess.run(
                    ["dpkg-deb", "-f", filepath, "Architecture"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0:
                    arch = proc.stdout.strip()
                    if arch:
                        return arch
            except (OSError, subprocess.SubprocessError):
                pass
        return super().extract_arch(filepath)
