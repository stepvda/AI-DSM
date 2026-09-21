"""Build the GoFundMe cover: a 4:3 artwork that survives both of GoFundMe's crops.

GoFundMe renders the fundraiser's cover at two different aspects:

  * the fundraiser page header requests it at 16:9  (``/720x405/``)
  * the embed widget requests it at 4:3              (``/640x480/``)

Both are centre crops of whatever is uploaded, so a 16:9 original loses its
left and right edges in the widget — which is what cut the "A" off the AI-DSM
wordmark. A 4:3 original is the fix: the widget then shows it untouched, and the
16:9 header trims only the top and bottom.

That leaves one constraint, and this file is laid out to satisfy it: everything
that matters sits inside the central band the 16:9 crop keeps, y from 900/8
(112) to 900*7/8 (787).

The composition follows the brand rules for a cover: the stacked lockup, centred,
with the kicker above it and the programme facts below.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
ROOT = HERE.parent
OUT = HERE / "assets"
LOCKUP = ROOT / "brand" / "logo" / "aidsm-lockup-stacked-on-dark.png"

W, H = 1200, 900                      # 4:3
SAFE_TOP, SAFE_BOTTOM = H // 8, H * 7 // 8    # what the 16:9 crop keeps

BG_TOP = (11, 16, 38)                 # sampled from website og-image.jpg
BG_BOTTOM = (21, 26, 56)
GOLD = (242, 184, 75)                 # PALETTES["proposal"]["accent"]
AQUA = (143, 211, 208)                # accent2
SAND = (241, 215, 155)                # serif
WHITE = (255, 255, 255)

SANS_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
SANS = "/System/Library/Fonts/Supplemental/Arial.ttf"

KICKER = "AI-DSM PROGRAMME  \u00b7  BRUSSELS"
STATS = "90 traits  \u00b7  10 axes  \u00b7  59 established  \u00b7  416 sources  \u00b7  7 models profiled"


def gradient() -> Image.Image:
    im = Image.new("RGB", (W, H), BG_TOP)
    dr = ImageDraw.Draw(im)
    for y in range(H):
        t = y / (H - 1)
        dr.line([(0, y), (W, y)],
                fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)))
    return im


def constellation(im: Image.Image, seed: int = 11) -> None:
    """The faint node field the programme's covers carry."""
    import random
    rnd = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    pts = []
    for _ in range(120):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        r = rnd.choice([1, 2, 3, 4])
        dr.ellipse([x - r, y - r, x + r, y + r], fill=WHITE + (28,))
        pts.append((x, y))
    for i, (x1, y1) in enumerate(pts):
        for x2, y2 in pts[i + 1:i + 4]:
            if ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 < W * 0.10:
                dr.line([(x1, y1), (x2, y2)], fill=WHITE + (12,), width=1)
    im.paste(layer, (0, 0), layer)


def faint_decagon(im: Image.Image) -> None:
    """A large decagon outline behind the lockup, echoing the instrument motif."""
    import math
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    cx, cy, R = W / 2, 470, 300
    pts = [(cx + R * math.cos(math.pi / 2 - i * math.pi / 5),
            cy - R * math.sin(math.pi / 2 - i * math.pi / 5)) for i in range(10)]
    dr.polygon(pts, outline=AQUA + (46,))
    for p in pts:
        dr.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=AQUA + (70,))
    im.paste(layer, (0, 0), layer)


def tracked(dr, text, font, y, fill, tracking):
    width = sum(dr.textlength(c, font=font) + tracking for c in text) - tracking
    x = (W - width) / 2
    for ch in text:
        dr.text((x, y), ch, font=font, fill=fill)
        x += dr.textlength(ch, font=font) + tracking


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    im = gradient()
    constellation(im)
    faint_decagon(im)
    dr = ImageDraw.Draw(im, "RGBA")

    # kicker, then the rule under it
    tracked(dr, KICKER, ImageFont.truetype(SANS_BOLD, 27), 148, GOLD + (255,), 4.2)
    dr.rectangle([(W - 440) / 2, 194, (W + 440) / 2, 198], fill=GOLD + (255,))

    # the stacked lockup, centred
    lock = Image.open(LOCKUP).convert("RGBA")
    target_w = 640
    lock = lock.resize((target_w, round(lock.height * target_w / lock.width)), Image.LANCZOS)
    lx, ly = (W - lock.width) // 2, 232
    im.paste(lock, (lx, ly), lock)
    lock_bottom = ly + lock.height

    # programme facts
    f_stats = ImageFont.truetype(SANS, 25)
    width = dr.textlength(STATS, font=f_stats)
    dr.text(((W - width) / 2, 742), STATS, font=f_stats, fill=SAND + (235,))

    assert lock_bottom < 742, f"lockup overlaps the facts line ({lock_bottom})"
    assert 194 > SAFE_TOP and 742 + 30 <= SAFE_BOTTOM + 2, "content leaves the 16:9 safe band"

    cover = OUT / "gofundme-cover-1200x900.jpg"
    im.save(cover, quality=93, optimize=True)

    # what the widget will actually be served, for eyeballing
    im.resize((640, 480), Image.LANCZOS).save(OUT / "widget-640x480.jpg", quality=92)
    im.crop((0, SAFE_TOP, W, SAFE_BOTTOM)).resize((720, 405), Image.LANCZOS).save(
        OUT / "header-720x405.jpg", quality=92)

    for name in ("gofundme-cover-1200x900.jpg", "widget-640x480.jpg", "header-720x405.jpg"):
        p = OUT / name
        print(f"{name:32s} {Image.open(p).size} {p.stat().st_size / 1024:.0f}KB")
    print(f"safe band y {SAFE_TOP}–{SAFE_BOTTOM}; lockup sits {ly}–{lock_bottom}, facts at 742")
    return cover


if __name__ == "__main__":
    build()
