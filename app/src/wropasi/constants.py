# ! constant variables

from textwrap import dedent

APP_ID = "io.github.wropasi"
APP_NAME = "wropasi"
APP_VERSION = "0.1.0"

# MIME types wropasi registers as its default handlers.
MIME_TYPES = [
    "application/vnd.debian.binary-package",
    "application/x-rpm",
    "application/vnd.snap",
    "application/vnd.flatpak",
    "application/vnd.flatpakref",
    "application/vnd.flatpak.ref",
    "application/vnd.appimage",
    "application/x-archlinux-package",
    "application/x-archlinux-pkgbuild",
    "application/x-pisi",
    "application/x-xbps",
    "application/x-eopkg",
    "application/x-alpine-apk",
    "application/x-nix",
    "application/x-nix-derivation",
    "application/x-desktop",
    "application/x-shellscript",
    "text/x-shellscript",
    "application/x-gentoo-ebuild",
    "application/x-gentoo-gpkg-tar",
    "application/x-gentoo-tbz2",
    "application/vnd.flatpak.repo",
    "application/x-rpm-source",
    "application/x-debian-udeb",
    "application/x-appstream",
    "application/pgp-keys",
    "application/pgp-signature",
    "application/x-pgp-key",
    "application/x-debian-source",
]

# MIME types owned by each native package manager; skipped by default during
# desktop MIME registration so Wropasi does not hijack native distro formats.
NATIVE_PM_MIME_TYPES: dict[str, tuple[str, ...]] = {
    "apt": (
        "application/vnd.debian.binary-package",
        "application/x-debian-udeb",
        "application/x-debian-source",
    ),
    "dpkg": (
        "application/vnd.debian.binary-package",
        "application/x-debian-udeb",
        "application/x-debian-source",
    ),
    "dnf": (
        "application/x-rpm",
        "application/x-rpm-source",
    ),
    "zypper": (
        "application/x-rpm",
        "application/x-rpm-source",
    ),
    "rpm": (
        "application/x-rpm",
        "application/x-rpm-source",
    ),
    "pacman": (
        "application/x-archlinux-package",
        "application/x-archlinux-pkgbuild",
    ),
    "pisi": ("application/x-pisi",),
    "eopkg": ("application/x-eopkg",),
    "xbps": ("application/x-xbps",),
    "apk": ("application/x-alpine-apk",),
    "nix": (
        "application/x-nix",
        "application/x-nix-derivation",
    ),
}

DESKTOP_ENTRY = dedent("""\
    [Desktop Entry]
    Name=wropasi
    Comment=Wrong Package Silly! wropasi solves a UX problem about package management in modern distros
    Exec={exec_path} %f
    Icon={icon_name}
    Terminal=false
    Type=Application
    NoDisplay=false
    StartupNotify=true
    StartupWMClass=io.github.wropasi.dashboard
    Categories=System;PackageManager;
    Keywords=package;install;deb;rpm;flatpak;snap;appimage;arch;pacman;pkgbuild;pisi;xbps;eopkg;apk;nix;drv;desktop;script;sh;gentoo;ebuild;gpkg;tbz2;flatpakrepo;srcrpm;spm;udeb;appstream;metainfo;pgp;gpg;key;dsc;changes;paket;
    MimeType={mime_types};
""")

