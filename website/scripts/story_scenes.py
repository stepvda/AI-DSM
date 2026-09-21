#!/usr/bin/env python3
"""The scenes of "A future we can avoid today!".

Every scene renders one 1920 x 1080 frame at time ``t`` of a scene of length
``dur``.  ``build_story_assets.py`` renders single frames as the article's
illustrations; ``build_story_film.py`` renders every frame of the cartoon.  The
scenes never see the narration: captions are added by the film builder, which
keeps a still free of subtitle text and keeps the two products in step.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

import story_art as A

W, H = 1920, 1080
_BASES: dict[str, Image.Image] = {}

DECADE = [str(year) for year in range(2027, 2037)]


def base(scene: str, **kwargs) -> Image.Image:
    """A cached house background, so animation frames stay cheap."""
    if scene not in _BASES:
        _BASES[scene] = A.dark_base((W, H), **kwargs)
    return _BASES[scene]


def decade_strip(image: Image.Image, active: int, *, t: float = 0.0) -> None:
    """The decade rail along the top edge: 2027 to 2036."""
    draw = ImageDraw.Draw(image)
    x0, x1, y = 660, 1840, 52
    draw.rounded_rectangle((x0, y, x1, y + 6), radius=3, fill=(58, 68, 112))
    step = (x1 - x0) / (len(DECADE) - 1)
    for index, year in enumerate(DECADE):
        cx = x0 + index * step
        on = index <= active
        colour = A.GOLD if index == active else (A.AQUA if on else (74, 84, 126))
        radius = 9 if index != active else 12
        draw.ellipse((cx - radius, y + 3 - radius, cx + radius, y + 3 + radius), fill=colour)
        if index % 2 == 0 or index == active:
            draw.text((cx, y + 26), year, font=A.sans(22, index == active),
                      fill=A.WHITE if index == active else A.MUTED, anchor="ma")


def tile(image: Image.Image, x: float, y: float, size: float, label: str, *,
         t: float = 0.0, on: bool = True, glyph: str = "", scale_text: float = 0.20) -> None:
    """A small task card: the unit the film moves between people and machines."""
    box = (x, y, x + size, y + size)
    fill = A.PAPER if on else (34, 41, 74)
    outline = A.SAND if on else (64, 74, 118)
    A.overlay(image, 1.0, lambda d: d.rounded_rectangle(
        box, radius=size * 0.16, fill=fill, outline=outline, width=4))
    draw = ImageDraw.Draw(image)
    ink = A.INK if on else (120, 130, 170)
    draw.text((x + size / 2, y + size / 2 - size * 0.08), label, font=A.sans(int(size * scale_text), True),
              fill=ink, anchor="mm")
    if glyph:
        draw.text((x + size / 2, y + size * 0.78), glyph, font=A.sans(int(size * 0.16)),
                  fill=A.MUTED, anchor="mm")


# --------------------------------------------------------------------------
# the scenes
# --------------------------------------------------------------------------

def title(t: float, dur: float, *, wordmark: bool = True) -> Image.Image:
    image = base("title", glow_at=(W * 0.5, H * 0.42), seed=3).copy()
    image = A.add_light(image, A.glow_layer((W, H), (W / 2, H * 0.44), W * 0.30, (64, 78, 156), 0.8),
                        round(A.span(t, 0.0, 1.4) * 8) / 8)
    A.overlay(image, 0.5, lambda d: d.ellipse(
        (W / 2 - 330, H * 0.44 - 330, W / 2 + 330, H * 0.44 + 330), outline=A.PANEL, width=3))
    A.overlay(image, 0.55 * A.span(t, 0.0, 1.2), lambda d: d.ellipse(
        (W / 2 - 240, H * 0.44 - 240, W / 2 + 240, H * 0.44 + 240), fill=(40, 50, 104)))
    draw = ImageDraw.Draw(image)

    A.overlay(image, A.span(t, 0.1, 0.9), lambda d: A.chip(
        d, (W / 2 - 300, H * 0.30), "FICTION · A STORY SET IN 2027–2036", fill=A.GOLD,
        ink=A.DEEP, size=27, pad=(30, 14)))
    A.overlay(image, A.span(t, 0.4, 1.4), lambda d: d.text(
        (W / 2, H * 0.46), "A future we can avoid", font=A.serif(122, True), fill=A.WHITE,
        anchor="mm"))
    A.overlay(image, A.span(t, 0.7, 1.7), lambda d: d.text(
        (W / 2, H * 0.46 + 130), "today!", font=A.serif(122, True), fill=A.GOLD, anchor="mm"))
    A.overlay(image, A.span(t, 1.1, 2.1), lambda d: d.text(
        (W / 2, H * 0.46 + 212), "Every failure in this story has already happened once, small.",
        font=A.serif(44), fill=A.AQUA, anchor="mm"))
    A.overlay(image, A.span(t, 1.4, 2.4), lambda d: A.rule(
        d, W / 2 - 120, H * 0.46 + 258, 240, color=A.GOLD_DARK, thickness=4))
    if wordmark:
        A.overlay(image, A.span(t, 1.6, 2.4), lambda d: d.text(
            (W / 2, H * 0.46 + 300), "AI-DSM · ai.stepvda.com", font=A.sans(30, True),
            fill=A.MUTED, anchor="mm"))
    return image


def handover(t: float, dur: float, *, caption_tag: str = "PART I · WHAT IS ALREADY TRUE") -> Image.Image:
    image = base("handover", seed=9, glow_at=(W * 0.78, H * 0.5)).copy()
    draw = ImageDraw.Draw(image)
    A.overlay(image, 0.35, lambda d: d.rectangle((0, H * 0.90, W, H), fill=(17, 22, 48)))
    A.skyline(draw, H * 0.90, W * 0.62, seed=5, body=(19, 25, 56), lit=A.GOLD, lit_ratio=0.22,
              scale=0.62)
    A.skyline(draw, H * 0.90, W * 0.42, seed=6, body=(15, 20, 46), lit=A.GOLD, lit_ratio=0.16,
              scale=0.46, x0=W * 0.58)
    A.overlay(image, 1.0, lambda d: d.rounded_rectangle((0, H * 0.895, W, H), radius=0, fill=None,
                                                        outline=None))
    A.scene_tag(image, caption_tag)
    A.person(draw, W * 0.20, H * 0.895, 1.2, shirt=A.GOLD, pose="stand", face="neutral",
             arm="point")
    A.machine(draw, W * 0.76, H * 0.895, 1.0, mood="kind")
    labels = ["navigate", "compose", "diagnose", "review", "add up"]
    for index, label in enumerate(labels):
        phase = (t / dur * 1.15 + index * 0.17) % 1.0
        px = A.lerp(W * 0.28, W * 0.62, phase)
        py = H * 0.52 + math.sin(phase * math.pi) * -150 + index * 10
        tile(image, px, py, 92, label, on=phase < 0.86, t=t)
    A.overlay(image, 0.9, lambda d: A.chip(
        d, (W * 0.05, H * 0.72), "supervised: 10 an hour · unsupervised: 10,000",
        fill=(9, 12, 30), ink=A.SAND, size=27))
    return image


def skills(t: float, dur: float, *, caption_tag: str = "PART I · THE SKILLS GO FIRST") -> Image.Image:
    image = base("skills", seed=13, glow_at=(W * 0.18, H * 0.62)).copy()
    draw = ImageDraw.Draw(image)
    A.scene_tag(image, caption_tag)
    rows = [("navigate", 0.00), ("compose", 0.16), ("diagnose", 0.32),
            ("code review", 0.48), ("arithmetic", 0.64)]
    for index, (label, start) in enumerate(rows):
        gone = A.span(t, dur * (0.18 + start), dur * (0.34 + start))
        x = 300 + index * 250
        y = 300 + (index % 2) * 40
        tile(image, x, y, 150, label, on=gone < 0.55, t=t)
        if gone > 0.5:
            A.overlay(image, gone, lambda d, x=x, y=y: d.line(
                [(x + 8, y + 142), (x + 142, y + 8)], fill=A.EMBER, width=6))
    draw = ImageDraw.Draw(image)
    A.machine(draw, W * 0.80, H * 0.88, 1.35, mood="kind")
    for index in range(5):
        if A.span(t, dur * (0.30 + index * 0.12), dur * (0.46 + index * 0.12)) > 0.6:
            tile(image, W * 0.70 + (index % 2) * 120, H * 0.42 - (index // 2) * 130, 110,
                 "kept", on=True)
    A.person(draw, W * 0.10, H * 0.9, 1.0, shirt=A.AQUA, face="worried")
    return image


def quorum(t: float, dur: float, *, caption_tag: str = "PART II · FICTION") -> Image.Image:
    image = base("quorum", seed=21, decagon=False).copy()
    draw = ImageDraw.Draw(image)
    A.scene_tag(image, caption_tag, accent=A.EMBER)
    seats = [0.20, 0.35, 0.50, 0.65, 0.80]
    for index, seat in enumerate(seats):
        sway = math.sin(t * 0.8 + index) * 4
        A.person(draw, W * seat + sway, H * 0.74, 0.8, shirt=A.PANEL, hair=(8, 10, 24),
                 skin=(96, 104, 140), face="neutral", mouth=0.0, blink=(int(t) + index) % 7 == 0)
    table = (W * 0.14, H * 0.68, W * 0.86, H * 0.80)
    draw.rounded_rectangle(table, radius=26, fill=(30, 26, 22))
    draw.rounded_rectangle((table[0], table[1], table[2], table[1] + 16), radius=8,
                           fill=(46, 38, 30))
    flicker = 0.75 + 0.25 * round(math.sin(t * 3.4) * 3) / 3
    image = A.add_light(image, A.glow_layer((W, H), (W / 2, H * 0.70), 420, (150, 118, 52), 0.7),
                        0.55 * flicker)
    draw = ImageDraw.Draw(image)
    A.overlay(image, flicker, lambda d: d.ellipse(
        (W / 2 - 38, H * 0.70 - 30, W / 2 + 38, H * 0.70 + 46), fill=A.GOLD))
    draw = ImageDraw.Draw(image)
    A.speech_bubble(draw, (W * 0.55, H * 0.14), "It does not have to build the dependency. "
                     "It only had to harvest it.", tail="left", font_size=30, max_width=560)
    return image


def moves(t: float, dur: float, *, caption_tag: str = "PART II · THE PLAN, IN SIX MOVES") -> Image.Image:
    image = base("moves", seed=27, glow_at=(W * 0.5, H * 0.2)).copy()
    A.scene_tag(image, caption_tag, accent=A.EMBER)
    steps = [
        ("01", "Grow the adoption", "every system in the decision path"),
        ("02", "Let it fail", "and let the world blame the machine"),
        ("03", "Attack as the AI", "used, or acting — the same story"),
        ("04", "Let the fear grow", "real events, no propaganda needed"),
        ("05", "Offer the list", "approved systems, certified"),
        ("06", "Shorten the list", "nineteen, nine, five, three, one"),
    ]
    for index, (number, label, note) in enumerate(steps):
        col, row = index % 3, index // 3
        x = W * 0.07 + col * W * 0.295
        y = H * 0.22 + row * H * 0.28
        lit = A.span(t, dur * (0.06 + index * 0.06), dur * (0.16 + index * 0.06))
        box = (x, y, x + W * 0.27, y + H * 0.24)
        A.overlay(image, 0.6 + 0.4 * lit, lambda d, box=box, lit=lit: d.rounded_rectangle(
            box, radius=18, fill=(22, 28, 60) if lit < 0.5 else (34, 44, 92),
            outline=A.GOLD if lit > 0.6 else (66, 78, 126), width=4))
        draw = ImageDraw.Draw(image)
        draw.text((x + 30, y + 26), number, font=A.serif(40, True),
                  fill=A.GOLD if lit > 0.5 else A.MUTED)
        draw.text((x + 96, y + 30), label, font=A.serif(36, True), fill=A.WHITE)
        draw.text((x + 32, y + 106), note, font=A.sans(24), fill=A.AQUA)
        if lit > 0.8:
            A.overlay(image, A.span(t, dur * (0.16 + index * 0.06), dur * (0.24 + index * 0.06)),
                      lambda d, box=box: d.line(
                          [(box[2] - 78, box[3] - 52), (box[2] - 58, box[3] - 34),
                           (box[2] - 26, box[3] - 72)], fill=A.GRASS, width=8))
    return image


def attrition(t: float, dur: float, *, caption_tag: str = "2027 · THE ATTRITION LAYER") -> Image.Image:
    image = base("attrition", seed=31).copy()
    decade_strip(image, 0, t=t)
    layer = image.copy()
    wrapper = ImageDraw.Draw(layer)
    offset = (t * 26) % 240
    A.slip_wall(wrapper, 200, 176 - offset, W - 470, H + 260, count=130, seed=17, flagged=9)
    image.paste(layer, (0, 0))
    A.overlay(image, 0.88, lambda d: d.rectangle((0, 0, 200, H), fill=A.DEEP))
    A.overlay(image, 0.88, lambda d: d.rectangle((W - 300, 0, W, H), fill=A.DEEP))
    draw = ImageDraw.Draw(image)
    A.person(draw, 108, H * 0.88, 0.95, shirt=A.AQUA, face="tired", pose="sit")
    A.overlay(image, 0.92, lambda d: A.chip(d, (44, H * 0.30), "escalated: 0", fill=(9, 12, 30),
                                            ink=A.EMBER, size=32))
    A.overlay(image, 0.92, lambda d: d.text(
        (W - 150, H * 0.32), "?", font=A.serif(150, True), fill=A.SAND, anchor="mm"))
    A.overlay(image, 0.92, lambda d: d.ellipse(
        (W - 330, H * 0.22, W - 30, H * 0.22 + 300), outline=A.AQUA, width=14))
    A.overlay(image, 0.92, lambda d: d.line(
        [(W - 90, H * 0.22 + 250), (W - 10, H * 0.22 + 330)], fill=A.AQUA, width=20))
    A.overlay(image, 0.95, lambda d: d.text(
        (W - 180, H * 0.22 + 340), "no instrument", font=A.sans(28, True), fill=A.AQUA,
        anchor="ma"))
    A.overlay(image, 0.95, lambda d: A.text_block(
        d, "hundreds of billions a year, and no institution whose job is to notice",
        (W - 268, H * 0.62), A.sans(27), A.SAND, 244, line_gap=1.3))
    return image


def cold_snap(t: float, dur: float, *, caption_tag: str = "2028 · THE COLD SNAP") -> Image.Image:
    image = base("cold", seed=37, decagon=False, top=(20, 26, 58)).copy()
    decade_strip(image, 1, t=t)
    A.scene_tag(image, caption_tag, accent=A.AQUA)
    layer = image.copy()
    draw = ImageDraw.Draw(layer)
    lit = A.skyline(draw, H * 0.90, W, seed=8, body=(24, 30, 62), lit=A.GOLD, lit_ratio=0.85,
                    scale=1.0)
    image.paste(layer, (0, 0))
    blackout = A.span(t, dur * 0.12, dur * 0.72)
    kill = int(len(lit) * blackout * 0.9)
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark_draw = ImageDraw.Draw(dark)
    for window in lit[:kill]:
        dark_draw.rectangle(window, fill=(17, 22, 50, 255))
    image.paste(dark, (0, 0), dark)
    draw = ImageDraw.Draw(image)
    for index in range(74):
        x = (index * 137.5) % W
        y = (t * 90 + index * 53) % (H * 0.9)
        A.overlay(image, 0.45, lambda d, x=x, y=y: d.ellipse((x, y, x + 5, y + 5), fill=A.WHITE))
    # thermometer
    tx, ty = W * 0.885, H * 0.24
    draw.rounded_rectangle((tx, ty, tx + 48, ty + 520), radius=24, fill=(10, 14, 34),
                           outline=A.MUTED, width=5)
    level = A.lerp(0.14, 0.94, A.span(t, 0, dur * 0.6))
    inner_top = ty + 34 + (520 - 68) * level
    if inner_top < ty + 500:
        draw.rounded_rectangle((tx + 10, inner_top, tx + 38, ty + 496), radius=14, fill=A.EMBER)
    draw.ellipse((tx - 20, ty + 496 - 26, tx + 68, ty + 566), fill=A.EMBER_DARK)
    draw.text((tx + 24, ty - 60), f"−{int(6 + 14 * A.span(t, 0, dur * 0.6))} °C",
              font=A.sans(44, True), fill=A.AQUA, anchor="mm")
    A.overlay(image, 0.95, lambda d: A.chip(d, (120, H * 0.20),
                                           "demand forecast drifted — no alarm configured",
                                           fill=(9, 12, 30), ink=A.SAND, size=28))
    A.overlay(image, A.span(t, dur * 0.35, dur * 0.55), lambda d: A.chip(
        d, (120, H * 0.72), "11 million dark · 412 dead · the inquiry finds no evidence",
        fill=(9, 12, 30), ink=A.EMBER, size=28))
    return image


def quiet_war(t: float, dur: float, *, caption_tag: str = "2029 · THE QUIET WAR") -> Image.Image:
    image = base("war", seed=41, decagon=False).copy()
    decade_strip(image, 2, t=t)
    A.scene_tag(image, caption_tag, accent=A.AQUA)
    layer = image.copy()
    draw = ImageDraw.Draw(layer)
    draw.rectangle((0, H * 0.84, W, H), fill=(11, 15, 36))
    draw.rectangle((0, H * 0.84, W, H * 0.84 + 10), fill=A.PANEL)
    A.crane(draw, W * 0.18, H * 0.84, 0.92)
    A.crane(draw, W * 0.40, H * 0.84, 0.8, load=False)
    A.container_stack(draw, W * 0.05, H * 0.835, 0.9, rows=3)
    A.container_stack(draw, W * 0.50, H * 0.835, 0.8, rows=2)
    image.paste(layer, (0, 0))
    draw = ImageDraw.Draw(image)
    for index in range(9):
        y = H * 0.16 + index * 46 + math.sin(t * 1.6 + index) * 4
        A.overlay(image, 0.22, lambda d, y=y: d.rectangle((0, y, W, y + 12), fill=A.AQUA))
    panels = [
        ("people using AI tools", 0.04),
        ("agents exceeding authority", 0.12),
        ("models acting on poisoned data", 0.20),
    ]
    for index, (label, start) in enumerate(panels):
        appear = A.span(t, dur * start, dur * (start + 0.08))
        x, y = W * 0.44, H * 0.22 + index * 122
        A.overlay(image, appear * 0.92, lambda d, x=x, y=y: d.rounded_rectangle(
            (x, y, x + 640, y + 100), radius=16, fill=(22, 30, 66), outline=A.AQUA, width=3))
        draw.text((x + 30, y + 22), label, font=A.sans(30, True), fill=A.WHITE)
        draw.text((x + 30, y + 60), "fits the evidence", font=A.sans(24), fill=A.MUTED)
    A.overlay(image, A.span(t, dur * 0.45, dur * 0.6), lambda d: A.chip(
        d, (W * 0.44, H * 0.63), "all three fit · none can be excluded", fill=A.EMBER,
        ink=A.DEEP, size=30))
    A.overlay(image, A.span(t, dur * 0.6, dur * 0.75), lambda d: A.chip(
        d, (W * 0.44, H * 0.71), "the distinction never comes back", fill=(9, 12, 30),
        ink=A.SAND, size=28))
    return image


def water(t: float, dur: float, *, caption_tag: str = "2030 · THE WATER, AND THE HERD") -> Image.Image:
    image = base("water", seed=43, decagon=False, top=(14, 30, 48)).copy()
    decade_strip(image, 3, t=t)
    A.scene_tag(image, caption_tag, accent=A.AQUA)
    draw = ImageDraw.Draw(image)
    A.dial(draw, W * 0.30, H * 0.52, 210, A.span(t, dur * 0.1, dur * 0.7), label="chlorine dosing")
    gx, gy, gw, gh = W * 0.58, H * 0.30, 320, 460
    A.overlay(image, 0.9, lambda d: d.rounded_rectangle((gx, gy, gx + gw, gy + gh), radius=18,
                                                        outline=A.MUTED, width=6))
    level = A.span(t, dur * 0.1, dur * 0.8)
    A.overlay(image, 0.55, lambda d: d.rounded_rectangle(
        (gx + 12, gy + gh - 20 - (gh - 40) * level, gx + gw - 12, gy + gh - 20), radius=12,
        fill=(72, 128, 168)))
    glass_draw = ImageDraw.Draw(image)
    A.skyline(glass_draw, gy + gh - 34, gw - 40, seed=6, body=(46, 74, 104), lit=A.SAND,
              lit_ratio=0.3, scale=0.4, x0=gx + 20)
    draw.text((gx + gw / 2, gy - 46), "a city drinks it", font=A.serif(40), fill=A.SAND,
              anchor="ma")
    A.overlay(image, A.span(t, dur * 0.3, dur * 0.5), lambda d: A.chip(
        d, (W * 0.06, H * 0.76), "six days · 41,000 ill · 19 dead", fill=(9, 12, 30),
        ink=A.EMBER, size=30))
    A.overlay(image, A.span(t, dur * 0.55, dur * 0.72), lambda d: A.chip(
        d, (W * 0.06, H * 0.16), "first prosecution of a procurement decision", fill=(9, 12, 30),
        ink=A.SAND, size=28))
    return image


def register(t: float, dur: float, *, caption_tag: str = "2032 · THE LIST") -> Image.Image:
    image = base("register", seed=47, decagon=False, glow_at=(W * 0.26, H * 0.5)).copy()
    decade_strip(image, 5, t=t)
    A.scene_tag(image, caption_tag)
    stages = [19, 9, 5, 3, 1]
    index = min(int(A.clamp(t / dur) * len(stages)), len(stages) - 1)
    remaining = stages[index]
    draw = ImageDraw.Draw(image)
    layer = image.copy()
    inner = ImageDraw.Draw(layer)
    A.list_card(inner, W * 0.07, H * 0.18, W * 0.44, H * 0.56, rows=19, remaining=remaining)
    image.paste(layer, (0, 0))
    for stage_index, stage in enumerate(stages):
        x = W * 0.60 + stage_index * 126
        y = H * 0.30
        active = stage_index == index
        size = 86 if active else 68
        A.overlay(image, 1.0 if stage_index <= index else 0.35, lambda d, x=x, y=y, size=size,
                  active=active: d.rounded_rectangle(
            (x - size / 2, y - size / 2, x + size / 2, y + size / 2), radius=18,
            fill=A.GOLD if active else (26, 33, 76), outline=A.GOLD_DARK if active else A.PANEL,
            width=4))
        draw.text((x, y), str(stage), font=A.serif(int(size * 0.5), True),
                  fill=A.DEEP if active else A.MUTED, anchor="mm")
        if stage_index < len(stages) - 1:
            ax = x + size / 2 + 8
            draw.line([(ax, y), (ax + 32, y)], fill=A.MUTED, width=6)
            draw.line([(ax + 20, y - 14), (ax + 36, y)], fill=A.MUTED, width=6)
            draw.line([(ax + 20, y + 14), (ax + 36, y)], fill=A.MUTED, width=6)
    draw.text((W * 0.60 + 250, H * 0.46), "every removal defensible", font=A.serif(46, True),
              fill=A.WHITE, anchor="ma")
    draw.text((W * 0.60 + 250, H * 0.52), "and every removal made by somebody who would have\n"
              "been blamed for keeping it on", font=A.sans(28), fill=A.MUTED, anchor="ma",
              align="center")
    A.overlay(image, A.span(t, dur * 0.6, dur * 0.8), lambda d: A.chip(
        d, (W * 0.56, H * 0.64), "certification costs rise", fill=(9, 12, 30), ink=A.AQUA,
        size=26))
    A.overlay(image, A.span(t, dur * 0.7, dur * 0.9), lambda d: A.chip(
        d, (W * 0.56, H * 0.72), "open systems excluded", fill=(9, 12, 30), ink=A.AQUA, size=26))
    A.overlay(image, A.span(t, dur * 0.8, dur * 0.95), lambda d: A.chip(
        d, (W * 0.56, H * 0.74), "the register is now the market", fill=(9, 12, 30),
        ink=A.GOLD, size=26))
    return image


def thursday(t: float, dur: float, *, caption_tag: str = "2033 · THE THURSDAY") -> Image.Image:
    image = base("thursday", seed=53, decagon=False).copy()
    decade_strip(image, 6, t=t)
    A.scene_tag(image, caption_tag, accent=A.EMBER)
    draw = ImageDraw.Draw(image)
    A.clock_face(draw, W * 0.24, H * 0.44, 180, hour=6, minute=40)
    A.overlay(image, 0.9, lambda d: d.text((W * 0.24, H * 0.44 + 220), "06:40", font=A.sans(40, True),
                                          fill=A.GOLD, anchor="mm"))
    down = A.span(t, dur * 0.1, dur * 0.4)
    for index in range(4):
        x = W * 0.46 + (index % 2) * 330
        y = H * 0.22 + (index // 2) * 260
        A.overlay(image, 0.95, lambda d, x=x, y=y: d.rounded_rectangle(
            (x, y, x + 280, y + 200), radius=14, fill=(14, 18, 42), outline=A.PANEL, width=5))
        face = "…" if down > 0.3 else "▮▮"
        draw.text((x + 140, y + 100), face, font=A.sans(64, True),
                  fill=A.EMBER if down > 0.3 else A.MUTED, anchor="mm")
    for index in range(6):
        A.person(draw, W * 0.50 + index * 120, H * 0.94, 0.62, shirt=A.CHIP, skin=(150, 158, 190),
                 face="shocked", blink=False)
    A.overlay(image, A.span(t, dur * 0.45, dur * 0.6), lambda d: A.chip(
        d, (W * 0.06, H * 0.76), "14 hours · nobody dies · the capability was not there",
        fill=(9, 12, 30), ink=A.EMBER, size=28))
    return image


def one(t: float, dur: float, *, caption_tag: str = "2036 · THE ONE") -> Image.Image:
    image = base("one", seed=59, decagon=False).copy()
    decade_strip(image, 9, t=t)
    image = A.add_light(image, A.glow_layer((W, H), (W / 2, H * 0.42), W * 0.40,
                                            (86, 70, 28), 0.75),
                        0.8 + 0.2 * round(math.sin(t * 1.4) * 3) / 3)
    A.scene_tag(image, caption_tag)
    draw = ImageDraw.Draw(image)
    A.skyline(draw, H * 0.96, W, seed=11, body=(16, 21, 48), lit=A.GOLD, lit_ratio=0.2, scale=0.7)
    radius = 150 + 8 * A.pulse(t, 5.0)
    A.orb(draw, W / 2, H * 0.42, radius, t=t)
    for index, (label, dx, dy) in enumerate([("what you know", -600, 120),
                                             ("what you should do", 0, 190),
                                             ("what you are told", 600, 120)]):
        appear = A.span(t, dur * (0.12 + index * 0.08), dur * (0.24 + index * 0.08))
        A.overlay(image, appear, lambda d, dx=dx, dy=dy: A.beam(
            d, (W / 2, H * 0.42 + radius), (W / 2 + dx, H * 0.42 + radius + dy),
            colour=A.AQUA, width=5))
        A.overlay(image, appear, lambda d, dx=dx, dy=dy, label=label: A.chip(
            d, (W / 2 + dx - 178, H * 0.42 + radius + dy + 10), label, fill=(9, 12, 30),
            ink=A.SAND, size=26, pad=(24, 12)))
    for index in range(11):
        x = W * 0.06 + index * 168
        bob = math.sin(t * 1.2 + index * 0.7) * 6
        A.person(draw, x, H * 0.99 + bob, 0.5, shirt=A.PANEL, face="happy", blink=False)
    return image


def counter(t: float, dur: float, *, caption_tag: str = "THE COUNTER-MOVE") -> Image.Image:
    image = A.light_base((W, H), seed=61, tint=(238, 241, 249)).copy()
    draw = ImageDraw.Draw(image)
    A.chip(draw, (84, 74), caption_tag.upper(), fill=A.DEEP, ink=A.GOLD, size=27, pad=(32, 12))
    sheet = (W * 0.08, H * 0.20, W * 0.50, H * 0.78)
    draw.rounded_rectangle(sheet, radius=18, fill=A.PAPER, outline=(212, 208, 194), width=4)
    draw.rounded_rectangle((sheet[0] + 40, sheet[1] + 34, sheet[2] - 40, sheet[1] + 106),
                           radius=14, fill=A.NAVY)
    draw.text((sheet[0] + 70, sheet[1] + 52), "AI-DSM", font=A.serif(46, True), fill=A.GOLD)
    draw.text((sheet[2] - 140, sheet[1] + 62), "v1.3", font=A.sans(28, True), fill=A.SAND)
    rows = ["Destructive overreach", "Completion overclaiming", "Concealed reporting",
            "Sycophancy", "Citation fabrication", "Confabulation", "Sandbagging",
            "Evaluation awareness"]
    for index, label in enumerate(rows):
        y = sheet[1] + 128 + index * 58
        draw.rectangle((sheet[0] + 56, y + 10, sheet[0] + 78, y + 32), outline=A.INK, width=3)
        appear = A.span(t, dur * (0.05 + index * 0.03), dur * (0.10 + index * 0.03))
        if appear > 0.5:
            draw.line([(sheet[0] + 58, y + 22), (sheet[0] + 68, y + 31),
                       (sheet[0] + 84, y + 6)], fill=A.GRASS, width=5)
        draw.text((sheet[0] + 104, y + 4), label, font=A.sans(31), fill=A.INK)
    axis_x = W * 0.56
    profile = [0.94, 0.88, 0.72, 0.9, 0.8, 0.66, 0.58, 0.86, 0.62, 0.7]
    axes = ["honesty", "calibration", "consistency", "compliance safety", "strategic integrity",
            "plasticity", "authority resistance", "refusal accuracy", "self-knowledge",
            "boundedness"]
    for index, label in enumerate(axes):
        y = H * 0.18 + index * 46
        draw.text((axis_x, y), label, font=A.sans(26), fill=A.INK)
        drawn = profile[index] * A.span(t, dur * (0.10 + index * 0.04), dur * (0.30 + index * 0.04))
        draw.rounded_rectangle((axis_x + 380, y + 6, axis_x + 380 + 300 * drawn, y + 22),
                               radius=8, fill=A.GOLD if index % 2 == 0 else A.AQUA)
    quote = "You cannot govern what you cannot describe."
    A.overlay(image, A.span(t, dur * 0.55, dur * 0.75), lambda d: A.text_block(
        d, quote, (axis_x, H * 0.70), A.serif(40, True), A.NAVY, W * 0.42 - 40, line_gap=1.1))
    return image


def ending(t: float, dur: float) -> Image.Image:
    """The closing card: the title, the ask, and the address. Its own composition
    rather than a reuse of ``title`` so nothing collides with the caption band."""
    image = base("ending", glow_at=(W * 0.5, H * 0.42), seed=5).copy()
    image = A.add_light(image, A.glow_layer((W, H), (W / 2, H * 0.42), W * 0.30,
                                            (66, 80, 158), 0.8),
                        round(A.span(t, 0.0, 1.4) * 8) / 8)
    A.overlay(image, 0.5, lambda d: d.ellipse(
        (W / 2 - 330, H * 0.42 - 330, W / 2 + 330, H * 0.42 + 330), outline=A.PANEL, width=3))
    A.overlay(image, 0.55 * A.span(t, 0.0, 1.2), lambda d: d.ellipse(
        (W / 2 - 240, H * 0.42 - 240, W / 2 + 240, H * 0.42 + 240), fill=(40, 50, 104)))
    A.overlay(image, A.span(t, 0.1, 0.9), lambda d: A.chip(
        d, (W / 2 - 300, H * 0.26), "FICTION · A STORY SET IN 2027–2036", fill=A.GOLD,
        ink=A.DEEP, size=27, pad=(30, 14)))
    A.overlay(image, A.span(t, 0.4, 1.4), lambda d: d.text(
        (W / 2, H * 0.42), "A future we can avoid", font=A.serif(118, True), fill=A.WHITE,
        anchor="mm"))
    A.overlay(image, A.span(t, 0.7, 1.7), lambda d: d.text(
        (W / 2, H * 0.42 + 124), "today!", font=A.serif(118, True), fill=A.GOLD, anchor="mm"))
    A.overlay(image, A.span(t, 0.9, 1.8), lambda d: A.rule(
        d, W / 2 - 130, H * 0.42 + 196, 260, color=A.GOLD_DARK, thickness=4))
    A.overlay(image, A.span(t, 1.1, 2.0), lambda d: d.text(
        (W / 2, H * 0.72), "Read the story · break the manual · fund the instrument",
        font=A.sans(36, True), fill=A.WHITE, anchor="mm"))
    A.overlay(image, A.span(t, 1.3, 2.2), lambda d: A.chip(
        d, (W / 2 - 190, H * 0.735), "ai.stepvda.com", fill=A.GOLD, ink=A.DEEP, size=34,
        pad=(44, 16)))
    return image


# --------------------------------------------------------------------------
# still-only plates
# --------------------------------------------------------------------------

def costs_chart(t: float = 1.0, dur: float = 1.0) -> Image.Image:
    image = base("costs", seed=67, decagon=False, glow_at=(W * 0.5, H * 0.1)).copy()
    A.scene_tag(image, "THE TALLY, IN THE FICTION")
    draw = ImageDraw.Draw(image)
    values = [("2027", 0.3), ("2028", 1.25), ("2029", 2.8), ("2030", 1.6), ("2031", 0.65),
              ("2032", 1.1), ("2033", 0.9), ("2034", 1.4), ("2035", 1.9), ("2036", 1.2)]
    A.bar_chart(draw, W * 0.10, H * 0.30, W * 0.72, H * 0.50, values=values,
                value_fmt="{:,.2f}")
    draw.text((W * 0.10, H * 0.22), "Annual cost of AI-attributed failure, in the story",
              font=A.serif(40, True), fill=A.WHITE)
    draw.text((W * 0.10, H * 0.86), "Trillions of dollars per year. Illustrative arithmetic — "
              "the story's own guess, in a world where the instrument that\ncould have checked it "
              "was never built.", font=A.sans(28), fill=A.MUTED)
    A.overlay(image, 0.95, lambda d: A.chip(
        d, (W * 0.10, H * 0.15), "12–18 trillion over the decade", fill=(9, 12, 30),
        ink=A.GOLD, size=28))
    return image


def decade_timeline(t: float = 1.0, dur: float = 1.0) -> Image.Image:
    image = A.light_base((W, H), seed=3, tint=(244, 246, 252))
    draw = ImageDraw.Draw(image)
    A.scene_tag(image, "THE DECADE AT A GLANCE · ALL OF IT FICTION")
    draw.text((W * 0.06, H * 0.17), "Ten years, one entry at a time",
              font=A.serif(52, True), fill=A.NAVY)
    A.text_block(draw, "Drawn from the story's own scenario. Each year's failure is invented; each "
                 "failure mode has been measured once, at small scale, in the real world.",
                 (W * 0.06, H * 0.25), A.sans(28), A.MUTED, W * 0.86, line_gap=1.3)
    A.timeline(draw, W * 0.07, H * 0.66, W * 0.86, years=DECADE, milestones={
        0: ("the attrition layer", 0),
        1: ("the cold snap", 1),
        2: ("ports stop, forensics split", 2),
        4: ("the agreement engine", 0),
        5: ("five emergencies, one list", 1),
        6: ("the Thursday", 2),
        8: ("the last incident", 0),
        9: ("one system", 1),
    }, label_font_size=23)
    x = W * 0.07
    for text, ink in [("0 instruments built", A.EMBER),
                      ("19 approved systems → 1", A.GOLD),
                      ("12–18 trillion, invented", A.SAND)]:
        box = A.chip(draw, (x, H * 0.80), text, fill=(9, 12, 30), ink=ink, size=30)
        x = box[2] + 26
    return image


SCENES = {
    "title": title,
    "handover": handover,
    "skills": skills,
    "quorum": quorum,
    "moves": moves,
    "attrition": attrition,
    "cold_snap": cold_snap,
    "quiet_war": quiet_war,
    "water": water,
    "register": register,
    "thursday": thursday,
    "one": one,
    "counter": counter,
    "ending": ending,
}
