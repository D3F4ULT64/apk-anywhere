"""Core tests for apk-anywhere. Runs with `python -m unittest` or `pytest`."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from apk_anywhere import apk as apk_tools
from apk_anywhere.backends import BACKENDS, QemuBackend, get_backend
from apk_anywhere.backends import BackendError
from apk_anywhere.cli import build_parser, detect_default_backend


def make_apk(directory: Path, name: str = "test.apk", with_manifest: bool = True) -> Path:
    path = directory / name
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("classes.dex", b"dex\n035\x00")
        if with_manifest:
            archive.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00")
    return path


class ValidateApkTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_accepts_valid_apk(self) -> None:
        apk_file = make_apk(self.dir)
        self.assertEqual(apk_tools.validate(apk_file), apk_file.resolve())

    def test_rejects_missing_file(self) -> None:
        with self.assertRaises(apk_tools.ApkError):
            apk_tools.validate(self.dir / "missing.apk")

    def test_rejects_wrong_extension(self) -> None:
        apk_file = make_apk(self.dir, name="test.zip")
        with self.assertRaises(apk_tools.ApkError):
            apk_tools.validate(apk_file)

    def test_rejects_non_zip(self) -> None:
        bogus = self.dir / "bogus.apk"
        bogus.write_bytes(b"not a zip file")
        with self.assertRaises(apk_tools.ApkError):
            apk_tools.validate(bogus)

    def test_rejects_zip_without_manifest(self) -> None:
        apk_file = make_apk(self.dir, with_manifest=False)
        with self.assertRaises(apk_tools.ApkError):
            apk_tools.validate(apk_file)

    def test_package_name_is_none_without_aapt(self) -> None:
        apk_file = make_apk(self.dir)
        self.assertIsNone(apk_tools.read_package_name(apk_file, None))


class BackendTests(unittest.TestCase):
    def test_registry_contains_expected_backends(self) -> None:
        self.assertEqual(set(BACKENDS), {"waydroid", "qemu"})

    def test_get_backend_returns_instance(self) -> None:
        self.assertEqual(get_backend("qemu").name, "qemu")

    def test_get_backend_rejects_unknown_name(self) -> None:
        with self.assertRaises(BackendError):
            get_backend("nonexistent")

    def test_qemu_ram_defaults_to_4096(self) -> None:
        import os
        os.environ.pop("APK_ANYWHERE_RAM_MB", None)
        self.assertEqual(QemuBackend().ram_mb(), 4096)

    def test_qemu_ram_rejects_non_integer(self) -> None:
        import os
        os.environ["APK_ANYWHERE_RAM_MB"] = "lots"
        try:
            with self.assertRaises(BackendError):
                QemuBackend().ram_mb()
        finally:
            os.environ.pop("APK_ANYWHERE_RAM_MB", None)


class CliTests(unittest.TestCase):
    def test_parser_accepts_doctor(self) -> None:
        args = build_parser().parse_args(["doctor"])
        self.assertEqual(args.command, "doctor")

    def test_parser_accepts_run_with_backend(self) -> None:
        args = build_parser().parse_args(["run", "app.apk", "--backend", "qemu"])
        self.assertEqual(args.command, "run")
        self.assertEqual(args.backend, "qemu")

    def test_default_backend_is_known(self) -> None:
        self.assertIn(detect_default_backend(), BACKENDS)


if __name__ == "__main__":
    unittest.main()
