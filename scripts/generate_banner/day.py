"""Light mode: the sea by day. One fish per active day - a minnow on light days,
a normal fish on busier days and a big fish on your busiest - and a slowly pulsing jellyfish
on any day with 30 or more contributions."""
import math
import random
from typing import NamedTuple

from PIL import Image, ImageDraw

import jellyfish
from data import ActiveDay
from drawing import (HEIGHT, TAU, WIDTH, Title, day_random, draw_light_shafts, draw_title, loop_fraction, phase,
                     timeline_slot, vertical_gradient)
from jellyfish import Jellyfish

WATER_TOP, WATER_BOTTOM = (192, 234, 246), (118, 190, 214)
SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER = (255, 255, 255), 60, 35
TITLE_FILL, TITLE_OUTLINE = (14, 48, 66), (172, 218, 234)
SAND, SEAWEED_COLOR, BUBBLE_COLOR, EYE = (226, 210, 164), (60, 140, 90), (255, 255, 255, 200), (20, 30, 40)
FISH_COLORS = [(242, 140, 50), (245, 200, 60), (70, 125, 210), (232, 100, 115)]
TAIL_SHADE = 0.65       # tail columns are this much darker than the body

# Pixel sprites facing right: X = body, E = eye, . = empty. The first two columns are the tail.
FISH = ["X..XXX..",
        "XXXXXXX.",
        ".XXXXXEX",
        "XXXXXXX.",
        "X..XXX.."]
MINNOW = ["X.XX.",
          "XXXXE",
          "X.XX."]

JELLY_COLORS = {"B": (240, 140, 200), "W": (255, 222, 242), "R": (250, 182, 222)}

ROW_BANDS = ((8, 72), (84, 128))     # vertical band fish start in, per row (Jan-Jun upper half, Jul-Dec lower half)
FISH_SPREAD = 3                         # px a fish scatters around its date
SWIM_RADIUS = (8, 14)                  # px range of each fish's back-and-forth loop
SWIM_BOB = 4                            # px up/down while swimming
SEABED_Y, SEABED_RIPPLE = 148, 2
SEAWEED_ROOT = 152
BUBBLE_COUNT, SEAWEED_COUNT = 40, 40
SEED_SALT = 73


class Fish(NamedTuple):
    x: float
    y: float
    sprite: list[str]
    scale: int              # 1 = normal pixels, 2 = double size
    color: tuple
    swim_phase: float
    swim_radius: float


class Sea(NamedTuple):
    fish: list[Fish]
    jellyfish: list[Jellyfish]


class Bubble(NamedTuple):
    x: float
    start: float            # 0-1, where in its rise it is at frame 0
    wobble_phase: float


class Seaweed(NamedTuple):
    x: float
    height: float
    sway_phase: float


# Fixed scenery, the same every run.
_scenery_rng = random.Random(77)
BUBBLES = [Bubble(_scenery_rng.uniform(0, WIDTH), _scenery_rng.random(), _scenery_rng.uniform(0, TAU))
           for _ in range(BUBBLE_COUNT)]
SEAWEED = [Seaweed(_scenery_rng.uniform(0, WIDTH), _scenery_rng.uniform(12, 30), _scenery_rng.uniform(0, TAU))
           for _ in range(SEAWEED_COUNT)]
WATER = vertical_gradient(WATER_TOP, WATER_BOTTOM)


def sprite_for(level: int):
    """Activity level 1-4 -> (sprite, scale)."""
    if level <= 2:
        return MINNOW, 2
    if level == 3:
        return FISH, 2
    return FISH, 3


def build(days: list[ActiveDay]) -> Sea:
    fish = []
    for day in days:
        if jellyfish.is_jellyfish_day(day):  # busiest days get a jellyfish instead
            continue
        rng = day_random(day, SEED_SALT)
        sprite, scale = sprite_for(day.level)
        x, row = timeline_slot(day)
        fish.append(Fish(
            x=x + rng.gauss(0, FISH_SPREAD),
            y=rng.uniform(*ROW_BANDS[row]),
            sprite=sprite,
            scale=scale,
            color=rng.choice(FISH_COLORS),
            swim_phase=rng.uniform(0, TAU),
            swim_radius=rng.uniform(*SWIM_RADIUS),
        ))
    return Sea(fish, jellyfish.place(days, ROW_BANDS, SEED_SALT))


def draw_sprite(d, x, y, sprite, scale, color, facing_right):
    tail = tuple(int(c * TAIL_SHADE) for c in color)
    width = len(sprite[0])
    for row_i, row in enumerate(sprite):
        for col_i, ch in enumerate(row):
            if ch == ".":
                continue
            px = col_i if facing_right else width - 1 - col_i
            fill = EYE if ch == "E" else (tail if col_i <= 1 else color)
            left, top = x + px * scale, y + row_i * scale
            d.rectangle([left, top, left + scale - 1, top + scale - 1], fill=fill + (255,))


def render(frame: int, sea: Sea, title: Title) -> Image.Image:
    img = draw_light_shafts(WATER.copy(), frame, SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER)
    d = ImageDraw.Draw(img)

    for x in range(0, WIDTH, 2):  # sandy seabed with a gentle ripple
        d.line([(x, SEABED_Y + SEABED_RIPPLE * math.sin(x * 0.05)), (x, HEIGHT)], fill=SAND + (255,), width=2)

    for w in SEAWEED:
        sway = 3 * math.sin(phase(frame) + w.sway_phase)
        d.line([(w.x, SEAWEED_ROOT), (w.x + sway * 0.5, SEAWEED_ROOT - w.height * 0.5), (w.x + sway, SEAWEED_ROOT - w.height)],
               fill=SEAWEED_COLOR + (255,), width=2)

    rise = HEIGHT + 8  # each bubble rises the full height once per loop
    for b in BUBBLES:
        y = rise - ((b.start * rise + loop_fraction(frame) * rise) % rise) - 3
        x = b.x + 2 * math.sin(phase(frame, 2) + b.wobble_phase)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], outline=BUBBLE_COLOR)

    for f in sea.fish:  # each fish swims a small loop around its day, turning at each end
        t = phase(frame) + f.swim_phase
        x = f.x + f.swim_radius * math.cos(t)
        y = f.y + SWIM_BOB * math.sin(2 * t)
        draw_sprite(d, int(x), int(y), f.sprite, f.scale, f.color, facing_right=-math.sin(t) > 0)

    for j in sea.jellyfish:
        sprite, x, y, _ = jellyfish.pose(frame, j)
        jellyfish.draw(d, x, y, sprite, JELLY_COLORS)

    return draw_title(img, title, TITLE_FILL, TITLE_OUTLINE)
