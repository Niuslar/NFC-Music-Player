"""The date and time: standby clock, the time while playing, the settings, and keeping the clock module right."""

import math
import subprocess
from datetime import datetime, timezone

import pytest

from player import clock as clock_mod
from player import events as ev
from player.app import CLOCK_ITEMS, SETTINGS_ITEMS, App, Mode
from player.cards import Store
from player.knob import COUNTS_PER_REV
from player.clock import SimClock, SystemClock
from player.library import Library
from player.playback import FakePlayback
from player.ui import render, tiny

from test_player import CARD, PER_ITEM, Clock, linked, music  # noqa: F401  (music is a fixture)

# Wednesday 2 December 2026, 14:05:30 UTC
WALL = datetime(2026, 12, 2, 14, 5, 30, tzinfo=timezone.utc).timestamp()


@pytest.fixture
def rig(music, tmp_path):  # noqa: F811
    clock = Clock()
    library = Library(music)
    store = Store(tmp_path / "state.json")
    playback = FakePlayback(library, clock)
    wall = SimClock(zone="UTC", wall=lambda: WALL)
    app = App(library, store, playback, clock=wall)

    def send(*events, advance=0.0):
        for e in events:
            app.handle(e, clock.t)
        clock.t += advance
        app.tick(clock.t)

    return app, send, clock, store, playback, None, tmp_path / "state.json"


def turn(send, rows):
    """Exactly rows steps of a list, however many: the knob keeps its leftover counts between turns."""
    per = COUNTS_PER_REV * 15 / 360
    sign = 1 if rows > 0 else -1
    for i in range(abs(rows)):
        counts = math.ceil((i + 1) * per - 1e-9) - math.ceil(i * per - 1e-9)
        send(ev.Rotate(sign * counts), advance=0.5)


def open_clock_settings(rig):
    app, send, *_ = rig
    send(ev.Press("knob_long"))
    turn(send, SETTINGS_ITEMS.index("Date and time"))
    send(ev.Press("knob"))
    assert app.mode is Mode.CLOCK


def capture(monkeypatch, name):
    calls = []
    monkeypatch.setattr(f"player.app.render.{name}", lambda *a, **k: calls.append((a, k)) or render.message("x"))
    return calls


# ---- what is shown ------------------------------------------------------------


def test_standby_shows_the_date_and_time(rig, monkeypatch):
    from player.app import SLEEP_MESSAGE_SECONDS

    app, send, clock, *_ = rig
    send(ev.Press("power"))
    shown = capture(monkeypatch, "standby_clock")
    later = clock.t + SLEEP_MESSAGE_SECONDS
    assert not app.screen_off(later)  # the screen stays on for the clock
    app.render(later)
    assert shown[0][0][:3] == ("14:05", "", "Wednesday 2 December 2026")


def test_standby_goes_dark_with_the_clock_switched_off_or_the_time_unknown(rig):
    from player.app import SLEEP_MESSAGE_SECONDS

    app, send, clock, store, *_ = rig
    store.standby_clock = False
    send(ev.Press("power"))
    assert app.screen_off(clock.t + SLEEP_MESSAGE_SECONDS)
    store.standby_clock = True
    app.clock = SimClock(zone="UTC", known=False)
    assert app.screen_off(clock.t + SLEEP_MESSAGE_SECONDS)


def test_the_time_is_at_the_top_while_playing(rig, monkeypatch):
    app, send, clock, store, *_ = rig
    linked(rig)
    shown = capture(monkeypatch, "now_playing")
    app.render(clock.t)
    store.clock_24h = False
    app.render(clock.t)
    assert [c[0][-1] for c in shown] == ["14:05", "2:05 pm"]


def test_no_time_while_playing_when_it_is_not_known(rig, monkeypatch):
    app, send, clock, *_ = rig
    app.clock = SimClock(zone="UTC", known=False)
    linked(rig)
    shown = capture(monkeypatch, "now_playing")
    app.render(clock.t)
    assert shown[0][0][-1] is None


