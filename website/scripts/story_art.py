#!/usr/bin/env python3
"""Art direction for the promoted story "A future we can avoid today!".

One drawing system, two products:

* the article's illustrations and social card, rendered once by
  ``build_story_assets.py``; and
* every frame of the animated cartoon, rendered by ``build_story_film.py``.

Both call the scene functions in this module, so a still is literally one
frame of the film: same geometry, same palette, same scene labels.  All
coordinates are written against a 1920 x 1080 design space and scale with the
canvas, which keeps a 1400 px illustration and a 1080p video frame identical
in composition.

The visual grammar follows the AI-DSM brand: deep navy field, gold rule, aqua
secondary, sand highlights, Georgia for display type and a sans for captions.
The cartoon itself is flat, limited animation: characters are drawn from
circle, rounded rectangle and line primitives, and motion is slow, stepped and
readable rather than smooth.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]

# --------------------------------------------------------------------------
# palette
# --------------------------------------------------------------------------

NAVY = (21, 27, 56)
DEEP = (12, 16, 39)
PANEL = (28, 36, 80)
CHIP = (40, 48, 94)
GOLD = (242, 184, 75)
GOLD_DARK = (200, 144, 31)
AQUA = (143, 211, 208)
SAND = (241, 215, 155)
WHITE = (247, 248, 252)
PAPER = (247, 245, 239)
MUTED = (150, 158, 190)
INK = (27, 36, 80)
BODY = (35, 40, 63)
EMBER = (216, 106, 74)
EMBER_DARK = (164, 66, 48)
GRASS = (126, 176, 118)
SKIN = (231, 190, 158)
SKIN_DARK = (196, 150, 118)
GREY = (108, 118, 152)

FONT_SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
FONT_SERIF_BOLD = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
FONT_SANS = "/System/Library/Fonts/Supplemental/Verdana.ttf"
FONT_SANS_BOLD = "/System/Library/Fonts/Supplemental/Verdana Bold.ttf"

FPS = 12


def _first(paths: tuple[str, ...], fallback: str) -> str:
    for path in paths:
        if Path(path).exists():
            return path
    return fallback


_SERIF = _first((FONT_SERIF, "/System/Library/Fonts/Supplemental/Charter.ttc"), FONT_SERIF)
_SERIF_BOLD = _first((FONT_SERIF_BOLD, "/System/Library/Fonts/Supplemental/Charter.ttc"), _SERIF)
_SANS = _first((FONT_SANS, "/System/Library/Fonts/Supplemental/Arial.ttf"), FONT_SANS)
_SANS_BOLD = _first((FONT_SANS_BOLD, "/System/Library/Fonts/Supplemental/Arial Bold.ttf"), _SANS)

_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def serif(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return _font(_SERIF_BOLD if bold else _SERIF, size)


def sans(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return _font(_SANS_BOLD if bold else _SANS, size)


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _CACHE:
        _CACHE[key] = ImageFont.truetype(path, size)
    return _CACHE[key]


# --------------------------------------------------------------------------
# small maths helpers
# --------------------------------------------------------------------------

def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def ease(value: float) -> float:
    """Smoothstep, for motions that should start and stop gently."""
    value = clamp(value)
    return value * value * (3 - 2 * value)


def span(t: float, start: float, end: float) -> float:
    """Progress of ``t`` through the interval [start, end], eased."""
    if end <= start:
        return 1.0
    return ease((t - start) / (end - start))


def pulse(t: float, period: float) -> float:
    return 0.5 + 0.5 * math.sin(2 * math.pi * t / period)


def mix(a, b, k: float):
    k = clamp(k)
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))


def lerp(a: float, b: float, k: float) -> float:
    return a + (b - a) * clamp(k)


# --------------------------------------------------------------------------
# backgrounds and light
# --------------------------------------------------------------------------

def vgrad(size: tuple[int, int], top, bottom) -> Image.Image:
    width, height = size
    ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    top_arr = np.array(top, dtype=np.float32)
    bottom_arr = np.array(bottom, dtype=np.float32)
    rows = top_arr * (1.0 - ramp) + bottom_arr * ramp
    arr = np.repeat(rows[:, None, :], width, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


@lru_cache(maxsize=24)
def glow_layer(size: tuple[int, int], center: tuple[float, float], radius: float,
               color, strength: float = 1.0) -> Image.Image:
    """A soft circular light, returned as an RGB layer to blend into a frame."""
    width, height = size
    ys, xs = np.mgrid[0:height, 0:width]
    dist = np.sqrt((xs - center[0]) ** 2 + (ys - center[1]) ** 2) / max(radius, 1.0)
    falloff = np.clip(1.0 - dist, 0.0, 1.0) ** 2 * clamp(strength)
    arr = (falloff[:, :, None] * np.array(color, dtype=np.float32)).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def grain(image: Image.Image, amount: int = 5, seed: int = 7) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(image, dtype=np.int16)
    noise = rng.integers(-amount, amount + 1, size=arr.shape[:2], dtype=np.int16)
    arr = np.clip(arr + noise[:, :, None], 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def overlay(image: Image.Image, alpha: float, draw_fn) -> None:
    """Draw on a transparent layer and composite it at ``alpha``."""
    if alpha <= 0.01:
        return
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    if alpha < 0.999:
        layer.putalpha(layer.getchannel("A").point(lambda value: int(value * clamp(alpha))))
    image.paste(layer, (0, 0), layer)


def add_light(image: Image.Image, glow: Image.Image, strength: float = 1.0) -> Image.Image:
    """Add a light layer to a frame (screen-like), never darkening it."""
    base = np.asarray(image, dtype=np.int16)
    light = (np.asarray(glow, dtype=np.float32) * clamp(strength)).astype(np.int16)
    return Image.fromarray(np.clip(base + light, 0, 255).astype(np.uint8), "RGB")


def decagon_points(cx: float, cy: float, r: float, rot: float = 0.0) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(rot + i * math.pi / 5), cy + r * math.sin(rot + i * math.pi / 5))
        for i in range(10)
    ]


def dark_base(size: tuple[int, int] = (1920, 1080), *,
              seed: int = 11, decagon: bool = True,
              glow_at: tuple[float, float] | None = None,
              top=(26, 33, 70)) -> Image.Image:
    """The house background: navy field, faint decagon echo, corner light."""
    width, height = size
    base = vgrad(size, top, DEEP)
    if glow_at:
        base = add_light(base, glow_layer(size, glow_at, width * 0.55, (46, 60, 122), 0.9), 0.9)
    if decagon:
        mask = Image.new("L", size, 0)
        mask_draw = ImageDraw.Draw(mask)
        for radius, alpha in ((width * 0.42, 30), (width * 0.55, 16)):
            points = decagon_points(width * 0.82, height * 0.18, radius, math.pi / 10)
            mask_draw.line(points + [points[0]], fill=alpha, width=4, joint="curve")
        base = Image.composite(Image.new("RGB", size, (120, 140, 220)), base, mask)
    return grain(base, 4, seed)


def light_base(size: tuple[int, int] = (1920, 1080), *, seed: int = 5,
               tint=(238, 241, 249)) -> Image.Image:
    base = vgrad(size, tint, (255, 255, 255))
    return grain(base, 3, seed)


# --------------------------------------------------------------------------
# typography and panels
# --------------------------------------------------------------------------

def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float,
         draw: ImageDraw.ImageDraw | None = None) -> list[str]:
    probe = draw or ImageDraw.Draw(Image.new("RGB", (8, 8)))
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if probe.textlength(candidate, font=font) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def text_block(draw: ImageDraw.ImageDraw, text: str, xy: tuple[float, float],
               font: ImageFont.FreeTypeFont, fill, max_width: float,
               line_gap: float = 1.28, anchor_top: bool = True) -> float:
    x, y = xy
    lines = wrap(text, font, max_width, draw)
    step = font.size * line_gap
    for index, line in enumerate(lines):
        draw.text((x, y + index * step), line, font=font, fill=fill)
    return y + len(lines) * step


def chip(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, *,
         fill=GOLD, ink=DEEP, size: int = 30, pad: tuple[int, int] = (22, 12),
         bold: bool = True, radius: int = 999) -> tuple[float, float, float, float]:
    font = sans(size, bold)
    width = draw.textlength(text, font=font)
    x, y = xy
    box = (x, y, x + width + pad[0] * 2, y + font.size + pad[1] * 2)
    draw.rounded_rectangle(box, radius=min(radius, (box[3] - box[1]) / 2), fill=fill)
    draw.text((x + pad[0], y + pad[1] - 1), text, font=font, fill=ink)
    return box


def rule(draw: ImageDraw.ImageDraw, x: float, y: float, width: float,
         color=GOLD, thickness: int = 5) -> None:
    draw.rounded_rectangle((x, y, x + width, y + thickness), radius=thickness / 2, fill=color)


def caption_card(image: Image.Image, text: str, *,
                 font_size: int = 40, fill=WHITE, bg=(9, 12, 30),
                 alpha: float = 0.84, margin: float = 96, bottom: float = 64) -> None:
    """Lower-third narration card, the film's subtitle voice."""
    width, height = image.size
    draw = ImageDraw.Draw(image)
    font = sans(font_size)
    max_width = width - margin * 2 - 64
    lines = wrap(text, font, max_width, draw)
    line_height = font.size * 1.34
    box_height = len(lines) * line_height + 46
    top = height - bottom - box_height
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    layer_draw = ImageDraw.Draw(layer)
    layer_draw.rounded_rectangle((margin, top, width - margin, top + box_height), radius=18,
                                 fill=bg + (int(255 * alpha),))
    layer_draw.rounded_rectangle((margin, top, margin + 7, top + box_height), radius=3,
                                fill=GOLD + (255,))
    for index, line in enumerate(lines):
        layer_draw.text((margin + 40, top + 24 + index * line_height), line, font=font, fill=fill)
    image.paste(layer, (0, 0), layer)


