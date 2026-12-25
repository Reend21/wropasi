# RPM source package (.src.rpm, .nosrc.rpm, .spm) handler.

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
    escape_markup,
    prettify_package_name,
)

_SRCRPM_SUFFIX_RE = re.compile(r"\.(?:src\.rpm|nosrc\.rpm|spm)$", re.I)


class SrcRpmHandler(BaseFormatHandler):
    mime_types = ("application/x-rpm-source",)
    display_name = "RPM Source Package (.src.rpm)"
    format_label = "RPM Source Package (.src.rpm)"
    required_pm = "rpm"

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        name = _SRCRPM_SUFFIX_RE.sub("", base)
        name = re.sub(r"-\d.*$", "", name)
        return name or base

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display = prettify_package_name(name)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        has_rpmbuild = bool(
            system_info.get("has_rpmbuild", shutil.which("rpmbuild") is not None)
        )
        has_mock = bool(
            system_info.get("has_mock", shutil.which("mock") is not None)
        )
        has_rpm = shutil.which("rpm") is not None

        inspect_cmd = (
            f"rpm -qpi {q_path}" if has_rpm else f"less {q_path}"
        )
        actions: list[Action] = [
            Action(
                title=_("Inspect Source Package"),
                subtitle=inspect_cmd,
                icon_name="dialog-information-symbolic",
                action_type="command",
                payload=inspect_cmd,
                dialog_heading=_("Inspect Source RPM"),
                dialog_body=_("View metadata of the source package:"),
            )
        ]
        if has_mock:
            actions.insert(
                0,
                Action(
                    title=_("Rebuild with Mock"),
                    subtitle=f"mock --rebuild {q_path}",
                    icon_name="utilities-terminal-symbolic",
                    action_type="command",
                    payload=f"mock --rebuild {q_path}",
                    dialog_heading=_("Rebuild Source RPM"),
                    dialog_body=_("Rebuild the source package with Mock:"),
                ),
            )
        elif has_rpmbuild:
            actions.insert(
                0,
                Action(
                    title=_("Rebuild with rpmbuild"),
                    subtitle=f"rpmbuild --rebuild {q_path}",
                    icon_name="utilities-terminal-symbolic",
                    action_type="command",
                    payload=f"rpmbuild --rebuild {q_path}",
                    dialog_heading=_("Rebuild Source RPM"),
                    dialog_body=_("Rebuild the source package with rpmbuild:"),
                ),
            )

        if has_mock or has_rpmbuild:
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("Source RPM Ready to Rebuild"),
                    _(
                        "<b>{name}</b> is an RPM source package. It is meant for rebuilding "
                        "packages from source rather than direct installation."
                    ).format(name=escape_markup(display)),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("RPM Build Tools Missing"),
                _(
                    "<b>{name}</b> is an RPM source package, but neither rpmbuild nor "
                    "mock was found on this system."
                ).format(name=escape_markup(display)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