def test_the_time_follows_the_time_zone(rig, monkeypatch):
    app, send, clock, *_ = rig
    app.clock.set_zone("America/New_York")
    linked(rig)
    shown = capture(monkeypatch, "now_playing")
    app.render(clock.t)
    assert shown[0][0][-1] == "09:05"


# ---- the settings ---------------------------------------------------------------


def test_setting_the_time_by_hand(rig):
    app, send, clock, *_ = rig
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index("Set the date and time"))
    send(ev.Press("knob"))
    assert app.mode is Mode.CLOCK_SET and app._edit == [2, 12, 2026, 14, 5]
    turn(send, 3)  # day 5
    send(ev.Press("knob"))
    send(ev.Press("knob"))  # month and year as they are
    send(ev.Press("knob"))
    turn(send, -2)  # hour 12
    send(ev.Press("back"), ev.Press("knob"))  # back to the year and on again changes nothing
    send(ev.Press("knob"))
    turn(send, 25)  # minute 30
    send(ev.Press("knob"))
    assert app.mode is Mode.CLOCK and app.selected == CLOCK_ITEMS.index("Set the date and time")
    now = app.clock.now()
    assert (now.day, now.month, now.year, now.hour, now.minute) == (5, 12, 2026, 12, 30)
    assert not app.clock.automatic and app.clock.saves == 1  # by hand from now on, and saved to the module


def test_turning_past_the_end_of_a_month_wraps_and_short_months_cut_the_day(rig):
    app, send, *_ = rig
    app.clock.set_time(datetime(2027, 1, 31, 8, 0))
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index("Set the date and time"))
    send(ev.Press("knob"))
    turn(send, 1)
    assert app._edit[0] == 1  # 31 January wraps round to the 1st
    turn(send, -1)
    send(ev.Press("knob"))
    turn(send, 1)  # February
    assert app._edit[:3] == [28, 2, 2027]


def test_cancelling_the_time_changes_nothing(rig):
    app, send, *_ = rig
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index("Set the date and time"))
    send(ev.Press("knob"))
    turn(send, 4)
    send(ev.Press("back"))  # on the first part: back out without setting it
    assert app.mode is Mode.CLOCK and app.clock.automatic and app.clock.saves == 0


def test_choosing_a_time_zone(rig):
    app, send, *_ = rig
    regions = list(clock_mod.zones())
    if "Asia" not in regions:
        pytest.skip("no time zone database on this computer")
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index("Time zone"))
    send(ev.Press("knob"))
    assert app.mode is Mode.ZONE_REGION and app.selected == regions.index("UTC")  # where the zone is now
    turn(send, regions.index("Asia") - app.selected)
    send(ev.Press("knob"))
    assert app.mode is Mode.ZONE_CITY
    turn(send, clock_mod.zones()["Asia"].index("Asia/Tokyo"))
    send(ev.Press("knob"))
    assert app.clock.zone == "Asia/Tokyo" and app.mode is Mode.CLOCK
    assert app.clock.now().hour == 23


def test_switches_in_the_clock_settings(rig, tmp_path):
    app, send, clock, store, *_ = rig
    open_clock_settings(rig)
    send(ev.Press("knob"))
    assert not app.clock.automatic
    send(ev.Press("knob"))
    assert app.clock.automatic
    turn(send, CLOCK_ITEMS.index("24-hour clock"))
    send(ev.Press("knob"))
    turn(send, 1)
    send(ev.Press("knob"))
    again = Store(tmp_path / "state.json")
    assert not again.clock_24h and not again.standby_clock
    turn(send, 1)
    send(ev.Press("knob"))
    assert app.mode is Mode.SETTINGS and app.selected == SETTINGS_ITEMS.index("Date and time")