def scene_tag(image: Image.Image, text: str, *, x: float = 84, y: float = 74,
              accent=GOLD) -> None:
    draw = ImageDraw.Draw(image)
    box = chip(draw, (x, y), text.upper(), fill=(9, 12, 30), ink=accent, size=27, pad=(46, 12))
    draw.ellipse((box[0] + 18, y + 22, box[0] + 32, y + 36), fill=accent)


# --------------------------------------------------------------------------
# characters and machines
# --------------------------------------------------------------------------

def person(draw: ImageDraw.ImageDraw, x: float, y: float, scale: float = 1.0, *,
           shirt=GOLD, trousers=PANEL, skin=SKIN, hair=DEEP, pose: str = "stand",
           arm: str = "down", face: str = "neutral", mouth: float = 0.0,
           blink: bool = False, flip: bool = False, alpha: float = 1.0) -> None:
    """A cartoon figure. ``x, y`` is the point between the feet."""
    s = scale
    step = -1 if flip else 1
    # legs
    draw.line([(x - 14 * s, y), (x - 14 * s, y - 96 * s)], fill=trousers, width=int(20 * s))
    draw.line([(x + 16 * s, y), (x + 16 * s, y - 96 * s)], fill=trousers, width=int(20 * s))
    # torso
    torso = (x - 40 * s, y - 196 * s, x + 42 * s, y - 96 * s)
    draw.rounded_rectangle(torso, radius=22 * s, fill=shirt)
    # head
    head_cy = y - 232 * s
    draw.ellipse((x - 34 * s, head_cy - 36 * s, x + 34 * s, head_cy + 36 * s), fill=skin)
    draw.pieslice((x - 36 * s, head_cy - 40 * s, x + 36 * s, head_cy + 30 * s), 180, 360, fill=hair)
    # face
    eye_y = head_cy - 4 * s
    for side in (-1, 1):
        ex = x + side * 13 * s * step
        if blink:
            draw.line([(ex - 6 * s, eye_y), (ex + 6 * s, eye_y)], fill=INK, width=max(2, int(3 * s)))
        else:
            draw.ellipse((ex - 4 * s, eye_y - 4 * s, ex + 4 * s, eye_y + 4 * s), fill=INK)
    brow_y = eye_y - 15 * s
    tilt = {"neutral": 0, "worried": -6, "happy": 4, "shocked": -9, "tired": -3}[face]
    for side in (-1, 1):
        bx = x + side * 14 * s * step
        draw.line([(bx - 9 * s, brow_y + tilt * s), (bx + 9 * s, brow_y - tilt * s)],
                  fill=INK, width=max(2, int(3 * s)))
    mouth_y = head_cy + 17 * s
    if mouth > 0.35:
        draw.ellipse((x - 10 * s, mouth_y - 8 * s, x + 10 * s, mouth_y + 10 * s), fill=INK)
    elif face == "happy":
        draw.arc((x - 12 * s, mouth_y - 12 * s, x + 12 * s, mouth_y + 6 * s), 20, 160, fill=INK,
                 width=max(2, int(3 * s)))
    elif face == "worried":
        draw.arc((x - 12 * s, mouth_y - 2 * s, x + 12 * s, mouth_y + 16 * s), 200, 340, fill=INK,
                 width=max(2, int(3 * s)))
    else:
        draw.line([(x - 10 * s, mouth_y), (x + 10 * s, mouth_y)], fill=INK, width=max(2, int(3 * s)))
    # arms
    shoulder_y = y - 178 * s
    if pose == "stand":
        for side in (-1, 1):
            ax = x + side * 40 * s
            draw.line([(ax, shoulder_y), (ax + side * 12 * s, y - 92 * s)], fill=skin,
                      width=int(16 * s))
    else:  # sit
        for side in (-1, 1):
            ax = x + side * 40 * s
            draw.line([(ax, shoulder_y), (ax + side * 20 * s, y - 120 * s)], fill=skin,
                      width=int(16 * s))
    if arm == "up":
        draw.line([(x + 42 * s, shoulder_y), (x + 78 * s, shoulder_y - 62 * s)], fill=skin,
                  width=int(16 * s))
    elif arm == "point":
        draw.line([(x + 42 * s, shoulder_y), (x + 104 * s, shoulder_y - 10 * s)], fill=skin,
                  width=int(16 * s))


