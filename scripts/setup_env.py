#!/usr/bin/env python3
"""Cross-platform setup for apk-anywhere.

Installs adb, aapt, and the backend for your OS:
  - Debian/Ubuntu/Raspberry Pi OS: adb, aapt, binder support, Waydroid
  - Fedora/RHEL: adb, aapt, QEMU, binder check, Waydroid (best effort)
  - macOS: adb, aapt, QEMU via Homebrew
  - Windows: adb via winget, QEMU via winget

Usage:
  python3 scripts/setup_env.py            # install everything for this OS
  python3 scripts/setup_env.py --check    # only report what is missing
  python3 scripts/setup_env.py --skip-backend
"""

from __future__ import annotations

import argparse
import platform
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WAYDROID_SCRIPT = REPO_ROOT / "scripts" / "install_waydroid_debian.sh"
MIN_PYTHON = (3, 10)


def log(msg: str) -> None:
    print(f"\n==> {msg}", flush=True)


def warn(msg: str) -> None:
    print(f"!!  {msg}", file=sys.stderr, flush=True)


def run(cmd: list[str], check: bool = True) -> int:
    print("    $ " + " ".join(cmd), flush=True)
    result = subprocess.run(cmd)
    if check and result.returncode != 0:
        raise SystemExit(f"Command failed with exit code {result.returncode}: {' '.join(cmd)}")
    return result.returncode


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def check_python() -> None:
    if sys.version_info < MIN_PYTHON:
        raise SystemExit(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required, "
            f"you have {platform.python_version()}."
        )


def detect_os() -> str:
    system = platform.system()
    if system == "Windows":
        return "windows"
    if system == "Darwin":
        return "macos"
    if system == "Linux":
        os_release = Path("/etc/os-release")
        ids: set[str] = set()
        if os_release.exists():
            for line in os_release.read_text().splitlines():
                if line.startswith(("ID=", "ID_LIKE=")):
                    value = line.split("=", 1)[1].strip().strip('"')
                    ids.update(value.split())
        if ids & {"debian", "ubuntu", "raspbian"}:
            return "debian"
        if ids & {"fedora", "rhel", "centos"}:
            return "fedora"
        return "linux-other"
    return "unknown"


def is_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def sudo_prefix() -> list[str]:
    return [] if is_root() else ["sudo"]


def binder_status() -> bool:
    return Path("/dev/binder").exists() or Path("/dev/binderfs/binder").exists()


def setup_binder() -> None:
    log("Checking binder support")
    if binder_status():
        print("Binder device is present.")
        return

    if Path("/boot/firmware/config.txt").exists() and platform.machine() in ("aarch64", "arm64"):
        config = Path("/boot/firmware/config.txt")
        if "dtoverlay=binder" not in config.read_text():
            warn("Raspberry Pi detected. Adding 'dtoverlay=binder' to /boot/firmware/config.txt.")
            run(sudo_prefix() + ["sh", "-c", "echo 'dtoverlay=binder' >> /boot/firmware/config.txt"])
            warn("A reboot is required for the binder overlay to take effect.")
            return

    if have("modprobe"):
        print("Trying to load binder kernel module with binderfs devices.")
        code = run(
            sudo_prefix() + ["modprobe", "binder_linux", "devices=binder,hwbinder,vndbinder"],
            check=False,
        )
        if code == 0 and binder_status():
            print("Binder is now available.")
            return

    warn("Binder is not available. Waydroid needs a kernel with binder support.")
    warn("Check your kernel config for CONFIG_ANDROID_BINDER_IPC, or reboot after the steps above.")


def install_debian() -> None:
    log("Installing adb and aapt via apt")
    run(sudo_prefix() + ["apt-get", "update"])
    run(sudo_prefix() + ["apt-get", "install", "-y",
                         "android-sdk-platform-tools", "aapt", "curl", "ca-certificates"])
    setup_binder()
    if WAYDROID_SCRIPT.exists() and not have("waydroid"):
        log("Installing Waydroid")
        run(sudo_prefix() + ["bash", str(WAYDROID_SCRIPT)], check=False)
    elif have("waydroid"):
        print("Waydroid is already installed.")


def install_fedora() -> None:
    log("Installing adb, aapt, and QEMU via dnf")
    run(sudo_prefix() + ["dnf", "install", "-y", "android-tools", "aapt", "qemu-system-x86"])
    setup_binder()
    warn("Waydroid on Fedora is not covered by the Debian installer. See waydroid.io for instructions.")


def install_linux_other() -> None:
    warn("Unrecognised Linux distribution. Install these manually: adb (android-tools), aapt, qemu-system-x86_64.")
    setup_binder()


def install_macos() -> None:
    if not have("brew"):
        raise SystemExit("Homebrew is required. Install it from https://brew.sh and run this again.")
    log("Installing adb, aapt, and QEMU via Homebrew")
    run(["brew", "install", "android-platform-tools", "qemu"])
    run(["brew", "install", "aapt"], check=False)


def install_windows() -> None:
    if not have("winget"):
        raise SystemExit("winget is required. Install App Installer from the Microsoft Store and run this again.")
    log("Installing adb and QEMU via winget")
    run(["winget", "install", "--id", "Google.PlatformTools", "-e", "--accept-package-agreements",
         "--accept-source-agreements"], check=False)
    run(["winget", "install", "--id", "SoftwareFreedomConservancy.QEMU", "-e",
         "--accept-package-agreements", "--accept-source-agreements"], check=False)
    warn("aapt is not available through winget. Install Android build-tools and add aapt to PATH if you need package name detection.")
    warn("Open a new terminal after installation so PATH updates take effect.")


def report() -> None:
    log("Current status")
    tools = {"adb": "adb", "aapt": "aapt", "qemu": "qemu-system-x86_64", "waydroid": "waydroid"}
    for label, binary in tools.items():
        status = "found" if have(binary) else "missing"
        print(f"  {label:<10} {status}")
    if platform.system() == "Linux":
        print(f"  {'binder':<10} {'present' if binder_status() else 'missing'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Set up apk-anywhere dependencies.")
    parser.add_argument("--check", action="store_true", help="only report status")
    parser.add_argument("--skip-backend", action="store_true", help="install adb and aapt only")
    args = parser.parse_args()

    check_python()
    os_name = detect_os()
    print(f"Detected platform: {os_name} ({platform.system()} {platform.machine()})")

    if args.check:
        report()
        return 0

    installers = {
        "debian": install_debian,
        "fedora": install_fedora,
        "linux-other": install_linux_other,
        "macos": install_macos,
        "windows": install_windows,
    }
    installer = installers.get(os_name)
    if installer is None:
        raise SystemExit(f"Unsupported platform: {platform.system()}")

    if args.skip_backend and os_name in ("debian", "fedora", "linux-other"):
        log("Installing adb and aapt only")
        if os_name == "debian":
            run(sudo_prefix() + ["apt-get", "update"])
            run(sudo_prefix() + ["apt-get", "install", "-y", "android-sdk-platform-tools", "aapt"])
        elif os_name == "fedora":
            run(sudo_prefix() + ["dnf", "install", "-y", "android-tools", "aapt"])
    else:
        installer()

    report()
    log("Setup finished. Next: python3 -m apk_anywhere doctor")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
