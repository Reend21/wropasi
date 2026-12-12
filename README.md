<p align="center">
  <img width="256" height="256" src="branding/wropasi.png" />
  <h1 align="center">wropasi (Wrong Package Silly!)</h1>
</p>
<p align="center">
  <img src="https://img.shields.io/github/license/Reend21/wropasi">
</p>

> wropasi is currently in alpha state. Which means still got a long way for stable release. Contributes will be appreciated.

wropasi, is an utility that solves an UX problem for the modern and user friendly Linux distributions.

## What does this software actually do?

Let me explain, in a regular Linux distribution, when you download a package that doesn't compatible with your package manager (installing .rpm on Linux Mint for an example) then if you try to install it, it will open the app selection dialog that connected to your desktop enviroment or just will open your archive manager.

And this can be confusing for an new Linux user, because on Windows or MacOS you just work with a single package management. This is a problem because Linux has so many package maneger and package format. wropasi targets to solve this UX problem.

## How does wropasi solves the problem?

wropasi, approach the problem with 2 simple method: **Inform the User** and **Guide the User**

### Inform the User
We first want to inform the user that installed package isn't compatible with their system. wropasi will inform the user with nice and understandable text and symbolic image on an Adwaita dialog. Now the user knows that their system can't install the current package. But without any **Guide**, means leaving the user in the lurch.

### Guide the User
After the inform, now we give a few options to the user with the package, according to their native package management and the package format that they currently trying to install. Searching the package in distributions repositories, searching on flatpak or snap, converting to .deb & .rpm with alien and a few other for other package management. With this method, now the user informed and knows what to do.

## Screenshots

<img src="showcase.gif" alt="showcase gif" width="1366" height="768"/>

## Supported Package Managers
Wropasi supports very few package managers. Lets take a look at them.

- **Debian** based package managements (DPKG/APT/DEB)
-  **openSUSUE** based package management (ZYPPER/RPM)
-  **Fedora** based package management (DNF/RPM)
-  **Arch Linux** based package managements (PACMAN/.zst/PKGBUILD)
-  **Void Linux** based package managements (XBPS/XBPS)
-  **Flatpak** based package managements (FLATPAK)
-  **AppImage** based package managements
-  **Snap** based package managements (SNAP)
-  **Solus and Pisi Linux** based package managements (EOPKG/PISI)
-  
## Development

wropasi is currently in **alpha** state, which means the app is working but i need to **finish localization integration**, **properly check all the both Turkish and English strings** and **package it to .deb and .rpm packages.** Then we can talk about an stable release.

You wanna contribute? I love you dude! You can check the [Contribution Guide](CONTRIBUTE.md) for that.

Found a thing? If you can fix yourself own, just make an pull request properly. If you cant just create a issue.

### Testing & Local Installation

#### Prerequisites
- Make sure you have these first:
- Python 3.10+
- GTK 4& Libadwaita
- PyGObject
- `xdg-utils` (`xdg-mime`)

#### Install Locally for Testing
You can install `wropasi` into `~/.local` to test real desktop & file manager integration:

```bash
git clone https://github.com/Reend21/wropasi.git
cd wropasi
PYTHONPATH=app/src python3 -m wropasi --install
```

Make sure `~/.local/bin` is in your `PATH`. Once installed, running supported package files (`.deb`, `.rpm`, `.flatpak`, `.flatpakref`, `.snap`, `.AppImage`, `.pkg.tar.*`, `PKGBUILD`) in your file manager will open `wropasi`, or you can run the packages via terminal with:

```bash
wropasi /path/to/package.deb
```

#### running test scenarios
To preview all UI dialogs and compatibility states without installing or creating package files:

```bash
PYTHONPATH=app/src python3 -m wropasi --test list
PYTHONPATH=app/src python3 -m wropasi --test <scenario-id>
```
(if you already installed wropasi, just use wropasi --test <>)

#### uninstall
To remove all locally installed files, MIME associations, and user data:

```bash
wropasi --uninstall
```
*(Or `PYTHONPATH=app/src python3 -m wropasi --uninstall` if `~/.local/bin` is not in your `PATH`.)*

## Large Language Model (AI) Usage Disclosure

Yes, i did use Large Language Models (AI) for this project. So you can call this project aislop if you want. But firstly, lets take a look that where and which AI models that we use in this software.

### Which AI models used?

These AI models used in this project:

- Gemini 3.8 Flash
- Gemini 4 Hydrogen
- Claude Sonnet & Opus 5.5
- Deepseek Flash V4.1

These AI model interfaces used in this project:

- Antigravity (agy)
- Opencode

### Which parts created by the AI models in this project?

    - Obviously, the source code of the software
    - project tree
    - Localization Integration (i18n)
    - All thingies in **po** and **app** dirs

### Which parts did not created by the AI models in this project?

    - Basic algorithm of the software (Inform and Guide)
    - Logo
    - This README file
    - Javascript Prototype
    - All strings in the project
    - Turkish and English localization
    - .rpm and .deb packages of the software

and thats it.

## License
This software absolutely gives no warranty.
wropasi is licensed under GPL-3.0 License. Check the LICENSE file for more information.