def machine(draw: ImageDraw.ImageDraw, x: float, y: float, scale: float = 1.0, *,
            body=PANEL, face=AQUA, mood: str = "kind", awake: bool = True,
            mouth: float = 0.0) -> None:
    """The assistant mascot: a rounded box with a screen face and an antenna."""
    s = scale
    draw.line([(x, y - 250 * s), (x, y - 292 * s)], fill=GREY, width=int(7 * s))
    draw.ellipse((x - 12 * s, y - 320 * s, x + 12 * s, y - 296 * s), fill=GOLD)
    draw.rounded_rectangle((x - 112 * s, y - 250 * s, x + 112 * s, y), radius=34 * s, fill=body)
    screen = (x - 88 * s, y - 222 * s, x + 88 * s, y - 62 * s)
    draw.rounded_rectangle(screen, radius=22 * s, fill=(9, 13, 32))
    if awake:
        eye_y = y - 158 * s
        draw.ellipse((x - 44 * s, eye_y - 15 * s, x - 14 * s, eye_y + 15 * s), fill=face)
        draw.ellipse((x + 14 * s, eye_y - 15 * s, x + 44 * s, eye_y + 15 * s), fill=face)
        mouth_y = y - 100 * s
        if mood == "kind":
            draw.arc((x - 34 * s, mouth_y - 26 * s, x + 34 * s, mouth_y + 18 * s), 15, 165,
                     fill=face, width=int(7 * s))
        elif mood == "flat":
            draw.line([(x - 30 * s, mouth_y), (x + 30 * s, mouth_y)], fill=face, width=int(7 * s))
        else:  # worried
            draw.arc((x - 34 * s, mouth_y - 4 * s, x + 34 * s, mouth_y + 40 * s), 195, 345,
                     fill=face, width=int(7 * s))
    else:
        draw.line([(x - 36 * s, y - 158 * s), (x - 12 * s, y - 158 * s)], fill=GREY,
                  width=int(9 * s))
        draw.line([(x + 12 * s, y - 158 * s), (x + 36 * s, y - 158 * s)], fill=GREY,
                  width=int(9 * s))
    # stubby arms
    draw.line([(x - 112 * s, y - 190 * s), (x - 150 * s, y - 150 * s)], fill=body,
              width=int(20 * s))
    draw.line([(x + 112 * s, y - 190 * s), (x + 150 * s, y - 150 * s)], fill=body,
              width=int(20 * s))


