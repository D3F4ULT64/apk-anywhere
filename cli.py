"""Command-line interface for apk-anywhere."""

from __future__ import annotations

import argparse
import platform
import shutil
import sys
from pathlib import Path

from . import __version__
from . import apk as apk_tools
from .backends import Backend, BackendError, BACKENDS, RunOptions, get_backend


def detect_default_backend() -> str:
    """Pick Waydroid on Linux (including Raspberry Pi OS), QEMU everywhere else."""
    if sys.platform.startswith("linux"):
        return "waydroid"
    return "qemu"


def cmd_doctor(_args: argparse.Namespace) -> int:
    print(f"apk-anywhere {__version__}")
    print(f"Python:        {sys.version.split()[0]}")
    print(f"OS:            {platform.system()} {platform.release()}")
    print(f"Machine:       {platform.machine()}")
    print(f"Default backend: {detect_default_backend()}")
    print(f"aapt:          {shutil.which('aapt') or shutil.which('aapt2') or 'not found (package detection disabled)'}")
    print()
    print("Backends:")
    for name in BACKENDS:
        ok, reason = get_backend(name).is_available()
        status = "ready" if ok else "not ready"
        print(f"  {name:<10} {status:<10} {reason}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        apk_path = apk_tools.validate(args.apk)
    except apk_tools.ApkError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    backend_name = args.backend or detect_default_backend()
    try:
        backend: Backend = get_backend(backend_name)
        options = RunOptions(
            apk_path=apk_path,
            package=args.package,
            aapt=args.aapt or shutil.which("aapt") or shutil.which("aapt2"),
        )
        backend.run(options)
    except BackendError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apk-anywhere",
        description="Run Android .apk files on any OS, including Raspberry Pi OS.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor = subparsers.add_parser("doctor", help="Report platform details and backend readiness.")
    doctor.set_defaults(func=cmd_doctor)

    run = subparsers.add_parser("run", help="Install an APK and launch it.")
    run.add_argument("apk", type=Path, help="Path to the .apk file.")
    run.add_argument(
        "--backend",
        choices=sorted(BACKENDS),
        help="Force a backend instead of auto-detecting one.",
    )
    run.add_argument("--package", help="Package name to launch, if auto-detection fails.")
    run.add_argument("--aapt", help="Path to the aapt or aapt2 binary.")
    run.set_defaults(func=cmd_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
