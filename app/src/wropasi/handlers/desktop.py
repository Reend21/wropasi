# Desktop Entry (.desktop) handler.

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
)


class DesktopEntryHandler(BaseFormatHandler):
    mime_types = ("application/x-desktop",)
    display_name = ".desktop (Desktop Entry)"
    format_label = ".desktop (Desktop Entry)"

    def extract_name(self, filepath: str) -> str:
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh.read(32768).splitlines():
                        if line.startswith("Name="):
                            value = line.split("=", 1)[1].strip()
                            if value:
                                return value
            except OSError:
                pass
        return clean_package_name(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        exec_line = ""
        entry_type = ""
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh.read(32768).splitlines():
                        if line.startswith("Exec="):
                            exec_line = line.split("=", 1)[1].strip()
                        elif line.startswith("Type="):
                            entry_type = line.split("=", 1)[1].strip()
            except OSError:
                pass

        actions: list[Action] = []
        if exec_line:
            actions.append(
                Action(
                    title=_("Inspect Exec Command"),
                    subtitle=exec_line,
                    icon_name="utilities-terminal-symbolic",
                    action_type="command",
                    payload=exec_line,
                    dialog_heading=_("Desktop Entry Exec Command"),
                    dialog_body=_(
                        "This is the command recorded in the desktop entry. "
                        "Nothing is executed automatically; review it before running."
                    ),
                    danger=True,
                )
            )
        if shutil.which("desktop-file-validate"):
            validate_cmd = f"desktop-file-validate {q_path}"
        else:
            validate_cmd = f"gtk-launch {q_path}"
        actions.append(
            Action(
                title=_("Validate Desktop Entry"),
                subtitle=validate_cmd,
                icon_name="emblem-ok-symbolic",
                action_type="command",
                payload=validate_cmd,
                dialog_heading=_("Validate Desktop Entry"),
                dialog_body=_("Run this command to validate the desktop entry file:"),
            )
        )
        launch_cmd = f"xdg-open {q_path}"
        actions.append(
            Action(
                title=_("Open with Default Application"),
                subtitle=launch_cmd,
                icon_name="utilities-terminal-symbolic",
                action_type="command",
                payload=launch_cmd,
                dialog_heading=_("Open Desktop Entry"),
                dialog_body=_(
                    "Nothing is launched silently. Run this command only if you trust this file."
                ),
                danger=True,
            )
        )
        editor_cmd = f"xdg-open {q_path}"
        actions.append(
            Action(
                title=_("Open in Editor"),
                subtitle=editor_cmd,
                icon_name="accessories-text-editor-symbolic",
                action_type="command",
                payload=editor_cmd,
                dialog_heading=_("Open in Editor"),
                dialog_body=_("Open the desktop entry in your default text editor:"),
            )
        )

        body = _(
            "<b>{name}</b> is a desktop entry file. Desktop entries can launch "
            "arbitrary commands, so inspect the Exec line before trusting it."
        ).format(name=escape_markup(name))
        if entry_type:
            body += " " + _("Entry type: <b>{type}</b>.").format(
                type=escape_markup(entry_type)
            )
        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Desktop Entry — Review Before Launching"),
                body,
            ),
            actions=actions,
            close_label=_("OK"),
        )
