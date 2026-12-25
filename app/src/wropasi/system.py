# System utilities, package manager detection, and desktop integration.

from __future__ import annotations

import hashlib
import json
import os
import platform
import shlex
import shutil
import stat
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .constants import APP_ID, DESKTOP_ENTRY, MIME_XML, MIME_TYPES, NATIVE_PM_MIME_TYPES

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
    "apk":    "APK (Alpine)",
    "nix":    "Nix",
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
    # Alpine Linux
    "alpine": "apk",
    # NixOS
    "nixos": "nix",
}


# Helpers
def _data_home() -> Path:
    val = os.environ.get("XDG_DATA_HOME", "").strip()
    return Path(val) if val else Path.home() / ".local" / "share"


def _config_home() -> Path:
    val = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(val) if val else Path.home() / ".config"


def _bin_dir() -> Path:
    val = os.environ.get("XDG_BIN_HOME", "").strip()
    return Path(val) if val else Path.home() / ".local" / "bin"


def _atomic_write_text(path: Path, content: str, *, mode: int | None = None) -> None:
    """Write text atomically to *path* using a same-directory temporary file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        if mode is not None:
            os.chmod(tmp_path, mode)
        elif path.exists():
            os.chmod(tmp_path, stat.S_IMODE(path.stat().st_mode))
        else:
            os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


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
    for pm in ("pacman", "dnf", "zypper", "apt", "dpkg", "rpm", "xbps", "apk", "eopkg", "pisi", "nix"):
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

    data_home = _data_home()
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
    return _data_home() / "wropasi" / "trusted_appimages.json"


def _file_sha256(filepath: str) -> str | None:
    try:
        with open(filepath, "rb") as fh:
            return hashlib.file_digest(fh, "sha256").hexdigest()
    except OSError:
        return None


def _load_trusted_appimages() -> list[dict[str, str]]:
    path = _trusted_appimages_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return []
        entries: list[dict[str, str]] = []
        for item in data:
            if isinstance(item, str) and item:
                entries.append({"path": item})
            elif isinstance(item, dict) and isinstance(item.get("path"), str):
                entry = {"path": item["path"]}
                if isinstance(item.get("sha256"), str) and item["sha256"]:
                    entry["sha256"] = item["sha256"]
                entries.append(entry)
        return entries
    except (OSError, json.JSONDecodeError):
        return []


def is_appimage_remembered(filepath: str) -> bool:
    if not os.path.isfile(filepath):
        return False
    canonical = os.path.realpath(filepath)
    for entry in _load_trusted_appimages():
        if entry.get("path") == canonical:
            expected_hash = entry.get("sha256")
            if expected_hash:
                return _file_sha256(canonical) == expected_hash
            return True
    return False


def remember_appimage(filepath: str) -> None:
    canonical = os.path.realpath(filepath)
    digest = _file_sha256(canonical)
    trusted = [e for e in _load_trusted_appimages() if e.get("path") != canonical]
    new_entry: dict[str, str] = {"path": canonical}
    if digest:
        new_entry["sha256"] = digest
    trusted.append(new_entry)
    _atomic_write_text(_trusted_appimages_path(), json.dumps(trusted, indent=2))


def launch_appimage(filepath: str) -> None:
    """Grant owner executable permission if needed and launch an AppImage detached."""
    abs_path = os.path.abspath(filepath)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(abs_path)

    if not os.access(abs_path, os.X_OK):
        st_mode = os.stat(abs_path).st_mode
        new_mode = st_mode | stat.S_IXUSR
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
def get_native_install_cmd(pkg: str, system_info: dict | None = None) -> str:
    info = system_info if system_info is not None else get_system_info()
    native = info.get("native_pm")
    q_pkg = shlex.quote(pkg)

    if native == "zypper":
        return f"sudo zypper install {q_pkg}"
    elif native == "dnf":
        return f"sudo dnf install {q_pkg}"
    elif native in ("apt", "dpkg"):
        return f"sudo apt install {q_pkg}"
    elif native == "pacman":
        return f"sudo pacman -S {q_pkg}"
    elif native == "rpm":
        return f"sudo rpm -i {q_pkg}"
    elif native == "pisi":
        return f"sudo pisi it {q_pkg}"
    elif native == "eopkg":
        return f"sudo eopkg it {q_pkg}"
    elif native == "xbps":
        return f"sudo xbps-install {q_pkg}"
    elif native == "apk":
        return f"sudo apk add {q_pkg}"
    elif shutil.which("pkcon"):
        return f"pkcon install {q_pkg}"

    for pm, cmd in (
        ("zypper", f"sudo zypper install {q_pkg}"),
        ("dnf", f"sudo dnf install {q_pkg}"),
        ("apt", f"sudo apt install {q_pkg}"),
        ("pacman", f"sudo pacman -S {q_pkg}"),
    ):
        if shutil.which(pm):
            return cmd

    return f"pkcon install {q_pkg}"


def get_native_search_cmd(pkg: str, system_info: dict | None = None) -> str:
    """Return the native CLI command to search for *pkg* in local repositories."""
    info = system_info if system_info is not None else get_system_info()
    native = info.get("native_pm")
    q_pkg = shlex.quote(pkg)

    if native == "zypper":
        return f"zypper --no-refresh search {q_pkg}"
    elif native == "dnf":
        return f"dnf --cacheonly search {q_pkg}"
    elif native in ("apt", "dpkg"):
        return f"apt-cache search {q_pkg}"
    elif native == "pacman":
        return f"pacman -Ss {q_pkg}"
    elif native == "pisi":
        return f"pisi sr {q_pkg}"
    elif native == "eopkg":
        return f"eopkg sr {q_pkg}"
    elif native == "xbps":
        return f"xbps-query -Rs {q_pkg}"
    elif native == "apk":
        return f"apk search {q_pkg}"
    elif shutil.which("pkcon"):
        return f"pkcon search name {q_pkg}"

    for pm, cmd in (
        ("zypper", f"zypper --no-refresh search {q_pkg}"),
        ("dnf", f"dnf --cacheonly search {q_pkg}"),
        ("apt-cache", f"apt-cache search {q_pkg}"),
        ("pacman", f"pacman -Ss {q_pkg}"),
    ):
        if shutil.which(pm):
            return cmd

    return f"pkcon search name {q_pkg}"


def search_local_repo(
    pkg: str,
    system_info: dict | None = None,
    timeout: float = 3.0,
) -> str | None:
    """Check whether *pkg* exists by exact name in local repository metadata.

    Only queries local caches (never refreshes/syncs remotes) and aborts after
    *timeout* seconds. Returns the matched package name or ``None``.
    """
    pkg = (pkg or "").strip()
    if not pkg or pkg.startswith("-"):
        return None

    info = system_info if system_info is not None else get_system_info()
    native = info.get("native_pm")

    cmd: list[str] | None = None
    require_stdout = False
    reject_phrase: str | None = None

    if native in ("apt", "dpkg") and shutil.which("apt-cache"):
        cmd = ["apt-cache", "show", "--", pkg]
        require_stdout = True
    elif native == "dnf" and shutil.which("dnf"):
        cmd = ["dnf", "--cacheonly", "-q", "info", "--", pkg]
        require_stdout = True
    elif native == "zypper" and shutil.which("zypper"):
        cmd = ["zypper", "--no-refresh", "--non-interactive", "info", pkg]
        require_stdout = True
        reject_phrase = "not found"
    elif native == "pacman" and shutil.which("pacman"):
        cmd = ["pacman", "-Si", "--", pkg]
        require_stdout = True
    elif native == "xbps" and shutil.which("xbps-query"):
        cmd = ["xbps-query", "-R", pkg]
        require_stdout = True
    elif native == "apk" and shutil.which("apk"):
        cmd = ["apk", "search", "-x", pkg]
        require_stdout = True
    elif native == "eopkg" and shutil.which("eopkg"):
        cmd = ["eopkg", "info", pkg]
        require_stdout = True
    elif native == "pisi" and shutil.which("pisi"):
        cmd = ["pisi", "info", pkg]
        require_stdout = True

    if cmd is None:
        return None

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if proc.returncode != 0:
        return None

    out = proc.stdout.strip()
    if require_stdout and not out:
        return None
    if reject_phrase and reject_phrase in out.lower():
        return None
    if native in ("apt", "dpkg") and "Package:" not in out:
        return None
    return pkg


def is_package_installed(
    pkg: str,
    system_info: dict | None = None,
    timeout: float = 2.0,
) -> bool:
    """Return True if *pkg* appears to be already installed on the local system."""
    pkg = (pkg or "").strip()
    if not pkg or pkg.startswith("-"):
        return False

    info = system_info if system_info is not None else get_system_info()
    native = info.get("native_pm")
    cmd: list[str] | None = None

    if native in ("apt", "dpkg") and shutil.which("dpkg-query"):
        cmd = ["dpkg-query", "-W", "-f=${Status}", "--", pkg]
    elif native in ("dnf", "zypper", "rpm") and shutil.which("rpm"):
        cmd = ["rpm", "-q", "--", pkg]
    elif native == "pacman" and shutil.which("pacman"):
        cmd = ["pacman", "-Q", "--", pkg]
    elif native == "xbps" and shutil.which("xbps-query"):
        cmd = ["xbps-query", pkg]
    elif native == "apk" and shutil.which("apk"):
        cmd = ["apk", "info", "-e", pkg]
    elif native in ("eopkg", "pisi") and shutil.which(native):
        cmd = [native, "info", "-s", pkg] if native == "eopkg" else [native, "info", pkg]

    if cmd is None:
        return False

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return False

    if proc.returncode != 0:
        return False

    if native in ("apt", "dpkg"):
        return "install ok installed" in proc.stdout.lower()
    if native in ("eopkg", "pisi"):
        out = proc.stdout.lower()
        return "installed package" in out or "kurulu paket" in out
    return True


def launch_in_terminal(
    command: str,
    prompt_text: str = "Press Enter to close...",
    preferred_terminal: str = "",
) -> bool:
    """Launch *command* inside the first available terminal emulator.

    Respects *preferred_terminal* (from settings), then the ``TERMINAL``
    environment variable, and falls back across common Linux terminal emulators.
    Returns True if a terminal process was spawned.
    """
    prompt = shlex.quote(prompt_text)
    shell_bin = "bash" if shutil.which("bash") else "sh"
    shell_cmd = f"{command}; echo; printf '%s' {prompt}; read -r _"
    q = shlex.quote(shell_cmd)

    attempts: list[list[str]] = []

    for candidate in (preferred_terminal.strip(), os.environ.get("TERMINAL", "").strip()):
        if not candidate:
            continue
        try:
            parts = shlex.split(candidate)
        except ValueError:
            parts = []
        if not parts:
            continue
        bin_name = os.path.basename(parts[0])
        if bin_name in ("gnome-terminal", "kgx", "ptyxis"):
            attempts.append([*parts, "--", shell_bin, "-c", shell_cmd])
        elif bin_name in ("kitty", "foot"):
            attempts.append([*parts, shell_bin, "-c", shell_cmd])
        elif bin_name == "wezterm":
            attempts.append([*parts, "start", "--", shell_bin, "-c", shell_cmd])
        elif bin_name in ("xfce4-terminal", "mate-terminal", "tilix"):
            attempts.append([*parts, "-e", f"{shell_bin} -c {q}"])
        else:
            attempts.append([*parts, "-e", shell_bin, "-c", shell_cmd])

    attempts += [
        ["xdg-terminal-exec", shell_bin, "-c", shell_cmd],
        ["ptyxis",            "--",   shell_bin, "-c", shell_cmd],
        ["gnome-terminal",    "--",   shell_bin, "-c", shell_cmd],
        ["kgx",               "--",   shell_bin, "-c", shell_cmd],
        ["konsole",           "-e",   shell_bin, "-c", shell_cmd],
        ["ghostty",           "-e",   shell_bin, "-c", shell_cmd],
        ["cosmic-term",       "-e",   shell_bin, "-c", shell_cmd],
        ["alacritty",         "-e",   shell_bin, "-c", shell_cmd],
        ["kitty",                     shell_bin, "-c", shell_cmd],
        ["foot",                      shell_bin, "-c", shell_cmd],
        ["wezterm", "start",  "--",   shell_bin, "-c", shell_cmd],
        ["xfce4-terminal",    "-e",   f"{shell_bin} -c {q}"],
        ["mate-terminal",     "-e",   f"{shell_bin} -c {q}"],
        ["tilix",             "-e",   f"{shell_bin} -c {q}"],
        ["xterm",             "-e",   shell_bin, "-c", shell_cmd],
    ]

    for args in attempts:
        if shutil.which(args[0]):
            try:
                subprocess.Popen(args, start_new_session=True)
                return True
            except OSError:
                continue

    return False


def _format_desktop_exec(exec_path: str) -> str:
    """Format an executable path for a Desktop Entry Exec= key per XDG spec."""
    needs_quote = any(c in exec_path for c in (' ', '\t', '\n', '"', '\\', '$', '`', "'", '>', '<', '~', '|', '&', ';', '*', '?', '#', '(', ')'))
    if not needs_quote:
        return exec_path
    escaped = exec_path.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
    return f'"{escaped}"'


def _mime_backup_path() -> Path:
    return _data_home() / "wropasi" / "mime_backup.json"


def _query_default_handler(mime: str) -> str:
    """Query the current default .desktop handler for *mime* respecting current XDG env vars."""
    if shutil.which("xdg-mime"):
        try:
            proc = subprocess.run(
                ["xdg-mime", "query", "default", mime],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass

    try:
        from gi.repository import Gio

        app_info = Gio.AppInfo.get_default_for_type(mime, False)
        return app_info.get_id() if app_info else ""
    except Exception:
        return ""


_UNSET: Any = object()


def get_mime_registration_plan(
    native_pm: str | None = _UNSET,
) -> tuple[list[str], list[str]]:
    """Split MIME_TYPES into (to_register, skipped_native) for *native_pm*."""
    pm = detect_native_pm() if native_pm is _UNSET else native_pm
    native_set = set(NATIVE_PM_MIME_TYPES.get(pm or "", ()))
    active = [m for m in MIME_TYPES if m not in native_set]
    skipped = [m for m in MIME_TYPES if m in native_set]
    return active, skipped


def _backup_mime_defaults(desktop_id: str, mime_types: list[str] | None = None) -> None:
    """Save existing non-wropasi default MIME handlers before overwriting them."""
    backup_file = _mime_backup_path()
    existing: dict[str, str] = {}
    if backup_file.is_file():
        try:
            loaded = json.loads(backup_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = {str(k): str(v) for k, v in loaded.items() if isinstance(v, str)}
        except (OSError, json.JSONDecodeError):
            existing = {}

    targets = MIME_TYPES if mime_types is None else mime_types
    changed = False
    for mime in targets:
        if mime in existing:
            continue
        current = _query_default_handler(mime)
        if current and current != desktop_id:
            existing[mime] = current
            changed = True

    if existing and (changed or not backup_file.exists()):
        _atomic_write_text(backup_file, json.dumps(existing, indent=2))


def _user_mimeapps_files() -> list[Path]:
    """Return user-level mimeapps.list paths per the XDG MIME Applications spec."""
    config_home = _config_home()
    data_home = _data_home()
    candidates: list[Path] = []
    if config_home.is_dir():
        candidates.append(config_home / "mimeapps.list")
        for p in sorted(config_home.glob("*-mimeapps.list")):
            if p not in candidates:
                candidates.append(p)
    else:
        candidates.append(config_home / "mimeapps.list")
    candidates.append(data_home / "applications" / "mimeapps.list")
    return candidates


def _desktop_id_exists(desktop_id: str) -> bool:
    """Check whether *desktop_id* exists in XDG application directories."""
    data_dirs: list[Path] = [_data_home() / "applications"]
    for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
        if d:
            data_dirs.append(Path(d) / "applications")
    rel = desktop_id.replace("-", "/")
    for app_dir in data_dirs:
        if (app_dir / desktop_id).is_file() or (app_dir / rel).is_file():
            return True
    return False


def _clean_mimeapps_file(mimeapps_file: Path, target_desktop_id: str) -> bool:
    """Remove *target_desktop_id* associations from *mimeapps_file* atomically."""
    if not mimeapps_file.is_file():
        return False
    lines = mimeapps_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    cleaned_lines: list[str] = []
    modified = False
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith(("#", ";", "[")) or "=" not in line:
            cleaned_lines.append(line)
            continue
        k, v = line.split("=", 1)
        apps = [a.strip() for a in v.split(";") if a.strip()]
        if target_desktop_id in apps:
            modified = True
            remaining = [a for a in apps if a != target_desktop_id]
            if remaining:
                cleaned_lines.append(f"{k}={''.join(a + ';' for a in remaining)}")
        else:
            cleaned_lines.append(line)
    if modified:
        content = ("\n".join(cleaned_lines) + "\n") if cleaned_lines else ""
        _atomic_write_text(mimeapps_file, content)
    return modified


def _restore_mime_defaults(target_desktop_id: str) -> int:
    """Restore backed-up MIME default handlers if their .desktop files still exist."""
    backup_file = _mime_backup_path()
    if not backup_file.is_file():
        return 0
    restored = 0
    try:
        data = json.loads(backup_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for mime, desktop_id in data.items():
                if (
                    isinstance(mime, str)
                    and isinstance(desktop_id, str)
                    and desktop_id
                    and desktop_id != target_desktop_id
                    and _desktop_id_exists(desktop_id)
                ):
                    if _run_quiet("xdg-mime", "default", desktop_id, mime):
                        restored += 1
    except (OSError, json.JSONDecodeError):
        pass
    backup_file.unlink(missing_ok=True)
    return restored


def diagnose_mime_integration(native_pm: str | None = None) -> dict:
    """Collect desktop environment and MIME association diagnostics (read-only)."""
    data_home = _data_home()
    config_home = _config_home()
    desktop_id = f"{APP_ID}.desktop"
    desktop_file = data_home / "applications" / desktop_id
    mime_xml_file = data_home / "mime" / "packages" / f"{APP_ID}.mime.xml"
    resolved_pm = detect_native_pm() if native_pm is None else native_pm
    _active_mimes, skipped_mimes = get_mime_registration_plan(resolved_pm)
    skipped_set = set(skipped_mimes)

    associations: dict[str, dict[str, str | bool]] = {}
    conflicts: list[str] = []
    for mime in MIME_TYPES:
        current = _query_default_handler(mime)
        is_wropasi = current == desktop_id
        is_skipped_native = mime in skipped_set
        if not is_skipped_native and current and not is_wropasi:
            conflicts.append(mime)
        associations[mime] = {
            "default": current,
            "is_wropasi": is_wropasi,
            "skipped_native": is_skipped_native,
        }

    return {
        "desktop_env": os.environ.get("XDG_CURRENT_DESKTOP", "") or "unknown",
        "session_type": os.environ.get("XDG_SESSION_TYPE", "") or "unknown",
        "xdg_data_home": str(data_home),
        "xdg_config_home": str(config_home),
        "native_pm": resolved_pm,
        "skipped_native_mimes": skipped_mimes,
        "desktop_file_installed": desktop_file.is_file(),
        "desktop_file_path": str(desktop_file),
        "mime_xml_installed": mime_xml_file.is_file(),
        "mime_xml_path": str(mime_xml_file),
        "has_backup": _mime_backup_path().is_file(),
        "tools": {
            tool: shutil.which(tool) is not None
            for tool in (
                "xdg-mime",
                "xdg-open",
                "xdg-terminal-exec",
                "update-mime-database",
                "update-desktop-database",
                "pkcon",
            )
        },
        "associations": associations,
        "conflicts": conflicts,
    }


# Desktop and MIME installation
def desktop_install() -> None:
    data_home = _data_home()
    bin_dir = _bin_dir()
    src_dir = Path(__file__).resolve().parent  # wropasi/ package directory
    wropasi_share = data_home / "wropasi"

    # 1. Copy package files
    pkg_dest = wropasi_share / "wropasi"
    if pkg_dest.exists():
        shutil.rmtree(pkg_dest)
    pkg_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_dir, pkg_dest)
    print(f"  ✓ package copied → {pkg_dest}")

    # 2. Create launcher script
    bin_dir.mkdir(parents=True, exist_ok=True)
    launcher = bin_dir / "wropasi"
    _atomic_write_text(
        launcher,
        "#!/usr/bin/env python3\n"
        "import sys\n"
        f"sys.path.insert(0, {repr(str(wropasi_share))})\n"
        "from wropasi.app import main\n"
        "main()\n",
        mode=0o755,
    )
    exec_path = _format_desktop_exec(str(launcher))
    print(f"  ✓ {launcher}")

    # 3. Desktop entry
    desktop_dir = data_home / "applications"
    desktop_file = desktop_dir / f"{APP_ID}.desktop"
    _atomic_write_text(
        desktop_file,
        DESKTOP_ENTRY.format(
            exec_path=exec_path,
            icon_name=APP_ID,
            mime_types=";".join(MIME_TYPES),
        ),
    )
    print(f"  ✓ {desktop_file}")

    # 4. MIME XML definition
    mime_packages_dir = data_home / "mime" / "packages"
    mime_file = mime_packages_dir / f"{APP_ID}.mime.xml"
    _atomic_write_text(mime_file, MIME_XML)
    print(f"  ✓ {mime_file}")

    # 5. Icons (PNG 256x256 and scalable SVG from branding/)
    icon_specs = [
        (
            ("wropasi.png", "wropasi-logo.png"),
            data_home / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
        ),
        (
            ("wropasi.svg",),
            data_home / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg",
        ),
    ]
    base_dirs = (
        src_dir.parent.parent.parent / "branding",
        src_dir / "assets",
        src_dir.parent.parent.parent,
        src_dir.parent.parent,
        Path.cwd() / "branding",
        Path.cwd(),
    )
    for names, icon_dst in icon_specs:
        icon_src = next(
            (d / name for name in names for d in base_dirs if (d / name).exists()),
            None,
        )
        if icon_src:
            icon_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(icon_src, icon_dst)
            print(f"  ✓ {icon_dst}")
        elif icon_dst.exists():
            print(f"  ✓ {icon_dst} (existing icon)")
        else:
            print(f"  ⚠ No icon found for {icon_dst.name}")

    # 6. Locale files (translations)
    pkg_locale = src_dir / "locale"
    if pkg_locale.exists():
        prefix_locale = data_home / "locale"
        shutil.copytree(pkg_locale, prefix_locale, dirs_exist_ok=True)
        print(f"  ✓ translations copied → {prefix_locale}")

    # 7. Update system databases
    print("Updating desktop, MIME, and icon databases...")
    apps_dir = str(desktop_dir)
    mime_base = str(data_home / "mime")
    icons_dir = str(data_home / "icons" / "hicolor")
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

    # 8. Back up existing MIME defaults and configure wropasi (excluding native PM formats)
    desktop_id = f"{APP_ID}.desktop"
    native_pm = detect_native_pm()
    active_mimes, skipped_mimes = get_mime_registration_plan(native_pm)
    if skipped_mimes:
        print(f"Skipping native {native_pm} MIME type(s) for default handler assignment:")
        for mime in skipped_mimes:
            print(f"  - {mime} (kept in Open With)")

    _backup_mime_defaults(desktop_id, active_mimes)
    print("Configuring default MIME handlers...")
    if active_mimes:
        batch_ok = _run_quiet("xdg-mime", "default", desktop_id, *active_mimes)
        if batch_ok:
            for mime in active_mimes:
                print(f"  ✓ {mime}")
        else:
            for mime in active_mimes:
                ok = _run_quiet("xdg-mime", "default", desktop_id, mime)
                print(f"  {'✓' if ok else '⚠'} {mime}")

    # 9. Verify the associations actually landed (and retry per-type if needed)
    print("Verifying MIME associations...")
    failed: list[str] = []
    for mime in active_mimes:
        current = _query_default_handler(mime)
        if current != desktop_id:
            _run_quiet("xdg-mime", "default", desktop_id, mime)
            current = _query_default_handler(mime)
        if current != desktop_id:
            failed.append(mime)

    if failed:
        print(f"  ⚠ {len(failed)} association(s) could not be verified")
        for mime in failed:
            print(f"    - {mime}")
    else:
        print(f"  ✓ all {len(active_mimes)} non-native MIME associations verified")

    print("Setup completed successfully!")


# Remove wropasi from system
def desktop_uninstall() -> None:
    data_home = _data_home()
    bin_dir = _bin_dir()
    desktop_id = f"{APP_ID}.desktop"

    targets = [
        bin_dir / "wropasi",
        data_home / "applications" / desktop_id,
        data_home / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
        data_home / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg",
        data_home / "mime" / "packages" / f"{APP_ID}.mime.xml",
        data_home / "locale" / "tr" / "LC_MESSAGES" / f"{APP_ID}.mo",
    ]
    for p in targets:
        if p.exists():
            p.unlink()
            print(f"removed: {p}")
        else:
            print(f"not found: {p}")

    # Remove autostart entry if enabled
    autostart_file = _autostart_desktop_path()
    if autostart_file.exists():
        autostart_file.unlink()
        print(f"removed: {autostart_file}")

    # Clean up associations from all XDG mimeapps.list files
    for mimeapps_file in _user_mimeapps_files():
        try:
            if _clean_mimeapps_file(mimeapps_file, desktop_id):
                print(f"  cleaned associations in {mimeapps_file}")
        except OSError:
            pass

    # Restore previously backed-up MIME defaults if available
    restored = _restore_mime_defaults(desktop_id)
    if restored:
        print(f"  restored {restored} previous MIME association(s)")

    # Remove package files and user data
    pkg_dir = data_home / "wropasi"
    if pkg_dir.exists():
        shutil.rmtree(pkg_dir)
        print(f"  removed: {pkg_dir}")

    # Remove cache directory if present from older versions
    cache_dir = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "wropasi"
    if cache_dir.exists():
        shutil.rmtree(cache_dir, ignore_errors=True)
        print(f"  removed cache: {cache_dir}")

    icon_cache_tool = (
        "gtk4-update-icon-cache"
        if shutil.which("gtk4-update-icon-cache")
        else "gtk-update-icon-cache"
    )
    _run_quiet("update-desktop-database", str(data_home / "applications"))
    _run_quiet("update-mime-database", str(data_home / "mime"))
    _run_quiet(icon_cache_tool, "-f", "-t", str(data_home / "icons" / "hicolor"))
    print("Uninstall completed.")


# ---------------------------------------------------------------------------
# User settings, autostart, and trusted AppImage management
# ---------------------------------------------------------------------------

SEARCH_ENGINE_URLS: dict[str, str] = {
    "duckduckgo": "https://duckduckgo.com/?q={q}",
    "startpage": "https://www.startpage.com/do/search?query={q}",
    "brave": "https://search.brave.com/search?q={q}",
    "google": "https://www.google.com/search?q={q}",
}

_DEFAULT_SETTINGS: dict[str, Any] = {
    "auto_repo_search": True,
    "repo_search_timeout": 3,
    "show_context_chips": True,
    "allow_alien_suggestions": True,
    "serious_mode": False,
    "silent_compatible_mode": False,
    "search_engine": "duckduckgo",
    "store_priority": "flatpak",
    "preferred_terminal": "",
    "enable_logging": False,
}


def _normalize_setting(key: str, value: Any) -> Any:
    default = _DEFAULT_SETTINGS[key]
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if key == "repo_search_timeout":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return max(1, min(10, int(value)))
        return default
    if key == "search_engine":
        if isinstance(value, str) and value in SEARCH_ENGINE_URLS:
            return value
        return default
    if key == "store_priority":
        if isinstance(value, str) and value in ("flatpak", "snap"):
            return value
        return default
    if key == "preferred_terminal":
        return value.strip() if isinstance(value, str) else default
    return default


def _settings_path() -> Path:
    return _config_home() / "wropasi" / "settings.json"


def _state_home() -> Path:
    val = os.environ.get("XDG_STATE_HOME", "").strip()
    return Path(val) if val else Path.home() / ".local" / "state"


def get_log_path() -> Path:
    return _state_home() / "wropasi" / "wropasi.log"


def write_log(message: str, *, force: bool = False) -> None:
    """Append a timestamped log line when logging is enabled (or *force* is True)."""
    if not force and not load_settings().get("enable_logging", False):
        return
    log_path = get_log_path()
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(f"[{ts}] {message}\n")
    except OSError:
        pass


def clear_log_file() -> bool:
    """Remove the log file if it exists. Returns True if removed."""
    path = get_log_path()
    if path.exists():
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError:
            return False
    return False


def _autostart_desktop_path() -> Path:
    return _config_home() / "autostart" / f"{APP_ID}.tray.desktop"


def load_settings() -> dict[str, Any]:
    """Load persistent user preferences from XDG config."""
    settings = dict(_DEFAULT_SETTINGS)
    path = _settings_path()
    if not path.is_file():
        return settings
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key in _DEFAULT_SETTINGS:
                if key in raw:
                    settings[key] = _normalize_setting(key, raw[key])
    except (OSError, json.JSONDecodeError):
        pass
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    """Persist user preferences atomically to XDG config."""
    merged = dict(_DEFAULT_SETTINGS)
    for key in _DEFAULT_SETTINGS:
        if key in settings:
            merged[key] = _normalize_setting(key, settings[key])
    _atomic_write_text(
        _settings_path(),
        json.dumps(merged, indent=2, ensure_ascii=False) + "\n",
    )


def _resolve_tray_exec_command() -> str:
    installed_bin = _bin_dir() / "wropasi"
    if installed_bin.exists():
        return f"{shlex.quote(str(installed_bin))} --tray"
    found = shutil.which("wropasi")
    if found:
        return f"{shlex.quote(found)} --tray"
    return "wropasi --tray"


def is_autostart_enabled() -> bool:
    return _autostart_desktop_path().is_file()


def set_autostart(enabled: bool) -> None:
    """Enable or disable launching wropasi minimized to the system tray on login."""
    path = _autostart_desktop_path()
    if enabled:
        entry = (
            "[Desktop Entry]\n"
            "Name=wropasi Tray\n"
            "Comment=Keep wropasi accessible in the system tray\n"
            f"Exec={_resolve_tray_exec_command()}\n"
            f"Icon={APP_ID}\n"
            "Terminal=false\n"
            "Type=Application\n"
            "X-GNOME-Autostart-enabled=true\n"
            "StartupNotify=false\n"
        )
        _atomic_write_text(path, entry, mode=0o644)
    else:
        path.unlink(missing_ok=True)


def count_trusted_appimages() -> int:
    return len(_load_trusted_appimages())


def clear_trusted_appimages() -> int:
    """Remove all remembered AppImage trust entries and return how many were cleared."""
    path = _trusted_appimages_path()
    entries = _load_trusted_appimages()
    count = len(entries)
    if path.exists():
        path.unlink(missing_ok=True)
    return count


def get_package_tools_info(system_info: dict | None = None) -> list[dict]:
    """Return companion package-management tools with availability and PackageKit package names."""
    info = system_info if system_info is not None else get_system_info()
    native = info.get("native_pm")
    has_gearlever = detect_gearlever_cmd() is not None
    has_pkcon = shutil.which("pkcon") is not None
    has_distrobox = shutil.which("distrobox") is not None
    has_toolbx = shutil.which("toolbox") is not None
    has_gnome_software = shutil.which("gnome-software") is not None

    # Distribution-specific package names when they differ
    snap_pkg = "snapd"
    pk_pkg = "packagekit"
    if native == "zypper":
        pk_pkg = "PackageKit"

    tools = [
        {
            "id": "flatpak",
            "pkg_name": "flatpak",
            "name": "Flatpak",
            "installed": bool(info.get("has_flatpak")),
            "icon_name": "application-x-executable-symbolic",
            "install_cmd": get_native_install_cmd("flatpak", system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "snapd",
            "pkg_name": snap_pkg,
            "name": "Snap (snapd)",
            "installed": bool(info.get("has_snap")),
            "icon_name": "package-x-generic-symbolic",
            "install_cmd": get_native_install_cmd(snap_pkg, system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "alien",
            "pkg_name": "alien",
            "name": "Alien",
            "installed": bool(info.get("has_alien")),
            "icon_name": "emblem-important-symbolic",
            "install_cmd": get_native_install_cmd("alien", system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "distrobox",
            "pkg_name": "distrobox",
            "name": "Distrobox",
            "installed": has_distrobox,
            "icon_name": "utilities-terminal-symbolic",
            "install_cmd": get_native_install_cmd("distrobox", system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "toolbox",
            "pkg_name": "toolbox",
            "name": "Toolbx",
            "installed": has_toolbx,
            "icon_name": "applications-system-symbolic",
            "install_cmd": get_native_install_cmd("toolbox", system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "packagekit",
            "pkg_name": pk_pkg,
            "name": "PackageKit",
            "installed": has_pkcon,
            "icon_name": "system-software-install-symbolic",
            "install_cmd": get_native_install_cmd(pk_pkg, system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "gnome-software",
            "pkg_name": "gnome-software",
            "name": "GNOME Software",
            "installed": has_gnome_software,
            "icon_name": "org.gnome.Software-symbolic",
            "install_cmd": get_native_install_cmd("gnome-software", system_info=info),
            "install_via_pk": True,
        },
        {
            "id": "gearlever",
            "pkg_name": "it.mijorus.gearlever",
            "name": "Gear Lever",
            "installed": has_gearlever,
            "icon_name": "application-x-addon-symbolic",
            "install_cmd": "flatpak install flathub it.mijorus.gearlever",
            "install_via_pk": False,
        },
    ]
    return tools
