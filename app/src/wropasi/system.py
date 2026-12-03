# System utilities, package manager detection, and desktop integration.

from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import subprocess
from pathlib import Path

from .constants import APP_ID, DESKTOP_ENTRY, MIME_XML, MIME_TYPES

# Package manager display names for the UI
PM_DISPLAY: dict[str, str] = {
    "apt":    "APT/dpkg",
    "dpkg":   "APT/dpkg",
    "dnf":    "DNF/RPM",
    "zypper": "Zypper/RPM",
    "rpm":    "RPM",
    "pacman": "Pacman",
    "pisi":   "PiSi",
    "eopkg":  "eopkg (Solus)",
    "xbps":   "XBPS (Void)",
}

PM_BINARIES: dict[str, str] = {
    "xbps": "xbps-install",
}

ARCH_ALIASES: dict[str, str] = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "x64": "x86_64",
    "aarch64": "aarch64",
    "arm64": "aarch64",
    "armv7hl": "armv7",
    "armv7h": "armv7",
    "armv7l": "armv7",
    "armhf": "armv7",
    "i386": "x86",
    "i486": "x86",
    "i586": "x86",
    "i686": "x86",
    "x86": "x86",
    "ppc64le": "ppc64le",
    "ppc64el": "ppc64le",
    "s390x": "s390x",
    "riscv64": "riscv64",
    "all": "noarch",
    "any": "noarch",
    "noarch": "noarch",
}


def normalize_arch(arch: str) -> str:
    key = arch.strip().lower()
    return ARCH_ALIASES.get(key, key)


def is_arch_compatible(pkg_arch: str | None, sys_arch: str | None) -> bool:
    if not pkg_arch or not sys_arch:
        return True
    norm_pkg = normalize_arch(pkg_arch)
    if norm_pkg == "noarch":
        return True
    return norm_pkg == normalize_arch(sys_arch)

# Distribution ID / ID_LIKE to native package manager mapping
DISTRO_PM_MAP: dict[str, str] = {
    # Arch-based
    "arch": "pacman",
    "manjaro": "pacman",
    "endeavouros": "pacman",
    "artix": "pacman",
    "garuda": "pacman",
    "cachyos": "pacman",
    "arco": "pacman",
    "arcolinux": "pacman",
    "blackarch": "pacman",
    # Red Hat / Fedora-based
    "fedora": "dnf",
    "rhel": "dnf",
    "centos": "dnf",
    "rocky": "dnf",
    "almalinux": "dnf",
    "nobara": "dnf",
    "oracle": "dnf",
    "amzn": "dnf",
    # SUSE-based
    "opensuse": "zypper",
    "opensuse-tumbleweed": "zypper",
    "opensuse-leap": "zypper",
    "opensuse-slowroll": "zypper",
    "sles": "zypper",
    "suse": "zypper",
    # Debian / Ubuntu-based
    "debian": "apt",
    "ubuntu": "apt",
    "linuxmint": "apt",
    "pop": "apt",
    "elementary": "apt",
    "zorin": "apt",
    "kali": "apt",
    "raspbian": "apt",
    "neon": "apt",
    "tuxedo": "apt",
    "deepin": "apt",
    # PiSi / eopkg-based
    "pisilinux": "pisi",
    "pisi": "pisi",
    "solus": "eopkg",
    # Void Linux
    "void": "xbps",
}


# Helpers
def _local_prefix() -> Path:
    return Path.home() / ".local"


def _get_os_release() -> dict[str, str]:
    # 1. Try platform.freedesktop_os_release() (Python 3.10+)
    try:
        return platform.freedesktop_os_release()
    except (AttributeError, OSError):
        pass

    # 2. Fallback: manual parse of /etc/os-release or /usr/lib/os-release
    for path in (Path("/etc/os-release"), Path("/usr/lib/os-release")):
        if path.exists():
            data: dict[str, str] = {}
            try:
                for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    data[k.strip()] = v.strip().strip("'\"")
                return data
            except OSError:
                pass
    return {}


