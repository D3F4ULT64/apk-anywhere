"""Detect the operating system, hardware, and available tools."""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class PlatformInfo:
    system: str
    machine: str
    is_raspberry_pi: bool = False
    is_wsl: bool = False
    binder_present: bool = False
    tools: dict[str, str | None] = field(default_factory=dict)

    @property
    def is_linux(self) -> bool:
        return self.system == "Linux"

    @property
    def is_64bit_arm(self) -> bool:
        return self.machine in ("aarch64", "arm64")

    @property
    def is_x86_64(self) -> bool:
        return self.machine in ("x86_64", "AMD64")


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(errors="ignore")
    except OSError:
        return ""


def _detect_raspberry_pi() -> bool:
    model = _read_text("/proc/device-tree/model")
    if "Raspberry Pi" in model:
        return True
    return "Raspberry Pi" in _read_text("/proc/cpuinfo")


def _detect_wsl() -> bool:
    return "microsoft" in _read_text("/proc/version").lower()


def _detect_binder() -> bool:
    # Binder appears as /dev/binderfs or /dev/binder depending on the kernel setup.
    return any(
        os.path.exists(p)
        for p in ("/dev/binder", "/dev/binderfs/binder", "/dev/anbox-binder")
    )


def _find_tools() -> dict[str, str | None]:
    names = ["waydroid", "adb", "aapt", "qemu-system-x86_64", "qemu-system-aarch64"]
    return {name: shutil.which(name) for name in names}


def detect() -> PlatformInfo:
    system = platform.system()
    info = PlatformInfo(system=system, machine=platform.machine())
    if info.is_linux:
        info.is_raspberry_pi = _detect_raspberry_pi()
        info.is_wsl = _detect_wsl()
        info.binder_present = _detect_binder()
    info.tools = _find_tools()
    return info


def describe(info: PlatformInfo) -> list[str]:
    lines = [
        f"System:        {info.system}",
        f"Machine:       {info.machine}",
        f"Raspberry Pi:  {'yes' if info.is_raspberry_pi else 'no'}",
        f"WSL:           {'yes' if info.is_wsl else 'no'}",
        f"Binder kernel: {'present' if info.binder_present else 'missing'}",
    ]
    for name, path in info.tools.items():
        lines.append(f"{name + ':':<24}{path or 'not found'}")
    return lines
