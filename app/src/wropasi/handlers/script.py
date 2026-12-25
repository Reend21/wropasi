# Shell script (.sh) handler.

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


class ShellScriptHandler(BaseFormatHandler):
    mime_types = (
        "application/x-shellscript",
        "text/x-shellscript",
    )
    display_name = "Shell Script (.sh)"
    format_label = "Shell Script (.sh)"

    def extract_name(self, filepath: str) -> str:
        return clean_package_name(filepath)

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        shell = "bash" if shutil.which("bash") else ("sh" if shutil.which("sh") else "")
        inspect_cmd = f"{shell} -n {q_path}" if shell else f"cat {q_path}"
        run_cmd = f"chmod +x {q_path} && {q_path}"
        editor_cmd = f"xdg-open {q_path}"

        actions = [
            Action(
                title=_("Inspect Script Syntax"),
                subtitle=inspect_cmd,
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=inspect_cmd,
                dialog_heading=_("Inspect Shell Script"),
                dialog_body=_("Check the script without executing it:"),
            ),
            Action(
                title=_("Make Executable and Run in Terminal"),
                subtitle=run_cmd,
                icon_name="utilities-terminal-symbolic",
                action_type="command",
                payload=run_cmd,
                dialog_heading=_("Run Shell Script"),
                dialog_body=_(
                    "Shell scripts can change your system or run any command. "
                    "Read the script carefully before running this command."
                ),
                danger=True,
            ),
            Action(
                title=_("Open in Editor"),
                subtitle=editor_cmd,
                icon_name="accessories-text-editor-symbolic",
                action_type="command",
                payload=editor_cmd,
                dialog_heading=_("Open Shell Script"),
                dialog_body=_("Open the script in your default editor:"),
            ),
            Action(
                title=_("Copy Path"),
                subtitle=abs_path,
                icon_name="edit-copy-symbolic",
                action_type="command",
                payload=f"printf '%s\\n' {q_path}",
                dialog_heading=_("Copy Script Path"),
                dialog_body=_("Copy the path to this shell script:"),
            ),
        ]

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Shell Script — Inspect Before Running"),
                _(
                    "<b>{name}</b> is a shell script, not an installable package. "
                    "It will never be executed automatically; inspect its contents first."
                ).format(name=escape_markup(name)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