def _detect_native_pm_from_os_release() -> str | None:
    os_info = _get_os_release()
    if not os_info:
        return None

    # 1. Check ID
    distro_id = os_info.get("ID", "").strip().lower()
    if distro_id in DISTRO_PM_MAP:
        pm = DISTRO_PM_MAP[distro_id]
        if shutil.which(PM_BINARIES.get(pm, pm)):
            return pm

    # 2. Check ID_LIKE tokens
    id_like = os_info.get("ID_LIKE", "").strip().lower()
    for token in id_like.split():
        if token in DISTRO_PM_MAP:
            pm = DISTRO_PM_MAP[token]
            if shutil.which(PM_BINARIES.get(pm, pm)):
                return pm

    return None


def _detect_native_pm_from_path() -> str | None:
    for pm in ("pacman", "dnf", "zypper", "apt", "dpkg", "rpm", "xbps"):
        if shutil.which(PM_BINARIES.get(pm, pm)):
            return pm
    return None


# Run a shell command silently; returns True if exit code is 0
def _run_quiet(*cmd: str) -> bool:
    try:
        subprocess.run(
            cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def detect_gearlever_cmd() -> list[str] | None:
    """Return command prefix to launch Gear Lever (native or Flatpak), or None."""
    if shutil.which("gearlever"):
        return ["gearlever"]
    if shutil.which("it.mijorus.gearlever"):
        return ["it.mijorus.gearlever"]

    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    flatpak_roots = [data_home / "flatpak", Path("/var/lib/flatpak")]
    for root in flatpak_roots:
        exported_bin = root / "exports" / "bin" / "it.mijorus.gearlever"
        exported_desktop = root / "exports" / "share" / "applications" / "it.mijorus.gearlever.desktop"
        if exported_bin.exists():
            return [str(exported_bin)]
        if exported_desktop.exists() and shutil.which("flatpak"):
            return ["flatpak", "run", "it.mijorus.gearlever"]

    return None


def _trusted_appimages_path() -> Path:
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data_home / "wropasi" / "trusted_appimages.json"


def _load_trusted_appimages() -> list[str]:
    path = _trusted_appimages_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(item) for item in data]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def is_appimage_remembered(filepath: str) -> bool:
    if not os.path.isfile(filepath):
        return False
    canonical = os.path.realpath(filepath)
    return canonical in _load_trusted_appimages()


def remember_appimage(filepath: str) -> None:
    canonical = os.path.realpath(filepath)
    trusted = _load_trusted_appimages()
    if canonical not in trusted:
        trusted.append(canonical)
        path = _trusted_appimages_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(trusted, indent=2), encoding="utf-8")