def speech_bubble(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, *,
                  tail: str = "left", font_size: int = 32, max_width: float = 460,
                  fill=WHITE, ink=INK) -> None:
    font = sans(font_size)
    lines = wrap(text, font, max_width, draw)
    line_height = font.size * 1.3
    width = max(draw.textlength(line, font=font) for line in lines) + 46
    height = len(lines) * line_height + 34
    x, y = xy
    box = (x, y, x + width, y + height)
    draw.rounded_rectangle(box, radius=18, fill=fill)
    if tail == "left":
        draw.polygon([(x + 34, y + height - 2), (x + 16, y + height + 26), (x + 62, y + height - 2)],
                     fill=fill)
    else:
        draw.polygon([(x + width - 62, y + height - 2), (x + width - 16, y + height + 26),
                      (x + width - 34, y + height - 2)], fill=fill)
    for index, line in enumerate(lines):
        draw.text((x + 23, y + 17 + index * line_height), line, font=font, fill=ink)


# --------------------------------------------------------------------------
# scenery
# --------------------------------------------------------------------------

def skyline(draw: ImageDraw.ImageDraw, baseline: float, width: float, *, seed: int = 3,
            body=PANEL, lit=GOLD, lit_ratio: float = 0.5, windows: bool = True,
            x0: float = 0.0, scale: float = 1.0) -> list[tuple[float, float, float, float]]:
    """A blocky city. Returns the window rectangles that were drawn lit."""
    rng = np.random.default_rng(seed)
    lit_windows: list[tuple[float, float, float, float]] = []
    x = x0
    while x < x0 + width:
        w = float(rng.integers(90, 190)) * scale
        h = float(rng.integers(120, 420)) * scale
        top = baseline - h
        draw.rectangle((x, top, x + w, baseline), fill=body)
        if windows and w > 110 * scale:
            cols = max(2, int(w // (34 * scale)))
            rows = max(2, int(h // (46 * scale)))
            for col in range(cols):
                for row in range(rows):
                    wx = x + 14 * scale + col * (w - 24 * scale) / cols
                    wy = top + 22 * scale + row * (h - 40 * scale) / rows
                    on = rng.random() < lit_ratio
                    colour = lit if on else (16, 21, 46)
                    draw.rectangle((wx, wy, wx + 15 * scale, wy + 20 * scale), fill=colour)
                    if on:
                        lit_windows.append((wx, wy, wx + 15 * scale, wy + 20 * scale))
        x += w + float(rng.integers(10, 34)) * scale
    return lit_windows


def crane(draw: ImageDraw.ImageDraw, x: float, y: float, scale: float = 1.0, *,
          colour=GREY, load: bool = True) -> None:
    s = scale
    draw.line([(x, y), (x, y - 300 * s)], fill=colour, width=int(16 * s))
    draw.line([(x - 150 * s, y - 300 * s), (x + 190 * s, y - 300 * s)], fill=colour,
              width=int(14 * s))
    draw.line([(x - 150 * s, y - 300 * s), (x, y - 210 * s)], fill=colour, width=int(8 * s))
    draw.line([(x + 190 * s, y - 300 * s), (x, y - 210 * s)], fill=colour, width=int(8 * s))
    if load:
        draw.line([(x + 140 * s, y - 292 * s), (x + 140 * s, y - 140 * s)], fill=(196, 202, 224),
                  width=int(5 * s))
        draw.rounded_rectangle((x + 92 * s, y - 140 * s, x + 188 * s, y - 70 * s), radius=6 * s,
                               fill=AQUA)


def container_stack(draw: ImageDraw.ImageDraw, x: float, y: float, scale: float = 1.0,
                    *, rows: int = 3, colour_a=EMBER, colour_b=AQUA) -> None:
    s = scale
    for row in range(rows):
        for col in range(2 + (row % 2)):
            cx = x + col * 118 * s + (row % 2) * 20 * s
            cy = y - row * 56 * s
            colour = colour_a if (row + col) % 2 == 0 else colour_b
            draw.rounded_rectangle((cx, cy - 52 * s, cx + 108 * s, cy), radius=5 * s, fill=colour)
            draw.rectangle((cx + 8 * s, cy - 46 * s, cx + 20 * s, cy - 6 * s), fill=(0, 0, 0))


def slip_wall(draw: ImageDraw.ImageDraw, x: float, y: float, width: float, height: float, *,
              count: int = 90, seed: int = 17, flagged: int = 7) -> None:
    """A wall of small forms: the attrition layer, invisible one at a time."""
    rng = np.random.default_rng(seed)
    cols = 15
    rows = max(1, count // cols)
    cw = width / cols
    ch = height / rows
    flag_at = set(rng.choice(count, size=flagged, replace=False).tolist())
    for index in range(cols * rows):
        col, row = index % cols, index // cols
        px = x + col * cw + 4
        py = y + row * ch + 3
        draw.rounded_rectangle((px, py, px + cw - 9, py + ch - 7), radius=4, fill=PAPER)
        for line in range(3):
            lw = (cw - 26) * (0.9 - 0.22 * line)
            draw.line([(px + 8, py + 12 + line * 9), (px + 8 + lw, py + 12 + line * 9)],
                      fill=(196, 200, 214), width=2)
        if index in flag_at:
            draw.line([(px + 8, py + ch - 20), (px + cw - 20, py + 10)], fill=EMBER, width=3)
            draw.line([(px + cw - 20, py + ch - 20), (px + 8, py + 10)], fill=EMBER, width=3)


def dial(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, value: float, *,
         label: str = "") -> None:
    box = (cx - radius, cy - radius, cx + radius, cy + radius)
    draw.ellipse(box, fill=(16, 21, 46), outline=GREY, width=6)
    draw.arc(box, 140, 400, fill=GRASS, width=18)
    draw.arc(box, 330, 400, fill=EMBER, width=18)
    angle = math.radians(140 + 260 * clamp(value))
    draw.line([(cx, cy), (cx + (radius - 34) * math.cos(angle), cy + (radius - 34) * math.sin(angle))],
              fill=GOLD, width=10)
    draw.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=GOLD)
    if label:
        draw.text((cx, cy + radius + 22), label, font=sans(30), fill=MUTED, anchor="ma")


def clock_face(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, *,
               hour: float = 6.0, minute: float = 40.0, colour=WHITE) -> None:
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(9, 13, 32),
                 outline=colour, width=8)
    for tick in range(12):
        angle = math.radians(tick * 30 - 90)
        inner = radius - 26
        draw.line([(cx + inner * math.cos(angle), cy + inner * math.sin(angle)),
                   (cx + (radius - 10) * math.cos(angle), cy + (radius - 10) * math.sin(angle))],
                  fill=(96, 106, 140), width=4)
    a_h = math.radians((hour % 12) * 30 + minute * 0.5 - 90)
    a_m = math.radians(minute * 6 - 90)
    draw.line([(cx, cy), (cx + radius * 0.5 * math.cos(a_h), cy + radius * 0.5 * math.sin(a_h))],
              fill=GOLD, width=11)
    draw.line([(cx, cy), (cx + radius * 0.76 * math.cos(a_m), cy + radius * 0.76 * math.sin(a_m))],
              fill=AQUA, width=7)


def orb(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, *, t: float = 0.0,
        colour=GOLD, ring=True, core=(255, 236, 196)) -> None:
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=colour)
    draw.ellipse((cx - radius * 0.55, cy - radius * 0.55, cx + radius * 0.55, cy + radius * 0.55),
                 fill=core)
    if ring:
        for index, scale in enumerate((1.22, 1.42)):
            rr = radius * scale * (1.0 + 0.03 * pulse(t, 4.0 + index))
            draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=mix(colour, DEEP, 0.55),
                         width=8)


def beam(draw: ImageDraw.ImageDraw, start: tuple[float, float], end: tuple[float, float], *,
         colour=AQUA, width: int = 6, dashes: int = 9) -> None:
    sx, sy = start
    ex, ey = end
    for index in range(dashes):
        t0 = index / dashes
        t1 = t0 + 0.55 / dashes
        draw.line([(lerp(sx, ex, t0), lerp(sy, ey, t0)), (lerp(sx, ex, t1), lerp(sy, ey, t1))],
                  fill=colour, width=width)


def list_card(draw: ImageDraw.ImageDraw, x: float, y: float, width: float, height: float, *,
              rows: int, remaining: int, title: str = "REGISTER OF APPROVED SYSTEMS",
              highlight=GOLD) -> None:
    draw.rounded_rectangle((x, y, x + width, y + height), radius=14, fill=PAPER,
                           outline=(214, 210, 196), width=3)
    draw.text((x + 30, y + 24), title, font=sans(27, True), fill=(90, 84, 66))
    rule(draw, x + 30, y + 66, width - 60, color=(206, 200, 184), thickness=3)
    row_h = (height - 110) / rows
    for index in range(rows):
        ry = y + 92 + index * row_h
        kept = index < remaining
        colour = INK if kept else (176, 172, 160)
        draw.text((x + 40, ry), f"{index + 1:02d}", font=sans(int(row_h * 0.55)), fill=colour)
        draw.line([(x + 96, ry + row_h * 0.35), (x + width - 150, ry + row_h * 0.35)],
                  fill=(206, 202, 188), width=4)
        if kept:
            draw.line([(x + width - 108, ry + row_h * 0.30), (x + width - 92, ry + row_h * 0.48),
                       (x + width - 58, ry + row_h * 0.12)], fill=GRASS, width=6)
        else:
            draw.line([(x + 96, ry + row_h * 0.35), (x + width - 60, ry + row_h * 0.35)],
                      fill=EMBER, width=4)


def bar_chart(draw: ImageDraw.ImageDraw, x: float, y: float, width: float, height: float, *,
              values: list[tuple[str, float]], vmax: float | None = None,
              colour=GOLD, accent=AQUA, value_fmt: str = "{:.1f}") -> None:
    vmax = vmax or max(v for _, v in values)
    baseline = y + height
    draw.line([(x, baseline), (x + width, baseline)], fill=(90, 100, 136), width=3)
    step = width / len(values)
    bar_w = step * 0.56
    for index, (label, value) in enumerate(values):
        bx = x + index * step + (step - bar_w) / 2
        bh = (value / vmax) * (height - 60)
        top = baseline - bh
        draw.rounded_rectangle((bx, top, bx + bar_w, baseline), radius=6,
                               fill=colour if index < len(values) - 1 else accent)
        draw.text((bx + bar_w / 2, top - 34), value_fmt.format(value), font=sans(26, True),
                  fill=WHITE, anchor="ma")
        draw.text((bx + bar_w / 2, baseline + 14), label, font=sans(24), fill=MUTED, anchor="ma")


def timeline(draw: ImageDraw.ImageDraw, x: float, y: float, width: float, *,
             years: list[str], milestones: dict[int, tuple[str, int]] | None = None,
             accent=GOLD, ink=INK, muted=NAVY, label_font_size: int = 24) -> None:
    """A decade rail. ``milestones`` maps a year index to (label, level); the
    level stacks labels at three heights so neighbours never collide."""
    milestones = milestones or {}
    draw.rounded_rectangle((x, y, x + width, y + 9), radius=5, fill=(120, 132, 168))
    step = width / (len(years) - 1)
    levels = {0: 0.0, 1: 66.0, 2: 132.0}
    for index, year in enumerate(years):
        cx = x + index * step
        draw.ellipse((cx - 13, y - 7, cx + 13, y + 19), fill=accent)
        draw.text((cx, y + 40), year, font=sans(24, True), fill=muted, anchor="ma")
        if index in milestones:
            label, level = milestones[index]
            offset = levels.get(level, 0.0)
            top = y - 26 - offset
            draw.line([(cx, y - 7), (cx, top + 6)], fill=(150, 160, 190), width=3)
            lines = wrap(label, sans(label_font_size), step * 1.9, draw)
            for line_index, line in enumerate(lines):
                draw.text((cx, top - (len(lines) - 1 - line_index) * 27 - 20), line,
                          font=sans(label_font_size), fill=ink, anchor="ma")
