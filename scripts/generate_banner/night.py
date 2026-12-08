"""Dark mode: the sea at night. One patch of glowing plankton per active day, and a glowing jellyfish
drifting above the plankton on any day with 30 or more contributions."""
import math
from typing import NamedTuple

from PIL import Image, ImageFilter

import jellyfish
from data import ActiveDay
from drawing import (HEIGHT, TAU, WIDTH, Title, add_glow, day_random, draw_light_shafts, draw_title, new_layer, phase,
                     timeline_slot)
from jellyfish import Jellyfish

WATER = (5, 10, 20)
PLANKTON = (70, 215, 255)
SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER = (70, 160, 190), 26, 18
JELLY_COLORS = {"B": (110, 150, 255), "W": (225, 235, 255), "R": (95, 120, 240)}
JELLY_ALPHA = (90, 170)     # see-through; dim while sinking, brightest at the top of each pulse
JELLY_TENTACLE_OPACITY = 0.55       # tentacles are fainter still than the bell
JELLY_HALO_ALPHA = (80, 180)        # the soft light around the bell, pulsing the same way
JELLY_HALO_PAD = 7                  # px the halo reaches past the bell
JELLY_HALO_BLUR = 6
TITLE_FILL, TITLE_OUTLINE, TITLE_SHADOW = (220, 255, 240), (7, 8, 15), (180, 200, 200, 150)

ROW_BANDS = ((8, 78), (82, 150))     # vertical band per row (Jan-Jun upper half, Jul-Dec lower half)
SPECK_SPREAD = 5                        # px a day's specks scatter around its date
CONTRIBUTIONS_PER_EXTRA_SPECK = 4       # one extra speck per this many contributions...
MAX_EXTRA_SPECKS = 5                    # ...up to this many
SWAY_X, SWAY_Y = 6, 4                   # px the water moves each speck in a small loop
SWAY_PER_PIXEL = 0.012                  # how the sway shifts across the banner (a travelling current)
GLOW_RADIUS = 4
SEED_SALT = 11


class Sea(NamedTuple):
    specks: list["Speck"]
    jellyfish: list[Jellyfish]


class Speck(NamedTuple):
    x: float
    y: float
    intensity: float        # 0-1, from how busy that day was
    twinkle_cycles: int     # pulses per loop
    twinkle_phase: float


def build(days: list[ActiveDay]) -> Sea:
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
    return Sea(specks, jellyfish.place(days, ROW_BANDS, SEED_SALT))


def render(frame: int, sea: Sea, title: Title) -> Image.Image:
    img = Image.new("RGBA", (WIDTH, HEIGHT), WATER + (255,))
    img = draw_light_shafts(img, frame, SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER)
    glow, d = new_layer()
    for s in sea.specks:
        sway = phase(frame) - s.x * SWAY_PER_PIXEL
        x, y = s.x + SWAY_X * math.cos(sway), s.y + SWAY_Y * math.sin(sway)
        lit = max(0.0, math.sin(phase(frame, s.twinkle_cycles) + s.twinkle_phase)) ** 2
        alpha = int(255 * (0.4 + 0.6 * lit) * (0.6 + 0.4 * s.intensity))
        d.rectangle([x, y, x + 2, y + 2], fill=PLANKTON + (alpha,))
        if lit > 0.5 and s.intensity > 0.3:  # brighter specks flare into a small halo
            d.rectangle([x - 2, y - 2, x + 4, y + 4], fill=PLANKTON + (int(alpha * 0.5),))
    img = add_glow(img, glow, GLOW_RADIUS)

    # Jellyfish get their own layers, so the plankton behind them shows through.
    halo, halo_d = new_layer()  # only ever blurred: a soft light around each bell
    bodies, d = new_layer()
    for j in sea.jellyfish:
        sprite, x, y, lift = jellyfish.pose(frame, j)
        low, high = JELLY_HALO_ALPHA
        bell_bottom = y + jellyfish.BELL_ROWS * jellyfish.SCALE
        halo_d.ellipse([x - JELLY_HALO_PAD, y - JELLY_HALO_PAD, x + jellyfish.WIDTH + JELLY_HALO_PAD,
                        bell_bottom + JELLY_HALO_PAD], fill=JELLY_COLORS["B"] + (int(low + (high - low) * lift),))
        low, high = JELLY_ALPHA
        alpha = low + (high - low) * lift
        jellyfish.draw(d, x, y, sprite, JELLY_COLORS, alpha=int(alpha), tentacle_alpha=int(alpha * JELLY_TENTACLE_OPACITY))
    img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(JELLY_HALO_BLUR)))
    img = add_glow(img, bodies, GLOW_RADIUS)
    return draw_title(img, title, TITLE_FILL, TITLE_OUTLINE, TITLE_SHADOW)
