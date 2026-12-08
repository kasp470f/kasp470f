"""Generate the animated profile banner: a sea scene built from this year's GitHub contributions.

Writes two seamlessly looping GIFs, one per README theme:
  banner_dark.gif   night sea - one patch of glowing plankton per active day,
                              and a glowing jellyfish on 30+ days                (night.py)
  banner_light.gif  day sea   - one fish per active day, bigger on busy days,
                              and a jellyfish on 30+ days                        (day.py)

The year is drawn in two rows, January-June above the title and July-December below it,
each running left to right; only days up to today are drawn. The banner is 1012x160: low enough
for desktop, yet still readable when a phone shrinks it to ~370 px wide.

Fetching and levelling the data lives in data.py, shared drawing helpers in drawing.py.
"""
import argparse
import datetime as dt
import os
import sys

from PIL import Image

import data
import day
import night
from drawing import FRAME_MS, FRAMES, HEIGHT, WIDTH, Title

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GIF_COLORS = 128

SCENES = {
    "dark": night,
    "light": day,
}


def save_gif(frames, out_path):
    # One shared palette for every frame keeps unchanged pixels identical between frames:
    # smaller files and no colour flicker.
    sample = Image.new("RGB", (WIDTH, HEIGHT * 4))
    for i, k in enumerate(range(0, FRAMES, FRAMES // 4)):
        sample.paste(frames[k], (0, i * HEIGHT))
    palette = sample.quantize(colors=GIF_COLORS, method=Image.Quantize.MEDIANCUT)
    quantized = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    quantized[0].save(out_path, save_all=True, append_images=quantized[1:], duration=FRAME_MS, loop=0, optimize=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--username", required=True)
    p.add_argument("--year", type=int, default=dt.date.today().year)
    p.add_argument("--token", default=None, help="GitHub token (optional). If not set, reads PAT env var.")
    p.add_argument("--header", default="", help="Header text drawn over the banner (default empty)")
    p.add_argument("--header-size", type=int, default=60, help="Header font size in px")
    p.add_argument("--header-offset", type=int, default=0, help="Vertical nudge of the header from the centre, in px")
    p.add_argument("--out-dir", default=os.path.join(SCRIPT_DIR, "..", "..", "public"), help="Where to write the GIFs")
    args = p.parse_args()

    token = args.token or os.getenv("PAT")
    try:
        counts = data.fetch_contributions(args.username, args.year, token)
    except Exception as e:
        print("Failed to fetch contributions:", e)
        sys.exit(1)

    days = data.active_days(counts, args.year, today=dt.date.today())
    title = Title(args.header, args.header_size, args.header_offset)

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    for theme, scene in SCENES.items():
        things = scene.build(days)
        frames = [scene.render(f, things, title).convert("RGB") for f in range(FRAMES)]
        out = os.path.join(out_dir, f"banner_{theme}.gif")
        save_gif(frames, out)
        print(f"Saved banner to {out}")


if __name__ == "__main__":
    main()
