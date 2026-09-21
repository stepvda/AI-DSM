#!/usr/bin/env python3
"""Render the illustrations for the promoted story "A future we can avoid today!".

    python3 website/scripts/build_story_assets.py [--force] [--only NAME ...]

Every illustration is one frame of the cartoon: the scenes come from
``story_scenes.py``, rendered at 1920 x 1080 and resampled to the size the page
uses, so the article and the film can never disagree about what happened.  The
outputs are

    website/assets/img/story/*.jpg      the article's figures, hero and social card
    website/assets/img/posters/film-future-we-can-avoid.jpg   the film's poster

Run this before ``build_story_film.py`` and before ``build_site.py``: the page
points at these files whether or not the cartoon master is present.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_data as D  # noqa: E402
import story_art as A  # noqa: E402
import story_scenes as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
STORY_DIR = ROOT / D.STORY_DIR

# scene -> (renderer, fraction of the scene used for the still)
STILLS = {
    "handover": (S.handover, 0.58),
    "moves": (S.moves, 0.96),
    "attrition": (S.attrition, 0.55),
    "cold_snap": (S.cold_snap, 0.88),
    "quiet_war": (S.quiet_war, 0.82),
    "water": (S.water, 0.9),
    "register": (S.register, 0.9),
    "thursday": (S.thursday, 0.82),
    "one": (S.one, 0.86),
    "counter": (S.counter, 0.96),
    "costs": (lambda t, dur: S.costs_chart(t, dur), 1.0),
    "timeline": (lambda t, dur: S.decade_timeline(t, dur), 1.0),
}

FIGURE_SIZE = (1400, 788)
HERO_SIZE = (1600, 900)
POSTER_SIZE = (1280, 720)
OG_SIZE = (1200, 630)


def save(image: Image.Image, path: Path, size: tuple[int, int], *, quality: int = 86) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.resize(size, Image.LANCZOS).save(path, "JPEG", quality=quality, optimize=True,
                                           progressive=True)
    print(f"  {path.relative_to(ROOT)}  {size[0]}×{size[1]}")


def render_still(name: str) -> Image.Image:
    renderer, fraction = STILLS[name]
    return renderer(fraction, 1.0)


def social_card() -> Image.Image:
    """The 1200 x 630 share card: the title frame, cropped for the wide ratio."""
    frame = S.title(2.9, 1.0).resize((OG_SIZE[0], int(OG_SIZE[0] * 9 / 16)), Image.LANCZOS)
    top = (frame.height - OG_SIZE[1]) // 2
    return frame.crop((0, top, OG_SIZE[0], top + OG_SIZE[1]))


def poster() -> Image.Image:
    frame = S.title(2.9, 1.0)
    draw = ImageDraw.Draw(frame)
    A.chip(draw, (72, 72), "ANIMATED SHORT · FICTION · 5 MIN", fill=A.GOLD, ink=A.DEEP,
           size=26, pad=(28, 12))
    return frame


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-render everything")
    parser.add_argument("--only", nargs="*", default=None, help="render only these figures")
    args = parser.parse_args()

    wanted = set(args.only) if args.only else set(STILLS) | {"hero", "og", "poster"}
    print("story assets")

    if "hero" in wanted:
        save(S.title(2.9, 1.0), STORY_DIR / "hero.jpg", HERO_SIZE)
    if "og" in wanted:
        save(social_card(), STORY_DIR / "og.jpg", OG_SIZE, quality=88)
    if "poster" in wanted:
        save(poster(), ROOT / D.STORY["film"]["poster"], POSTER_SIZE, quality=88)

    for name, (_, _fraction) in STILLS.items():
        if name not in wanted:
            continue
        save(render_still(name), STORY_DIR / f"{name}.jpg", FIGURE_SIZE)

    print(f"done · {STORY_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
