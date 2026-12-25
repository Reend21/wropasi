# Gentoo (.ebuild, .gpkg.tar, .tbz2) format handler.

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
    build_store_search_actions,
    escape_markup,
    prettify_package_name,
)

_GENTOO_SUFFIX_RE = re.compile(
    r"\.(?:ebuild|gpkg\.tar(?:\.\w+)?|tbz2)$", re.I
)


class GentooHandler(BaseFormatHandler):
    mime_types = (
        "application/x-gentoo-ebuild",
        "application/x-gentoo-gpkg-tar",
        "application/x-gentoo-tbz2",
    )
    display_name = "Gentoo (.ebuild, .gpkg.tar, .tbz2)"
    format_label = "Gentoo (.ebuild, .gpkg.tar, .tbz2)"
    required_pm = "portage"

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        name = _GENTOO_SUFFIX_RE.sub("", base)
        name = re.sub(r"-\d.*$", "", name)
        return name or base

    @staticmethod
    def _has_portage(system_info: dict) -> bool:
        if "has_portage" in system_info:
            return bool(system_info["has_portage"])
        if system_info.get("native_pm") in ("portage", "gentoo"):
            return True
        return shutil.which("emerge") is not None or shutil.which("ebuild") is not None

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display = prettify_package_name(name)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        lower = filepath.lower()
        has_portage = self._has_portage(system_info)

        if lower.endswith(".ebuild"):
            inspect_cmd = f"less {q_path}"
            install_cmd = f"sudo ebuild {q_path} manifest"
            fmt_label = ".ebuild"
        else:
            inspect_cmd = f"less {q_path}"
            install_cmd = f"sudo emerge --usepkg={q_path}"
            fmt_label = ".gpkg.tar" if ".gpkg.tar" in lower else ".tbz2"

        actions: list[Action] = []
        if has_portage:
            actions.append(
                Action(
                    title=_("Install with Portage"),
                    subtitle=install_cmd,
                    icon_name="system-software-install-symbolic",
                    action_type="command",
                    payload=install_cmd,
                    dialog_heading=_("Gentoo Portage"),
                    dialog_body=_("Run this command in your terminal:"),
                )
            )
        actions.append(
            Action(
                title=_("Inspect File"),
                subtitle=inspect_cmd,
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=inspect_cmd,
                dialog_heading=_("Inspect Gentoo File"),
                dialog_body=_("View the contents of this Gentoo file:"),
            )
        )
        copy_cmd = f"printf '%s\\n' {q_path}"
        actions.append(
            Action(
                title=_("Copy Path"),
                subtitle=abs_path,
                icon_name="edit-copy-symbolic",
                action_type="command",
                payload=copy_cmd,
                dialog_heading=_("Copy Path"),
                dialog_body=_("Copy the path to this file:"),
            )
        )

        if has_portage:
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("Gentoo Package Ready"),
                    _(
                        "<b>{name}</b> is a Gentoo {fmt} file and Portage is available "
                        "on your system."
                    ).format(
                        name=escape_markup(display),
                        fmt=escape_markup(fmt_label),
                    ),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        actions.extend(
            build_store_search_actions(
                name,
                system_info.get("native_pm"),
                system_info,
                include_repo_search=bool(system_info.get("native_pm")),
            )
        )
        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("Portage Not Found"),
                _(
                    "<b>{name}</b> is a Gentoo {fmt} file, but emerge/Portage is not "
                    "available on this system. You can still inspect the file."
                ).format(
                    name=escape_markup(display),
                    fmt=escape_markup(fmt_label),
                ),
            ),
            actions=actions,
            close_label=_("OK"),
        )
