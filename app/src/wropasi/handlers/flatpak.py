# Flatpak (.flatpak / .flatpakref) format handlers.

from __future__ import annotations

import os
import shlex

from ..i18n import _
from .base import (
    BaseFormatHandler,
    Action,
    FormatResult,
    StatusInfo,
    build_store_search_actions,
    clean_package_name,
    escape_markup,
    prettify_package_name,
)
from ..system import get_native_install_cmd


class _FlatpakBaseHandler(BaseFormatHandler):
    """Shared action builders for Flatpak bundle and reference handlers."""

    def extract_name(self, filepath: str) -> str:
        return clean_package_name(filepath)

    def _build_has_flatpak_result(
        self,
        name: str,
        filepath: str,
        title: str,
        body_template: str,
    ) -> FormatResult:
        abs_path = os.path.abspath(filepath)
        fallback_cmd = f"flatpak install {shlex.quote(abs_path)}"

        actions = [
            Action(
                title=_("Open with Software Center"),
                subtitle=_("Hand the file over to your GUI software center or PackageKit"),
                icon_name="system-software-install-symbolic",
                action_type="packagekit_file",
                payload=abs_path,
                dialog_heading=_("Software Center Vanished"),
                dialog_body=_(
                    "Neither PackageKit session bus nor any graphical software store wanted to talk to us.\n"
                    "You can still install the package yourself via terminal:"
                ),
                fallback_command=fallback_cmd,
            ),
            Action(
                title=_("Install via Terminal (flatpak install)"),
                subtitle=f"flatpak install {os.path.basename(filepath)}",
                icon_name="utilities-terminal-symbolic",
                action_type="command",
                payload=fallback_cmd,
                dialog_heading=_("Terminal Installation"),
                dialog_body=_("Run this command in your terminal to install the package:"),
            ),
        ]

        return FormatResult(
            status=StatusInfo(
                "emblem-ok-symbolic",
                "success",
                title,
                body_template.format(name=escape_markup(prettify_package_name(name))),
            ),
            actions=actions,
            close_label=_("OK"),
            close_suggested=False,
        )

    def _build_no_flatpak_result(
        self,
        name: str,
        system_info: dict,
        body_template: str,
    ) -> FormatResult:
        flatpak_install_cmd = get_native_install_cmd("flatpak", system_info=system_info)
        actions: list[Action] = [
            Action(
                title=_("Install Flatpak"),
                subtitle=_("Install the Flatpak runtime through your software center"),
                icon_name="folder-download-symbolic",
                action_type="packagekit_install",
                payload="flatpak",
                dialog_heading=_("Flatpak Installation"),
                dialog_body=_(
                    "No graphical software store or PackageKit service was found.\n"
                    "You can install Flatpak via terminal with this command:"
                ),
                fallback_command=flatpak_install_cmd,
            )
        ]

        actions.extend(
            build_store_search_actions(
                name,
                system_info.get("native_pm"),
                system_info,
                include_flatpak=False,
                include_snap=True,
            )
        )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Flatpak is Missing"),
                body_template.format(name=escape_markup(prettify_package_name(name))),
            ),
            actions=actions,
            close_label=_("OK"),
        )


# Handler for Flatpak application bundles (.flatpak)
class FlatpakBundleHandler(_FlatpakBaseHandler):
    mime_types = ("application/vnd.flatpak",)
    display_name = "Flatpak (.flatpak)"

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        if system_info.get("has_flatpak", False):
            return self._build_has_flatpak_result(
                name,
                filepath,
                _("Flatpak Bundle Ready to Deploy"),
                _(
                    "<b>{name}</b> is an offline Flatpak bundle (.flatpak).\n"
                    "Flatpak is installed on your system, so you can install this right away."
                ),
            )
        return self._build_no_flatpak_result(
            name,
            system_info,
            _(
                "<b>{name}</b> is a Flatpak bundle (.flatpak).\n"
                "Linux's favorite universal sandbox runtime is not installed on this machine."
            ),
        )


# Handler for Flatpak reference files (.flatpakref)
class FlatpakRefHandler(_FlatpakBaseHandler):
    mime_types = (
        "application/vnd.flatpak.ref",
        "application/vnd.flatpakref",
    )
    display_name = "Flatpak Reference (.flatpakref)"
    required_pm = "flatpak"

    def extract_name(self, filepath: str) -> str:
        if os.path.isfile(filepath):
            try:
                ref_title = None
                ref_name = None
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f.read(65536).splitlines():
                        line = line.strip()
                        if line.startswith("Title="):
                            ref_title = line.split("=", 1)[1].strip()
                        elif line.startswith("Name="):
                            ref_name = line.split("=", 1)[1].strip()
                if ref_title:
                    return ref_title
                if ref_name:
                    return ref_name
            except Exception:
                pass

        return super().extract_name(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        if system_info.get("has_flatpak", False):
            return self._build_has_flatpak_result(
                name,
                filepath,
                _("Flatpak Reference Ready to Install"),
                _(
                    "<b>{name}</b> is a Flatpak reference file (.flatpakref).\n"
                    "Flatpak is installed on your system — this file points to an online source "
                    "and can be installed directly."
                ),
            )
        return self._build_no_flatpak_result(
            name,
            system_info,
            _(
                "<b>{name}</b> is a Flatpak reference file (.flatpakref).\n"
                "Linux's favorite universal sandbox runtime is not installed on this machine."
            ),
        )
