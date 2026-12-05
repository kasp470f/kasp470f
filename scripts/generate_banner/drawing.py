"""Canvas size, animation timing and drawing helpers shared by the night and day scenes."""
import functools
import math
import os
import random
from typing import NamedTuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from data import ActiveDay

WIDTH, HEIGHT = 1012, 240
FRAMES = 96         # frames per loop
FRAME_MS = 60       # ~5.8 s per loop
TAU = 2 * math.pi

TIMELINE_MARGIN = 10    # px kept free at both ends of each timeline row

FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "PressStart2P-Regular.ttf")
TITLE_OUTLINE = 3       # px of background-coloured outline that keeps the title legible


class Title(NamedTuple):
    text: str
    size: int       # font size in px
    offset: int     # vertical nudge from the centre, in px


def phase(frame: int, cycles: int = 1) -> float:
    """An angle that makes `cycles` whole turns per loop, so frame FRAMES looks exactly like frame 0."""
    return TAU * cycles * (frame % FRAMES) / FRAMES


def loop_fraction(frame: int) -> float:
    """How far through the loop this frame is: 0.0 up to (but not including) 1.0."""
    return (frame % FRAMES) / FRAMES


def timeline_slot(day: ActiveDay) -> tuple[float, int]:
    """Where a day goes: (x, row). Row 0 = January-June above the title, row 1 = July-December below it,
    each running left to right."""
    row = 0 if day.position < 0.5 else 1
    across = day.position * 2 - row
    return TIMELINE_MARGIN + across * (WIDTH - 2 * TIMELINE_MARGIN), row


def day_random(day: ActiveDay, salt: int) -> random.Random:
    """A random generator seeded by the date, so a day's fish or plankton never move between runs,
    and each year gets its own arrangement."""
    return random.Random((day.year * 1000 + day.day_of_year) * 7919 + salt)


def new_layer():
    """A transparent full-size layer and a pen for it."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def vertical_gradient(top, bottom):
    img = Image.new("RGBA", (WIDTH, HEIGHT))
    d = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        d.line([(0, y), (WIDTH, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    return img


def add_glow(img, glow_layer, radius):
    """Composite a layer twice: blurred (the glow) and sharp (the light itself)."""
    img = Image.alpha_composite(img, glow_layer.filter(ImageFilter.GaussianBlur(radius)))
    return Image.alpha_composite(img, glow_layer)


@functools.lru_cache(maxsize=None)
def font(size):
    return ImageFont.truetype(FONT_PATH, size)


def draw_title(img, title: Title, fill, outline, shadow=None):
    if not title.text:
        return img
    overlay, d = new_layer()
    pos = (WIDTH // 2, HEIGHT // 2 + title.offset)
    f = font(title.size)
    d.text(pos, title.text, font=f, anchor="mm", fill=outline + (255,), stroke_width=TITLE_OUTLINE, stroke_fill=outline + (255,))
    if shadow:
        d.text((pos[0] + 2, pos[1] + 2), title.text, font=f, anchor="mm", fill=shadow)
    d.text(pos, title.text, font=f, anchor="mm", fill=fill + (255,))
    return Image.alpha_composite(img, overlay)


# ---------------------------------------------------------------- light shafts (both scenes)
class LightShaft(NamedTuple):
    x: float                # where it starts at the top
    width: float
    sway_phase: float
    flicker_cycles: int     # brightness pulses per loop


SHAFT_COUNT = 9
SHAFT_SWAY = 14         # px left/right
SHAFT_SLANT = 100       # px the shaft leans to the right from top to bottom
SHAFT_BLUR = 9

_shaft_rng = random.Random(61)
LIGHT_SHAFTS = [
    LightShaft(
        x=_shaft_rng.uniform(-60, WIDTH),
        width=_shaft_rng.uniform(14, 48),
        sway_phase=_shaft_rng.uniform(0, TAU),
        flicker_cycles=_shaft_rng.choice((1, 2)),
    )
    for _ in range(SHAFT_COUNT)
]


def draw_light_shafts(img, frame, color, alpha, flicker):
    """Soft slanted beams from the surface, swaying and gently pulsing. `alpha` +/- `flicker` is their opacity."""
    shafts, d = new_layer()
    for s in LIGHT_SHAFTS:
        x = s.x + SHAFT_SWAY * math.sin(phase(frame) + s.sway_phase)
        a = int(alpha + flicker * math.sin(phase(frame, s.flicker_cycles) + s.sway_phase))
        d.polygon([(x, 0), (x + s.width, 0), (x + s.width + SHAFT_SLANT, HEIGHT), (x + SHAFT_SLANT - s.width * 0.3, HEIGHT)],
                  fill=color + (a,))
    return Image.alpha_composite(img, shafts.filter(ImageFilter.GaussianBlur(SHAFT_BLUR)))
