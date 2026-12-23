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
]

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
    Keywords=package;install;deb;rpm;flatpak;snap;appimage;arch;pacman;pkgbuild;pisi;xbps;eopkg;apk;paket;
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

    </mime-info>
""")
