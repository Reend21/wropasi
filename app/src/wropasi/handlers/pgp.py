# PGP/GPG key (.asc, .gpg, .pgp, .key) handler.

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

_PGP_SUFFIX_RE = re.compile(r"\.(?:asc|gpg|pgp|key)$", re.I)


class PgpKeyHandler(BaseFormatHandler):
    mime_types = (
        "application/pgp-keys",
        "application/pgp-signature",
        "application/x-pgp-key",
    )
    display_name = "PGP/GPG Key (.asc, .gpg, .pgp, .key)"
    format_label = "PGP/GPG Key (.asc, .gpg, .pgp, .key)"
    required_pm = "gpg"

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        name = _PGP_SUFFIX_RE.sub("", base)
        return clean_package_name(name) or base

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        abs_path = os.path.abspath(filepath)
        q_path = shlex.quote(abs_path)
        has_gpg = bool(
            system_info.get("has_gpg", shutil.which("gpg") is not None)
        )

        actions: list[Action] = []
        if has_gpg:
            inspect_cmd = f"gpg --show-keys {q_path}"
            import_cmd = f"gpg --import {q_path}"
            actions.append(
                Action(
                    title=_("Inspect PGP Key"),
                    subtitle=inspect_cmd,
                    icon_name="dialog-information-symbolic",
                    action_type="command",
                    payload=inspect_cmd,
                    dialog_heading=_("Inspect PGP Key"),
                    dialog_body=_("Show the key identifiers without importing:"),
                )
            )
            actions.append(
                Action(
                    title=_("Import PGP Key"),
                    subtitle=import_cmd,
                    icon_name="system-software-install-symbolic",
                    action_type="command",
                    payload=import_cmd,
                    dialog_heading=_("Import PGP Key"),
                    dialog_body=_(
                        "Run this command to import the key into your keyring:"
                    ),
                    danger=True,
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
                    dialog_heading=_("Inspect Key File"),
                    dialog_body=_("gpg is missing; inspect the key file directly:"),
                )
            )

        if has_gpg:
            return FormatResult(
                status=StatusInfo(
                    "emblem-ok-symbolic",
                    "success",
                    _("PGP Key File"),
                    _(
                        "<b>{name}</b> is a PGP/GPG key file. Inspect it before importing "
                        "into your keyring."
                    ).format(name=escape_markup(name)),
                ),
                actions=actions,
                close_label=_("OK"),
            )

        return FormatResult(
            status=StatusInfo(
                "dialog-warning-symbolic",
                "warning",
                _("GnuPG Not Found"),
                _(
                    "<b>{name}</b> is a PGP/GPG key file, but gpg is not installed "
                    "on this system."
                ).format(name=escape_markup(name)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
