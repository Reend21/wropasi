# Nix (.nix, .drv) format handler.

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

_NIX_STORE_HASH_RE = re.compile(r"^[a-z0-9]{32}-")


class NixHandler(BaseFormatHandler):
    mime_types = (
        "application/x-nix",
        "application/x-nix-derivation",
    )
    display_name = "Nix (.nix, .drv)"
    required_pm = "nix"

    @staticmethod
    def _is_drv(filepath: str) -> bool:
        return filepath.lower().endswith(".drv")

    def extract_name(self, filepath: str) -> str:
        base = os.path.basename(filepath)
        name = re.sub(r"\.(?:drv|nix)$", "", base, flags=re.I)
        name = _NIX_STORE_HASH_RE.sub("", name)
        return name or base or filepath

    def analyze(self, filepath: str, system_info: dict) -> FormatResult:
        name = self.extract_name(filepath)
        display_name = prettify_package_name(name)
        native_pm = system_info.get("native_pm")
        if "has_nix" in system_info:
            nix_available = native_pm == "nix" or bool(system_info["has_nix"])
        else:
            nix_available = native_pm == "nix" or shutil.which("nix") is not None

        if nix_available:
            q_path = shlex.quote(os.path.abspath(filepath))
            if self._is_drv(filepath):
                command = f"nix-store --realise {q_path}"
            else:
                command = f"nix-build {q_path}"

            return FormatResult(
                status=StatusInfo(
                    icon_name="dialog-information-symbolic",
                    css_class="success",
                    title=_("Nix is ready to build this!"),
                    body=_(
                        "<b>{name}</b> is a Nix expression or derivation. Nix is available "
                        "on your system, so you can build or realise it directly."
                    ).format(name=escape_markup(display_name)),
                ),
                actions=[
                    Action(
                        title=_("Build with Nix"),
                        subtitle=command,
                        icon_name="utilities-terminal-symbolic",
                        action_type="command",
                        payload=command,
                        dialog_heading=_("Nix Build Command"),
                        dialog_body=_(
                            "Run this command in your terminal to build or realise it with Nix:"
                        ),
                    )
                ],
                close_label=_("OK"),
                close_suggested=False,
            )

        actions = [
            Action(
                title=_("Download Nix"),
                subtitle=_(
                    "Install the Nix package manager from the official website"
                ),
                icon_name="web-browser-symbolic",
                action_type="url",
                payload="https://nixos.org/download/",
            )
        ]
        actions.extend(
            build_store_search_actions(
                name,
                native_pm,
                system_info,
                include_repo_search=bool(native_pm),
            )
        )

        return FormatResult(
            status=StatusInfo(
                icon_name="dialog-warning-symbolic",
                css_class="warning",
                title=_("Nix is not installed"),
                body=_(
                    "<b>{name}</b> is a Nix expression or derivation, but <b>Nix</b> "
                    "is not installed on your system.\nInstall Nix first, then build "
                    "or realise this file."
                ).format(name=escape_markup(display_name)),
            ),
            actions=actions,
            close_label=_("OK"),
        )
