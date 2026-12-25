# AppStream metadata (.metainfo.xml / .appdata.xml) handler.

from __future__ import annotations

import os
import re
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


class AppStreamHandler(BaseFormatHandler):
    mime_types = ("application/x-appstream",)
    display_name = "AppStream Metadata (.metainfo.xml)"
    format_label = "AppStream Metadata (.metainfo.xml)"
    required_pm = "appstream"

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    content = fh.read(65536)
                for tag in ("id", "name"):
                    match = re.search(
                        rf"<{tag}[^>]*>\s*([^<]+?)\s*</{tag}>",
                        content,
                        re.I,
                    )
                    if match:
                        return match.group(1).strip()
            except OSError:
                pass
        name = re.sub(r"\.(?:metainfo|appdata)\.xml$", "", base, flags=re.I)
        if name == base:
            name = re.sub(r"\.xml$", "", base, flags=re.I)
        return clean_package_name(name) or base

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display = prettify_package_name(name)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        has_appstreamcli = bool(
            system_info.get(
                "has_appstreamcli", shutil.which("appstreamcli") is not None
            )
        )
        actions: list[Action] = []
        if has_appstreamcli:
            validate_cmd = f"appstreamcli validate --no-net {q_path}"
            actions.append(
                Action(
                    title=_("Validate Metadata"),
                    subtitle=validate_cmd,
                    icon_name="emblem-ok-symbolic",
                    action_type="command",
                    payload=validate_cmd,
                    dialog_heading=_("Validate AppStream Metadata"),
                    dialog_body=_("Validate the AppStream metadata file:"),
                )
            )
            view_cmd = f"appstreamcli get {shlex.quote(name)}"
        else:
            view_cmd = f"less {q_path}"
        actions.append(
            Action(
                title=_("View Metadata"),
                subtitle=view_cmd,
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=view_cmd,
                dialog_heading=_("View AppStream Metadata"),
                dialog_body=_("View this AppStream metadata file:"),
            )
        )

        if has_appstreamcli:
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("AppStream Metadata Ready"),
                    _(
                        "<b>{name}</b> is AppStream metadata. appstreamcli is available "
                        "so you can validate this file."
                    ).format(name=escape_markup(display)),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("appstreamcli Not Found"),
                _(
                    "<b>{name}</b> is AppStream metadata, but appstreamcli is not "
                    "installed on this system."
                ).format(name=escape_markup(display)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
