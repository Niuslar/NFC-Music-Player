"""The date and time: where they come from, keeping the clock module right, and the time zone.

On the Pi the time comes from the internet (systemd-timesyncd) when there is a connection.
A DS1307 (or DS3231) clock module on the I2C bus keeps it through power cuts and shutdowns:
the kernel's driver makes it /dev/rtc0, system/nfc-player-clock sets the Pi's clock from it at
boot, and the player saves the Pi's clock back to it once the internet has set it, every hour
after that, and whenever the time is set by hand. Setting or zone changes go through that
helper, since only root may change them.

The app only asks for now(): local time in the chosen zone, or None when the player cannot
know it (no clock module, no internet and not set by hand), so a wrong time is never shown.
"""

import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

HELPER = "/usr/local/sbin/nfc-player-clock"
SYNCED_FLAG = Path("/run/systemd/timesync/synchronized")  # timesyncd makes it on its first sync after boot
STATE_DIR = Path("/run/nfc-player-clock")  # the helper notes there that the time came from the module, or was set by hand
RTC = Path("/sys/class/rtc/rtc0")
SAVE_EVERY = 3600.0  # seconds between saves to the module while the internet keeps the time right
# Regions offered when choosing a time zone, in the order shown. Etc, US, SystemV and the other
# old aliases are left out: every place in them is also in one of these.
REGIONS = ("Europe", "America", "Asia", "Africa", "Australia", "Pacific", "Atlantic", "Indian", "Antarctica", "Arctic")
EARLIEST = datetime(2025, 1, 1, tzinfo=timezone.utc)  # a clock earlier than this has lost its time


@lru_cache(maxsize=None)
def tz(name: str):
    """The zone, or UTC where the time zone database is missing (Windows without tzdata)."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:
        return timezone.utc


@lru_cache(maxsize=1)
def zones() -> dict[str, list[str]]:
    """Region -> the zones in it, sorted by place name; UTC is a region of its own."""
    try:
        from zoneinfo import available_timezones

        names = available_timezones()
    except Exception:
        names = set()
    out = {r: sorted(n for n in names if n.startswith(r + "/")) for r in REGIONS}
    out = {r: z for r, z in out.items() if z}
    out["UTC"] = ["UTC"]
    return out


def place(name: str) -> str:
    """Europe/London -> London; America/Argentina/Buenos_Aires -> Argentina, Buenos Aires."""
    return ", ".join(name.split("/")[1:] or [name]).replace("_", " ")


def offset(name: str, when: datetime | None = None) -> str:
    """UTC+01:00, for the zone at that moment (now by default)."""
    delta = (when or datetime.now(timezone.utc)).astimezone(tz(name)).utcoffset() or timedelta(0)
    minutes = int(delta.total_seconds()) // 60
    sign = "+" if minutes >= 0 else "-"
    return f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


def system_zone(localtime: Path = Path("/etc/localtime")) -> str:
    """The computer's own zone name, from the /etc/localtime link; UTC if it cannot tell."""
    try:
        target = str(localtime.resolve())
    except OSError:
        return "UTC"
    marker = "zoneinfo/"
    return target.split(marker, 1)[1] if marker in target else "UTC"


class SimClock:
    """The computer's clock, for the simulator and tests: setting the time keeps an offset from it.

    known is False until set by hand when it stands in for a player with no internet and no module.
    """

    can_change = True  # its settings are its own to change

    def __init__(self, zone: str | None = None, automatic: bool = True, known: bool = True, has_rtc: bool = False, wall=time.time):
        self.zone = zone or system_zone()
        self.automatic = automatic
        self.has_rtc = has_rtc
        self._known = known
        self._wall = wall
        self._offset = 0.0
        self.saves = 0  # how many times the time went to the (pretend) module

    def now(self) -> datetime | None:
        if not self._known and not self.has_rtc:
            return None
        return datetime.fromtimestamp(self._wall() + (0 if self.automatic else self._offset), tz(self.zone))

    def source(self) -> str | None:
        if self.now() is None:
            return None
        return "internet" if self.automatic else "hand"

    def set_automatic(self, on: bool) -> None:
        if on and not self.automatic:
            self._offset = 0.0
        self.automatic = on

    def set_time(self, local: datetime) -> None:
        """local is a naive date and time in the chosen zone. Turns automatic time off, as on a phone."""
        self.automatic = False
        self._offset = local.replace(tzinfo=tz(self.zone)).timestamp() - self._wall()
        self._known = True
        self.saves += 1

    def set_zone(self, name: str) -> None:
        self.zone = name

    def tick(self, now: float) -> None:
        pass


