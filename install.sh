#!/bin/bash
# AirPods Suite — Installer
# Supports Debian/Ubuntu-based systems (apt)

set -e

echo "╔══════════════════════════════════════╗"
echo "║       AirPods Suite — Installer      ║"
echo "╚══════════════════════════════════════╝"
echo ""

# ── Preflight ──────────────────────────────────────────────────────────────────
if ! command -v apt &> /dev/null; then
    echo "ERROR: This installer requires a Debian/Ubuntu-based system (apt)."
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── System packages ────────────────────────────────────────────────────────────
echo "==> Updating package list..."
sudo apt update -qq

echo "==> Installing Python 3 + pip..."
sudo apt install -y python3 python3-pip

echo "==> Installing GTK3 / PyGObject + libnotify..."
sudo apt install -y \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gtk-3.0 \
    gir1.2-notify-0.7 \
    gir1.2-gdkpixbuf-2.0 \
    libgirepository1.0-dev \
    libcairo2-dev \
    pkg-config \
    gcc \
    libnotify-bin

echo "==> Installing Bluetooth tools..."
sudo apt install -y bluez

echo "==> Installing playerctl (media controls)..."
sudo apt install -y playerctl || echo "  playerctl not found in apt, trying snap..."
if ! command -v playerctl &> /dev/null; then
    sudo snap install playerctl || echo "  WARNING: playerctl could not be installed. Media controls will not work."
fi

echo "==> Installing dbus tools (busctl)..."
sudo apt install -y dbus

echo "==> Installing PulseAudio/PipeWire tools (pactl)..."
sudo apt install -y pulseaudio-utils || true

# ── kAirPods ───────────────────────────────────────────────────────────────────
echo ""
echo "==> Checking for kAirPods (kairpodsd)..."
if systemctl --user is-active --quiet kairpodsd 2>/dev/null; then
    echo "  kairpodsd is already running, skipping install."
else
    echo "  Installing kAirPods from GitHub..."
    sudo apt install -y git python3-dbus
    TMP=$(mktemp -d)
    git clone https://github.com/kavishdevar/kAirPods "$TMP/kairpods"
    cd "$TMP/kairpods"
    pip3 install . --break-system-packages 2>/dev/null \
        || sudo pip3 install . \
        || { echo "ERROR: Failed to install kAirPods. Install manually from https://github.com/kavishdevar/kAirPods"; exit 1; }
    cd "$SCRIPT_DIR"
    rm -rf "$TMP"
    echo "  kAirPods installed."

    # Enable kairpodsd as a user systemd service if the unit exists
    if systemctl --user list-unit-files 2>/dev/null | grep -q kairpodsd; then
        echo "==> Enabling kairpodsd user service..."
        systemctl --user enable --now kairpodsd || true
    else
        echo "  NOTE: kairpodsd systemd unit not found."
        echo "        Start it manually with: kairpodsd &"
        echo "        Or add it to your session startup."
    fi
fi

# ── Config reminder ────────────────────────────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  IMPORTANT: Set your AirPods MAC address             ║"
echo "║  Open airpods_suite.py and edit line ~22:            ║"
echo "║    AIRPODS_MAC = \"XX:XX:XX:XX:XX:XX\"                 ║"
echo "║  Find your MAC with: bluetoothctl -> devices         ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""

# ── Pair check ─────────────────────────────────────────────────────────────────
echo "==> Checking Bluetooth service..."
if ! systemctl is-active --quiet bluetooth; then
    echo "  Starting Bluetooth service..."
    sudo systemctl start bluetooth
fi

# ── Launch ─────────────────────────────────────────────────────────────────────
echo "==> All dependencies installed successfully!"
echo ""
echo "==> Launching AirPods Suite..."
echo "    (Make sure your AirPods are paired and connected first)"
echo ""

python3 "$SCRIPT_DIR/airpods_suite.py"
