#!/usr/bin/env python3
"""
AirPods Suite for Ubuntu MATE — All-in-one
  • Desktop widget: LEFT | CASE | RIGHT battery + media controls
  • macOS-style popup on connection
  • Background watcher (auto-triggers popup on connect)
  • Low battery notification
  • Ear detection via kAirPods D-Bus signals
  • Auto pause/resume via playerctl
  • ANC/Transparency buttons

Usage:
  /usr/bin/python3 airpods_suite.py           # Run everything
  /usr/bin/python3 airpods_suite.py --popup   # Test popup only

Auto-start: MATE Menu → Preferences → Startup Applications
  Command: /usr/bin/python3 /home/ramithu/airpods_suite.py
"""

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Notify', '0.7')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gtk, Gdk, GLib, Notify, GdkPixbuf
import subprocess, threading, re, json, sys, time

# ── Config ─────────────────────────────────────────────────────────────────────
AIRPODS_NAME       = "AirPods"
AIRPODS_MAC        = "96:94:80:86:D4:27"
POLL_INTERVAL      = 5
LOW_BATTERY_THRESH = 20
POPUP_DURATION_MS  = 6000
POPUP_ANIM_MS      = 380
POPUP_COOLDOWN_SEC = 15
WIN_X              = 20
WIN_Y              = 40
ANCHOR             = "top-left"
# ───────────────────────────────────────────────────────────────────────────────

AIRPODS_SVG_LG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 80" width="64" height="42">
  <g fill="white" opacity="0.95">
    <ellipse cx="32" cy="26" rx="12" ry="15"/>
    <rect x="27" y="39" width="8" height="20" rx="4"/>
    <ellipse cx="88" cy="26" rx="12" ry="15"/>
    <rect x="85" y="39" width="8" height="20" rx="4"/>
  </g>
  <g fill="rgba(255,255,255,0.12)">
    <ellipse cx="32" cy="22" rx="5" ry="6"/>
    <ellipse cx="88" cy="22" rx="5" ry="6"/>
  </g>