@pytest.mark.parametrize("item", ["Set automatically", "Set the date and time", "Time zone"])
def test_a_setting_that_needs_setup_says_so_and_changes_nothing(rig, monkeypatch, item):
    app, send, clock, *_ = rig
    app.clock.can_change = False  # updated over Wi-Fi: the clock's root helper is not installed
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index(item))
    send(ev.Press("knob"))
    assert app.mode is Mode.CLOCK_NEEDS_SETUP
    titles, draw = [], render.message
    monkeypatch.setattr("player.app.render.message", lambda title, body="": titles.append(title) or draw(title, body))
    app.render(clock.t)
    assert titles == ["Setup needed"]
    volume = app.store.volume
    send(ev.Rotate(40))
    assert app.store.volume == volume  # there is nowhere on this screen to show it
    send(ev.Press("back"))
    assert app.mode is Mode.CLOCK and app.selected == CLOCK_ITEMS.index(item)
    send(ev.Press("knob"))
    send(ev.Press("knob"))  # a push leaves the screen too
    assert app.mode is Mode.CLOCK
    assert app.clock.automatic and app.clock.zone == "UTC" and app.clock.saves == 0 and app.clock.now().hour == 14


def test_the_clock_switches_work_without_setup(rig):
    app, send, clock, store, *_ = rig
    app.clock.can_change = False
    open_clock_settings(rig)
    turn(send, CLOCK_ITEMS.index("24-hour clock"))
    send(ev.Press("knob"))
    turn(send, 1)
    send(ev.Press("knob"))
    assert app.mode is Mode.CLOCK and not store.clock_24h and not store.standby_clock
    subs = {title: sub for title, sub, _value in app._clock_rows()}
    assert all("eeds setup" in subs[title] for title in CLOCK_ITEMS[:3])


@pytest.mark.parametrize("ui", [render, tiny])
def test_every_clock_screen_draws(rig, ui):
    app, send, clock, store, *_ = rig
    app.ui = ui
    size = (render.W, render.H) if ui is render else (tiny.W, tiny.H)
    open_clock_settings(rig)
    for item in range(len(CLOCK_ITEMS)):
        app.selected = item
        assert app.render(clock.t).size == size
    app.clock.can_change = False
    assert app.render(clock.t).size == size
    app.mode = Mode.CLOCK_NEEDS_SETUP
    assert app.render(clock.t).size == size
    app.clock.can_change = True
    app._start_setting_time()
    for field in range(5):
        app._field = field
        assert app.render(clock.t).size == size
    for zone in ("Europe/London", "UTC"):
        app.clock.set_zone(zone)
        app._open_list(Mode.ZONE_REGION, 0)
        assert app.render(clock.t).size == size
    for suffix in ("", "pm"):
        for minute in (0, 59):
            assert ui.standby_clock("12:59", suffix, "Wednesday 30 September 2026", minute).size == size


# ---- the Pi's clock and the module ------------------------------------------------


class Runs:
    def __init__(self, ntp="yes"):
        self.calls = []
        self.ntp = ntp

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        out = self.ntp if cmd[0] == "timedatectl" else ""
        return subprocess.CompletedProcess(cmd, 0, out, "")


@pytest.fixture
def pi(tmp_path):
    rtc = tmp_path / "rtc0"
    rtc.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    synced = tmp_path / "synchronized"
    runs = Runs()
    zoneinfo = tmp_path / "usr/share/zoneinfo/Europe"
    zoneinfo.mkdir(parents=True)
    (zoneinfo / "London").write_text("")
    localtime = tmp_path / "localtime"
    localtime.symlink_to(zoneinfo / "London")
    c = SystemClock(run=runs, synced_flag=synced, state_dir=state, rtc=rtc, localtime=localtime)
    c._helper = lambda *args, wait=False: runs.calls.append(["helper", *args])
    return c, runs, synced, state, rtc


def test_the_pi_clock_reads_its_zone_and_where_the_time_came_from(pi):
    c, runs, synced, state, rtc = pi
    assert c.zone == "Europe/London" and c.automatic
    assert c.now() is None and c.source() is None  # no internet, no module time, not set by hand
    (state / "rtc").touch()
    assert c.source() == "module" and c.now() is not None
    synced.touch()
    assert c.source() == "internet"


def test_the_module_is_saved_once_the_internet_sets_the_time_then_hourly(pi):
    c, runs, synced, *_ = pi
    c.tick(0.0)
    assert runs.calls[-1][0] == "timedatectl"  # nothing to save before the internet answers
    synced.touch()
    c.tick(10.0)
    c.tick(100.0)
    c.tick(10.0 + clock_mod.SAVE_EVERY)
    assert [x for x in runs.calls if x[0] == "helper"] == [["helper", "save"], ["helper", "save"]]


