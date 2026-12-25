#!/usr/bin/env bash
# install_waydroid_debian.sh
# Installs Waydroid on Debian/Ubuntu-based systems, including 64-bit Raspberry Pi OS.
# Usage: sudo ./scripts/install_waydroid_debian.sh [--images GAPPS|VANILLA]
set -euo pipefail

IMAGE_TYPE="GAPPS"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --images)
            IMAGE_TYPE="${2:-}"
            shift 2
            ;;
        -h|--help)
            sed -n '2,5p' "$0"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 2
            ;;
    esac
done

if [[ "$IMAGE_TYPE" != "GAPPS" && "$IMAGE_TYPE" != "VANILLA" ]]; then
    echo "--images must be GAPPS or VANILLA" >&2
    exit 2
fi

log() { printf '\n==> %s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

if [[ "$(id -u)" -ne 0 ]]; then
    die "Run this script with sudo or as root."
fi

if [[ "$(uname -m)" != "x86_64" && "$(uname -m)" != "aarch64" ]]; then
    die "Unsupported architecture: $(uname -m). Waydroid needs x86_64 or aarch64."
fi

if ! command -v apt-get >/dev/null 2>&1; then
    die "apt-get not found. This script supports Debian and Ubuntu based systems only."
fi

log "Checking binder support"
if [[ -e /dev/binder || -e /dev/binderfs/binder ]]; then
    echo "Binder device found."
else
    echo "No binder device found yet."
    echo "On Raspberry Pi OS, add 'dtoverlay=binder' to /boot/firmware/config.txt"
    echo "or enable binder through the kernel options your distribution provides,"
    echo "then reboot and run this script again."
    echo "Continuing with installation so packages are ready after reboot."
fi

log "Installing prerequisites"
apt-get update
apt-get install -y curl ca-certificates gnupg lsb-release

log "Adding the Waydroid package repository"
if ! apt-cache policy waydroid 2>/dev/null | grep -q 'Candidate:' || \
   ! apt-cache policy waydroid 2>/dev/null | grep -q 'repo.waydro.id'; then
    curl -fsSL https://repo.waydro.id | bash
fi

log "Installing Waydroid"
apt-get update
apt-get install -y waydroid

log "Enabling the Waydroid container service"
systemctl enable --now waydroid-container.service

log "Initialising Waydroid with the $IMAGE_TYPE image"
if [[ -f /var/lib/waydroid/images/system.img ]]; then
    echo "Waydroid images already present, skipping download."
else
    waydroid init -s "$IMAGE_TYPE"
fi

log "Done"
echo "Start the Android session with: waydroid session start"
echo "Then run: python3 -m apk_anywhere doctor"
echo "Install an APK with: python3 -m apk_anywhere run <file.apk>"
