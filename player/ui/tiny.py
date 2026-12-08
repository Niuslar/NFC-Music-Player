"""The same screens as render.py, drawn for a 128x32 one-colour OLED.

Three short lines fit, so lists show three rows with the chosen one inverted,
and the cover is left out. Pixels are on or off: white means lit.
"""

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

W, H = 128, 32
ON, OFF = 255, 0
ROW_H = 11
LINES = (0, 11, 22)  # top of each text line
BADGE = (115, 0, W, 10)  # the Wi-Fi icon's corner


@lru_cache(maxsize=None)
def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


SMALL = 10
BIG = 11


def _canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("1", (W, H), OFF)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"  # no grey edges on a screen that has none
    return img, d


def _fit(text: str, f, width: int) -> str:
    if f.getlength(text) <= width:
        return text
    while text and f.getlength(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _clock(seconds: float) -> str:
    s = max(int(seconds), 0)
    return f"{s // 60}:{s % 60:02d}"


def forget_covers() -> None:
    """No covers on this screen."""


def _lines(text: str, f, width: int, max_lines: int) -> list[str]:
    out: list[str] = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if f.getlength(trial) <= width or not line:
                line = trial
            else:
                out.append(line)
                line = word
        if line:
            out.append(line)
    if len(out) > max_lines:
        out = out[:max_lines]
        out[-1] = _fit(out[-1] + " …", f, width)
    return [_fit(line, f, width) for line in out]


def message(title: str, body: str = "") -> Image.Image:
    img, d = _canvas()
    body_lines = _lines(body, font(SMALL), W - 2, 2) if body else []
    # Up to two lines go on the lower two, leaving the top line for the time (clock_badge).
    top = LINES[1] if len(body_lines) <= 1 else 0
    d.text((W // 2, top), _fit(title, font(BIG), W - 24), font=font(BIG), fill=ON, anchor="mt")  # clear of the Wi-Fi icon
    for i, line in enumerate(body_lines):
        d.text((W // 2, top + ROW_H * (i + 1)), line, font=font(SMALL), fill=ON, anchor="mt")
    return img


def list_screen(header: str, rows: list[tuple[str, str]], selected: int) -> Image.Image:
    """Three rows; the header and subtitles do not fit and are left out.

    A row's optional third part, a short value such as "On", is drawn at its right end.
    """
    img, d = _canvas()
    visible = len(LINES)
    top = min(max(selected - 1, 0), max(len(rows) - visible, 0))
    marker = len(rows) > visible
    text_w = W - 6 - (3 if marker else 0)
    for i, (title, _sub, *value) in enumerate(rows[top : top + visible]):
        y = LINES[i]
        if top + i == selected:
            d.rectangle((0, y, W - (4 if marker else 1), y + ROW_H - 1), fill=ON)
            colour = OFF
        else:
            colour = ON
        title_w = text_w
        if value and value[0]:
            right = 3 + text_w
            d.text((right, y + ROW_H // 2), value[0], font=font(SMALL), fill=colour, anchor="rm")
            title_w -= font(SMALL).getlength(value[0]) + 6
        d.text((3, y + ROW_H // 2), _fit(title, font(SMALL), title_w), font=font(SMALL), fill=colour, anchor="lm")
    if marker:  # scroll position, a thin bar on the right edge
        bar_h = max(H * visible // len(rows), 4)
        bar_y = (H - bar_h) * top // (len(rows) - visible)
        d.rectangle((W - 2, bar_y, W - 1, bar_y + bar_h - 1), fill=ON)
    return img


def now_playing(name: str, details: tuple[str, str], art: bytes | None, status, note: str | None = None, clock: str | None = None) -> Image.Image:
    """Track, then the album or artist line, then time and a progress bar.

    clock, the time of day, goes at the right of the first line, left of the Wi-Fi icon's corner.
    """
    img, d = _canvas()
    finished = status.state == "stop"
    title_w = W - 13
    if clock:
        right = BADGE[0] - 2
        d.text((right, LINES[0] + ROW_H // 2), clock, font=font(SMALL), fill=ON, anchor="rm")
        title_w = right - int(font(SMALL).getlength(clock)) - 4
    d.text((0, LINES[0]), _fit("Finished" if finished else status.title, font(BIG), title_w), font=font(BIG), fill=ON)
    if finished:
        d.text((0, LINES[1]), "Push to play again", font=font(SMALL), fill=ON)
        return img
    d.text((0, LINES[1]), _fit(details[0], font(SMALL), W - 2), font=font(SMALL), fill=ON)

    y = LINES[2]
    if note:
        left = ">>" if note == "Fast forward" else "<<"
    else:
        left = "Paused" if status.state == "pause" else _clock(status.elapsed)
    right = _clock(status.duration)
    frac = status.elapsed / status.duration if status.duration else 0
    d.text((0, y + 5), left, font=font(SMALL), fill=ON, anchor="lm")
    d.text((W, y + 5), right, font=font(SMALL), fill=ON, anchor="rm")
    x0 = max(int(font(SMALL).getlength(left)) + 4, 30)
    x1 = W - 1 - int(font(SMALL).getlength("00:00")) - 3
    d.rectangle((x0, y + 3, x1, y + 7), outline=ON)
    fill = int((x1 - x0 - 2) * min(max(frac, 0), 1))
    if fill > 0:
        d.rectangle((x0 + 1, y + 4, x0 + 1 + fill, y + 6), fill=ON)
    return img


VOLUME_BARS = 12


def volume_screen(volume: int, limit: int = 100) -> Image.Image:
    """The whole screen while the knob turns: the number on the left, a wedge of bars, short to tall, on the right."""
    img, d = _canvas()
    d.text((0, H // 2), str(volume), font=font(22), fill=ON, anchor="lm")
    left, right, base, short, tall = 40, 112, H - 2, 3, 20  # clear of the Wi-Fi icon's corner, top right
    gap = 2
    bar_w = (right - left - gap * (VOLUME_BARS - 1)) / VOLUME_BARS
    for i in range(VOLUME_BARS):
        step = 100 * (i + 1) / VOLUME_BARS
        if step - 100 / VOLUME_BARS >= limit:
            break
        x0 = round(left + i * (bar_w + gap))
        x1 = round(left + i * (bar_w + gap) + bar_w) - 1
        top = round(base - (short + (tall - short) * i / (VOLUME_BARS - 1)))
        if volume >= step - 100 / VOLUME_BARS / 2:
            d.rectangle((x0, top, x1, base), fill=ON)
        else:
            d.rectangle((x0, top, x1, base), outline=ON)
    return img


def standby_clock(time: str, suffix: str, date: str, minute: int = 0) -> Image.Image:
    """Standby: the time, large, with the short date beside it.

    It moves a few pixels each minute, so the same pixels are not lit for hours on end
    (an OLED left showing one picture wears unevenly).
    """
    img, d = _canvas()
    dx, dy = (minute % 5) * 2, (minute // 5) % 3
    big = font(22)
    d.text((dx, 1 + dy), time, font=big, fill=ON)
    x = dx + int(big.getlength(time)) + 5
    day, rest = (date.split(" ", 1) + [""])[:2]
    short = " ".join(rest.split()[:2])  # "2 December"
    small = font(SMALL)
    d.text((x, 2 + dy), _fit(f"{suffix} {day[:3]}" if suffix else day, small, W - x), font=small, fill=ON)  # "pm Wed", or "Wednesday" on the 24-hour clock
    d.text((x, 13 + dy), _fit(short, small, W - x), font=small, fill=ON)
    return img


def clock_set(fields: list[str], selected: int) -> Image.Image:
    """Setting the time by hand: the date on the first line, the time on the second, the chosen part inverted."""
    img, d = _canvas()
    f = font(BIG)

    def row(parts: list[tuple[str, int | None]], y: int) -> None:
        widths = [int(f.getlength(text)) + (4 if index is not None else 0) for text, index in parts]
        x = (W - sum(widths) - 2 * (len(parts) - 1)) // 2
        for (text, index), w in zip(parts, widths):
            if index == selected:
                d.rectangle((x, y, x + w, y + ROW_H - 1), fill=ON)
            d.text((x + w // 2, y + ROW_H // 2), text, font=f, fill=OFF if index == selected else ON, anchor="mm")
            x += w + 2

    row([(fields[0], 0), (fields[1], 1), (fields[2], 2)], LINES[0])
    row([(fields[3], 3), (":", None), (fields[4], 4)], LINES[1])
    hint = "Turn, push: next" if selected < len(fields) - 1 else "Turn, push: set"
    d.text((W // 2, LINES[2] + ROW_H // 2), hint, font=font(SMALL), fill=ON, anchor="mm")
    return img


def test_pattern() -> Image.Image:
    """A border, a checkerboard and the size: every edge pixel and the text should be visible."""
    img, d = _canvas()
    d.rectangle((0, 0, W - 1, H - 1), outline=ON)
    for y in range(2, H - 2, 4):
        for x in range(2, 30, 4):
            if (x // 4 + y // 4) % 2 == 0:
                d.rectangle((x, y, x + 3, y + 3), fill=ON)
    d.text((80, 9), "Screen test", font=font(BIG), fill=ON, anchor="mm")
    d.text((80, 22), "128 x 32", font=font(SMALL), fill=ON, anchor="mm")
    return img


def splash() -> Image.Image:
    """The boot logo, shown from the moment the player starts until it can play a card."""
    img, d = _canvas()
    d.rounded_rectangle((1, 8, 21, 24), radius=3, outline=ON, width=2)  # a card
    d.rectangle((5, 12, 10, 16), fill=ON)  # its chip
    for r in (5, 9, 13):
        d.arc((21 - r, 16 - r, 21 + r, 16 + r), -50, 50, fill=ON, width=2)
    d.text((40, 2), "NFC Player", font=font(BIG), fill=ON)
    d.text((40, 18), "Starting…", font=font(SMALL), fill=ON)
    return img


CLOCK_AREA = (44, 0, 84, 10)  # the middle of the top line


def clock_badge(img: Image.Image, time: str) -> Image.Image:
    """The time in the middle of the top line, where it is empty.

    Three short lines leave no strip to spare, so lists and most messages have no room for it;
    the playing screen puts it at the end of its first line instead (now_playing).
    """
    if img.crop(CLOCK_AREA).getbbox() is not None:
        return img
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    d.text((W // 2, 0), time, font=font(SMALL), fill=ON, anchor="mt")
    return img


def wifi_badge(img: Image.Image, bars: int | None) -> Image.Image:
    """The Wi-Fi signal in the top right corner, struck through with no connection.

    Three short lines leave no spare corner on lists, so it is drawn only where
    the corner is empty and never covers text.
    """
    if img.crop(BADGE).getbbox() is not None:
        return img
    d = ImageDraw.Draw(img)
    cx, by = 122, 8
    d.point([(cx - 1, by - 1), (cx, by - 1), (cx + 1, by - 1), (cx, by - 2)], fill=ON)  # the dot
    for i, r in enumerate((3, 5, 7)):
        if bars is None or i + 1 < bars:
            d.arc((cx - r, by - 1 - r, cx + r, by - 1 + r), 225, 315, fill=ON)
    if bars is None:
        d.line((116, 0, 127, 9), fill=OFF, width=3)
        d.line((116, 0, 127, 9), fill=ON)
    return img


def wifi_join(ssid: str, password: str, address: str, note: str = "") -> Image.Image:
    """Join this network with this password, then open this address. A note (an error) replaces the name."""
    img, d = _canvas()
    rows = (note or ssid, f"Password {password}", f"Open {address}")
    for y, text in zip(LINES, rows):
        d.text((0, y), _fit(text, font(SMALL), W - 13 if y == 0 else W), font=font(SMALL), fill=ON)
    return img