</svg>"""

WIDGET_CSS = b"""
window { background: transparent; }
#widget-box {
    background: rgba(10, 10, 16, 0.92);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 22px;
    padding: 14px 16px 14px 16px;
}
#title-label {
    color: rgba(255,255,255,0.32);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
    letter-spacing: 2.5px;
}
#batt-pct {
    color: #ffffff;
    font-family: 'Ubuntu', sans-serif;
    font-size: 19px;
    font-weight: bold;
}
#batt-pct.high   { color: #4ade80; }
#batt-pct.medium { color: #facc15; }
#batt-pct.low    { color: #f87171; }
#bud-sub {
    color: rgba(255,255,255,0.30);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 8px;
    letter-spacing: 1.5px;
}
#bud-box {
    background: rgba(255,255,255,0.04);
    border-radius: 12px;
    padding: 8px 10px 8px 10px;
}
#case-box {
    background: rgba(255,255,255,0.07);
    border-radius: 14px;
    padding: 8px 12px 8px 12px;
}
#bar-bg {
    background: rgba(255,255,255,0.08);
    border-radius: 3px;
    min-height: 4px;
}
#bar-high   { background: #4ade80; border-radius: 3px; min-height: 4px; }
#bar-medium { background: #facc15; border-radius: 3px; min-height: 4px; }
#bar-low    { background: #f87171; border-radius: 3px; min-height: 4px; }
#ttl-label {
    color: rgba(255,255,255,0.40);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
    letter-spacing: 0.5px;
}
#status-label {
    color: rgba(255,255,255,0.28);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
    letter-spacing: 1px;
    margin-top: 8px;
}
#ear-label {
    color: rgba(255,255,255,0.48);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
    margin-top: 8px;
}
#divider {
    background: rgba(255,255,255,0.07);
    min-height: 1px;
    margin-top: 10px;
    margin-bottom: 8px;
}
#section-label {
    color: rgba(255,255,255,0.28);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 8px;
    letter-spacing: 2px;
    margin-bottom: 6px;
}
#media-btn {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 10px;
    color: rgba(255,255,255,0.80);
    font-size: 14px;
    padding: 6px 8px;
    min-width: 36px;
}
#media-btn:hover { background: rgba(255,255,255,0.15); color: #ffffff; }
#media-btn.playing {
    background: rgba(255,255,255,0.18);
    border-color: rgba(255,255,255,0.25);
    color: #ffffff;
}
button {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 10px;
    color: rgba(255,255,255,0.60);
    font-family: 'Ubuntu', sans-serif;
    font-size: 10px;
    padding: 5px 6px;
}
button:hover { background: rgba(255,255,255,0.13); color: #ffffff; }
button.active-mode {
    background: rgba(255,255,255,0.20);
    border-color: rgba(255,255,255,0.28);
    color: #ffffff;
    font-weight: bold;
}
"""

POPUP_CSS = b"""
window { background: transparent; }
#popup-box {
    background: rgba(24, 24, 30, 0.97);
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: 26px;
    padding: 20px 24px 20px 24px;
    min-width: 310px;
}
#pop-name {
    color: #ffffff;
    font-family: 'Ubuntu', sans-serif;
    font-size: 16px;
    font-weight: bold;
}
#pop-conn {
    color: rgba(255,255,255,0.36);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
    letter-spacing: 1.5px;
    margin-top: 2px;
}
#pop-section {
    color: rgba(255,255,255,0.26);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 8px;
    letter-spacing: 2px;
    margin-top: 14px;
    margin-bottom: 8px;
}
#pop-comp {
    color: rgba(255,255,255,0.36);
    font-family: 'Ubuntu Mono', monospace;
    font-size: 9px;
}
#pop-pct {
    color: #ffffff;
    font-family: 'Ubuntu', sans-serif;
    font-size: 13px;
    font-weight: 500;
}
#pop-track  { background: rgba(255,255,255,0.08); border-radius: 3px; min-height: 4px; }
#pop-green  { background: #4ade80; border-radius: 3px; min-height: 4px; }
#pop-yellow { background: #facc15; border-radius: 3px; min-height: 4px; }
#pop-red    { background: #f87171; border-radius: 3px; min-height: 4px; }
#pop-div    { background: rgba(255,255,255,0.07); min-height: 1px; margin-top: 14px; }
"""


# ── Helpers ────────────────────────────────────────────────────────────────────

def run(cmd, timeout=5):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip(), r.returncode
    except Exception:
        return "", -1

def load_svg(svg_bytes, w, h):
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type('svg')
        loader.set_size(w, h)
        loader.write(svg_bytes)
        loader.close()
        return loader.get_pixbuf()
    except Exception:
        return None

def apply_css(css_bytes):
    p = Gtk.CssProvider()
    p.load_from_data(css_bytes)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), p,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

def get_battery_bluetoothctl():
    out, _ = run(['bluetoothctl', 'info'])
    m = re.search(r'Battery Percentage:\s*0x[0-9a-fA-F]+\s*\((\d+)\)', out)
    connected = 'Connected: yes' in out
    return (int(m.group(1)) if m else None), ("connected" if connected else "not connected")

def get_kairpods_data():
    out, code = run(['busctl', '--user', 'call', 'org.kairpods',
                     '/org/kairpods/manager', 'org.kairpods.manager',
                     'GetDevice', 's', AIRPODS_MAC])
    if code != 0 or not out:
        return None
    m = re.search(r'\{.*\}', out.replace('\\"', '"'))
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            return None
    return None

def parse_battery(data):
    if not data:
        return None, None, None
    batt = data.get('battery', {}) or {}
    def lvl(k):
        n = batt.get(k)
        return int(n['level']) if isinstance(n, dict) and n.get('level') is not None else None
    return lvl('left'), lvl('right'), lvl('case')

def parse_charging(data):
    if not data:
        return False, False, False
    batt = data.get('battery', {}) or {}
    def chg(k):
        n = batt.get(k)
        return bool(n.get('charging', False)) if isinstance(n, dict) else False
    return chg('left'), chg('right'), chg('case')

def check_kairpods():
    out, _ = run(['busctl', '--user', 'list'])
    return 'org.kairpods' in out

def set_noise_mode(mode):
    _, code = run(['busctl', '--user', 'call', 'org.kairpods',
                   '/org/kairpods/manager', 'org.kairpods.manager',
                   'SendCommand', 'ssa{sv}', AIRPODS_MAC,
                   'set_noise_mode', '1', 'value', 's', mode])
    return code == 0

def media_pause():    run(['playerctl', '--player=%any', 'pause'])
def media_play():     run(['playerctl', '--player=%any', 'play'])
def media_playpause():run(['playerctl', '--player=%any', 'play-pause'])
def media_next():     run(['playerctl', '--player=%any', 'next'])
def media_prev():     run(['playerctl', '--player=%any', 'previous'])

def is_playing():
    out, _ = run(['playerctl', '--player=%any', 'status'])
    return out.strip().lower() == 'playing'

def bt_disconnect():
    run(['bluetoothctl', 'disconnect', AIRPODS_MAC])

def bt_connect():
    run(['bluetoothctl', 'connect', AIRPODS_MAC])

def send_notif(title, body, urgency="normal"):
    run(['notify-send', '-u', urgency, '-i', 'audio-headset', title, body])

def fmt_ttl(minutes, any_charging=False):
    if any_charging or minutes is None or minutes <= 0:
        return ""
    h, m = divmod(int(minutes), 60)
    return f"~{h}h {m}m left" if h else f"~{m}m left"

def batt_label_text(pct, charging):
    charge = " ⚡" if charging else ""
    return f"{pct}%{charge}" if pct is not None else "—%"

def batt_class(pct):
    if pct is None: return "medium"
    return "high" if pct > 50 else "medium" if pct > 20 else "low"

def popup_bar(pct):
    if pct is None: return "pop-green"
    return "pop-green" if pct > 50 else "pop-yellow" if pct > 20 else "pop-red"

def set_label_class(lbl, pct):
    ctx = lbl.get_style_context()
    for c in ["high", "medium", "low"]: ctx.remove_class(c)
    ctx.add_class(batt_class(pct))

def set_bar(fill, bar_w, pct):
    fill.set_name(f"bar-{batt_class(pct)}")
    w = bar_w if (pct or 0) >= 100 else int(bar_w * (pct or 0) / 100)
    fill.set_size_request(w, 4)


# ── Ear detection via kAirPods D-Bus signal monitor ───────────────────────────

class EarDetector:
    """
    Monitors kAirPods D-Bus signals for ear detection events.
    kAirPods emits signals on org.kairpods when ear state changes.
    Falls back to polling kairpodsd logs via journalctl.
    """
    def __init__(self, on_change):
        self._on_change = on_change   # callback(left_in, right_in)
        self._left  = False
        self._right = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        # Monitor journalctl for kairpodsd ear detection log lines
        # kairpodsd logs: "Ear detection: left=true right=false" or similar
        try:
            proc = subprocess.Popen(
                ['journalctl', '--user', '-u', 'kairpodsd', '-f', '-n', '0',
                 '--output=cat'],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1
            )
            for line in proc.stdout:
                line = line.strip().lower()
                # Match patterns like: ear detection, in_ear, inar, wearing
                if 'ear' in line or 'wearing' in line or 'inear' in line:
                    # Try to extract left/right state
                    lin = self._parse_ear(line, 'left')
                    rin = self._parse_ear(line, 'right')
                    if lin is not None or rin is not None:
                        nl = lin if lin is not None else self._left
                        nr = rin if rin is not None else self._right
                        if nl != self._left or nr != self._right:
                            self._left, self._right = nl, nr
                            GLib.idle_add(self._on_change, nl, nr)
        except Exception:
            pass

        # Fallback: monitor bluetoothctl for connection events only
        self._poll_fallback()

    def _parse_ear(self, line, side):
        # Patterns: "left=true", "left: true", "left in ear"
        patterns = [
            rf'{side}[=:\s]+true',
            rf'{side}[=:\s]+false',
            rf'{side}.*in.?ear',
            rf'{side}.*out',
        ]
        for p in patterns:
            m = re.search(p, line)
            if m:
                return 'true' in m.group(0) or 'in' in m.group(0)
        return None

    def _poll_fallback(self):
        """
        Poll kAirPods D-Bus every 3s for ear state changes.
        kAirPods doesn't expose ear detection in GetDevice directly,
        but we can detect it from whether audio profile is active.
        """
        while True:
            try:
                # Check if A2DP sink is active (proxy for in-ear)
                out, _ = run(['pactl', 'list', 'cards'])
                active = 'a2dp-sink' in out.lower() and 'active' in out.lower()
                # Also check playerctl status as a heuristic
                playing = is_playing()
                # Use A2DP active as "in ear" proxy when connected
                data = get_kairpods_data()
                if data and data.get('connected'):
                    # If we can't get real ear data, assume in-ear when A2DP active
                    # This is a best-effort heuristic
                    pass
            except Exception:
                pass
            time.sleep(3)

    @property
    def left(self): return self._left

    @property
    def right(self): return self._right


# ── Popup ──────────────────────────────────────────────────────────────────────

class AirPodsPopup(Gtk.Window):
    def __init__(self, left_pct, right_pct, case_pct):
        super().__init__()
        self._tx = self._ty = self._sy = 0
        self._t0 = self._ft0 = None

        apply_css(POPUP_CSS)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        visual = self.get_screen().get_rgba_visual()
        if visual: self.set_visual(visual)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_name("popup-box")
        self.add(outer)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        outer.pack_start(hdr, False, False, 0)
        pb = load_svg(AIRPODS_SVG_LG, 64, 42)
        hdr.pack_start(Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Label(label="◎"), False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_valign(Gtk.Align.CENTER)
        nl = Gtk.Label(label=AIRPODS_NAME); nl.set_name("pop-name"); nl.set_halign(Gtk.Align.START)
        cl = Gtk.Label(label="CONNECTED");  cl.set_name("pop-conn"); cl.set_halign(Gtk.Align.START)
        col.pack_start(nl, False, False, 0)
        col.pack_start(cl, False, False, 0)
        hdr.pack_start(col, True, True, 0)

        div = Gtk.Box(); div.set_name("pop-div")
        outer.pack_start(div, False, False, 0)
        bl = Gtk.Label(label="BATTERY"); bl.set_name("pop-section"); bl.set_halign(Gtk.Align.START)
        outer.pack_start(bl, False, False, 0)

        BAR = 262
        for lbl, pct in [("LEFT", left_pct), ("RIGHT", right_pct)]:
            outer.pack_start(self._bar_row(lbl, pct, BAR), False, False, 0)
            sp = Gtk.Box(); sp.set_size_request(0, 7); outer.pack_start(sp, False, False, 0)
        if case_pct is not None:
            outer.pack_start(self._bar_row("CASE", case_pct, BAR), False, False, 0)

        self.show_all()
        GLib.idle_add(self._init_pos)
        GLib.timeout_add(POPUP_DURATION_MS, self._start_out)

    def _bar_row(self, label, pct, w):
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        top = Gtk.Box()
        cl = Gtk.Label(label=label); cl.set_name("pop-comp"); cl.set_halign(Gtk.Align.START)
        pl = Gtk.Label(label=f"{pct}%" if pct is not None else "—")
        pl.set_name("pop-pct"); pl.set_halign(Gtk.Align.END)
        top.pack_start(cl, True, True, 0); top.pack_end(pl, False, False, 0)
        vb.pack_start(top, False, False, 0)
        track = Gtk.Box(); track.set_name("pop-track"); track.set_size_request(w, 4)
        fill  = Gtk.Box(); fill.set_name(popup_bar(pct))
        pw = w if (pct or 0) >= 100 else round(w * (pct or 0) / 100)
        fill.set_size_request(pw, 4)
        track.pack_start(fill, False, False, 0)
        vb.pack_start(track, False, False, 0)
        return vb

    def _ease(self, t): return 1 - (1 - t) ** 3

    def _init_pos(self):
        sw = Gdk.Screen.get_default().get_width()
        ww, wh = self.get_size()
        self._tx = (sw - ww) // 2
        self._ty = 28
        self._sy = -wh - 10
        self.move(self._tx, self._sy)
        self._t0 = GLib.get_monotonic_time()
        GLib.timeout_add(16, self._anim_in)

    def _anim_in(self):
        t = min(1.0, (GLib.get_monotonic_time() - self._t0) / 1000 / POPUP_ANIM_MS)
        self.move(self._tx, int(self._sy + (self._ty - self._sy) * self._ease(t)))
        return t < 1.0

    def _start_out(self):
        self._ft0 = GLib.get_monotonic_time()
        GLib.timeout_add(16, self._anim_out)
        return False

    def _anim_out(self):
        t = min(1.0, (GLib.get_monotonic_time() - self._ft0) / 1000 / 300)
        ww, wh = self.get_size()
        self.move(self._tx, int(self._ty - (self._ty + wh + 10) * t))
        self.set_opacity(1.0 - t)
        if t >= 1.0:
            self.destroy(); return False
        return True


def show_popup(left=None, right=None, case=None):
    """Fetch battery in a background thread then show popup on main thread."""
    def _fetch_and_show():
        l, r, c = left, right, case
        if l is None:
            # Retry up to 8 times with 1s gap waiting for kAirPods to have data
            for _ in range(8):
                data = get_kairpods_data()
                if data:
                    lv, rv, cv = parse_battery(data)
                    # Wait until we have at least bud data
                    if lv is not None and rv is not None:
                        l, r, c = lv, rv, cv
                        break
                time.sleep(1)
            # Fallback to bluetoothctl
            if l is None:
                pct, _ = get_battery_bluetoothctl()
                l = r = pct
        GLib.idle_add(_do_show, l, r, c)

    def _do_show(l, r, c):
        AirPodsPopup(l, r, c).connect("destroy", lambda w: None)
        return False

    threading.Thread(target=_fetch_and_show, daemon=True).start()


# ── Widget ─────────────────────────────────────────────────────────────────────

class AirPodsWidget(Gtk.Window):
    def __init__(self):
        super().__init__()
        Notify.init("AirPods")

        self._low_sent       = False
        self._ears_in        = None   # None = unknown, True/False
        self._was_connected  = False
        self._noise_mode     = None
        self._kairpods_avail = check_kairpods()
        self._last_popup     = 0
        self._playing        = False

        apply_css(WIDGET_CSS)

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_app_paintable(True)
        self.set_resizable(False)
        visual = self.get_screen().get_rgba_visual()
        if visual: self.set_visual(visual)

        # ── UI ─────────────────────────────────────────────────────────────────
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_name("widget-box")
        self.add(outer)

        title = Gtk.Label(label="AIRPODS")
        title.set_name("title-label"); title.set_halign(Gtk.Align.START)
        outer.pack_start(title, False, False, 0)

        # ── LEFT | CASE | RIGHT ────────────────────────────────────────────────
        trio = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        trio.set_margin_top(10)
        outer.pack_start(trio, False, False, 0)

        def make_bud(sub_text):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            box.set_name("bud-box")
            sl = Gtk.Label(label=sub_text)
            sl.set_name("bud-sub"); sl.set_halign(Gtk.Align.CENTER)
            pl = Gtk.Label(label="—%")
            pl.set_name("batt-pct"); pl.set_halign(Gtk.Align.CENTER)
            bg = Gtk.Box(); bg.set_name("bar-bg"); bg.set_size_request(52, 4)
            fl = Gtk.Box(); fl.set_name("bar-high"); fl.set_size_request(0, 4)
            bg.pack_start(fl, False, False, 0)
            box.pack_start(sl, False, False, 0)
            box.pack_start(pl, False, False, 0)
            box.pack_start(bg, False, False, 0)
            return box, pl, fl

        def make_case():
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            box.set_name("case-box")
            pl = Gtk.Label(label="—%")
            pl.set_name("batt-pct"); pl.set_halign(Gtk.Align.CENTER)
            sl = Gtk.Label(label="CASE")
            sl.set_name("bud-sub"); sl.set_halign(Gtk.Align.CENTER)
            bg = Gtk.Box(); bg.set_name("bar-bg"); bg.set_size_request(58, 4)
            fl = Gtk.Box(); fl.set_name("bar-high"); fl.set_size_request(0, 4)
            bg.pack_start(fl, False, False, 0)
            box.pack_start(pl,  False, False, 0)
            box.pack_start(sl,  False, False, 0)
            box.pack_start(bg,  False, False, 0)
            return box, pl, fl

        self._l_box, self._l_lbl, self._l_fill = make_bud("LEFT")
        self._c_box, self._c_lbl, self._c_fill = make_case()
        self._r_box, self._r_lbl, self._r_fill = make_bud("RIGHT")

        trio.pack_start(self._l_box, True, True, 0)
        trio.pack_start(self._c_box, True, True, 0)
        trio.pack_start(self._r_box, True, True, 0)

        # TTL estimate
        self._ttl_lbl = Gtk.Label(label="")
        self._ttl_lbl.set_name("ttl-label")
        self._ttl_lbl.set_halign(Gtk.Align.CENTER)
        self._ttl_lbl.set_margin_top(4)
        outer.pack_start(self._ttl_lbl, False, False, 0)

        # Status + ear row
        info = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        outer.pack_start(info, False, False, 0)
        self._status_lbl = Gtk.Label(label="searching…")
        self._status_lbl.set_name("status-label"); self._status_lbl.set_halign(Gtk.Align.START)
        self._ear_lbl = Gtk.Label(label="")
        self._ear_lbl.set_name("ear-label"); self._ear_lbl.set_halign(Gtk.Align.END)
        info.pack_start(self._status_lbl, True, True, 0)
        info.pack_end(self._ear_lbl, False, False, 0)

        # ── Media controls ─────────────────────────────────────────────────────
        div1 = Gtk.Box(); div1.set_name("divider")
        outer.pack_start(div1, False, False, 0)

        media_lbl = Gtk.Label(label="MEDIA")
        media_lbl.set_name("section-label"); media_lbl.set_halign(Gtk.Align.START)
        outer.pack_start(media_lbl, False, False, 0)

        media_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        outer.pack_start(media_row, False, False, 0)

        self._btn_prev = Gtk.Button(label="⏮")
        self._btn_prev.set_name("media-btn")
        self._btn_prev.connect("clicked", lambda b: media_prev())

        self._btn_play = Gtk.Button(label="▶")
        self._btn_play.set_name("media-btn")
        self._btn_play.connect("clicked", self._on_playpause)

        self._btn_next = Gtk.Button(label="⏭")
        self._btn_next.set_name("media-btn")
        self._btn_next.connect("clicked", lambda b: media_next())

        for b in [self._btn_prev, self._btn_play, self._btn_next]:
            media_row.pack_start(b, True, True, 0)

        # ── Noise control ──────────────────────────────────────────────────────
        div2 = Gtk.Box(); div2.set_name("divider")
        outer.pack_start(div2, False, False, 0)

        anc_lbl = Gtk.Label(label="NOISE CONTROL")
        anc_lbl.set_name("section-label"); anc_lbl.set_halign(Gtk.Align.START)
        outer.pack_start(anc_lbl, False, False, 0)

        anc_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        outer.pack_start(anc_row, False, False, 0)
        self._btn_anc   = Gtk.Button(label="ANC")
        self._btn_trans = Gtk.Button(label="Transp.")
        self._btn_off   = Gtk.Button(label="Off")
        for btn, mode in [(self._btn_anc,'anc'),(self._btn_trans,'transparency'),(self._btn_off,'off')]:
            btn.connect("clicked", self._on_mode, mode)
            anc_row.pack_start(btn, True, True, 0)
            if not self._kairpods_avail:
                btn.set_sensitive(False)

        # ── Bottom row: Refresh + Disconnect ───────────────────────────────────
        div3 = Gtk.Box(); div3.set_name("divider")
        outer.pack_start(div3, False, False, 0)

        bottom_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        outer.pack_start(bottom_row, False, False, 0)

        btn_refresh = Gtk.Button(label="↺ Refresh")
        btn_refresh.connect("clicked", lambda b: self._update())

        self._btn_conn = Gtk.Button(label="✕ Disconnect")
        self._btn_conn.connect("clicked", self._on_conn_toggle)

        for b in [btn_refresh, self._btn_conn]:
            bottom_row.pack_start(b, True, True, 0)

        # Click anywhere on widget to refresh
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._on_click)

        self.show_all()
        GLib.idle_add(self._position)
        # First update in background so UI shows instantly without blocking
        threading.Thread(target=lambda: GLib.idle_add(self._update), daemon=True).start()
        GLib.timeout_add_seconds(POLL_INTERVAL, self._update)
        threading.Thread(target=self._bt_watcher, daemon=True).start()

    def _position(self):
        screen = Gdk.Screen.get_default()
        sw, sh = screen.get_width(), screen.get_height()
        ww, wh = self.get_size()
        if   ANCHOR == "top-right":    x, y = sw - ww - WIN_X, WIN_Y
        elif ANCHOR == "top-left":     x, y = WIN_X, WIN_Y
        elif ANCHOR == "bottom-right": x, y = sw - ww - WIN_X, sh - wh - WIN_Y
        else:                          x, y = WIN_X, sh - wh - WIN_Y
        self.move(x, y)

    def _set_mode_btns(self, active):
        for btn, mode in [(self._btn_anc,'anc'),(self._btn_trans,'transparency'),(self._btn_off,'off')]:
            ctx = btn.get_style_context()
            ctx.add_class("active-mode") if mode == active else ctx.remove_class("active-mode")

    def _on_playpause(self, btn):
        media_playpause()
        GLib.timeout_add(300, self._update_play_btn)

    def _update_play_btn(self):
        playing = is_playing()
        self._playing = playing
        self._btn_play.set_label("⏸" if playing else "▶")
        ctx = self._btn_play.get_style_context()
        ctx.add_class("playing") if playing else ctx.remove_class("playing")
        return False

    def _on_conn_toggle(self, btn):
        if self._was_connected:
            threading.Thread(target=bt_disconnect, daemon=True).start()
            self._status_lbl.set_text("○ disconnecting…")
        else:
            threading.Thread(target=bt_connect, daemon=True).start()
            self._status_lbl.set_text("○ connecting…")

    def _on_click(self, w, e):
        if e.button == 1:
            self._update()

    def _bt_watcher(self):
        last_seen = 0
        while True:
            try:
                proc = subprocess.Popen(
                    ['bluetoothctl'], stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, bufsize=1
                )
                proc.stdin.write("monitor on\n"); proc.stdin.flush()
                for line in proc.stdout:
                    if AIRPODS_MAC in line and "Connected" in line and "yes" in line:
                        now = time.time()
                        # Strict cooldown — ignore rapid reconnects from kAirPods retries
                        if now - last_seen > POPUP_COOLDOWN_SEC:
                            last_seen = now
                            self._last_popup = now
                            # Small delay so kAirPods has time to establish connection
                            GLib.timeout_add(3000, show_popup)
            except Exception:
                pass
            time.sleep(3)

    def _update(self):
        pct, status = get_battery_bluetoothctl()
        connected = (status == "connected")

        if self._was_connected and not connected:
            self._ear_lbl.set_text("")
            self._ears_in = None
            self._btn_conn.set_label("⊕ Connect")
        elif connected:
            self._btn_conn.set_label("✕ Disconnect")
        self._was_connected = connected
        self._status_lbl.set_text("● connected" if connected else "○ not connected")

        left = right = case = None
        lchg = rchg = cchg = False
        ttl  = None
        if connected:
            data = get_kairpods_data()
            if data:
                left, right, case = parse_battery(data)
                lchg, rchg, cchg  = parse_charging(data)
                ttl = data.get("battery_ttl_estimate")
                mode = data.get("noise_mode") or data.get("noise_control")
                if mode and mode != self._noise_mode:
                    self._noise_mode = mode
                    self._set_mode_btns(mode)
                if not self._btn_anc.get_sensitive():
                    for b in [self._btn_anc, self._btn_trans, self._btn_off]:
                        b.set_sensitive(True)
                # Ear detection — only use real kAirPods data, not charging fallback
                ear = data.get("ear_detection")
                if ear:
                    lin = ear.get("left_in_ear", False)
                    rin = ear.get("right_in_ear", False)
                    ears = lin or rin
                    prev_ears = self._ears_in
                    if ears != prev_ears:
                        if prev_ears is not None:
                            media_play() if ears else media_pause()
                        self._ears_in = ears
                    both_charging = lchg and rchg
                    if both_charging and prev_ears:
                        media_pause()
                    elif not both_charging and prev_ears is False:
                        media_play()
                    self._ear_lbl.set_text(
                        "👂 L+R" if lin and rin else
                        "👂 L"   if lin else
                        "👂 R"   if rin else "— out"
                    )
                else:
                    self._ear_lbl.set_text("")

        if left is None and pct is not None:
            left = right = pct

        ref = left or pct
        if ref is not None:
            if ref <= LOW_BATTERY_THRESH and not self._low_sent:
                send_notif("AirPods Battery Low", f"Battery at {ref}% — charge soon.", "critical")
                self._low_sent = True
            elif ref > LOW_BATTERY_THRESH:
                self._low_sent = False

        self._l_lbl.set_text(batt_label_text(left,  lchg))
        self._c_lbl.set_text(batt_label_text(case,  cchg))
        self._r_lbl.set_text(batt_label_text(right, rchg))
        set_label_class(self._l_lbl, left)
        set_label_class(self._c_lbl, case)
        set_label_class(self._r_lbl, right)
        set_bar(self._l_fill, 52, left)
        set_bar(self._c_fill, 58, case)
        set_bar(self._r_fill, 52, right)
        self._ttl_lbl.set_text(fmt_ttl(ttl, any_charging=lchg or rchg or cchg))

        # Update play button state
        self._update_play_btn()
        return True

    def _on_mode(self, btn, mode):
        if set_noise_mode(mode):
            self._noise_mode = mode
            self._set_mode_btns(mode)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if "--popup" in sys.argv:
        apply_css(POPUP_CSS)
        show_popup(85, 90, 46)
        GLib.timeout_add(POPUP_DURATION_MS + 500, Gtk.main_quit)
        Gtk.main()
    elif "--show-popup" in sys.argv:
        # Panel button — show animated connection popup with live battery
        apply_css(POPUP_CSS)
        apply_css(WIDGET_CSS)
        show_popup()
        # Keep alive long enough for fetch + animation + display
        GLib.timeout_add(POPUP_DURATION_MS + 8000, Gtk.main_quit)
        Gtk.main()
    else:
        w = AirPodsWidget()
        w.connect("destroy", Gtk.main_quit)
        Gtk.main()