class SystemClock:
    """The Pi's own clock, changed through system/nfc-player-clock. Helper calls run in the background."""

    def __init__(self, helper: str = HELPER, run=subprocess.run, synced_flag: Path = SYNCED_FLAG, state_dir: Path = STATE_DIR, rtc: Path = RTC, localtime: Path = Path("/etc/localtime")):
        self.helper = helper
        self._run = run
        self._synced_flag, self._state_dir, self._rtc = synced_flag, state_dir, rtc
        self.zone = system_zone(localtime)
        self.automatic = self._ntp_on()
        self._last_save = None  # monotonic time of the last save after a sync
        self._lock = threading.Lock()
        self.error = ""  # what went wrong with the last change, for the screen

    @property
    def has_rtc(self) -> bool:
        return self._rtc.exists()

    @property
    def can_change(self) -> bool:
        """False without the root helper, as on a player that got the clock in an update over Wi-Fi:
        a release cannot install it, so setup.sh has to be run again."""
        return Path(self.helper).exists()

    def _ntp_on(self) -> bool:
        try:
            done = self._run(["timedatectl", "show", "-p", "NTP", "--value"], capture_output=True, text=True, timeout=5)
            return done.stdout.strip() != "no"
        except (OSError, subprocess.SubprocessError):
            return True

    def _synced(self) -> bool:
        return self.automatic and self._synced_flag.exists()

    def source(self) -> str | None:
        if self._synced():
            return "internet"
        if (self._state_dir / "manual").exists():
            return "hand"
        if (self._state_dir / "rtc").exists():
            return "module"
        return None

    def now(self) -> datetime | None:
        if self.source() is None:
            return None
        current = datetime.now(timezone.utc)
        if current < EARLIEST:
            return None  # the Pi's clock was never set
        return current.astimezone(tz(self.zone))

    def _helper(self, *args: str, wait: bool = False) -> None:
        def go():
            with self._lock:
                try:
                    done = self._run(["sudo", "-n", self.helper, *args], capture_output=True, text=True, timeout=30)
                    self.error = (done.stderr.strip() or done.stdout.strip() or "The clock could not be changed.") if done.returncode else ""
                except (OSError, subprocess.SubprocessError) as e:
                    self.error = str(e)
                if self.error:
                    print(f"Clock: {' '.join(args)}: {self.error}", flush=True)

        if wait:
            go()
        else:
            threading.Thread(target=go, daemon=True).start()

    def set_automatic(self, on: bool) -> None:
        self.automatic = on
        self._last_save = None
        self._helper("ntp-on" if on else "ntp-off")

    def set_time(self, local: datetime) -> None:
        self.automatic = False
        epoch = int(local.replace(tzinfo=tz(self.zone)).timestamp())
        self._helper("set", str(epoch), wait=True)  # wait, so the screen shows the new time at once

    def set_zone(self, name: str) -> None:
        self.zone = name
        self._helper("zone", name)

    def tick(self, now: float) -> None:
        """Saves the internet's time to the module once it arrives, then every hour."""
        if not self.has_rtc or not self._synced():
            return
        if self._last_save is None or now - self._last_save >= SAVE_EVERY:
            self._last_save = now
            self._helper("save")


def rtc_status(rtc: Path = RTC) -> str:
    """For the Setup page: "ok" with a module on the bus, otherwise why not."""
    if not rtc.exists():
        return "not fitted"
    try:
        name = (rtc / "name").read_text().strip()
    except OSError as e:
        return f"{type(e).__name__}: {e}"
    try:
        reading = int((rtc / "since_epoch").read_text().strip() or 0)
    except (OSError, ValueError):
        reading = 0  # a new module with its clock stopped will not give a time at all
    if reading < EARLIEST.timestamp():
        return f"no time yet ({name}): it gets one from the internet, or set it in the player's settings"
    return "ok"
