"""Dark mode: the sea at night. One patch of glowing plankton per active day."""
import math
from typing import NamedTuple

from PIL import Image

from data import ActiveDay
from drawing import (HEIGHT, TAU, WIDTH, Title, add_glow, day_random, draw_light_shafts, draw_title, new_layer, phase,
                     timeline_slot)

WATER = (5, 10, 20)
PLANKTON = (70, 215, 255)
SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER = (70, 160, 190), 26, 18
TITLE_FILL, TITLE_OUTLINE, TITLE_SHADOW = (220, 255, 240), (7, 8, 15), (180, 200, 200, 150)

ROW_BANDS = ((10, 118), (122, 228))     # vertical band per row (Jan-Jun upper half, Jul-Dec lower half)
SPECK_SPREAD = 5                        # px a day's specks scatter around its date
CONTRIBUTIONS_PER_EXTRA_SPECK = 4       # one extra speck per this many contributions...
MAX_EXTRA_SPECKS = 5                    # ...up to this many
SWAY_X, SWAY_Y = 6, 4                   # px the water moves each speck in a small loop
SWAY_PER_PIXEL = 0.012                  # how the sway shifts across the banner (a travelling current)
GLOW_RADIUS = 4
SEED_SALT = 11


class Speck(NamedTuple):
    x: float
    y: float
    intensity: float        # 0-1, from how busy that day was
    twinkle_cycles: int     # pulses per loop
    twinkle_phase: float


def build(days: list[ActiveDay]) -> list[Speck]:
    specks = []
    for day in days:
        rng = day_random(day, SEED_SALT)
        x, row = timeline_slot(day)
        for _ in range(1 + min(MAX_EXTRA_SPECKS, day.count // CONTRIBUTIONS_PER_EXTRA_SPECK)):
            specks.append(Speck(
                x=x + rng.gauss(0, SPECK_SPREAD),
                y=rng.uniform(*ROW_BANDS[row]),
                intensity=day.intensity,
                twinkle_cycles=rng.choice((1, 2, 3)),
                twinkle_phase=rng.uniform(0, TAU),
            ))
    return specks


def render(frame: int, specks: list[Speck], title: Title) -> Image.Image:
    img = Image.new("RGBA", (WIDTH, HEIGHT), WATER + (255,))
    img = draw_light_shafts(img, frame, SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER)
    glow, d = new_layer()
    for s in specks:
        sway = phase(frame) - s.x * SWAY_PER_PIXEL
        x, y = s.x + SWAY_X * math.cos(sway), s.y + SWAY_Y * math.sin(sway)
        lit = max(0.0, math.sin(phase(frame, s.twinkle_cycles) + s.twinkle_phase)) ** 2
        alpha = int(255 * (0.4 + 0.6 * lit) * (0.6 + 0.4 * s.intensity))
        d.rectangle([x, y, x + 2, y + 2], fill=PLANKTON + (alpha,))
        if lit > 0.5 and s.intensity > 0.3:  # brighter specks flare into a small halo
            d.rectangle([x - 2, y - 2, x + 4, y + 4], fill=PLANKTON + (int(alpha * 0.5),))
    img = add_glow(img, glow, GLOW_RADIUS)
    return draw_title(img, title, TITLE_FILL, TITLE_OUTLINE, TITLE_SHADOW)
