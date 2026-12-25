# WATCH OUT! THIS IS A TODO FILE

## LEGEND

[ ^DEPRECATED^ ] ---> I gave up on this feature or deprecated it.

[ !STABLE! ] ---> This feature was successfully added to the software.

[ ¡UNSTABLE¡ ] ---> This feature has not been added to the software successfully yet.

[ LATER ] ---> This feature will be added on the project, just not yet.

[ NEXT ] ---> Current target(s) of the project for the next release.

## REPOSITORY

- [ !STABLE! ] README will be updated.
- [ !STABLE! ] Social preview image will be added.
- [ !STABLE! ] Issue templates will be created. (Feature Request, Bug and Algorithm)
- [ !STABLE! ] Discussions page will be added.
- [ !STABLE! ] Release tags will be added.
- [ LATER ] Sponsor button will be added.

## PACKAGE HANDLERS

- [ !STABLE! ] Options were organised on all handler dialogs.
- [ !STABLE! ] Debian (.deb) handler was added.
- [ !STABLE! ] RPM (.rpm) handler was added.
- [ !STABLE! ] Flatpak bundle (.flatpak) and Flatpak reference (.flatpakref) handlers were added.
- [ !STABLE! ] Snap (.snap) handler was added.
- [ !STABLE! ] AppImage (.AppImage) handler was added.
- [ !STABLE! ] Pacman (.pkg.tar.*) handler was added.
- [ !STABLE! ] PKGBUILD (AUR) handler was added.
- [ !STABLE! ] Handler selection was moved from file extensions to MIME types.
- [ !STABLE! ] Desktop MIME registration and default associations were completed, including .pkg.tar.* and PKGBUILD.
- [ !STABLE! ] Void Linux (.xbps) handler was added.
- [ !STABLE! ] PiSi (.pisi) handler was added (supports Pisi Linux & legacy Solus .pisi packages).
- [ !STABLE! ] Solus (.eopkg) handler was added.
- [ !STABLE! ] Alpine APK (.apk) handler was added (excludes Android APKs).
- [ NEXT ] .exe, .msi, .msix, .appx, .msu, .cab and .dll handler will be added.
- [ !STABLE! ] .desktop handler was added.
- [ !STABLE! ] .sh handler was added.
- [ !STABLE! ] .ebuild, .gpkg.tar and .tbz2 handler was added.
- [ !STABLE! ] Nix (.nix, .drv) handler will be added.
- [ !STABLE! ] Flatpak repository (.flatpakrepo) handler was added.
- [ !STABLE! ] .src.rpm handler was added.
- [ !STABLE! ] .udeb handler was added.
- [ !STABLE! ] AppStream metadata handler was added.
- [ !STABLE! ] PGP/GPG key handler was added. 
- [ !STABLE! ] Debian source package (.dsc, .changes) handler was added.
- [ LATER ] .elf handler will be added.
- [ LATER ] Android APK (.apk) handler will be added.
- [ LATER ] PKG and Ports handler will be added.
- [ LATER ] .ipk handler will be added.
- [ LATER ] Installer (.run, .bin, makeself) handler will be added.
- [ LATER ] Slackware package (.tgz, .txz, .tlz) handler will be added.
- [ LATER ] .SRCINFO handler will be added.
- [ LATER ] .p5p handler will be added.
- [ LATER ] .pet handler will be added.
- [ LATER ] systemd unit (.service, .timer, .socket) handler will be added.
- [ LATER ] Squashfs image handler will be added.
- [ LATER ] Repository definition (.repo, .sources) handler will be added.

## FEATURES

- [ !STABLE! ] CLI test options were added
- [ !STABLE! ] CLI --version flag and path validation were added
- [ !STABLE! ] OS-release based distribution detection and expanded package manager probing were added
- [ !STABLE! ] Architecture check was added for native packages (.deb, .rpm, .pkg.tar.*)
- [ !STABLE! ] Settings page, system tray icon, supported formats info page, and PackageKit companion tools installer were added
- [ !STABLE! ] Cache system was replaced with real-time dynamic system detection.
- [ !STABLE! ] Proper AppImage integration was added (direct run with chmod + remember choice, Gear Lever integration, and AppImage icon/badge)
- [ !STABLE! ] System Information dialog and About dialog were added
- [ !STABLE! ] Adwaita UI was reviewed (HeaderBar menu, context chips, PreferencesGroup, quick copy with ToastOverlay, Escape shortcut)
- [ !STABLE! ] Automatic local repository search was added (3s timeout, animated row, graphical store fallback, Settings toggle)
- [ !STABLE! ] Display name cleanup and revamped Settings page (dialog chips, serious mode, alien toggle, search engine, store priority, repo timeout, preferred terminal, silent compatible mode, diagnostic logging, GUI test scenario launcher) were added
- [ !STABLE! ] Already-installed package warning was added
- [ !STABLE! ] Bug report flag button was added to package dialogs
- [ !STABLE! ] Native package manager formats are skipped by default during desktop MIME registration (kept available in Open With)
- [ ¡UNSTABLE¡ ] Windows package (.exe, .msi, .msix, .appx, .msu, .cab, .dll) placeholder dialog was added (not registered as default MIME handler)
- [ NEXT ] Package details and content preview will be added. (metadata, file list, maintainer scripts)
- [ NEXT ] Signature and trust verification will be added
- [ NEXT ] Install-in-container action (Distrobox/Toolbx) will be added
- [ LATER ] Uninstall and update actions will be added
- [ LATER ] Alternative comparison (native, Flatpak, Snap, AppImage) will be added
- [ LATER ] Analysis history and report export will be added
- [ LATER ] Batch CLI and JSON output will be added
- [ LATER ] Package reputation system (!)
- [ LATER ] Safe package extraction and preview will be added
- [ LATER ] Plugin API will be added
- [ LATER ] Accessibility features will be added
- [ LATER ] Spanish, Japanese, Arabic, German and French translations will be added
- [ LATER ] Diagnostics will be added

## PACKAGING

- [ NEXT ] Software will be distributed as .rpm
- [ NEXT ] Software will be distributed as .deb
- [ LATER ] Software will be distributed as .pkg.tar.zst
