"""Knob and buttons on the Pi's GPIO pins.

The encoder is decoded on every edge with lgpio (fast, level comes with the
edge), and movement is sent on as one Rotate event every 20 ms.
"""

import threading
import time

from .. import events as ev
from ..knob import COUNTS_PER_REV

# Quadrature transitions: index is (previous AB << 2) | current AB.
_STEP = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)

ENCODERS = {
    # name: (pulses per revolution, use the Pi's pull-ups, debounce in microseconds)
    "pec11": (24, True, 800),  # clicky mechanical encoder, 24 clicks per turn, contacts to ground
}
# Volume steps per turn: two per click on the clicky one, so every click feels the same.
VOLUME_STEPS_PER_REV = {"pec11": 48}


class Quadrature:
    """Pure decoder: feed pin levels, collect counts scaled to COUNTS_PER_REV."""

    def __init__(self, ppr: int, reverse: bool = False):
        self._scale = COUNTS_PER_REV / (4 * ppr) * (-1 if reverse else 1)
        self._state = 0
        self._edges = 0
        self._lock = threading.Lock()

    def update(self, a: int, b: int) -> None:
        state = (a << 1) | b
        with self._lock:
            self._edges += _STEP[(self._state << 2) | state]
            self._state = state

    def take(self) -> float:
        with self._lock:
            edges, self._edges = self._edges, 0
        return edges * self._scale


class PushGuard:
    """Pushing the knob rocks its shaft: turning is ignored while it is down and for a moment after it comes up."""

    def __init__(self, settle_seconds: float = 0.3, clock=time.monotonic):
        self.settle_seconds = settle_seconds
        self._clock = clock
        self._down = False
        self._up_at = -1e9

    def down(self) -> None:
        self._down = True

    def up(self) -> None:
        self._down = False
        self._up_at = self._clock()

    def quiet(self) -> bool:
        return self._down or self._clock() - self._up_at < self.settle_seconds


class Encoder:
    def __init__(self, event_queue, pin_a: int, pin_b: int, kind: str = "pec11", reverse: bool = False, guard: PushGuard | None = None):
        import lgpio

        ppr, pull_up, debounce = ENCODERS[kind]
        self.queue = event_queue
        self.decoder = Quadrature(ppr, reverse)
        self.guard = guard
        self._lg, self._pins = lgpio, (pin_a, pin_b)
        self._chip = lgpio.gpiochip_open(0)
        flags = lgpio.SET_PULL_UP if pull_up else lgpio.SET_PULL_NONE
        self._levels = {}
        self._callbacks = []
        for pin in self._pins:
            lgpio.gpio_claim_alert(self._chip, pin, lgpio.BOTH_EDGES, flags)
            if debounce:
                lgpio.gpio_set_debounce_micros(self._chip, pin, debounce)
            self._levels[pin] = lgpio.gpio_read(self._chip, pin)
            self._callbacks.append(lgpio.callback(self._chip, pin, lgpio.BOTH_EDGES, self._edge))
        self.decoder.update(self._levels[pin_a], self._levels[pin_b])
        self.decoder.take()
        threading.Thread(target=self._flush, daemon=True).start()

    def _edge(self, chip, pin, level, tick) -> None:
        if level in (0, 1):  # 2 is a watchdog timeout, not an edge
            self._levels[pin] = level
            self.decoder.update(self._levels[self._pins[0]], self._levels[self._pins[1]])

    def _flush(self) -> None:
        while True:
            time.sleep(0.02)
            counts = self.decoder.take()
            if counts and not (self.guard and self.guard.quiet()):
                self.queue.put(ev.Rotate(counts))


# Buttons that do something different when held: a short press is sent on release instead.
HOLD_NAMES = {"knob": "knob_long", "back": "back_long", "prev": "prev_hold", "next": "next_hold", "power": "power_long"}
# Restarting the album and turning the Pi right off are drastic: they need a deliberate hold.
HOLD_SECONDS = {"back": 2.0, "power": 2.0, "knob": 1.0}
REPEATS = {"prev", "next"}  # these keep sending their hold event while held, to scan through a track


class Buttons:
    """buttons maps a name (prev, play, next, back, power) to its GPIO; knob is the encoder's push switch.

    The knob sends knob_long once after 1 second; back and power send back_long / power_long once after 2 seconds. Previous and next
    send prev_hold / next_hold every scan_seconds while held, and nothing on release; a short press sends the plain name.
    """

    def __init__(self, event_queue, knob_pin: int, buttons: dict[str, int], hold_seconds: float = 0.6, scan_seconds: float = 0.4, guard: PushGuard | None = None):
        from gpiozero import Button

        self.queue = event_queue
        self._held: dict[str, bool] = {}
        self._devices = []
        for name, pin in {"knob": knob_pin, **buttons}.items():
            if name in HOLD_NAMES:
                repeat = name in REPEATS
                b = Button(pin, pull_up=True, bounce_time=0.02, hold_time=scan_seconds if repeat else HOLD_SECONDS.get(name, hold_seconds), hold_repeat=repeat)
                b.when_held = lambda name=name: self.held(name)
                b.when_released = lambda name=name: self.released(name)
                if name == "knob" and guard:
                    b.when_pressed = guard.down
                    b.when_released = lambda: (guard.up(), self.released("knob"))
            else:
                b = Button(pin, pull_up=True, bounce_time=0.02)
                b.when_pressed = lambda name=name: self.queue.put(ev.Press(name))
            self._devices.append(b)

    def held(self, name: str) -> None:
        self._held[name] = True
        self.queue.put(ev.Press(HOLD_NAMES[name]))

    def released(self, name: str) -> None:
        if not self._held.get(name):
            self.queue.put(ev.Press(name))
        self._held[name] = False
