<p align="center">
  <img width="256" height="256" src="branding/wropasi.png" />
  <h1 align="center">wropasi (Wrong Package Silly!)</h1>
</p>
<p align="center">
  <img src="https://img.shields.io/github/license/Reend21/wropasi">
</p>

wropasi is a utility that solves a UX problem for modern and user-friendly Linux distributions.

## What does this software actually do?

Let me explain: on a regular Linux distribution, when you download a package that isn't compatible with your package manager (for example, trying to install an `.rpm` on Linux Mint), opening it either triggers the app selection dialog of your desktop environment or simply opens your archive manager.

This can be confusing for a new Linux user, because on Windows or macOS you usually work with a single package management system. On Linux, however, there are many package managers and package formats. wropasi aims to solve this UX problem.

## How does wropasi solve the problem?

wropasi approaches the problem with 2 simple methods: **Inform the User** and **Guide the User**.

### Inform the User
We first want to inform the user that the downloaded package isn't compatible with their system. wropasi informs the user with clear, friendly text and a symbolic icon on an Adwaita dialog. Now the user knows that their system can't install the current package. However, informing without **guiding** means leaving the user in the lurch.

### Guide the User
After informing the user, we give a few options based on their native package manager and the package format they are trying to install: searching for the package on Flathub or the Snap Store, converting between `.deb` and `.rpm` with `alien`, searching the web for a compatible installer, and offering tailored actions for other package managers. With this method, the user is both informed and knows what to do next.

## Screenshots

<img src="showcase.gif" alt="showcase gif" width="1366" height="768"/>

## Supported Package Managers
Wropasi supports a lot of package managers. Lets take a look at them.

- **Debian** based package managers (DPKG/APT/.DEB)
-  **openSUSE** based package managers (ZYPPER/.rpm)
-  **Fedora** based package managers (DNF/.RPM)
-  **Arch Linux** based package managers (PACMAN/.zst/PKGBUILD)
-  **Void Linux** based package managers (XBPS/.xbps)
-  **Flatpak** based package managers (.flatpak/.flatpakref)
-  **AppImage** based package managers
-  **Snap** based package managers (.snap)
-  **Solus and Pisi Linux** based package managers (.EOPKG/.PISI)
-  **Nix** based package managers (NIX/.nix/.drv)
  
## Development

wropasi is currently in **alpha** state, which means the app is working, but I need to **finish localization integration**, **properly review all Turkish and English strings**, and **package it as `.deb` and `.rpm` packages**. After that, we can talk about a stable release.

Want to contribute? Check out the [Contribution Guide](CONTRIBUTE.md).

Found a bug? If you can fix it yourself, open a pull request. If you can't, just create an issue.

### Testing & Local Installation

#### Prerequisites
Make sure you have these first:
- Python 3.10+
- GTK 4 & Libadwaita
- PyGObject
- xdg-utils (`xdg-mime`)

#### Install Locally for Testing
You can install `wropasi` into `~/.local` to test real desktop & file manager integration:

```bash
git clone https://github.com/Reend21/wropasi.git
cd wropasi
PYTHONPATH=app/src python3 -m wropasi --install
```

Make sure `~/.local/bin` is in your `PATH`. Once installed, running supported package files (`.deb`, `.rpm`, `.flatpak`, `.flatpakref`, `.snap`, `.AppImage`, `.pkg.tar.*`, `PKGBUILD`, `.pisi`, `.eopkg`, `.xbps`, `.apk`, `.desktop`, `.sh`, `.ebuild`, `.gpkg.tar`, `.tbz2`, `.flatpakrepo`, `.src.rpm`, `.udeb`, `.metainfo.xml`, `.asc`, `.dsc`) in your file manager will open `wropasi`, or you can run them via terminal:

```bash
wropasi /path/to/package.deb
```

You can also open the dashboard, start in the system tray, or run diagnostics:

```bash
wropasi --dashboard
wropasi --tray
wropasi --diagnose
```

#### Running Test Scenarios
To preview all UI dialogs and compatibility states without installing or creating package files:

```bash
PYTHONPATH=app/src python3 -m wropasi --test list
PYTHONPATH=app/src python3 -m wropasi --test <scenario-id>
```
*(If you already installed wropasi, just use `wropasi --test <scenario-id>`.)*

#### Uninstall
To remove all locally installed files, MIME associations, and user data:

```bash
wropasi --uninstall
```
*(Or `PYTHONPATH=app/src python3 -m wropasi --uninstall` if `~/.local/bin` is not in your `PATH`.)*

## Large Language Model (AI) Usage Disclosure

Yes, I did use Large Language Models (AI) for this project. You can call this project AI slop if you want, but first let's take a look at where and which AI models were used in this software.

### Which AI models were used?

These AI models were used in this project:

```bash
- Gemini 3.8 Flash
- Gemini 4 Hydrogen
- Claude Sonnet & Opus 5.5
- Deepseek Flash V4.1
```

These AI model interfaces were used in this project:

```bash
- Antigravity (agy)
- Opencode
```

### Which parts were created by the AI models in this project?

```bash
- Obviously, the source code of the software
- Project tree
- Localization integration (i18n)
- Files in the **po** and **app** directories
```

### Which parts were not created by the AI models in this project?

```bash
- Basic algorithm of the software (Inform and Guide)
- Logo
- This README file
- JavaScript prototype
- All strings in the project
- Turkish and English localization
- `.rpm` and `.deb` packages of the software
```

And that's it.

## License
This software comes with absolutely no warranty.
wropasi is licensed under the GPL-3.0 License. Check the [LICENSE](LICENSE) file for more information.

Wropasi'nin, sistemde tespit edilen yerel paket yöneticisinin formatlarına varsayılan olarak MIME ataması yapmasını engelle