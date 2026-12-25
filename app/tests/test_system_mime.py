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
from wropasi.constants import APP_ID, DESKTOP_ENTRY, MIME_TYPES, MIME_XML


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
                "application/vnd.debian.binary-package=org.gnome.Software.desktop;\n"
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

            with (
                mock.patch.dict(os.environ, env),
                mock.patch("wropasi.system.detect_native_pm", return_value="apt"),
            ):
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

                # Native .deb stays in .desktop MimeType= for Open With
                desktop_text = desktop_file.read_text(encoding="utf-8")
                self.assertIn("application/vnd.debian.binary-package", desktop_text)

                backup_data = json.loads(backup_file.read_text(encoding="utf-8"))
                self.assertEqual(backup_data.get("application/x-rpm"), "org.gnome.Software.desktop")
                self.assertNotIn("application/vnd.debian.binary-package", backup_data)
                self.assertNotIn("application/x-debian-udeb", backup_data)
                self.assertNotIn("application/x-debian-source", backup_data)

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
                self.assertEqual(diag["native_pm"], "apt")
                self.assertNotIn("application/vnd.debian.binary-package", diag["conflicts"])
                for native_mime in (
                    "application/vnd.debian.binary-package",
                    "application/x-debian-udeb",
                    "application/x-debian-source",
                ):
                    self.assertTrue(diag["associations"][native_mime]["skipped_native"])
                if shutil.which("xdg-mime"):
                    for mime in MIME_TYPES:
                        if not diag["associations"][mime]["skipped_native"]:
                            self.assertTrue(diag["associations"][mime]["is_wropasi"], msg=mime)
                    self.assertEqual(
                        diag["associations"]["application/vnd.debian.binary-package"]["default"],
                        "org.gnome.Software.desktop",
                    )

                mimeapps_text = mimeapps.read_text(encoding="utf-8")
                for native_mime in (
                    "application/vnd.debian.binary-package",
                    "application/x-debian-udeb",
                    "application/x-debian-source",
                ):
                    self.assertNotIn(f"{native_mime}={APP_ID}.desktop", mimeapps_text)

                # Now uninstall and verify clean removal + restoration
                system.desktop_uninstall()

                self.assertFalse(desktop_file.exists())
                self.assertFalse(mime_xml.exists())
                self.assertFalse(launcher.exists())
                self.assertFalse((data_home / "wropasi").exists())

                cleaned_text = mimeapps.read_text(encoding="utf-8")
                self.assertIn("# User MIME configuration = keep me!", cleaned_text)
                self.assertIn("text/plain=org.gnome.TextEditor.desktop;", cleaned_text)
                self.assertIn(
                    "application/vnd.debian.binary-package=org.gnome.Software.desktop;",
                    cleaned_text,
                )
                self.assertNotIn(f"{APP_ID}.desktop", cleaned_text)
                if shutil.which("xdg-mime"):
                    self.assertIn("application/x-rpm=org.gnome.Software.desktop", cleaned_text)

                cleaned_gnome = gnome_mimeapps.read_text(encoding="utf-8")
                self.assertNotIn(f"{APP_ID}.desktop", cleaned_gnome)
                self.assertIn("org.gnome.Software.desktop;", cleaned_gnome)

    def test_native_pm_mime_exclusion_mapping(self):
        cases = {
            "apt": {
                "application/vnd.debian.binary-package",
                "application/x-debian-udeb",
                "application/x-debian-source",
            },
            "dpkg": {
                "application/vnd.debian.binary-package",
                "application/x-debian-udeb",
                "application/x-debian-source",
            },
            "dnf": {"application/x-rpm", "application/x-rpm-source"},
            "zypper": {"application/x-rpm", "application/x-rpm-source"},
            "rpm": {"application/x-rpm", "application/x-rpm-source"},
            "pacman": {
                "application/x-archlinux-package",
                "application/x-archlinux-pkgbuild",
            },
            "pisi": {"application/x-pisi"},
            "eopkg": {"application/x-eopkg"},
            "xbps": {"application/x-xbps"},
            "apk": {"application/x-alpine-apk"},
            "nix": {"application/x-nix", "application/x-nix-derivation"},
            None: set(),
            "unknown-pm": set(),
        }
        for pm, expected_skipped in cases.items():
            active, skipped = system.get_mime_registration_plan(pm)
            self.assertEqual(set(skipped), expected_skipped, msg=f"pm={pm}")
            self.assertEqual(set(active) & set(skipped), set(), msg=f"pm={pm}")
            self.assertEqual(set(active) | set(skipped), set(MIME_TYPES), msg=f"pm={pm}")


