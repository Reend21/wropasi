# Debian source package (.dsc, .changes) handler.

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
)


class DebSourceHandler(BaseFormatHandler):
    mime_types = ("application/x-debian-source",)
    display_name = "Debian Source Package (.dsc, .changes)"
    format_label = "Debian Source Package (.dsc, .changes)"
    required_pm = "dpkg"

    def extract_name(self, filepath: str) -> str:
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh.read(32768).splitlines():
                        if line.startswith(("Source:", "Source ")):
                            sep = ":" if ":" in line else " "
                            value = line.split(sep, 1)[1].strip()
                            if value:
                                return value
            except OSError:
                pass
        base = os.path.basename(filepath)
        name = re.sub(r"\.(?:dsc|changes)$", "", base, flags=re.I)
        if "_" in name:
            name = name.split("_", 1)[0]
        return clean_package_name(name) or base

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        lower = filepath.lower()
        has_dpkg_source = bool(
            system_info.get(
                "has_dpkg_source", shutil.which("dpkg-source") is not None
            )
        )
        has_debuild = bool(
            system_info.get("has_debuild", shutil.which("debuild") is not None)
        )
        has_sbuild = bool(
            system_info.get("has_sbuild", shutil.which("sbuild") is not None)
        )

        actions: list[Action] = [
            Action(
                title=_("Inspect Source Metadata"),
                subtitle=f"less {q_path}",
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=f"less {q_path}",
                dialog_heading=_("Inspect Debian Source Metadata"),
                dialog_body=_("View the source control file:"),
            )
        ]

        if lower.endswith(".dsc") and has_dpkg_source:
            extract_cmd = f"dpkg-source -x {q_path}"
            actions.append(
                Action(
                    title=_("Extract Source Package"),
                    subtitle=extract_cmd,
                    icon_name="folder-open-symbolic",
                    action_type="command",
                    payload=extract_cmd,
                    dialog_heading=_("Extract Debian Source"),
                    dialog_body=_("Extract and unpack the source package:"),
                )
            )
        if has_sbuild and lower.endswith(".dsc"):
            build_cmd = f"sbuild {q_path}"
            tool = "sbuild"
        elif has_debuild:
            build_cmd = f"debuild -us -uc"
            tool = "debuild"
        elif has_dpkg_source:
            build_cmd = f"dpkg-source -x {q_path} && cd $(basename {q_path} .dsc) && dpkg-buildpackage -b -us -uc"
            tool = "dpkg-buildpackage"
        else:
            build_cmd = ""
            tool = ""

        if build_cmd:
            actions.append(
                Action(
                    title=_("Build with {tool}").format(tool=tool),
                    subtitle=build_cmd,
                    icon_name="utilities-terminal-symbolic",
                    action_type="command",
                    payload=build_cmd,
                    dialog_heading=_("Build Debian Source Package"),
                    dialog_body=_("Run this command to build the package:"),
                )
            )
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("Debian Source Package Ready"),
                    _(
                        "<b>{name}</b> is a Debian source control file. Build tooling "
                        "is available to inspect or build it."
                    ).format(name=escape_markup(name)),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Debian Source Tools Missing"),
                _(
                    "<b>{name}</b> is a Debian source control file, but dpkg-source, "
                    "debuild and sbuild were not found on this system."
                ).format(name=escape_markup(name)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
