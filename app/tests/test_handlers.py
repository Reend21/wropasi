"""Unit and regression tests for wropasi format handlers and MIME resolution."""

from __future__ import annotations

import io
import os
import plistlib
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from wropasi.handlers import (
    get_handler,
    get_unknown_result,
    get_unsupported_result,
)
from wropasi.handlers.apk import AlpineApkHandler
from wropasi.handlers.appimage import AppImageHandler
from wropasi.handlers.deb import DebHandler
from wropasi.handlers.eopkg import EopkgHandler
from wropasi.handlers.flatpak import FlatpakBundleHandler, FlatpakRefHandler
from wropasi.handlers.nix import NixHandler
from wropasi.handlers.pacman import PKGBUILDHandler, PkgTarHandler
from wropasi.handlers.pisi import PisiHandler
from wropasi.handlers.rpm import RpmHandler
from wropasi.handlers.snap import SnapHandler
from wropasi.handlers.xbps import XbpsHandler


class HandlerResolutionTests(unittest.TestCase):
    def test_mime_type_direct_lookup(self):
        self.assertIsInstance(get_handler("application/vnd.debian.binary-package"), DebHandler)
        self.assertIsInstance(get_handler("application/x-rpm"), RpmHandler)
        self.assertIsInstance(get_handler("application/vnd.flatpak"), FlatpakBundleHandler)
        self.assertIsInstance(get_handler("application/vnd.flatpak.ref"), FlatpakRefHandler)
        self.assertIsInstance(get_handler("application/vnd.flatpakref"), FlatpakRefHandler)
        self.assertIsInstance(get_handler("application/vnd.snap"), SnapHandler)
        self.assertIsInstance(get_handler("application/vnd.appimage"), AppImageHandler)
        self.assertIsInstance(get_handler("application/x-archlinux-package"), PkgTarHandler)
        self.assertIsInstance(get_handler("application/x-archlinux-pkgbuild"), PKGBUILDHandler)
        self.assertIsInstance(get_handler("application/x-pisi"), PisiHandler)
        self.assertIsInstance(get_handler("application/x-xbps"), XbpsHandler)
        self.assertIsInstance(get_handler("application/x-eopkg"), EopkgHandler)
        self.assertIsInstance(get_handler("application/x-alpine-apk"), AlpineApkHandler)
        self.assertIsInstance(get_handler("application/x-nix"), NixHandler)
        self.assertIsInstance(get_handler("application/x-nix-derivation"), NixHandler)

    def test_real_files_with_magic_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Snap with squashfs magic should resolve via .snap extension fallback
            snap_file = root / "hello-world_1.0_amd64.snap"
            snap_file.write_bytes(b"hsqs" + b"\x00" * 64)
            self.assertIsInstance(get_handler(str(snap_file)), SnapHandler)

            # Flatpakref with [Flatpak Ref] magic
            ref_file = root / "org.example.App.flatpakref"
            ref_file.write_text("[Flatpak Ref]\nTitle=Example App\nName=org.example.App\n", encoding="utf-8")
            self.assertIsInstance(get_handler(str(ref_file)), FlatpakRefHandler)
            self.assertEqual(FlatpakRefHandler().extract_name(str(ref_file)), "Example App")

            # AppImage with generic ELF header (no AI\x02 at offset 8) still resolves via .AppImage
            appimg = root / "MyTool-1.2.3-x86_64.AppImage"
            appimg.write_bytes(b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 64)
            self.assertIsInstance(get_handler(str(appimg)), AppImageHandler)

            # PKGBUILD with exact name
            pkgbuild = root / "PKGBUILD"
            pkgbuild.write_text("pkgname=cool-aur-app\npkgver=1.0\n", encoding="utf-8")
            self.assertIsInstance(get_handler(str(pkgbuild)), PKGBUILDHandler)
            self.assertEqual(PKGBUILDHandler().extract_name(str(pkgbuild)), "cool-aur-app")

    def test_unsupported_variants_rejected_from_handlers(self):
        from wropasi.handlers.flatpakrepo import FlatpakRepoHandler
        from wropasi.handlers.srcrpm import SrcRpmHandler
        from wropasi.handlers.udeb import UdebHandler

        supported = {
            "pkg.src.rpm": SrcRpmHandler,
            "pkg.nosrc.rpm": SrcRpmHandler,
            "pkg.spm": SrcRpmHandler,
            "installer.udeb": UdebHandler,
            "flathub.flatpakrepo": FlatpakRepoHandler,
        }
        for name, expected_cls in supported.items():
            self.assertIsInstance(get_handler(f"/tmp/{name}"), expected_cls, msg=name)
            self.assertIsNone(get_unsupported_result(f"/tmp/{name}"), msg=name)

        for name in ("setup.exe", "installer.msi"):
            self.assertIsNone(get_handler(f"/tmp/{name}"), msg=name)
            res = get_unsupported_result(f"/tmp/{name}")
            self.assertIsNotNone(res, msg=name)
            self.assertEqual(res.status.css_class, "warning")

    def test_unknown_extension_escapes_markup(self):
        res = get_unknown_result(".<bad>&fmt")
        self.assertIn("&lt;bad&gt;&amp;fmt", res.status.body)
        self.assertNotIn("<bad>", res.status.body)


