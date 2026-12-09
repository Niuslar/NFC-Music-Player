"""Bring-up checks, one part at a time. Stop the player first so the pins are free:

    sudo systemctl stop nfc-player
    python3 -m player.hw.check display     # test picture for 10 s, on the screen chosen in Setup
    python3 -m player.hw.check display --ssd1306   # ...or name the screen: --st7789 / --ssd1306
    python3 -m player.hw.check nfc         # prints card UIDs for 30 s
    python3 -m player.hw.check nfc-sweep   # with a card in the slot: how often it reads at each radio setting
    python3 -m player.hw.check inputs      # prints knob and button events for 30 s
    python3 -m player.hw.check audio       # lists sound cards, then plays through MPD
    python3 -m player.hw.check usb         # shows what the USB port sees
    python3 -m player.hw.check clock       # reads the clock module and compares it with the Pi's clock
"""

import queue
import subprocess
import sys
import time

from .. import hwconfig
from ..main import PINS, open_display, open_nfc

HARDWARE_FILE = "/var/lib/nfc-player/hardware.json"


def _config(args) -> dict:
    config = hwconfig.load(HARDWARE_FILE)
    for kind in hwconfig.DISPLAYS:
        if f"--{kind}" in args:
            config["display"] = kind
    return config


def display(args) -> None:
    from ..ui import render, tiny

    config = _config(args)
    ui = tiny if config["display"] == "ssd1306" else render
    open_display(config["display"], "--rotate" in args).show(ui.test_pattern())
    print(f"Screen: {hwconfig.DISPLAYS[config['display']]}")
    print("You should see a border on every edge and 'Screen test' reading left to right.")
    print("Upside down? Run again with --rotate, then choose 'Upside down' on the Setup page.")
    time.sleep(10)


def nfc(args) -> None:
    reader = open_nfc()
    version, revision = reader.begin()
    print(f"PN532 found, firmware {version}.{revision}. Hold a card to the reader...")
    last, end = "", time.monotonic() + 30
    while time.monotonic() < end:
        uid = reader.find_uid() or ""  # as the player reads, at each of its radio settings in turn
        if uid != last:
            print(f"card {uid}" if uid else "card removed", flush=True)
            last = uid
        time.sleep(0.2)


def nfc_sweep(args) -> None:
    from .pn532 import DEFAULT_RADIO, DRIVES, RX_GAINS

    tries = 20
    reader = open_nfc()
    reader.begin()
    uid = next((u for u in (reader.read_uid() for _ in range(25)) if u), None)
    print(f"Card {uid}. Leave it where it is until the table is done." if uid else "No card read at the usual setting. Leave it in the slot; trying every setting anyway.")
    gains = [g for g in RX_GAINS if g >= 33]
    print(f"\nReads out of {tries}. Rows: transmitter drive. Columns: receiver gain. * is the usual setting.\n")
    print("drive  " + "".join(f"{g:>7} dB" for g in gains))
    for drive in DRIVES:
        row = []
        for gain in gains:
            reader.set_radio(gain, drive)
            got = sum(1 for _ in range(tries) if reader.read_uid())
            row.append(f"{got:>9}{'*' if (gain, drive) == DEFAULT_RADIO else ' '} ")
        print(f"{drive}/4    " + "".join(row), flush=True)
    reader.set_radio(*DEFAULT_RADIO)
    print("\nDo this for each card, with the reader where you mean to keep it.")


def inputs(args) -> None:
    from .inputs import Buttons, Encoder, PushGuard

    events: queue.Queue = queue.Queue()
    kind = "pec11" if "--pec11" in args else _config(args)["encoder"]
    guard = PushGuard()
    _keep = (
        Encoder(events, PINS["encoder_a"], PINS["encoder_b"], kind, guard=guard),
        Buttons(events, PINS["knob_switch"], PINS["buttons"], guard=guard),
    )
    print(f"Encoder type {kind}. Turn the knob (clockwise should be positive), push it, hold it, press each button...")
    if kind == "pec11":
        print("Each click should print about +11 or -11.")
    total, end = 0.0, time.monotonic() + 30
    while time.monotonic() < end:
        try:
            event = events.get(timeout=0.5)
        except queue.Empty:
            continue
        if hasattr(event, "counts"):
            total += event.counts
            print(f"rotate {event.counts:+.0f}   (total {total:+.0f}; one full turn is 256)", flush=True)
        else:
            print(event, flush=True)


def audio(args) -> None:
    from ..library import Library
    from ..playback import MpdPlayback

    print(subprocess.run(["aplay", "-l"], capture_output=True, text=True).stdout)
    albums = Library("/mnt/music").albums
    if not albums:
        print("No albums on the music drive yet, so nothing to play.")
        return
    player = MpdPlayback()
    player.rescan()
    player.set_volume(25)
    player.play_album(albums[0].path)
    print(f"Playing '{albums[0].title}' for 10 s at volume 25...")
    time.sleep(10)
    print(player.status())
    player.stop()


def usb(args) -> None:
    print(subprocess.run(["/usr/local/sbin/nfc-player-usb", "status"], capture_output=True, text=True).stdout)
    print("'configured' means a computer is connected; 'not attached' means none (or a charger).")


def clock(args) -> None:
    from pathlib import Path

    from ..clock import RTC, rtc_status

    if not RTC.exists():
        print("No clock module found (no /sys/class/rtc/rtc0).")
        print("Check its wiring, that 'dtoverlay=i2c-rtc,ds1307' is in /boot/firmware/config.txt, and reboot.")
        print("'i2cdetect -y 1' should show 68 (the clock) and 50 or 57 (its memory chip) as well as the DAC.")
        return
    print(f"Clock module: {(RTC / 'name').read_text().strip()}")
    print(subprocess.run(["timedatectl"], capture_output=True, text=True).stdout)
    try:
        module = int((RTC / "since_epoch").read_text())
        print(f"Module minus Pi: {module - int(time.time()):+d} s (a second or two either way is fine)")
    except (OSError, ValueError):
        print("The module has no time yet.")
    print(f"Setup page: {rtc_status()}")
    synced = Path("/run/systemd/timesync/synchronized").exists()
    print("The internet has set the time since boot." if synced else "The internet has not set the time since boot.")


CHECKS = {"display": display, "nfc": nfc, "nfc-sweep": nfc_sweep, "inputs": inputs, "audio": audio, "usb": usb, "clock": clock}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    if name not in CHECKS:
        sys.exit(__doc__)
    CHECKS[name](sys.argv[2:])
