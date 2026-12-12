"""Isolated XDG desktop/MIME integration, security, and CLI tests for wropasi."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wropasi import system
from wropasi.app import _resolve_cli_target
from wropasi.constants import APP_ID, MIME_TYPES


class SecurityAndTrustTests(unittest.TestCase):
    def test_appimage_remember_verifies_sha256_on_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_home = Path(tmp) / "data"
            appimg = Path(tmp) / "Sample-1.0-x86_64.AppImage"
            appimg.write_bytes(b"\x7fELF" + b"A" * 64)

            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(data_home)}):
                self.assertFalse(system.is_appimage_remembered(str(appimg)))
                system.remember_appimage(str(appimg))
                self.assertTrue(system.is_appimage_remembered(str(appimg)))

                # Tamper with binary -> trust must be invalidated
                appimg.write_bytes(b"\x7fELF" + b"B" * 64)
                self.assertFalse(system.is_appimage_remembered(str(appimg)))

    def test_appimage_remember_supports_legacy_string_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_home = Path(tmp) / "data"
            appimg = Path(tmp) / "Legacy.AppImage"
            appimg.write_bytes(b"legacy")

            trusted_path = data_home / "wropasi" / "trusted_appimages.json"
            trusted_path.parent.mkdir(parents=True, exist_ok=True)
            trusted_path.write_text(json.dumps([os.path.realpath(appimg)]), encoding="utf-8")

            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(data_home)}):
                self.assertTrue(system.is_appimage_remembered(str(appimg)))

    def test_launch_appimage_sets_only_user_exec_bit(self):
        with tempfile.TemporaryDirectory() as tmp:
            appimg = Path(tmp) / "Tool.AppImage"
            appimg.write_bytes(b"#!/bin/sh\nexit 0\n")
            appimg.chmod(0o644)

            with mock.patch("subprocess.Popen") as popen_mock:
                system.launch_appimage(str(appimg))
                popen_mock.assert_called_once()

            mode = stat.S_IMODE(appimg.stat().st_mode)
            self.assertTrue(mode & stat.S_IXUSR)
            self.assertFalse(mode & stat.S_IXOTH)

    def test_native_install_cmd_quotes_pkg_and_reuses_system_info(self):
        with mock.patch("wropasi.system.get_system_info") as mock_info:
            cmd = system.get_native_install_cmd(
                "pkg; rm -rf /", system_info={"native_pm": "apt"}
            )
            mock_info.assert_not_called()
            self.assertEqual(cmd, "sudo apt install 'pkg; rm -rf /'")


class IsolatedXdgIntegrationTests(unittest.TestCase):
    def test_install_backup_diagnose_and_uninstall_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_home = root / "xdg_data"
            config_home = root / "xdg_config"
            bin_dir = root / "bin"
            cache_home = root / "xdg_cache"
            data_home.mkdir()
            config_home.mkdir()
            bin_dir.mkdir()
            cache_home.mkdir()

            # Pre-existing mimeapps.list with a comment, an unrelated handler, and a backupable handler
            fake_sys_apps = root / "sys_data" / "applications"
            fake_sys_apps.mkdir(parents=True)
            (fake_sys_apps / "org.gnome.Software.desktop").write_text(
                "[Desktop Entry]\nName=Software\nExec=true\nType=Application\n", encoding="utf-8"
            )

            mimeapps = config_home / "mimeapps.list"
            mimeapps.write_text(
                "# User MIME configuration = keep me!\n"
                "[Default Applications]\n"
                "application/x-rpm=org.gnome.Software.desktop;\n"
                "text/plain=org.gnome.TextEditor.desktop;\n",
                encoding="utf-8",
            )
            gnome_mimeapps = config_home / "gnome-mimeapps.list"
            gnome_mimeapps.write_text(
                "[Default Applications]\n"
                f"application/x-rpm={APP_ID}.desktop;org.gnome.Software.desktop;\n",
                encoding="utf-8",
            )

            env = {
                "XDG_DATA_HOME": str(data_home),
                "XDG_CONFIG_HOME": str(config_home),
                "XDG_BIN_HOME": str(bin_dir),
                "XDG_CACHE_HOME": str(cache_home),
                "XDG_DATA_DIRS": str(root / "sys_data"),
                "XDG_CURRENT_DESKTOP": "",
            }

            with mock.patch.dict(os.environ, env):
                system.desktop_install()

                desktop_file = data_home / "applications" / f"{APP_ID}.desktop"
                mime_xml = data_home / "mime" / "packages" / f"{APP_ID}.mime.xml"
                launcher = bin_dir / "wropasi"
                backup_file = data_home / "wropasi" / "mime_backup.json"

                self.assertTrue(desktop_file.is_file())
                self.assertTrue(mime_xml.is_file())
                self.assertTrue(launcher.is_file())
                self.assertTrue(os.access(launcher, os.X_OK))
                self.assertTrue(backup_file.is_file())

                backup_data = json.loads(backup_file.read_text(encoding="utf-8"))
                self.assertEqual(backup_data.get("application/x-rpm"), "org.gnome.Software.desktop")

                if shutil.which("desktop-file-validate"):
                    proc = subprocess.run(
                        ["desktop-file-validate", str(desktop_file)],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

                diag = system.diagnose_mime_integration()
                self.assertTrue(diag["desktop_file_installed"])
                self.assertTrue(diag["mime_xml_installed"])
                if shutil.which("xdg-mime"):
                    for mime in MIME_TYPES:
                        self.assertTrue(diag["associations"][mime]["is_wropasi"], msg=mime)

                # Now uninstall and verify clean removal + restoration
                system.desktop_uninstall()

                self.assertFalse(desktop_file.exists())
                self.assertFalse(mime_xml.exists())
                self.assertFalse(launcher.exists())
                self.assertFalse((data_home / "wropasi").exists())

                cleaned_text = mimeapps.read_text(encoding="utf-8")
                self.assertIn("# User MIME configuration = keep me!", cleaned_text)
                self.assertIn("text/plain=org.gnome.TextEditor.desktop;", cleaned_text)
                self.assertNotIn(f"{APP_ID}.desktop", cleaned_text)
                if shutil.which("xdg-mime"):
                    self.assertIn("application/x-rpm=org.gnome.Software.desktop", cleaned_text)

                cleaned_gnome = gnome_mimeapps.read_text(encoding="utf-8")
                self.assertNotIn(f"{APP_ID}.desktop", cleaned_gnome)
                self.assertIn("org.gnome.Software.desktop;", cleaned_gnome)


class CliTests(unittest.TestCase):
    def test_resolve_cli_target_file_uri(self):
        self.assertEqual(
            _resolve_cli_target("file:///tmp/my%20pkg%20(1).deb"),
            "/tmp/my pkg (1).deb",
        )
        self.assertEqual(_resolve_cli_target("/tmp/plain.rpm"), "/tmp/plain.rpm")

    def test_cli_flags_and_errors(self):
        app_src = str(Path(__file__).resolve().parent.parent / "src")
        env = dict(os.environ, PYTHONPATH=app_src)

        for args in (["--help"], ["--version"], ["--test", "list"], ["--diagnose"]):
            proc = subprocess.run(
                [sys.executable, "-m", "wropasi", *args],
                capture_output=True,
                text=True,
                env=env,
                timeout=10,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{args}: {proc.stderr}")

        proc_missing = subprocess.run(
            [sys.executable, "-m", "wropasi", "--", "-nonexistent.deb"],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(proc_missing.returncode, 1)
        self.assertIn("-nonexistent.deb", proc_missing.stderr)


class SoftwareStoreFallbackTests(unittest.TestCase):
    def test_deb_packagekit_fallback_launches_ubuntu_app_center(self):
        from wropasi.app import WropasiWindow
        from wropasi.handlers.base import Action

        fake_win = mock.MagicMock(spec=WropasiWindow)
        fake_win._find_store_executable = WropasiWindow._find_store_executable
        fake_win._launch_first_available_store = (
            lambda stores: WropasiWindow._launch_first_available_store(fake_win, stores)
        )

        def fake_call_async(_method, _arg, on_fallback):
            on_fallback()

        fake_win._call_packagekit_async.side_effect = fake_call_async

        action = Action(
            title="Open with Software Center",
            subtitle="",
            icon_name="system-software-install-symbolic",
            action_type="packagekit_file",
            payload="/tmp/sample_1.0_amd64.deb",
            fallback_command="sudo apt install /tmp/sample_1.0_amd64.deb",
        )

        with (
            mock.patch(
                "shutil.which",
                side_effect=lambda name: "/snap/bin/snap-store" if name == "snap-store" else None,
            ),
            mock.patch("subprocess.Popen") as popen_mock,
        ):
            WropasiWindow._exec_packagekit_file(fake_win, action)

        popen_mock.assert_called_once_with(
            ["/snap/bin/snap-store", "/tmp/sample_1.0_amd64.deb"],
            start_new_session=True,
        )
        fake_win._show_command_dialog.assert_not_called()

    def test_flatpak_packagekit_fallback_skips_snap_store(self):
        from wropasi.app import WropasiWindow
        from wropasi.handlers.base import Action

        fake_win = mock.MagicMock(spec=WropasiWindow)
        fake_win._find_store_executable = WropasiWindow._find_store_executable
        fake_win._launch_first_available_store = (
            lambda stores: WropasiWindow._launch_first_available_store(fake_win, stores)
        )

        def fake_call_async(_method, _arg, on_fallback):
            on_fallback()

        fake_win._call_packagekit_async.side_effect = fake_call_async

        action = Action(
            title="Open with Software Center",
            subtitle="",
            icon_name="system-software-install-symbolic",
            action_type="packagekit_file",
            payload="/tmp/sample.flatpak",
            fallback_command="flatpak install /tmp/sample.flatpak",
        )

        with (
            mock.patch(
                "shutil.which",
                side_effect=lambda name: "/snap/bin/snap-store" if name == "snap-store" else None,
            ),
            mock.patch("subprocess.Popen") as popen_mock,
        ):
            WropasiWindow._exec_packagekit_file(fake_win, action)

        popen_mock.assert_not_called()
        fake_win._show_command_dialog.assert_called_once()


if __name__ == "__main__":
    unittest.main()
