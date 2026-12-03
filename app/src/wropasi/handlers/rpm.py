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

    def extract_arch(self, filepath: str) -> str | None:
        if os.path.isfile(filepath) and shutil.which("rpm"):
            try:
                proc = subprocess.run(
                    ["rpm", "-qp", "--nosignature", "--qf", "%{ARCH}", filepath],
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