class NixMimeDetectionTests(unittest.TestCase):
    def test_nix_mime_constants_and_assets(self):
        self.assertIn("application/x-nix", MIME_TYPES)
        self.assertIn("application/x-nix-derivation", MIME_TYPES)
        self.assertIn("nix;drv;", DESKTOP_ENTRY)
        for mime in ("application/x-nix", "application/x-nix-derivation"):
            self.assertIn(f'<mime-type type="{mime}">', MIME_XML)
        self.assertIn('glob pattern="*.nix"', MIME_XML)
        self.assertIn('glob pattern="*.drv"', MIME_XML)

        repo_root = Path(__file__).resolve().parents[2]
        mime_xml = (repo_root / "app" / "data" / "io.github.wropasi.mime.xml").read_text(
            encoding="utf-8"
        )
        desktop = (repo_root / "app" / "data" / "io.github.wropasi.desktop").read_text(
            encoding="utf-8"
        )
        for mime in ("application/x-nix", "application/x-nix-derivation"):
            self.assertIn(f'<mime-type type="{mime}">', mime_xml)
            self.assertIn(mime, desktop)
        self.assertIn('glob pattern="*.nix"', mime_xml)
        self.assertIn('glob pattern="*.drv"', mime_xml)

    def test_nix_pm_detection(self):
        self.assertEqual(system.PM_DISPLAY.get("nix"), "Nix")
        self.assertEqual(system.DISTRO_PM_MAP.get("nixos"), "nix")
        with mock.patch(
            "wropasi.system.shutil.which",
            side_effect=lambda cmd: "/usr/bin/nix" if cmd == "nix" else None,
        ):
            self.assertEqual(system._detect_native_pm_from_path(), "nix")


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


class DashboardAndSettingsTests(unittest.TestCase):
    def test_settings_and_autostart_roundtrip_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_home = Path(tmp) / "config"
            data_home = Path(tmp) / "data"
            bin_dir = Path(tmp) / "bin"
            with mock.patch.dict(
                os.environ,
                {
                    "XDG_CONFIG_HOME": str(config_home),
                    "XDG_DATA_HOME": str(data_home),
                    "XDG_BIN_HOME": str(bin_dir),
                },
            ):
                defaults = system.load_settings()
                self.assertTrue(defaults["auto_repo_search"])
                self.assertEqual(defaults["repo_search_timeout"], 3)
                self.assertTrue(defaults["show_context_chips"])
                self.assertTrue(defaults["allow_alien_suggestions"])
                self.assertFalse(defaults["serious_mode"])
                self.assertFalse(defaults["silent_compatible_mode"])
                self.assertEqual(defaults["search_engine"], "duckduckgo")
                self.assertEqual(defaults["store_priority"], "flatpak")
                self.assertEqual(defaults["preferred_terminal"], "")
                self.assertFalse(defaults["enable_logging"])

                system.save_settings(
                    {
                        "auto_repo_search": False,
                        "repo_search_timeout": 99,  # clamped to 10
                        "show_context_chips": False,
                        "allow_alien_suggestions": False,
                        "serious_mode": True,
                        "silent_compatible_mode": True,
                        "search_engine": "brave",
                        "store_priority": "snap",
                        "preferred_terminal": "kitty",
                        "enable_logging": True,
                    }
                )
                loaded = system.load_settings()
                self.assertFalse(loaded["auto_repo_search"])
                self.assertEqual(loaded["repo_search_timeout"], 10)
                self.assertFalse(loaded["show_context_chips"])
                self.assertFalse(loaded["allow_alien_suggestions"])
                self.assertTrue(loaded["serious_mode"])
                self.assertTrue(loaded["silent_compatible_mode"])
                self.assertEqual(loaded["search_engine"], "brave")
                self.assertEqual(loaded["store_priority"], "snap")
                self.assertEqual(loaded["preferred_terminal"], "kitty")
                self.assertTrue(loaded["enable_logging"])

                self.assertFalse(system.is_autostart_enabled())
                system.set_autostart(True)
                self.assertTrue(system.is_autostart_enabled())
                autostart_file = config_home / "autostart" / f"{APP_ID}.tray.desktop"
                content = autostart_file.read_text(encoding="utf-8")
                self.assertIn("--tray", content)
                system.set_autostart(False)
                self.assertFalse(system.is_autostart_enabled())

    def test_clear_trusted_appimages(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_home = Path(tmp) / "data"
            appimg = Path(tmp) / "Demo.AppImage"
            appimg.write_bytes(b"\x7fELFdemo")
            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(data_home)}):
                system.remember_appimage(str(appimg))
                self.assertEqual(system.count_trusted_appimages(), 1)
                removed = system.clear_trusted_appimages()
                self.assertEqual(removed, 1)
                self.assertEqual(system.count_trusted_appimages(), 0)

    def test_package_tools_info_structure(self):
        fake_sys = {
            "native_pm": "zypper",
            "arch": "x86_64",
            "has_flatpak": True,
            "has_snap": False,
            "has_alien": False,
        }
        tools = system.get_package_tools_info(fake_sys)
        by_id = {t["id"]: t for t in tools}
        self.assertIn("flatpak", by_id)
        self.assertIn("packagekit", by_id)
        self.assertIn("gearlever", by_id)
        self.assertTrue(by_id["flatpak"]["installed"])
        self.assertEqual(by_id["packagekit"]["pkg_name"], "PackageKit")
        self.assertFalse(by_id["gearlever"]["install_via_pk"])

    def test_tray_module_imports_and_builds_menu(self):
        from wropasi.tray import StatusNotifierTray

        tray = StatusNotifierTray(on_open=lambda _p: None, on_quit=lambda: None)
        node_id, root_props, children = tray._build_layout_node()
        self.assertEqual(node_id, 0)
        self.assertIn("children-display", root_props)
        self.assertGreaterEqual(len(children), 6)


