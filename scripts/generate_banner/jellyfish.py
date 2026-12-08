"""Jellyfish for days with 30 or more contributions, shared by both scenes: a two-pose pixel sprite that
barely travels - it drifts a little and bobs up on each pulse of its bell. Each scene picks its own colours."""
import math
from typing import NamedTuple

from data import ActiveDay
from drawing import TAU, day_random, loop_fraction, phase, timeline_slot

# Two poses: bell squeezed (pushing itself up) and relaxed (sinking back). B = bell, W = highlight, R = tentacles.
POSES = [["...BBBB...",
          "..BBBBBB..",
          ".BBWBBBBB.",
          ".BBBBBBBB.",
          ".R.R..R.R.",
          ".R.R..R.R.",
          "R..R.R..R.",
          "R...R.R...",
          ".R..R..R.."],
         ["..........",
          "..BBBBBB..",
          ".BBWBBBBB.",
          "BBBBBBBBBB",
          ".R.R..R.R.",
          "..R.R..R.R",
          "..R..R.R..",
          ".R...R..R.",
          ".R..R...R."]]

MIN_COUNT = 30          # contributions in a day that earn a jellyfish
SCALE = 3
SPREAD = 3              # px a jellyfish scatters around its date
PULSES = 2              # bell pulses per loop (~2.9 s each)
SQUEEZE = 0.3           # share of each pulse spent squeezed and rising; the rest it sinks slowly
RISE = 6                # px it rises per pulse
DRIFT = 4               # px of slow side-to-side drift per loop (fish swim 8-14)
WIDTH, HEIGHT = len(POSES[0][0]) * SCALE, len(POSES[0]) * SCALE
BELL_ROWS = 4           # sprite rows that are bell; the rest are tentacles
GAP = 2 * DRIFT + 2     # px kept between neighbours, so their drifts never touch


class Jellyfish(NamedTuple):
    x: float
    y: float
    pulse_offset: float     # 0-1, so neighbouring jellyfish don't pulse in step
    drift_phase: float


def is_jellyfish_day(day: ActiveDay) -> bool:
    return day.count >= MIN_COUNT


def place(days: list[ActiveDay], row_bands, seed_salt: int) -> list[Jellyfish]:
    """One jellyfish per 30+ day, within its timeline row's vertical band."""
    jellyfish = []
    for day in filter(is_jellyfish_day, days):
        rng = day_random(day, seed_salt)
        x, row = timeline_slot(day)
        top, bottom = row_bands[row]
        x += rng.gauss(0, SPREAD)
        y = rng.uniform(top + RISE, bottom - HEIGHT // 2)
        for other in jellyfish:  # back-to-back busy days would stack, and jellyfish barely move: step aside
            if abs(y - other.y) < HEIGHT and abs(x - other.x) < WIDTH + GAP:
                x = other.x + WIDTH + GAP
        jellyfish.append(Jellyfish(x, y, pulse_offset=rng.random(), drift_phase=rng.uniform(0, TAU)))
    return jellyfish


def pose(frame: int, j: Jellyfish) -> tuple[list[str], float, float, float]:
    """(sprite, x, y, lift) for this frame. Lift (0-1) is how far up it has bobbed: a quick squeeze raises it,
    then it sinks slowly back to where it started."""
    u = (loop_fraction(frame) * PULSES + j.pulse_offset) % 1    # how far through its current pulse
    if u < SQUEEZE:
        sprite, lift = POSES[0], math.sin(u / SQUEEZE * TAU / 4)
    else:
        sprite, lift = POSES[1], 1 - (u - SQUEEZE) / (1 - SQUEEZE)
    x = j.x + DRIFT * math.sin(phase(frame) + j.drift_phase)
    return sprite, x, j.y - RISE * lift, lift


def draw(d, x, y, sprite, colors, alpha=255, tentacle_alpha=None):
    """`colors` maps B, W and R to RGB. Tentacles (R) use `tentacle_alpha` if given, else `alpha`."""
    for row_i, row in enumerate(sprite):
        for col_i, ch in enumerate(row):
            if ch != ".":
                a = tentacle_alpha if ch == "R" and tentacle_alpha is not None else alpha
                left, top = int(x) + col_i * SCALE, int(y) + row_i * SCALE
                d.rectangle([left, top, left + SCALE - 1, top + SCALE - 1], fill=colors[ch] + (a,))