def launch_appimage(filepath: str) -> None:
    """Grant executable permissions if needed and launch an AppImage detached."""
    abs_path = os.path.abspath(filepath)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(abs_path)

    st_mode = os.stat(abs_path).st_mode
    new_mode = st_mode | stat.S_IXUSR
    if st_mode & stat.S_IRGRP:
        new_mode |= stat.S_IXGRP
    if st_mode & stat.S_IROTH:
        new_mode |= stat.S_IXOTH
    if new_mode != st_mode:
        os.chmod(abs_path, new_mode)

    subprocess.Popen(
        [abs_path],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


# Probe system in real time for OS details and installed package managers
def _build_system_info() -> dict:
    os_info = _get_os_release()
    native_pm = _detect_native_pm_from_os_release()
    if not native_pm:
        native_pm = _detect_native_pm_from_path()

    # Traditional & independent package managers
    pms: dict[str, bool] = {
        "pacman": shutil.which("pacman") is not None,
        "dnf": shutil.which("dnf") is not None,
        "zypper": shutil.which("zypper") is not None,
        "apt": shutil.which("apt") is not None,
        "dpkg": shutil.which("dpkg") is not None,
        "rpm": shutil.which("rpm") is not None,
        "pkcon": shutil.which("pkcon") is not None,
        "apk": shutil.which("apk") is not None,
        "xbps": shutil.which("xbps-install") is not None,
        "pisi": shutil.which("pisi") is not None,
        "eopkg": shutil.which("eopkg") is not None,
        "emerge": shutil.which("emerge") is not None,
        "nix": shutil.which("nix") is not None,
        "guix": shutil.which("guix") is not None,
    }

    # Universal runtimes & AppImage integrators
    has_flatpak = shutil.which("flatpak") is not None
    has_snap = shutil.which("snap") is not None
    gearlever_cmd = detect_gearlever_cmd()
    has_gearlever = gearlever_cmd is not None
    has_appimagelauncher = shutil.which("appimagelauncher") is not None

    # AUR & packaging build tools
    has_makepkg = shutil.which("makepkg") is not None
    has_yay = shutil.which("yay") is not None
    has_paru = shutil.which("paru") is not None
    has_alien = shutil.which("alien") is not None

    # Container environments
    has_distrobox = shutil.which("distrobox") is not None
    has_toolbox = shutil.which("toolbox") is not None

    available_pms = [name for name, is_installed in pms.items() if is_installed]
    aur_helper = "yay" if has_yay else ("paru" if has_paru else None)

    sys_arch = platform.machine()

    return {
        # OS / distribution metadata
        "os_name": os_info.get("PRETTY_NAME") or os_info.get("NAME") or "Linux",
        "distro_id": os_info.get("ID", "").strip().lower(),
        "distro_like": os_info.get("ID_LIKE", "").strip().lower(),
        "distro_version": os_info.get("VERSION_ID", "").strip(),
        "arch": sys_arch,
        "arch_canonical": normalize_arch(sys_arch),

        # Native package manager
        "native_pm": native_pm,
        "available_pms": available_pms,

        # Standard boolean flags (used by format handlers)
        "has_flatpak": has_flatpak,
        "has_snap": has_snap,
        "has_alien": has_alien,
        "has_makepkg": has_makepkg,

        # Extended tool detection (for future System Info UI & actions)
        "has_distrobox": has_distrobox,
        "has_toolbox": has_toolbox,
        "has_nix": pms["nix"],
        "has_gearlever": has_gearlever,
        "gearlever_cmd": gearlever_cmd,
        "has_appimagelauncher": has_appimagelauncher,
        "aur_helper": aur_helper,
        "package_managers": pms,
    }


# Retrieve system info dynamically in real time (no stale cache file)
def get_system_info() -> dict:
    return _build_system_info()


def detect_native_pm() -> str | None:
    return get_system_info()["native_pm"]


# Return native install command for a package name
def get_native_install_cmd(pkg: str) -> str:
    info = get_system_info()
    native = info.get("native_pm")

    if native == "zypper":
        return f"sudo zypper install {pkg}"
    elif native == "dnf":
        return f"sudo dnf install {pkg}"
    elif native in ("apt", "dpkg"):
        return f"sudo apt install {pkg}"
    elif native == "pacman":
        return f"sudo pacman -S {pkg}"
    elif native == "rpm":
        return f"sudo rpm -i {pkg}"
    elif native == "pisi":
        return f"sudo pisi it {pkg}"
    elif native == "eopkg":
        return f"sudo eopkg it {pkg}"
    elif native == "xbps":
        return f"sudo xbps-install {pkg}"
    elif shutil.which("pkcon"):
        return f"pkcon install {pkg}"

    for pm, cmd in (
        ("zypper", f"sudo zypper install {pkg}"),
        ("dnf", f"sudo dnf install {pkg}"),
        ("apt", f"sudo apt install {pkg}"),
        ("pacman", f"sudo pacman -S {pkg}"),
    ):
        if shutil.which(pm):
            return cmd

    return f"pkcon install {pkg}"


# Desktop and MIME installation
def desktop_install() -> None:
    prefix = _local_prefix()
    src_dir = Path(__file__).resolve().parent  # wropasi/ package directory

    # 1. Copy package files
    pkg_dest = prefix / "share" / "wropasi" / "wropasi"
    if pkg_dest.exists():
        shutil.rmtree(pkg_dest)
    pkg_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_dir, pkg_dest)
    print(f"  ✓ package copied → {pkg_dest}")

    # 2. Create launcher script
    bin_dir = prefix / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    launcher = bin_dir / "wropasi"
    launcher.write_text(
        "#!/usr/bin/env python3\n"
        "import sys, os\n"
        f"sys.path.insert(0, os.path.expanduser('{prefix / 'share' / 'wropasi'}'))\n"
        "from wropasi.app import main\n"
        "main()\n",
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    exec_path = str(launcher)
    print(f"  ✓ {launcher}")

    # 3. Desktop entry
    desktop_dir = prefix / "share" / "applications"
    desktop_dir.mkdir(parents=True, exist_ok=True)
    desktop_file = desktop_dir / f"{APP_ID}.desktop"
    desktop_file.write_text(
        DESKTOP_ENTRY.format(
            exec_path=exec_path,
            icon_name=APP_ID,
            mime_types=";".join(MIME_TYPES),
        ),
        encoding="utf-8",
    )
    print(f"  ✓ {desktop_file}")

    # 4. MIME XML definition
    mime_packages_dir = prefix / "share" / "mime" / "packages"
    mime_packages_dir.mkdir(parents=True, exist_ok=True)
    mime_file = mime_packages_dir / f"{APP_ID}.mime.xml"
    mime_file.write_text(MIME_XML, encoding="utf-8")
    print(f"  ✓ {mime_file}")

    # 5. Icon
    icon_candidates = [
        src_dir.parent.parent.parent / "branding" / "wropasi-logo.png",  # repo root
        src_dir.parent.parent.parent / "wropasi-logo.png",
        src_dir.parent.parent / "wropasi-logo.png",
        Path.cwd() / "branding" / "wropasi-logo.png",
        Path.cwd() / "wropasi-logo.png",
    ]
    icon_src = next((p for p in icon_candidates if p.exists()), None)
    icon_dst = (
        prefix / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png"
    )
    if icon_src:
        icon_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(icon_src, icon_dst)
        print(f"  ✓ {icon_dst}")
    elif icon_dst.exists():
        print(f"  ✓ {icon_dst} (existing icon)")
    else:
        print("  ⚠ No icon found")

    # 6. Locale files (translations)
    pkg_locale = src_dir / "locale"
    if pkg_locale.exists():
        prefix_locale = prefix / "share" / "locale"
        shutil.copytree(pkg_locale, prefix_locale, dirs_exist_ok=True)
        print(f"  ✓ translations copied → {prefix_locale}")

    # 7. Update system databases
    print("Updating desktop, MIME, and icon databases...")
    apps_dir = str(prefix / "share" / "applications")
    mime_base = str(prefix / "share" / "mime")
    icons_dir = str(prefix / "share" / "icons" / "hicolor")
    icon_cache_tool = (
        "gtk4-update-icon-cache"
        if shutil.which("gtk4-update-icon-cache")
        else "gtk-update-icon-cache"
    )
    print(
        "  ✓ desktop-database"
        if _run_quiet("update-desktop-database", apps_dir)
        else "  ⚠ update-desktop-database not available"
    )
    print(
        "  ✓ mime-database"
        if _run_quiet("update-mime-database", mime_base)
        else "  ⚠ update-mime-database not available"
    )
    print(
        "  ✓ icon-cache"
        if _run_quiet(icon_cache_tool, "-f", "-t", icons_dir)
        else "  ⚠ gtk-update-icon-cache not available"
    )

    # 8. Configure default MIME associations (single batch xdg-mime invocation)
    print("Configuring default MIME handlers...")
    desktop_id = f"{APP_ID}.desktop"
    batch_ok = _run_quiet("xdg-mime", "default", desktop_id, *MIME_TYPES)
    if batch_ok:
        for mime in MIME_TYPES:
            print(f"  ✓ {mime}")
    else:
        for mime in MIME_TYPES:
            ok = _run_quiet("xdg-mime", "default", desktop_id, mime)
            print(f"  {'✓' if ok else '⚠'} {mime}")

    # 9. Verify the associations actually landed
    print("Verifying MIME associations...")
    failed: list[str] = []
    try:
        from gi.repository import Gio

        for mime in MIME_TYPES:
            app_info = Gio.AppInfo.get_default_for_type(mime, False)
            current = app_info.get_id() if app_info else ""
            if current != desktop_id:
                failed.append(mime)
    except Exception:
        for mime in MIME_TYPES:
            try:
                proc = subprocess.run(
                    ["xdg-mime", "query", "default", mime],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                current = proc.stdout.strip()
            except (OSError, subprocess.SubprocessError):
                current = ""
            if current != desktop_id:
                failed.append(mime)

    if failed:
        print(f"  ⚠ {len(failed)} association(s) could not be verified")
        for mime in failed:
            print(f"    - {mime}")
    else:
        print(f"  ✓ all {len(MIME_TYPES)} MIME associations verified")

    print("Setup completed successfully!")


# Remove wropasi from system
def desktop_uninstall() -> None:
    prefix = _local_prefix()
    targets = [
        prefix / "bin" / "wropasi",
        prefix / "share" / "applications" / f"{APP_ID}.desktop",
        prefix / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
        prefix / "share" / "mime" / "packages" / f"{APP_ID}.mime.xml",
        prefix / "share" / "locale" / "tr" / "LC_MESSAGES" / f"{APP_ID}.mo",
    ]
    for p in targets:
        if p.exists():
            p.unlink()
            print(f"removed: {p}")
        else:
            print(f"not found: {p}")

    # Remove package files
    pkg_dir = prefix / "share" / "wropasi"
    if pkg_dir.exists():
        shutil.rmtree(pkg_dir)
        print(f"  removed: {pkg_dir}")

    # Remove cache directory if present from older versions
    cache_dir = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "wropasi"
    if cache_dir.exists():
        shutil.rmtree(cache_dir, ignore_errors=True)
        print(f"  removed cache: {cache_dir}")

    # Remove trusted AppImages list if present
    trusted_file = _trusted_appimages_path()
    if trusted_file.exists():
        trusted_file.unlink(missing_ok=True)
        print(f"  removed: {trusted_file}")

    # Clean up associations from mimeapps.list
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    mimeapps_file = config_home / "mimeapps.list"
    if mimeapps_file.exists():
        try:
            lines = mimeapps_file.read_text(encoding="utf-8").splitlines()
            target = f"{APP_ID}.desktop"
            cleaned_lines = []
            for line in lines:
                if "=" in line and target in line:
                    k, v = line.split("=", 1)
                    apps = [a.strip() for a in v.split(";") if a.strip() and a.strip() != target]
                    if apps:
                        cleaned_lines.append(f"{k}={''.join(a + ';' for a in apps)}")
                else:
                    cleaned_lines.append(line)
            mimeapps_file.write_text("\n".join(cleaned_lines) + "\n", encoding="utf-8")
            print(f"  cleaned associations in {mimeapps_file}")
        except OSError:
            pass

    icon_cache_tool = (
        "gtk4-update-icon-cache"
        if shutil.which("gtk4-update-icon-cache")
        else "gtk-update-icon-cache"
    )
    _run_quiet("update-desktop-database", str(prefix / "share" / "applications"))
    _run_quiet("update-mime-database", str(prefix / "share" / "mime"))
    _run_quiet(icon_cache_tool, "-f", "-t", str(prefix / "share" / "icons" / "hicolor"))
    print("Uninstall completed.")
