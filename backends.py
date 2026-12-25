"""Backends that install and launch APKs: Waydroid on Linux, QEMU elsewhere."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import apk as apk_tools

ADB_PORT = 5555
DEFAULT_RAM_MB = 4096
BOOT_TIMEOUT_S = 300


class BackendError(Exception):
    """Raised when a backend cannot install or launch an APK."""


@dataclass
class RunOptions:
    apk_path: Path
    package: str | None = None
    aapt: str | None = None


class Backend:
    name = "base"

    def is_available(self) -> tuple[bool, str]:
        raise NotImplementedError

    def run(self, options: RunOptions) -> None:
        raise NotImplementedError


class WaydroidBackend(Backend):
    """Runs Android apps natively in a Waydroid container. Needs Linux with binder support."""

    name = "waydroid"

    def is_available(self) -> tuple[bool, str]:
        if shutil.which("waydroid") is None:
            return False, "waydroid is not installed (see scripts/install_waydroid_debian.sh)"
        if not Path("/dev/binder").exists() and not Path("/dev/binderfs").exists():
            return False, "binder support not found (/dev/binder missing)"
        return True, "waydroid found"

    def _waydroid(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["waydroid", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _ensure_session(self) -> None:
        status = self._waydroid("status", timeout=30)
        if "RUNNING" in status.stdout:
            return
        subprocess.Popen(
            ["waydroid", "session", "start"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        deadline = time.monotonic() + BOOT_TIMEOUT_S
        while time.monotonic() < deadline:
            time.sleep(3)
            if "RUNNING" in self._waydroid("status", timeout=30).stdout:
                return
        raise BackendError("Waydroid session did not start in time")

    def run(self, options: RunOptions) -> None:
        ok, reason = self.is_available()
        if not ok:
            raise BackendError(reason)

        self._ensure_session()

        install = self._waydroid("app", "install", str(options.apk_path), timeout=600)
        if install.returncode != 0:
            raise BackendError(f"Install failed: {install.stderr.strip() or install.stdout.strip()}")

        package = options.package or apk_tools.read_package_name(options.apk_path, options.aapt)
        if package is None:
            print("Installed. Could not determine the package name, so the app was not launched.")
            return

        launch = self._waydroid("app", "launch", package, timeout=60)
        if launch.returncode != 0:
            raise BackendError(f"Launch failed: {launch.stderr.strip() or launch.stdout.strip()}")
        print(f"Launched {package} in Waydroid.")


class QemuBackend(Backend):
    """Runs an Android-x86 image in QEMU and installs the APK over adb.

    Set APK_ANYWHERE_IMAGE to the disk image path and optionally
    APK_ANYWHERE_RAM_MB (default 4096) to change memory.
    """

    name = "qemu"

    def image_path(self) -> Path | None:
        value = os.environ.get("APK_ANYWHERE_IMAGE")
        return Path(value).expanduser() if value else None

    def ram_mb(self) -> int:
        raw = os.environ.get("APK_ANYWHERE_RAM_MB", str(DEFAULT_RAM_MB))
        try:
            ram = int(raw)
        except ValueError as exc:
            raise BackendError(f"APK_ANYWHERE_RAM_MB must be an integer, got: {raw!r}") from exc
        if ram < 1024:
            raise BackendError("APK_ANYWHERE_RAM_MB must be at least 1024")
        return ram

    def is_available(self) -> tuple[bool, str]:
        missing = [tool for tool in ("qemu-system-x86_64", "adb") if shutil.which(tool) is None]
        if missing:
            return False, f"missing tools: {', '.join(missing)}"
        image = self.image_path()
        if image is None:
            return False, "APK_ANYWHERE_IMAGE is not set"
        if not image.is_file():
            return False, f"disk image not found: {image}"
        return True, "qemu and adb found"

    def _qemu_command(self, image: Path) -> list[str]:
        accel = ["-enable-kvm"] if Path("/dev/kvm").exists() else []
        return [
            "qemu-system-x86_64",
            *accel,
            "-m", str(self.ram_mb()),
            "-smp", str(max(2, os.cpu_count() or 2)),
            "-drive", f"file={image},format=raw,if=virtio",
            "-netdev", f"user,id=net0,hostfwd=tcp::{ADB_PORT}-:5555",
            "-device", "virtio-net-pci,netdev=net0",
            "-vga", "virtio",
            "-display", "gtk",
        ]

    def _adb(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["adb", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _wait_for_boot(self) -> None:
        self._adb("connect", f"localhost:{ADB_PORT}", timeout=30)
        deadline = time.monotonic() + BOOT_TIMEOUT_S
        while time.monotonic() < deadline:
            result = self._adb("-s", f"localhost:{ADB_PORT}", "shell", "getprop", "sys.boot_completed", timeout=30)
            if result.stdout.strip() == "1":
                return
            time.sleep(5)
            self._adb("connect", f"localhost:{ADB_PORT}", timeout=30)
        raise BackendError("Android did not finish booting in time")

    def run(self, options: RunOptions) -> None:
        ok, reason = self.is_available()
        if not ok:
            raise BackendError(reason)

        image = self.image_path()
        assert image is not None
        subprocess.Popen(
            self._qemu_command(image),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        print("Booting Android in QEMU. This can take several minutes the first time.")
        self._wait_for_boot()

        serial = f"localhost:{ADB_PORT}"
        install = self._adb("-s", serial, "install", "-r", str(options.apk_path), timeout=600)
        if install.returncode != 0 or "Success" not in install.stdout:
            raise BackendError(f"Install failed: {install.stderr.strip() or install.stdout.strip()}")

        package = options.package or apk_tools.read_package_name(options.apk_path, options.aapt)
        if package is None:
            print("Installed. Could not determine the package name, so the app was not launched.")
            return

        self._adb("-s", serial, "shell", "monkey", "-p", package, "-c",
                  "android.intent.category.LAUNCHER", "1", timeout=60)
        print(f"Launched {package} in QEMU.")


BACKENDS: dict[str, type[Backend]] = {
    WaydroidBackend.name: WaydroidBackend,
    QemuBackend.name: QemuBackend,
}


def get_backend(name: str) -> Backend:
    """Return a backend instance by name."""
    try:
        return BACKENDS[name]()
    except KeyError as exc:
        raise BackendError(f"Unknown backend: {name}") from exc
