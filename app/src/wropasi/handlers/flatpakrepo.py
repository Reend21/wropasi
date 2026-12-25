# Flatpak repository (.flatpakrepo) handler.

from __future__ import annotations

import os
import shlex
import shutil

from ..i18n import _
from .base import (
    Action,
    BaseFormatHandler,
    FormatResult,
    StatusInfo,
    clean_package_name,
    escape_markup,
    prettify_package_name,
)
from ..system import get_native_install_cmd


class FlatpakRepoHandler(BaseFormatHandler):
    mime_types = ("application/vnd.flatpak.repo",)
    display_name = "Flatpak Repository (.flatpakrepo)"
    format_label = "Flatpak Repository (.flatpakrepo)"
    required_pm = "flatpak"

    def extract_name(self, filepath: str) -> str:
        if os.path.isfile(filepath):
            try:
                title = None
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh.read(65536).splitlines():
                        if line.strip().startswith("Title="):
                            title = line.split("=", 1)[1].strip()
                            break
                if title:
                    return title
            except OSError:
                pass
        return clean_package_name(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display = prettify_package_name(name)
        abs_path = os.path.abspath(filepath)
        source = abs_path
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh.read(65536).splitlines():
                        if line.strip().startswith("Url="):
                            url = line.split("=", 1)[1].strip()
                            if url:
                                source = url
                            break
            except OSError:
                pass

        has_flatpak = bool(system_info.get("has_flatpak", shutil.which("flatpak") is not None))
        add_cmd = (
            f"flatpak remote-add --if-not-exists {shlex.quote(name)} "
            f"{shlex.quote(source)}"
        )
        actions: list[Action] = []
        if has_flatpak:
            actions.append(
                Action(
                    title=_("Add Flatpak Repository"),
                    subtitle=add_cmd,
                    icon_name="system-software-install-symbolic",
                    action_type="command",
                    payload=add_cmd,
                    dialog_heading=_("Add Flatpak Remote"),
                    dialog_body=_("Run this command to add the repository:"),
                )
            )
        view_cmd = f"less {shlex.quote(abs_path)}"
        actions.append(
            Action(
                title=_("Inspect Repository File"),
                subtitle=view_cmd,
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=view_cmd,
                dialog_heading=_("Inspect Flatpak Repository"),
                dialog_body=_("View the contents of the repository configuration:"),
            )
        )

        if has_flatpak:
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("Flatpak Repository Ready"),
                    _(
                        "<b>{name}</b> is a Flatpak repository configuration. "
                        "Flatpak is installed, so you can add this remote."
                    ).format(name=escape_markup(display)),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        install_cmd = get_native_install_cmd("flatpak", system_info=system_info)
        actions.append(
            Action(
                title=_("Install Flatpak"),
                subtitle=install_cmd,
                icon_name="folder-download-symbolic",
                action_type="command",
                payload=install_cmd,
                dialog_heading=_("Install Flatpak"),
                dialog_body=_("Install Flatpak first, then add this repository:"),
            )
        )
        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Flatpak is Missing"),
                _(
                    "<b>{name}</b> is a Flatpak repository configuration, but Flatpak "
                    "is not installed on this system."
                ).format(name=escape_markup(display)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