class LocalRepoSearchTests(unittest.TestCase):
    def test_get_native_search_cmd_variants(self):
        self.assertEqual(
            system.get_native_search_cmd("vlc", {"native_pm": "apt"}),
            "apt-cache search vlc",
        )
        self.assertEqual(
            system.get_native_search_cmd("vlc", {"native_pm": "dnf"}),
            "dnf --cacheonly search vlc",
        )
        self.assertEqual(
            system.get_native_search_cmd("vlc", {"native_pm": "pacman"}),
            "pacman -Ss vlc",
        )
        self.assertEqual(
            system.get_native_search_cmd("vlc", {"native_pm": "zypper"}),
            "zypper --no-refresh search vlc",
        )

    def test_search_local_repo_found_and_not_found(self):
        import subprocess

        fake_ok = mock.MagicMock(returncode=0, stdout="Package: vlc\nVersion: 3.0\n")
        fake_miss = mock.MagicMock(returncode=1, stdout="")

        with (
            mock.patch("shutil.which", return_value="/usr/bin/apt-cache"),
            mock.patch("subprocess.run", return_value=fake_ok) as run_mock,
        ):
            self.assertEqual(
                system.search_local_repo("vlc", {"native_pm": "apt"}, timeout=3.0),
                "vlc",
            )
            self.assertEqual(run_mock.call_args.kwargs["timeout"], 3.0)

        with (
            mock.patch("shutil.which", return_value="/usr/bin/apt-cache"),
            mock.patch("subprocess.run", return_value=fake_miss),
        ):
            self.assertIsNone(
                system.search_local_repo("missing-pkg", {"native_pm": "apt"}, timeout=3.0)
            )

        with (
            mock.patch("shutil.which", return_value="/usr/bin/pacman"),
            mock.patch(
                "subprocess.run",
                side_effect=subprocess.TimeoutExpired(["pacman", "-Si", "vlc"], 3.0),
            ),
        ):
            self.assertIsNone(
                system.search_local_repo("vlc", {"native_pm": "pacman"}, timeout=3.0)
            )

    def test_search_local_repo_rejects_empty_and_flag_like_names(self):
        self.assertIsNone(system.search_local_repo("", {"native_pm": "apt"}))
        self.assertIsNone(system.search_local_repo("--all", {"native_pm": "apt"}))

    def test_incompatible_handler_includes_repo_search_action_first(self):
        from wropasi.handlers.deb import DebHandler

        result = DebHandler().analyze(
            "/tmp/vlc_3.0_amd64.deb",
            {"native_pm": "dnf", "has_flatpak": True, "has_snap": False, "has_alien": False},
        )
        self.assertGreaterEqual(len(result.actions), 1)
        self.assertEqual(result.actions[0].action_type, "repo_search")
        self.assertEqual(result.actions[0].payload, "vlc")
        self.assertEqual(result.actions[0].matched_arch, "")

    def test_arch_mismatch_sets_matched_arch_on_repo_search(self):
        from wropasi.handlers.deb import DebHandler

        result = DebHandler().analyze(
            "/tmp/vlc_3.0_arm64.deb",
            {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True, "has_snap": False, "has_alien": False},
        )
        self.assertGreaterEqual(len(result.actions), 1)
        self.assertEqual(result.actions[0].action_type, "repo_search")
        self.assertEqual(result.actions[0].matched_arch, "x86_64")

    def test_prettify_package_name_cleans_display_names(self):
        from wropasi.handlers.base import prettify_package_name

        self.assertEqual(prettify_package_name("vlc"), "Vlc")
        self.assertEqual(prettify_package_name("org.mozilla.firefox"), "Mozilla Firefox")
        self.assertEqual(prettify_package_name("com.spotify.Client"), "Spotify Client")
        self.assertEqual(prettify_package_name("io.github.reend.wropasi"), "Github Reend Wropasi")
        self.assertEqual(prettify_package_name("org.videolan.VLC"), "Videolan VLC")
        self.assertEqual(prettify_package_name("VSCodium"), "VSCodium")
        self.assertEqual(prettify_package_name("myapp_9f8e7d6c5b4a"), "Myapp")
        self.assertEqual(prettify_package_name("cool-app-linux-a1b2c3d4"), "Cool App")

    def test_diagnostic_logging_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_home = Path(tmp) / "config"
            state_home = Path(tmp) / "state"
            with mock.patch.dict(
                os.environ,
                {"XDG_CONFIG_HOME": str(config_home), "XDG_STATE_HOME": str(state_home)},
            ):
                system.write_log("should not be written")
                self.assertFalse(system.get_log_path().exists())

                system.save_settings({"enable_logging": True})
                system.write_log("test entry")
                log_path = system.get_log_path()
                self.assertTrue(log_path.is_file())
                self.assertIn("test entry", log_path.read_text(encoding="utf-8"))

                self.assertTrue(system.clear_log_file())
                self.assertFalse(log_path.exists())

    def test_is_package_installed_and_warning_notice(self):
        from wropasi.handlers.deb import DebHandler

        fake_ok = mock.MagicMock(returncode=0, stdout="install ok installed")
        fake_no = mock.MagicMock(returncode=1, stdout="")

        with (
            mock.patch("shutil.which", return_value="/usr/bin/dpkg-query"),
            mock.patch("subprocess.run", return_value=fake_ok),
        ):
            self.assertTrue(system.is_package_installed("vlc", {"native_pm": "apt"}))
            res = DebHandler().analyze(
                "/tmp/vlc_3.0_amd64.deb",
                {"native_pm": "apt", "arch": "x86_64", "has_flatpak": True},
            )
            self.assertEqual(res.status.css_class, "warning")

        with (
            mock.patch("shutil.which", return_value="/usr/bin/dpkg-query"),
            mock.patch("subprocess.run", return_value=fake_no),
        ):
            self.assertFalse(system.is_package_installed("vlc", {"native_pm": "apt"}))

    def test_windows_extensions_return_in_development_notice(self):
        from wropasi.handlers import get_unsupported_result

        for ext in (".exe", ".msi", ".msix", ".appx", ".msu", ".cab", ".dll"):
            res = get_unsupported_result(f"/tmp/sample{ext}")
            self.assertIsNotNone(res, f"Missing placeholder for {ext}")
            self.assertIn(ext, res.status.body)


if __name__ == "__main__":
    unittest.main()
