"""Light mode: the sea by day. One fish per active day - a minnow on light days,
a normal fish on busier days and a big fish on your busiest."""
import math
import random
from typing import NamedTuple

from PIL import Image, ImageDraw

from data import ActiveDay
from drawing import (HEIGHT, TAU, WIDTH, Title, day_random, draw_light_shafts, draw_title, loop_fraction, phase,
                     timeline_x, vertical_gradient)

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

FISH_TOP, FISH_BOTTOM = 18, 96          # vertical band fish start in
FISH_MIN_Y, FISH_MAX_Y = 10, 100
FISH_SPREAD = 3                         # px a fish scatters around its date
SWIM_RADIUS = (5, 10)                   # px range of each fish's back-and-forth loop
SWIM_BOB = 3                            # px up/down while swimming
SEABED_Y, SEABED_RIPPLE = 112, 2
SEAWEED_ROOT = 114
BUBBLE_COUNT, SEAWEED_COUNT = 28, 34
SEED_SALT = 73


class Fish(NamedTuple):
    x: float
    y: float
    sprite: list[str]
    scale: int              # 1 = normal pixels, 2 = double size
    color: tuple
    swim_phase: float
    swim_radius: float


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
SEAWEED = [Seaweed(_scenery_rng.uniform(0, WIDTH), _scenery_rng.uniform(10, 26), _scenery_rng.uniform(0, TAU))
           for _ in range(SEAWEED_COUNT)]
WATER = vertical_gradient(WATER_TOP, WATER_BOTTOM)


def sprite_for(level: int):
    """Activity level 1-4 -> (sprite, scale)."""
    if level <= 2:
        return MINNOW, 1
    if level == 3:
        return FISH, 1
    return FISH, 2


def build(days: list[ActiveDay]) -> list[Fish]:
    fish = []
    for day in days:
        rng = day_random(day, SEED_SALT)
        sprite, scale = sprite_for(day.level)
        fish.append(Fish(
            x=timeline_x(day) + rng.gauss(0, FISH_SPREAD),
            y=max(FISH_MIN_Y, min(FISH_MAX_Y, rng.uniform(FISH_TOP, FISH_BOTTOM))),
            sprite=sprite,
            scale=scale,
            color=rng.choice(FISH_COLORS),
            swim_phase=rng.uniform(0, TAU),
            swim_radius=rng.uniform(*SWIM_RADIUS),
        ))
    return fish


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


def render(frame: int, fish: list[Fish], title: Title) -> Image.Image:
    img = draw_light_shafts(WATER.copy(), frame, SHAFT_COLOR, SHAFT_ALPHA, SHAFT_FLICKER)
    d = ImageDraw.Draw(img)

    for x in range(0, WIDTH, 2):  # sandy seabed with a gentle ripple
        d.line([(x, SEABED_Y + SEABED_RIPPLE * math.sin(x * 0.05)), (x, HEIGHT)], fill=SAND + (255,), width=2)

    for w in SEAWEED:
        sway = 3 * math.sin(phase(frame) + w.sway_phase)
        d.line([(w.x, SEAWEED_ROOT), (w.x + sway * 0.5, SEAWEED_ROOT - w.height * 0.5), (w.x + sway, SEAWEED_ROOT - w.height)],
               fill=SEAWEED_COLOR + (255,), width=2)

    rise = HEIGHT + 6  # each bubble rises the full height once per loop
    for b in BUBBLES:
        y = rise - ((b.start * rise + loop_fraction(frame) * rise) % rise) - 3
        x = b.x + 2 * math.sin(phase(frame, 2) + b.wobble_phase)
        d.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], outline=BUBBLE_COLOR)

    for f in fish:  # each fish swims a small loop around its day, turning at each end
        t = phase(frame) + f.swim_phase
        x = f.x + f.swim_radius * math.cos(t)
        y = f.y + SWIM_BOB * math.sin(2 * t)
        draw_sprite(d, int(x), int(y), f.sprite, f.scale, f.color, facing_right=-math.sin(t) > 0)

    return draw_title(img, title, TITLE_FILL, TITLE_OUTLINE)
