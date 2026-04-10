# AirPods Suite 🎧

A lightweight GTK3 desktop widget for Linux that shows AirPods battery status with a macOS-style connection popup, media controls, ANC/Transparency switching, and ear detection — powered by [kAirPods](https://github.com/kavishdevar/kAirPods).

Built and tested on Ubuntu MATE with AirPods 4 ANC.

---

## Features

- 🔋 **Battery display** — Left, Case, Right with colour-coded levels (green / yellow / red)
- ⚡ **Charging indicators** — shows `⚡` next to any component that's charging
- ⏱️ **TTL estimate** — time remaining from kAirPods data
- 🎵 **Media controls** — play/pause, previous, next via `playerctl`
- 🎧 **Noise control** — ANC / Transparency / Off buttons
- 👂 **Ear detection** — auto pause/resume playback when you take AirPods out/in
- 🔔 **macOS-style popup** — animated slide-in notification on connection
- 🔕 **Low battery notification** — system notification when below 20%
- 🔗 **Connect / Disconnect toggle** — one click via `bluetoothctl`

---

## Requirements

- Linux, Debian/Ubuntu-based (apt)
- Bluetooth support + AirPods paired
- [kAirPods](https://github.com/kavishdevar/kAirPods) — provides the `kairpodsd` D-Bus service

---

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/airpods-suite.git
cd airpods-suite
chmod +x install.sh
./install.sh
```

The installer will set up all dependencies and launch the widget automatically.

### Dependencies installed

| Package | Purpose |
|---|---|
| `python3`, `python3-pip` | Runtime |
| `python3-gi`, `gir1.2-gtk-3.0` | GTK3 GUI |
| `gir1.2-notify-0.7` | Desktop notifications |
| `gir1.2-gdkpixbuf-2.0` | SVG icon rendering |
| `libnotify-bin` | `notify-send` CLI |
| `bluez` | `bluetoothctl` |
| `playerctl` | Media playback control |
| `dbus` | `busctl` for kAirPods D-Bus calls |
| `pulseaudio-utils` | `pactl` for audio card info |
| `kAirPods` | AirPods battery + ear detection + noise control |

---

## Configuration

Before running, open `airpods_suite.py` and set your AirPods MAC address near the top of the file:

```python
AIRPODS_MAC = "XX:XX:XX:XX:XX:XX"   # ← change this
AIRPODS_NAME = "AirPods"             # ← optional: rename
```

To find your MAC address:
```bash
bluetoothctl
[bluetooth]# devices
```

Other config options at the top of the file:

| Variable | Default | Description |
|---|---|---|
| `POLL_INTERVAL` | `5` | Battery refresh interval (seconds) |
| `LOW_BATTERY_THRESH` | `20` | Low battery notification threshold (%) |
| `POPUP_DURATION_MS` | `6000` | How long the connection popup stays (ms) |
| `WIN_X` / `WIN_Y` | `20` / `40` | Widget position offset (px) |
| `ANCHOR` | `"top-left"` | Widget corner: `top-left`, `top-right`, `bottom-left`, `bottom-right` |

---

## Usage

```bash
# Run the full widget + background watcher
python3 airpods_suite.py

# Test the connection popup only (with dummy battery values)
python3 airpods_suite.py --popup

# Show a live popup with real battery data (e.g. from a panel button)
python3 airpods_suite.py --show-popup
```

---

## Auto-start on login

**MATE:** Menu → Preferences → Startup Applications → Add

```
Name:    AirPods Suite
Command: /usr/bin/python3 /home/YOUR_USER/airpods-suite/airpods_suite.py
```

**Other desktops:** add the above command to your session autostart config.

Make sure `kairpodsd` is also running before the widget starts. If it doesn't start automatically as a systemd user service, add it to startup too:

```
Name:    kairpodsd
Command: kairpodsd
```

---

## How it works

- Battery and ear detection data comes from **kAirPods** via D-Bus (`busctl --user call org.kairpods ...`)
- Falls back to `bluetoothctl info` for basic battery percentage if kAirPods data isn't available
- A background thread watches `bluetoothctl monitor` for connection events and triggers the popup
- Ear detection triggers `playerctl play/pause` automatically
- Noise mode (ANC/Transparency) is sent as a D-Bus command to kAirPods

---

## License

MIT