class MetadataAndRegressionTests(unittest.TestCase):
    def test_underscore_in_rpm_and_flatpak_names_not_truncated(self):
        self.assertEqual(
            RpmHandler().extract_name("/tmp/gnome_tweaks-42.0-1.fc40.noarch.rpm"),
            "gnome_tweaks",
        )
        self.assertEqual(
            FlatpakBundleHandler().extract_name("/tmp/my_cool_app-2.1.0-x86_64.flatpak"),
            "my_cool_app",
        )
        # Debian uses underscore as field separator
        self.assertEqual(
            DebHandler().extract_name("/tmp/my-cool-app_1.2.3_amd64.deb"),
            "my-cool-app",
        )

    def test_xbps_name_without_arch_suffix(self):
        self.assertEqual(
            XbpsHandler().extract_name("/tmp/my-tool-1.0.2_1.xbps"),
            "my-tool",
        )
        self.assertEqual(
            XbpsHandler().extract_name("/tmp/my-tool-1.0.2_1.x86_64-musl.xbps"),
            "my-tool",
        )
        self.assertEqual(
            XbpsHandler().extract_arch("/tmp/my-tool-1.0.2_1.x86_64-musl.xbps"),
            "x86_64-musl",
        )

    def test_xbps_reads_props_plist_from_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            xbps_path = Path(tmp) / "custom-pkg-1.0_1.x86_64.xbps"
            plist_bytes = plistlib.dumps({"pkgname": "real-xbps-name", "architecture": "aarch64"})
            with tarfile.open(xbps_path, "w:gz") as tf:
                ti = tarfile.TarInfo("./props.plist")
                ti.size = len(plist_bytes)
                tf.addfile(ti, io.BytesIO(plist_bytes))

            handler = XbpsHandler()
            res = handler.analyze(str(xbps_path), {"native_pm": "xbps", "arch": "x86_64"})
            self.assertEqual(res.pkg_arch, "aarch64")
            self.assertIn("Real Xbps Name", res.status.body)
            self.assertEqual(res.status.css_class, "warning")  # arch mismatch

    def test_pkgtar_reads_dot_slash_pkginfo(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg_path = Path(tmp) / "demo-1.0-1-x86_64.pkg.tar.gz"
            info_bytes = b"pkgname = real-arch-pkg\narch = any\n"
            with tarfile.open(pkg_path, "w:gz") as tf:
                ti = tarfile.TarInfo("./.PKGINFO")
                ti.size = len(info_bytes)
                tf.addfile(ti, io.BytesIO(info_bytes))

            handler = PkgTarHandler()
            res = handler.analyze(str(pkg_path), {"native_pm": "pacman", "arch": "x86_64"})
            self.assertEqual(res.pkg_arch, "any")
            self.assertIn("Real Arch Pkg", res.status.body)
            self.assertEqual(res.status.css_class, "success")

    def test_pisi_distinguishes_pisi_linux_and_solus(self):
        with tempfile.TemporaryDirectory() as tmp:
            solus_pisi = Path(tmp) / "app-1.0-1-x86_64.pisi"
            xml_data = (
                "<PISI><Source><Name>solus-real</Name><Packager><Email>dev@getsol.us</Email></Packager></Source>"
                "<Package><Name>solus-real</Name><Architecture>x86_64</Architecture><Distribution>Solus</Distribution></Package></PISI>"
            )
            with zipfile.ZipFile(solus_pisi, "w") as zf:
                zf.writestr("./metadata.xml", xml_data)

            handler = PisiHandler()
            res_on_pisi = handler.analyze(str(solus_pisi), {"native_pm": "pisi", "arch": "x86_64"})
            self.assertEqual(res_on_pisi.status.css_class, "warning")
            self.assertIn("Solus", res_on_pisi.status.body)

            res_on_eopkg = handler.analyze(str(solus_pisi), {"native_pm": "eopkg", "arch": "x86_64"})
            self.assertEqual(res_on_eopkg.status.css_class, "success")

    def test_eopkg_reads_metadata_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            eopkg_path = Path(tmp) / "demo-1.0-1-x86_64.eopkg"
            xml_data = (
                "<PISI><Source><Name>real-solus-pkg</Name></Source>"
                "<Package><Name>real-solus-pkg</Name><Architecture>x86_64</Architecture></Package></PISI>"
            )
            with zipfile.ZipFile(eopkg_path, "w") as zf:
                zf.writestr("metadata.xml", xml_data)

            self.assertIsInstance(get_handler(str(eopkg_path)), EopkgHandler)
            handler = EopkgHandler()
            res_ok = handler.analyze(str(eopkg_path), {"native_pm": "eopkg", "arch": "x86_64"})
            self.assertEqual(res_ok.status.css_class, "success")
            self.assertIn("Real Solus Pkg", res_ok.status.body)

            res_bad = handler.analyze(str(eopkg_path), {"native_pm": "apt", "arch": "x86_64"})
            self.assertEqual(res_bad.status.css_class, "warning")
            self.assertIn("Solus", res_bad.status.body)

    def test_alpine_apk_reads_pkginfo_and_rejects_android_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            alpine_path = Path(tmp) / "curl-8.5.0-r0.apk"
            info_bytes = b"pkgname = real-alpine-pkg\narch = x86_64\n"
            with tarfile.open(alpine_path, "w:gz") as tf:
                ti = tarfile.TarInfo(".PKGINFO")
                ti.size = len(info_bytes)
                tf.addfile(ti, io.BytesIO(info_bytes))

            self.assertIsInstance(get_handler(str(alpine_path)), AlpineApkHandler)
            handler = AlpineApkHandler()
            res_ok = handler.analyze(str(alpine_path), {"native_pm": "apk", "arch": "x86_64"})
            self.assertEqual(res_ok.status.css_class, "success")
            self.assertIn("Real Alpine Pkg", res_ok.status.body)

            cmd_action = next(a for a in res_ok.actions if a.action_type == "command")
            self.assertIn("sudo apk add --allow-untrusted", cmd_action.payload)

            res_bad = handler.analyze(str(alpine_path), {"native_pm": "dnf", "arch": "x86_64"})
            self.assertEqual(res_bad.status.css_class, "warning")
            self.assertIn("Alpine Linux", res_bad.status.body)

            # Android APK (ZIP with AndroidManifest.xml) must NOT route to Alpine handler
            android_path = Path(tmp) / "sample-app.apk"
            with zipfile.ZipFile(android_path, "w") as zf:
                zf.writestr("AndroidManifest.xml", b"manifest")
            self.assertIsNone(get_handler(str(android_path)))
            unsupported = get_unsupported_result(str(android_path))
            self.assertIsNotNone(unsupported)
            self.assertIn("Android", unsupported.status.body)

    def test_nix_routing_names_and_analysis(self):
        # Extension routing works even for files that do not exist yet.
        self.assertIsInstance(get_handler("/tmp/configuration.nix"), NixHandler)
        self.assertIsInstance(get_handler("/tmp/hello.drv"), NixHandler)
        self.assertIsInstance(get_handler("/tmp/HELLO.DRV"), NixHandler)

        handler = NixHandler()
        self.assertEqual(handler.extract_name("/tmp/configuration.nix"), "configuration")
        self.assertEqual(
            handler.extract_name(
                "/nix/store/0123456789abcdefghijklmnopqrstuv-hello-2.12.drv"
            ),
            "hello-2.12",
        )
        # Fallback to the basename when stripping leaves nothing.
        self.assertEqual(handler.extract_name("/tmp/.nix"), ".nix")

        # Compatible: native_pm is nix.
        res_ok = handler.analyze("/tmp/configuration.nix", {"native_pm": "nix"})
        self.assertEqual(res_ok.status.css_class, "success")
        self.assertIn("Configuration", res_ok.status.body)
        cmd_action = next(a for a in res_ok.actions if a.action_type == "command")
        self.assertIn("nix-build", cmd_action.payload)
        self.assertIn("/tmp/configuration.nix", cmd_action.payload)

        # Compatible: nix binary present even without native_pm == nix.
        with mock.patch("shutil.which", return_value="/usr/bin/nix"):
            res_bin = handler.analyze("/tmp/hello.drv", {"native_pm": "apt"})
        self.assertEqual(res_bin.status.css_class, "success")
        cmd_action = next(a for a in res_bin.actions if a.action_type == "command")
        self.assertIn("nix-store --realise", cmd_action.payload)
        self.assertIn("/tmp/hello.drv", cmd_action.payload)

        # Paths with spaces are always shell-quoted.
        with mock.patch("shutil.which", return_value=None):
            res_quote = handler.analyze(
                "/tmp/my app.nix", {"native_pm": "nix", "has_nix": True}
            )
        cmd_action = next(a for a in res_quote.actions if a.action_type == "command")
        self.assertIn("'/tmp/my app.nix'", cmd_action.payload)

        # Missing Nix: warning, official download action, and repo search alternative.
        with mock.patch("shutil.which", return_value=None):
            res_missing = handler.analyze(
                "/tmp/<bad>&.nix",
                {"native_pm": "apt", "has_flatpak": False, "has_snap": False},
            )
        from wropasi.i18n import _

        self.assertEqual(res_missing.status.css_class, "warning")
        self.assertIn(_("Nix is not installed"), res_missing.status.title)
        self.assertIn("&lt;bad&gt;&amp;", res_missing.status.body)
        self.assertNotIn("<bad>", res_missing.status.body)
        download = next(a for a in res_missing.actions if a.action_type == "url")
        self.assertEqual(download.payload, "https://nixos.org/download/")
        self.assertTrue(
            any(a.action_type == "repo_search" for a in res_missing.actions)
        )

        # Missing Nix on a system without a native PM: no repo search action.
        with mock.patch("shutil.which", return_value=None):
            res_no_pm = handler.analyze(
                "/tmp/app.drv",
                {"native_pm": None, "has_flatpak": False, "has_snap": False},
            )
        self.assertEqual(res_no_pm.status.css_class, "warning")
        self.assertFalse(
            any(a.action_type == "repo_search" for a in res_no_pm.actions)
        )

    def test_pkgbuild_incompatible_respects_mock_system_info(self):
        with mock.patch("shutil.which", return_value="/usr/bin/makepkg"):
            res = PKGBUILDHandler().analyze(
                "/tmp/PKGBUILD",
                {"native_pm": "dnf", "has_flatpak": True, "has_snap": False},
            )
        self.assertEqual(res.status.css_class, "warning")

    def test_compatible_commands_use_abspath_against_dash_filenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                pkg = Path(tmp) / "-evil&name_1.0_amd64.deb"
                pkg.write_bytes(b"!<arch>\ndebian-binary   ")
                res = DebHandler().analyze(
                    "-evil&name_1.0_amd64.deb",
                    {"native_pm": "apt", "arch": "x86_64"},
                )
                cmd_action = next(a for a in res.actions if a.action_type == "command")
                self.assertIn(tmp, cmd_action.payload)
                self.assertIn("&amp;", res.status.body)
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
