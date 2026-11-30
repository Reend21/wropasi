# Debian (.deb) format handler.

from __future__ import annotations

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