def test_no_saves_without_a_module_or_with_time_set_by_hand(pi):
    c, runs, synced, state, rtc = pi
    synced.touch()
    c.set_automatic(False)
    c.tick(1.0)
    rtc.rmdir()
    c.set_automatic(True)
    c.tick(2.0)
    assert [x for x in runs.calls if x[0] == "helper"] == [["helper", "ntp-off"], ["helper", "ntp-on"]]


def test_setting_the_time_and_zone_go_through_the_helper(pi):
    c, runs, *_ = pi
    c.set_zone("Asia/Tokyo")
    c.set_time(datetime(2027, 3, 1, 9, 30))  # Tokyo time
    assert runs.calls[-2:] == [["helper", "zone", "Asia/Tokyo"], ["helper", "set", str(int(datetime(2027, 3, 1, 0, 30, tzinfo=timezone.utc).timestamp()))]]
    assert not c.automatic


def test_the_pi_clock_can_be_changed_only_with_its_helper_installed(tmp_path):
    helper = tmp_path / "nfc-player-clock"
    c = SystemClock(helper=str(helper), run=Runs(), localtime=tmp_path / "localtime")
    assert not c.can_change
    helper.touch()  # setup.sh has run: no restart needed to notice
    assert c.can_change


def test_setup_page_reports_the_module(tmp_path):
    rtc = tmp_path / "rtc0"
    assert clock_mod.rtc_status(rtc) == "not fitted"
    rtc.mkdir()
    (rtc / "name").write_text("rtc-ds1307 1-0068\n")
    assert clock_mod.rtc_status(rtc).startswith("no time yet")  # a new module with its clock stopped
    (rtc / "since_epoch").write_text(f"{int(WALL)}\n")
    assert clock_mod.rtc_status(rtc) == "ok"


def test_place_and_offset_names():
    assert clock_mod.place("America/Argentina/Buenos_Aires") == "Argentina, Buenos Aires"
    assert clock_mod.place("UTC") == "UTC"
    assert clock_mod.offset("UTC") == "UTC+00:00"
    if "Asia" in clock_mod.zones():
        assert clock_mod.offset("Asia/Kolkata") == "UTC+05:30"
        assert clock_mod.offset("America/New_York", datetime(2026, 1, 1, tzinfo=timezone.utc)) == "UTC-05:00"


def test_the_time_is_at_the_top_centre_of_every_screen_but_standby(rig, monkeypatch):
    from player.app import SLEEP_MESSAGE_SECONDS

    app, send, clock, store, *_ = rig
    badges = []
    monkeypatch.setattr("player.app.render.clock_badge", lambda img, t: badges.append(t) or img)
    app.render(clock.t)  # Place a card
    send(ev.Press("knob_long"))
    app.render(clock.t)  # the settings
    linked(rig)
    app.render(clock.t)  # playing
    assert badges == ["14:05"] * 3
    send(ev.Press("power"))
    app.render(clock.t)  # Going to sleep
    app.render(clock.t + SLEEP_MESSAGE_SECONDS)  # the standby clock, where the time is the main text
    assert len(badges) == 3


def test_no_badge_when_the_time_is_not_known(rig, monkeypatch):
    app, send, clock, *_ = rig
    app.clock = SimClock(zone="UTC", known=False)
    badges = []
    monkeypatch.setattr("player.app.render.clock_badge", lambda img, t: badges.append(t) or img)
    app.render(clock.t)
    assert badges == []


def test_the_oled_shows_the_time_only_where_the_top_line_is_free():
    blank = tiny.message("", "")
    assert tiny.clock_badge(blank.copy(), "14:05").crop(tiny.CLOCK_AREA).getbbox() is not None
    busy = tiny.list_screen("x", [("A long row title here", "")] * 3, 0)
    assert tiny.clock_badge(busy.copy(), "14:05").tobytes() == busy.tobytes()
