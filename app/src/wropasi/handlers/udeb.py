# Debian installer micro-package (.udeb) handler.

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
    escape_markup,
    prettify_package_name,
)


class UdebHandler(BaseFormatHandler):
    mime_types = ("application/x-debian-udeb",)
    display_name = "Debian Installer Package (.udeb)"
    format_label = "Debian Installer Package (.udeb)"

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        name = base[:-5] if base.lower().endswith(".udeb") else base
        if "_" in name:
            name = name.split("_", 1)[0]
        return name or base

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display = prettify_package_name(name)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        has_dpkg_deb = shutil.which("dpkg-deb") is not None

        actions: list[Action] = []
        if has_dpkg_deb:
            actions.append(
                Action(
                    title=_("Inspect Package Metadata"),
                    subtitle=f"dpkg-deb -I {q_path}",
                    icon_name="dialog-information-symbolic",
                    action_type="command",
                    payload=f"dpkg-deb -I {q_path}",
                    dialog_heading=_("Inspect udeb"),
                    dialog_body=_("View control metadata of this udeb:"),
                )
            )
            actions.append(
                Action(
                    title=_("Extract Package"),
                    subtitle=f"dpkg-deb -x {q_path} extracted-udeb",
                    icon_name="folder-open-symbolic",
                    action_type="command",
                    payload=f"dpkg-deb -x {q_path} extracted-udeb",
                    dialog_heading=_("Extract udeb"),
                    dialog_body=_("Extract the contents into a local directory:"),
                )
            )
        else:
            actions.append(
                Action(
                    title=_("Inspect File"),
                    subtitle=f"less {q_path}",
                    icon_name="dialog-information-symbolic",
                    action_type="command",
                    payload=f"less {q_path}",
                    dialog_heading=_("Inspect udeb"),
                    dialog_body=_("dpkg-deb is missing; inspect the file directly:"),
                )
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Debian Installer Package (udeb)"),
                _(
                    "<b>{name}</b> is a Debian installer micro-package (.udeb) meant "
                    "for system installers, not for regular desktop installation."
                ).format(name=escape_markup(display)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
