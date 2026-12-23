# Changelog

All notable changes to **wropasi** will be documented in this file.

## [Unreleased] - 0.1.0

### Added
- Native format handlers: Debian (`.deb`), RPM (`.rpm`), Arch Linux (`.pkg.tar.*`, `PKGBUILD`), PiSi (`.pisi`), Solus (`.eopkg`), Void Linux (`.xbps`), Alpine Linux (`.apk`).
- Universal format handlers: Flatpak (`.flatpak`, `.flatpakref`), Snap (`.snap`), AppImage (`.AppImage`).
- CPU architecture compatibility checks and OS-release based package manager detection.
- Persistent Adwaita dashboard (System/Formats, Tools, Settings, About) and StatusNotifierItem system tray integration.
- PackageKit session D-Bus support with graphical software store and terminal fallbacks.
- Desktop MIME integration (`--install`, `--uninstall`, `--diagnose`) with backup/restore of prior default handlers.
- Turkish (`tr`) localization via gettext.
- CLI test scenario runner (`--test list`, `--test <scenario-id>`).
