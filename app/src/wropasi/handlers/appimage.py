# AppImage (.AppImage) format handler.

from __future__ import annotations

import os
import re
from pathlib import Path

from ..i18n import _
from .base import Action, BaseFormatHandler, FormatResult, StatusInfo, escape_markup, prettify_package_name

_APPIMAGE_LOGO = str(
    Path(__file__).resolve().parent.parent / "assets" / "appimage-logo.svg"
)


class AppImageHandler(BaseFormatHandler):
    mime_types = (
        "application/vnd.appimage",
        "application/x-iso9660-appimage",
    )
    display_name = "AppImage (.AppImage)"
    required_pm = None  # Portable bundle; does not require a native package manager

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        cleaned = re.sub(r"\.appimage$", "", base, flags=re.I)
        cleaned = re.sub(
            r"[-._](x86_64|x86-64|amd64|aarch64|arm64|armhf|i[3-6]86|x64)$",
            "",
            cleaned,
            flags=re.I,
        )
        parts = re.split(r"-(?=\d)", cleaned)
        return parts[0]

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        has_gearlever = system_info.get("has_gearlever", False)

        gearlever_subtitle = (
            _("Integrate this AppImage into your desktop like a native app")
            if has_gearlever
            else _("Manage and integrate AppImages into your app menu")
        )

        actions = [
            Action(
                title=_("Run AppImage Directly"),
                subtitle=_("Grant executable permission if needed and launch it"),
                icon_name="media-playback-start-symbolic",
                action_type="appimage_run",
                payload=filepath,
            ),
            Action(
                title=_("Install with Gear Lever"),
                subtitle=gearlever_subtitle,
                icon_name="system-software-install-symbolic",
                action_type="appimage_gearlever",
                payload=filepath,
            ),
        ]

        return FormatResult(
            status=StatusInfo(
                icon_name="application-vnd.appimage",
                css_class="success",
                title=_("Surprise! This actually runs everywhere."),
                body=_(
                    "<b>{name}</b> is an AppImage. Believe it or not, these portable bundles "
                    "work on virtually any Linux distro without throwing a tantrum. "
                    "You can run it directly or use <b>Gear Lever</b> to integrate it into "
                    "your desktop like a regular app."
                ).format(name=escape_markup(prettify_package_name(name))),
                alt_icon_names=(
                    "application-vnd.appimage",
                    "application-x-iso9660-appimage",
                    "application-x-appimage",
                ),
                fallback_icon_path=_APPIMAGE_LOGO,
                badge_icon_name="emblem-ok-symbolic",
            ),
            actions=actions,
            close_label=_("Close"),
            close_suggested=False,
        )