MIME_XML = dedent("""\
    <?xml version="1.0" encoding="UTF-8"?>
    <mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">

    <mime-type type="application/vnd.flatpak">
        <comment>Flatpak Application Bundle</comment>
        <comment xml:lang="tr">Flatpak Uygulama Paketi</comment>
        <acronym>Flatpak</acronym>
        <glob pattern="*.flatpak"/>
    </mime-type>

    <mime-type type="application/vnd.flatpak.ref">
        <comment>Flatpak Repository Reference</comment>
        <comment xml:lang="tr">Flatpak Depo Referansı</comment>
        <acronym>Flatpak</acronym>
        <sub-class-of type="text/plain"/>
        <alias type="application/vnd.flatpakref"/>
        <magic>
            <match type="string" value="[Flatpak Ref]" offset="0:256"/>
        </magic>
        <glob pattern="*.flatpakref"/>
    </mime-type>

    <!-- AppImage (.AppImage / .appimage) -->
    <mime-type type="application/vnd.appimage">
        <comment>AppImage Application Bundle</comment>
        <comment xml:lang="tr">AppImage Uygulama Paketi</comment>
        <acronym>AppImage</acronym>
        <sub-class-of type="application/x-executable"/>
        <glob pattern="*.AppImage"/>
        <glob pattern="*.appimage"/>
        <magic priority="60">
        <match type="string" offset="8" value="AI\\x02"/>
        </magic>
    </mime-type>

    <!-- Arch Linux binary package (.pkg.tar / .pkg.tar.*) -->
    <mime-type type="application/x-archlinux-package">
        <comment>Arch Linux Package</comment>
        <comment xml:lang="tr">Arch Linux Paketi</comment>
        <acronym>Arch</acronym>
        <glob pattern="*.pkg.tar" weight="90"/>
        <glob pattern="*.pkg.tar.zst" weight="95"/>
        <glob pattern="*.pkg.tar.xz" weight="95"/>
        <glob pattern="*.pkg.tar.gz" weight="95"/>
        <glob pattern="*.pkg.tar.bz2" weight="95"/>
        <glob pattern="*.pkg.tar.lz4" weight="95"/>
        <glob pattern="*.pkg.tar.lz" weight="95"/>
        <glob pattern="*.pkg.tar.lzma" weight="95"/>
        <glob pattern="*.pkg.tar.lzo" weight="95"/>
        <glob pattern="*.pkg.tar.Z" weight="95"/>
        <glob pattern="*.pkg.tar.z" weight="95"/>
        <glob pattern="*.pkg.tar.*" weight="90"/>
    </mime-type>

    <!-- Arch Linux / AUR PKGBUILD recipe -->
    <mime-type type="application/x-archlinux-pkgbuild">
        <comment>Arch Linux PKGBUILD</comment>
        <comment xml:lang="tr">Arch Linux PKGBUILD Dosyası</comment>
        <acronym>PKGBUILD</acronym>
        <glob pattern="PKGBUILD"/>
    </mime-type>

    <!-- PiSi Linux / legacy Solus package (.pisi) -->
    <mime-type type="application/x-pisi">
        <comment>PiSi Package</comment>
        <comment xml:lang="tr">PiSi Paketi</comment>
        <acronym>PiSi</acronym>
        <glob pattern="*.pisi" weight="90"/>
    </mime-type>

    <!-- Void Linux binary package (.xbps) -->
    <mime-type type="application/x-xbps">
        <comment>Void Linux XBPS Package</comment>
        <comment xml:lang="tr">Void Linux XBPS Paketi</comment>
        <acronym>XBPS</acronym>
        <glob pattern="*.xbps" weight="90"/>
    </mime-type>

    <!-- Solus package (.eopkg) -->
    <mime-type type="application/x-eopkg">
        <comment>Solus Package</comment>
        <comment xml:lang="tr">Solus Paketi</comment>
        <acronym>eopkg</acronym>
        <glob pattern="*.eopkg" weight="90"/>
    </mime-type>

    <!-- Alpine Linux package (.apk) -->
    <mime-type type="application/x-alpine-apk">
        <comment>Alpine Linux Package</comment>
        <comment xml:lang="tr">Alpine Linux Paketi</comment>
        <acronym>APK</acronym>
        <glob pattern="*.apk" weight="80"/>
    </mime-type>

    <!-- Nix expression (.nix) -->
    <mime-type type="application/x-nix">
        <comment>Nix Expression</comment>
        <comment xml:lang="tr">Nix İfadesi</comment>
        <acronym>Nix</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.nix" weight="80"/>
    </mime-type>

    <!-- Nix derivation (.drv) -->
    <mime-type type="application/x-nix-derivation">
        <comment>Nix Derivation</comment>
        <comment xml:lang="tr">Nix Türetmesi</comment>
        <acronym>Nix</acronym>
        <glob pattern="*.drv" weight="80"/>
    </mime-type>


    <!-- Desktop Entry (.desktop) -->
    <mime-type type="application/x-desktop">
        <comment>Desktop Entry</comment>
        <comment xml:lang="tr">Masaüstü Girdisi</comment>
        <acronym>Desktop</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.desktop"/>
    </mime-type>

    <!-- Shell script (.sh) -->
    <mime-type type="application/x-shellscript">
        <comment>Shell Script</comment>
        <comment xml:lang="tr">Kabuk Betiği</comment>
        <acronym>Shell</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.sh"/>
        <magic>
            <match type="string" value="#!/bin/sh" offset="0"/>
            <match type="string" value="#!/bin/bash" offset="0"/>
        </magic>
    </mime-type>

    <!-- Gentoo package files -->
    <mime-type type="application/x-gentoo-ebuild">
        <comment>Gentoo Ebuild</comment>
        <comment xml:lang="tr">Gentoo Ebuild Dosyası</comment>
        <acronym>Gentoo</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.ebuild"/>
    </mime-type>
    <mime-type type="application/x-gentoo-gpkg-tar">
        <comment>Gentoo Binary Package</comment>
        <comment xml:lang="tr">Gentoo İkili Paketi</comment>
        <acronym>Gentoo</acronym>
        <glob pattern="*.gpkg.tar" weight="90"/>
        <glob pattern="*.gpkg.tar.*" weight="90"/>
    </mime-type>
    <mime-type type="application/x-gentoo-tbz2">
        <comment>Gentoo Legacy Binary Package</comment>
        <comment xml:lang="tr">Gentoo Eski İkili Paketi</comment>
        <acronym>Gentoo</acronym>
        <glob pattern="*.tbz2"/>
    </mime-type>

    <!-- Flatpak repository (.flatpakrepo) -->
    <mime-type type="application/vnd.flatpak.repo">
        <comment>Flatpak Repository Configuration</comment>
        <comment xml:lang="tr">Flatpak Depo Yapılandırması</comment>
        <acronym>Flatpak</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.flatpakrepo"/>
        <magic>
            <match type="string" value="[Flatpak Repo]" offset="0:256"/>
        </magic>
    </mime-type>

    <!-- RPM source package -->
    <mime-type type="application/x-rpm-source">
        <comment>RPM Source Package</comment>
        <comment xml:lang="tr">RPM Kaynak Paketi</comment>
        <acronym>SRPM</acronym>
        <glob pattern="*.src.rpm" weight="95"/>
        <glob pattern="*.nosrc.rpm" weight="95"/>
        <glob pattern="*.spm"/>
    </mime-type>

    <!-- Debian installer micro-package (.udeb) -->
    <mime-type type="application/x-debian-udeb">
        <comment>Debian Installer Package</comment>
        <comment xml:lang="tr">Debian Yükleyici Paketi</comment>
        <acronym>udeb</acronym>
        <glob pattern="*.udeb" weight="95"/>
    </mime-type>

    <!-- AppStream metadata -->
    <mime-type type="application/x-appstream">
        <comment>AppStream Metadata</comment>
        <comment xml:lang="tr">AppStream Üst Verisi</comment>
        <acronym>AppStream</acronym>
        <sub-class-of type="application/xml"/>
        <glob pattern="*.metainfo.xml" weight="90"/>
        <glob pattern="*.appdata.xml" weight="90"/>
    </mime-type>

    <!-- PGP/GPG keys -->
    <mime-type type="application/pgp-keys">
        <comment>PGP/GPG Key</comment>
        <comment xml:lang="tr">PGP/GPG Anahtarı</comment>
        <acronym>PGP</acronym>
        <glob pattern="*.asc" weight="80"/>
        <glob pattern="*.gpg" weight="80"/>
        <glob pattern="*.pgp" weight="80"/>
        <glob pattern="*.key" weight="70"/>
    </mime-type>
    <mime-type type="application/x-pgp-key">
        <comment>PGP/GPG Key</comment>
        <comment xml:lang="tr">PGP/GPG Anahtarı</comment>
        <acronym>PGP</acronym>
        <glob pattern="*.asc" weight="70"/>
        <glob pattern="*.gpg" weight="70"/>
        <glob pattern="*.pgp" weight="70"/>
    </mime-type>

    <!-- Debian source package control files -->
    <mime-type type="application/x-debian-source">
        <comment>Debian Source Control File</comment>
        <comment xml:lang="tr">Debian Kaynak Denetim Dosyası</comment>
        <acronym>DSC</acronym>
        <sub-class-of type="text/plain"/>
        <glob pattern="*.dsc"/>
        <glob pattern="*.changes"/>
    </mime-type>

    </mime-info>
""")
