# apk-anywhere

Run Android `.apk` files on any operating system, including Raspberry Pi OS.

`apk-anywhere` picks a suitable Android runtime for your platform, starts it if needed, and installs and launches your APK.

## Backends

| Platform | Backend | Status |
|---|---|---|
| Linux x86_64 (Ubuntu, Debian, Fedora) | Waydroid | Supported |
| Raspberry Pi 4/5 (64-bit Raspberry Pi OS) | Waydroid | Experimental. Requires binder kernel support. |
| Windows, macOS, others | QEMU + Android-x86 image | Experimental and slow |

## Requirements

- Python 3.10 or newer
- adb and aapt (`scripts/setup_env.py` can install them)
- Waydroid on Linux, or QEMU (`qemu-system-x86_64`) on other platforms
- For QEMU: an Android-x86 disk image

## Installation

Clone the repository and change into it:

```bash
git clone https://github.com/D3F4ULT64/apk-anywhere.git
cd apk-anywhere
```

Install dependencies with the setup script:

```bash
python3 scripts/setup_env.py
```

On Windows, use `python` in place of `python3`.

On Debian, Ubuntu, and Raspberry Pi OS, you can also install and initialise Waydroid directly:

```bash
bash scripts/install_waydroid_debian.sh
```

## Usage

Check your platform and see which backend will be used:

```bash
python3 -m apk_anywhere doctor
```

Install and launch an APK:

```bash
python3 -m apk_anywhere run path/to/app.apk
```

### Configuration

QEMU backend settings are read from environment variables:

| Variable | Default | Description |
|---|---|---|
| `APK_ANYWHERE_IMAGE` | none | Path to the Android-x86 disk image |
| `APK_ANYWHERE_RAM_MB` | `4096` | RAM in megabytes given to the QEMU virtual machine |

Example:

```bash
export APK_ANYWHERE_IMAGE=/path/to/android-x86.img
export APK_ANYWHERE_RAM_MB=6144
```

## Raspberry Pi notes

Waydroid on Raspberry Pi needs the binder kernel module. Enable it by adding `dtoverlay=binder` to `/boot/firmware/config.txt` (or `/boot/config.txt` on older releases) and rebooting. `scripts/setup_env.py` and `scripts/install_waydroid_debian.sh` can make this change for you.

## Testing

Run the unit tests from the repository root:

```bash
python3 -m unittest discover -s tests
```

## Limitations

- Waydroid needs a kernel with binder support, which not every system provides.
- The QEMU backend is slow and depends on a correctly prepared Android-x86 image.
- Not every app will run correctly, especially those that depend on Google services, hardware features, or specific Android versions.
- The Raspberry Pi backend is experimental.

## Licence

Copyright (c) D3F4ULT64. See [LICENSE](LICENSE) for details.
