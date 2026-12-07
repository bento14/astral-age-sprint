#!/usr/bin/env python3
"""Astral Age Sprint — procedural generator for a 60s vertical pilot.

Renders 8 distinct 1080x1920 shots with PIL/numpy (nebula skies, chrome
geometry, glowing sigils, a hooded traveller in shots 1 and 8), assembles
them with ffmpeg (slow zoom + crossfades), and synthesises an original
synth-pad soundtrack with ffmpeg aevalsrc. Everything is original and
procedural: no downloaded media, no borrowed art/music.

Outputs (in the work dir): shot-0.png .. shot-7.png, audio.wav (via ffmpeg),
video.mp4 (60s, 1080x1920, H.264 + AAC).
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
SHOT_SECS = 8.0          # each shot clip length; crossfades overlap them
FADE = 0.5               # crossfade seconds between shots
N_SHOTS = 8
OUT = os.path.dirname(os.path.abspath(__file__))

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


# ---------------------------------------------------------------- helpers
def blank_sky():
    return np.zeros((H, W, 3), dtype=np.float32)


def to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def paint_cloud(arr, cx, cy, sigma, color, peak=1.0):
    """Soft radial colour blob (airbrushed nebula cloud)."""
    yy, xx = np.mgrid[0:H, 0:W]
    g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * sigma * sigma)))
    for c in range(3):
        arr[:, :, c] += g * color[c] * peak
    return arr


def paint_gradient(arr, top, bottom):
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top = np.array(top, dtype=np.float32)[None, None, :]
    bottom = np.array(bottom, dtype=np.float32)[None, None, :]
    arr[:, :, :] += top * (1 - t) + bottom * t
    return arr


def paint_stars(img, seed, count=420, max_r=2.2):
    rng = random.Random(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(count):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * 0.92)
        b = rng.uniform(90, 255)
        r = rng.uniform(0.6, max_r)
        tint = rng.choice([(255, 255, 255), (200, 220, 255), (255, 230, 200),
                           (255, 200, 230)])
        col = tuple(int(v * b / 255) for v in tint) + (255,)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r > 1.7 and rng.random() < 0.5:  # sparkle cross on bright stars
            L = r * 4
            d.line([x - L, y, x + L, y], fill=col[:3] + (140,), width=1)
            d.line([x, y - L, x, y + L], fill=col[:3] + (140,), width=1)
    return img


def make_glow(size, draw_fn, blur=18):
    """Draw on a transparent layer, blur it, return (glow, sharp) pair."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return layer.filter(ImageFilter.GaussianBlur(blur)), layer


def sigil_ring(img, cx, cy, r, color, width=10, ticks=48, runes=True, seed=7):
    """Glowing concentric ring with tick marks and rune dots."""
    rng = random.Random(seed)

    def draw(d):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (255,),
                  width=width)
        d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
                  outline=color + (200,), width=max(3, width // 3))
        for i in range(ticks):
            a = 2 * math.pi * i / ticks
            long_tick = i % 6 == 0
            r1 = r + 8
            r2 = r + (42 if long_tick else 20)
            d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                    cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
                   fill=color + (230,), width=5 if long_tick else 3)
        if runes:
            for i in range(12):
                a = 2 * math.pi * i / 12 + 0.26
                rr = r * 0.89
                x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
                s = rng.uniform(10, 18)
                d.line([x - s, y, x + s, y], fill=color + (255,), width=4)
                d.line([x, y - s, x, y + s], fill=color + (255,), width=4)

    glow, sharp = make_glow(img.size, draw, blur=22)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    return img


def ridge(img, y_base, jag, color=(8, 6, 18, 255), seed=3):
    """Dark jagged mountain ridge silhouette along the bottom."""
    rng = random.Random(seed)
    pts = [(0, H)]
    x = 0
    while x < W:
        pts.append((x, y_base - rng.uniform(0, jag)))
        x += rng.uniform(60, 170)
    pts.append((W, y_base - rng.uniform(0, jag)))
    pts.append((W, H))
    d = ImageDraw.Draw(img)
    d.polygon(pts, fill=color)
    return img


def traveller(img, cx, ground_y, scale=1.0, rim=(150, 200, 255, 255),
              cloak=(14, 10, 30, 255)):
    """Hooded traveller silhouette with rim light and a glowing staff orb."""
    s = scale
    # cloak body: wide flared robe
    body = [(cx - 52 * s, ground_y),
            (cx - 46 * s, ground_y - 300 * s),
            (cx - 30 * s, ground_y - 430 * s),
            (cx + 30 * s, ground_y - 430 * s),
            (cx + 46 * s, ground_y - 300 * s),
            (cx + 52 * s, ground_y)]
    # hood: rounded cap above shoulders
    hood = [(cx - 34 * s, ground_y - 420 * s),
            (cx - 40 * s, ground_y - 500 * s),
            (cx - 18 * s, ground_y - 545 * s),
            (cx + 18 * s, ground_y - 545 * s),
            (cx + 40 * s, ground_y - 500 * s),
            (cx + 34 * s, ground_y - 420 * s)]
    d = ImageDraw.Draw(img)
    # rim light: same shapes shifted a few px toward the light, then cover
    shift = 5 * s
    d.polygon([(x + shift, y) for x, y in body], fill=rim)
    d.polygon([(x + shift, y) for x, y in hood], fill=rim)
    d.polygon(body, fill=cloak)
    d.polygon(hood, fill=cloak)
    # face shadow: dark hollow inside the hood
    d.ellipse([cx - 20 * s, ground_y - 520 * s, cx + 20 * s, ground_y - 470 * s],
              fill=(2, 2, 8, 255))
    # two faint star-eyes
    d.ellipse([cx - 10 * s, ground_y - 505 * s, cx - 4 * s, ground_y - 499 * s],
              fill=(190, 220, 255, 255))
    d.ellipse([cx + 4 * s, ground_y - 505 * s, cx + 10 * s, ground_y - 499 * s],
              fill=(190, 220, 255, 255))
    # staff with glowing orb
    staff_x = cx + 62 * s
    d.line([staff_x, ground_y - 20 * s, staff_x, ground_y - 470 * s],
           fill=(60, 50, 90, 255), width=int(7 * s))
    orb_c = (staff_x, ground_y - 490 * s)
    glow, sharp = make_glow(img.size, lambda dd: dd.ellipse(
        [orb_c[0] - 26 * s, orb_c[1] - 26 * s, orb_c[0] + 26 * s,
         orb_c[1] + 26 * s], fill=(140, 220, 255, 255)), blur=26)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    d = ImageDraw.Draw(img)
    d.ellipse([orb_c[0] - 14 * s, orb_c[1] - 14 * s, orb_c[0] + 14 * s,
               orb_c[1] + 14 * s], fill=(230, 250, 255, 255))
    return img


def chrome_sphere(img, cx, cy, r):
    """Polished chrome orb: bright offset highlight, dark belly, coloured rim."""
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - cx) / r
    dy = (yy - cy) / r
    dist = np.sqrt(dx * dx + dy * dy)
    mask = dist <= 1.0
    # base: vertical falloff light->dark, plus highlight blob upper-left
    shade = 0.92 - 0.75 * np.clip(dy * 0.5 + 0.5, 0, 1)
    hx, hy = cx - r * 0.42, cy - r * 0.48
    hl = np.exp(-(((xx - hx) ** 2 + (yy - hy) ** 2) / (2 * (r * 0.34) ** 2)))
    shade = np.clip(shade + hl * 0.9, 0, 1)
    # faint nebula tint reflected on the lower half
    tint = np.zeros((H, W, 3), dtype=np.float32)
    tint[:, :, 0] = 90 + 90 * np.clip(dy, 0, 1)      # magenta low
    tint[:, :, 1] = 60
    tint[:, :, 2] = 200 - 60 * np.clip(dy, 0, 1)     # blue high
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        rgb[:, :, c] = 235 * shade + tint[:, :, c] * (1 - shade) * 0.45
    # rim light on the upper-left edge
    rim = np.exp(-((dist - 0.97) ** 2) / (2 * 0.02 ** 2)) * np.clip(
        -(dx + dy) * 0.5 + 0.4, 0, 1)
    rgb[:, :, 0] += rim * 120
    rgb[:, :, 1] += rim * 160
    rgb[:, :, 2] += rim * 200
    orb = to_image(rgb)
    m = Image.fromarray((mask * 255).astype(np.uint8), "L")
    img.paste(orb, (0, 0), m)
    return img


def tracked_title(img, text, cx, y, size, color, tracking=26):
    """Letter-spaced title with a soft glow, drawn centred at (cx, y)."""
    font = ImageFont.truetype(FONT_BOLD, size)
    widths = [font.getlength(ch) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = cx - total / 2

    def draw(d):
        xx = x
        for ch, wch in zip(text, widths):
            d.text((xx, y), ch, font=font, fill=color + (255,))
            xx += wch + tracking

    glow, sharp = make_glow(img.size, draw, blur=14)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    return img


# ------------------------------------------------------------------- shots
def shot_ridge_traveller():
    """1 — Traveller on a ridge under a ringed planet; title card."""
    arr = blank_sky()
    paint_gradient(arr, (24, 8, 52), (70, 14, 60))
    paint_cloud(arr, 240, 380, 320, (150, 40, 160), 0.85)
    paint_cloud(arr, 850, 700, 380, (40, 90, 190), 0.8)
    paint_cloud(arr, 540, 1500, 420, (190, 70, 40), 0.55)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=11, count=520)
    d = ImageDraw.Draw(img)
    # ringed planet, upper right
    px, py, pr = 800, 330, 150
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(235, 190, 220, 255))
    d.ellipse([px - pr * 0.55, py - pr * 0.62, px + pr * 0.1, py - pr * 0.1],
              fill=(255, 235, 245, 255))
    d.ellipse([px - pr * 1.9, py - pr * 0.28, px + pr * 1.9, py + pr * 0.28],
              outline=(255, 200, 140, 220), width=14)
    d.ellipse([px - pr * 1.55, py - pr * 0.2, px + pr * 1.55, py + pr * 0.2],
              outline=(255, 220, 170, 160), width=7)
    # distant glowing sigil in the sky
    img = sigil_ring(img, 250, 850, 110, (120, 220, 255), width=7, ticks=24,
                     runes=False, seed=5)
    ridge(img, 1560, 190, seed=4)
    ridge(img, 1700, 130, color=(5, 4, 14, 255), seed=9)
    img = traveller(img, 540, 1700, scale=1.15, rim=(255, 190, 150, 255))
    tracked_title(img, "ASTRAL AGE", 540, 1180, 92, (255, 226, 160))
    return img


def shot_monolith():
    """2 — Chrome monolith with a floating sigil ring."""
    arr = blank_sky()
    paint_gradient(arr, (6, 26, 44), (30, 8, 52))
    paint_cloud(arr, 540, 500, 420, (30, 120, 170), 0.8)
    paint_cloud(arr, 180, 1300, 360, (150, 50, 170), 0.6)
    paint_cloud(arr, 950, 1500, 300, (40, 170, 150), 0.5)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=21, count=430)
    # chrome monolith: tall slab, bright left edge, dark right
    d = ImageDraw.Draw(img)
    x0, x1, y0, y1 = 420, 660, 420, 1560
    grad = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.float32)
    t = np.linspace(0, 1, x1 - x0)[None, :]
    base = 60 + 190 * (1 - t) ** 1.6
    grad[:, :, 0] = base * 0.85 + 40 * t
    grad[:, :, 1] = base * 0.95 + 50 * t
    grad[:, :, 2] = base + 70 * t
    slab = to_image(grad).convert("RGBA")
    img.paste(slab, (x0, y0))
    d.line([x0, y0, x0, y1], fill=(220, 245, 255, 255), width=8)
    d.line([x1, y0, x1, y1], fill=(20, 16, 40, 255), width=6)
    d.line([x0, y0, x1, y0], fill=(200, 230, 255, 255), width=6)
    img = sigil_ring(img, 540, 300, 130, (255, 170, 220), width=8, ticks=36,
                     seed=8)
    ridge(img, 1620, 150, seed=12)
    # ground glow reflection under the monolith
    glow, _ = make_glow(img.size, lambda dd: dd.ellipse(
        [380, 1520, 700, 1620], fill=(120, 200, 255, 130)), blur=30)
    img.alpha_composite(glow)
    return img


def shot_sigil_gate():
    """3 — Giant glowing sigil gate / portal ring."""
    arr = blank_sky()
    paint_gradient(arr, (52, 10, 40), (20, 10, 70))
    paint_cloud(arr, 540, 900, 520, (200, 70, 130), 0.9)
    paint_cloud(arr, 200, 300, 320, (90, 40, 180), 0.7)
    paint_cloud(arr, 900, 1600, 380, (220, 120, 40), 0.55)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=31, count=380)
    # light rays fanning from the gate centre
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 540, 940
    for i in range(24):
        a = 2 * math.pi * i / 24
        d.line([cx, cy, cx + 900 * math.cos(a), cy + 900 * math.sin(a)],
               fill=(255, 150, 200, 26), width=10)
    img = sigil_ring(img, cx, cy, 380, (255, 190, 120), width=16, ticks=72,
                     seed=13)
    img = sigil_ring(img, cx, cy, 300, (140, 220, 255), width=6, ticks=48,
                     runes=False, seed=14)
    # bright portal heart
    glow, sharp = make_glow(img.size, lambda dd: dd.ellipse(
        [cx - 150, cy - 150, cx + 150, cy + 150],
        fill=(255, 240, 210, 255)), blur=60)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    ridge(img, 1680, 120, seed=15)
    return img


def shot_crystals():
    """4 — Field of glowing crystals under a teal nebula."""
    arr = blank_sky()
    paint_gradient(arr, (8, 30, 54), (50, 10, 66))
    paint_cloud(arr, 300, 420, 360, (40, 160, 190), 0.85)
    paint_cloud(arr, 850, 800, 380, (170, 60, 190), 0.7)
    paint_cloud(arr, 540, 1600, 420, (30, 90, 140), 0.5)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=41, count=460)

    def crystal(cx, base_y, h, wdt, col):
        pts = [(cx - wdt, base_y), (cx - wdt * 0.55, base_y - h * 0.82),
               (cx, base_y - h), (cx + wdt * 0.55, base_y - h * 0.82),
               (cx + wdt, base_y)]
        glow, sharp = make_glow(img.size, lambda dd: dd.polygon(
            pts, fill=col + (255,)), blur=24)
        img.alpha_composite(glow)
        img.alpha_composite(sharp)
        d = ImageDraw.Draw(img)
        d.polygon(pts, fill=col + (255,))
        # bright facet
        d.polygon([(cx - wdt * 0.55, base_y - h * 0.82), (cx, base_y - h),
                   (cx, base_y - h * 0.25)], fill=(255, 255, 255, 200))

    crystal(250, 1620, 520, 120, (90, 220, 255))
    crystal(540, 1660, 700, 150, (255, 120, 220))
    crystal(830, 1620, 560, 125, (140, 255, 210))
    crystal(120, 1700, 300, 80, (180, 160, 255))
    crystal(960, 1700, 320, 85, (255, 200, 120))
    ridge(img, 1720, 90, color=(6, 8, 20, 255), seed=16)
    return img


def shot_chrome_sphere():
    """5 — Giant chrome sphere with orbiting rings and floating shards."""
    arr = blank_sky()
    paint_gradient(arr, (30, 8, 60), (10, 20, 50))
    paint_cloud(arr, 540, 500, 460, (170, 60, 170), 0.85)
    paint_cloud(arr, 150, 1400, 360, (40, 120, 200), 0.6)
    paint_cloud(arr, 950, 1500, 360, (220, 100, 60), 0.5)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=51, count=480)
    d = ImageDraw.Draw(img)
    # orbit rings around the sphere
    for ry, rw, col in [(760, 12, (255, 200, 140, 200)),
                        (1180, 8, (140, 220, 255, 180))]:
        d.ellipse([540 - 430, ry - 90, 540 + 430, ry + 90],
                  outline=col, width=rw)
    img = chrome_sphere(img, 540, 960, 330)
    # floating chrome shards
    rng = random.Random(52)
    for _ in range(9):
        x = rng.uniform(80, 1000)
        y = rng.uniform(300, 1650)
        s = rng.uniform(18, 55)
        a = rng.uniform(0, math.pi)
        pts = [(x + s * math.cos(a), y + s * math.sin(a)),
               (x + s * math.cos(a + 2.1), y + s * math.sin(a + 2.1)),
               (x + s * math.cos(a + 4.2), y + s * math.sin(a + 4.2))]
        d.polygon(pts, fill=(200, 220, 255, 220),
                  outline=(255, 255, 255, 255))
    ridge(img, 1700, 110, seed=17)
    return img


def shot_light_bridge():
    """6 — A bridge of light across a starry chasm, sigil markers."""
    arr = blank_sky()
    paint_gradient(arr, (12, 10, 56), (64, 16, 60))
    paint_cloud(arr, 540, 400, 420, (120, 60, 200), 0.8)
    paint_cloud(arr, 200, 1500, 400, (200, 80, 60), 0.55)
    paint_cloud(arr, 900, 1200, 340, (40, 150, 190), 0.6)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=61, count=500)
    d = ImageDraw.Draw(img, "RGBA")
    # bridge: glowing diagonal band of light segments, near to far
    for i in range(9):
        t = i / 8
        y = 1560 - t * 900
        wdt = 300 - t * 180
        x0, x1 = 540 - wdt / 2, 540 + wdt / 2
        d.polygon([(x0, y), (x1, y), (x1 + 26, y + 34), (x0 + 26, y + 34)],
                  fill=(255, 210, 140, 220))
        d.polygon([(x0, y), (x1, y), (x1 + 26, y + 34), (x0 + 26, y + 34)],
                  outline=(255, 240, 200, 255))
    glow, _ = make_glow(img.size, lambda dd: dd.polygon(
        [(240, 1560), (840, 1560), (660, 660), (420, 660)],
        fill=(255, 190, 110, 90)), blur=40)
    img.alpha_composite(glow)
    img = sigil_ring(img, 540, 620, 120, (150, 230, 255), width=7, ticks=32,
                     seed=18)
    img = sigil_ring(img, 540, 1560, 90, (255, 200, 140), width=6, ticks=24,
                     runes=False, seed=19)
    ridge(img, 1750, 100, color=(6, 5, 18, 255), seed=20)
    return img


def shot_vortex():
    """7 — Nebula vortex: a spiral galaxy swirling to a bright core."""
    arr = blank_sky()
    paint_gradient(arr, (10, 6, 44), (60, 12, 58))
    paint_cloud(arr, 540, 900, 560, (140, 50, 180), 0.9)
    paint_cloud(arr, 200, 500, 320, (40, 100, 200), 0.6)
    paint_cloud(arr, 900, 1400, 340, (200, 80, 120), 0.55)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=71, count=420)
    rng = random.Random(72)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 540, 900
    # spiral arms: glowing dots along a logarithmic spiral
    for arm in range(3):
        off = arm * 2 * math.pi / 3
        for k in range(240):
            t = k / 240
            a = off + t * 5.2
            r = 60 + t * 620
            x = cx + r * math.cos(a)
            y = cy + r * math.sin(a) * 0.62
            if not (0 <= x < W and 0 <= y < H):
                continue
            s = 7 * (1 - t) + 1.5
            col = [(255, 170, 220), (150, 220, 255), (255, 220, 150)][arm]
            alpha = int(230 * (1 - t * 0.7))
            d.ellipse([x - s, y - s, x + s, y + s], fill=col + (alpha,))
    # bright core
    glow, sharp = make_glow(img.size, lambda dd: dd.ellipse(
        [cx - 130, cy - 130, cx + 130, cy + 130],
        fill=(255, 245, 225, 255)), blur=70)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    ridge(img, 1740, 90, color=(5, 4, 16, 255), seed=21)
    return img


def shot_sunrise_traveller():
    """8 — Traveller returns, facing a rising portal sun on the horizon."""
    arr = blank_sky()
    paint_gradient(arr, (58, 14, 66), (120, 40, 30))
    paint_cloud(arr, 540, 700, 480, (230, 120, 60), 0.95)
    paint_cloud(arr, 200, 300, 340, (150, 50, 190), 0.7)
    paint_cloud(arr, 900, 400, 320, (60, 120, 220), 0.6)
    img = to_image(arr).convert("RGBA")
    img = paint_stars(img, seed=81, count=380)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 540, 1180
    # sun rays
    for i in range(28):
        a = math.pi + 2 * math.pi * i / 28  # fan upward
        if math.sin(a) > -0.05:
            continue
        d.line([cx, cy, cx + 1000 * math.cos(a), cy + 1000 * math.sin(a)],
               fill=(255, 190, 110, 30), width=12)
    # rising portal sun
    glow, sharp = make_glow(img.size, lambda dd: dd.ellipse(
        [cx - 260, cy - 260, cx + 260, cy + 260],
        fill=(255, 225, 170, 255)), blur=80)
    img.alpha_composite(glow)
    img.alpha_composite(sharp)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - 200, cy - 200, cx + 200, cy + 200],
              fill=(255, 240, 205, 255))
    img = sigil_ring(img, cx, cy, 300, (255, 200, 130), width=10, ticks=60,
                     seed=22)
    ridge(img, 1560, 170, seed=23)
    ridge(img, 1700, 120, color=(5, 4, 14, 255), seed=24)
    img = traveller(img, 540, 1700, scale=1.15, rim=(255, 210, 140, 255))
    return img


class Shot:
    """One of the 8 shots: a name and the painter that renders its frame."""

    def __init__(self, name, painter):
        self.name = name
        self.painter = painter

    def render(self, index):
        img = self.painter()
        path = os.path.join(OUT, f"shot-{index}.png")
        img.convert("RGB").save(path)
        print(f"shot {index} ({self.name}): {path}", flush=True)
        return path


SHOT_REGISTRY = {
    0: Shot("ridge traveller + title", shot_ridge_traveller),
    1: Shot("chrome monolith", shot_monolith),
    2: Shot("sigil gate", shot_sigil_gate),
    3: Shot("crystal field", shot_crystals),
    4: Shot("chrome sphere", shot_chrome_sphere),
    5: Shot("light bridge", shot_light_bridge),
    6: Shot("nebula vortex", shot_vortex),
    7: Shot("sunrise traveller", shot_sunrise_traveller),
}


# ------------------------------------------------------------------- audio
def chord_expr(notes):
    """One chord as a sum of detuned sine partials (saw-ish pad)."""
    terms = []
    for f in notes:
        terms.append(f"0.22*sin(2*PI*{f}*t)+0.11*sin(2*PI*{f}*2*t)"
                     f"+0.05*sin(2*PI*{f}*3*t)")
    return "+".join(terms)


CHORDS = [  # Am9, Fmaj7, Cmaj7, Gadd9 — one per 15 seconds
    [110.00, 164.81, 246.94, 261.63],
    [87.31, 110.00, 130.81, 164.81],
    [130.81, 196.00, 246.94, 329.63],
    [98.00, 146.83, 220.00, 246.94],
]


def audio_filter():
    parts = []
    for i, notes in enumerate(CHORDS):
        lo, hi = i * 15, (i + 1) * 15
        cond = f"if(between(t,{lo},{hi}),{chord_expr(notes)},0)"
        parts.append(cond)
    pad = "+".join(parts)
    drone = "0.14*sin(2*PI*55*t)+0.07*sin(2*PI*110*t)"
    lfo = "(0.72+0.28*sin(2*PI*0.07*t))"
    expr = f"({pad})*{lfo}+{drone}"
    return (f"aevalsrc='{expr}':s=44100:d=60,"
            "aecho=0.8:0.7:55|130:0.7|0.45,volume=0.55,aresample=44100")


# ------------------------------------------------------------------- build
def run(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def render_shots():
    return [SHOT_REGISTRY[i].render(i) for i in range(N_SHOTS)]


def video_inputs():
    """One looped-image input per shot, each 8 seconds at 30 fps."""
    args = []
    for i in range(N_SHOTS):
        args += ["-loop", "1", "-framerate", str(FPS), "-t", str(SHOT_SECS),
                 "-i", os.path.join(OUT, f"shot-{i}.png")]
    return args


def video_filtergraph():
    """Slow zoom per shot, 0.5 s crossfades, fade in/out at the ends."""
    filters = []
    for i in range(N_SHOTS):
        filters.append(
            f"[{i}:v]zoompan=z='min(zoom+0.0004,1.10)':x='iw/2-(iw/zoom/2)'"
            f":y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
            f"format=yuv420p,settb=AVTB[v{i}]")
    cur = "v0"
    for k in range(1, N_SHOTS):
        off = k * (SHOT_SECS - FADE)
        filters.append(
            f"[{cur}][v{k}]xfade=transition=fade:duration={FADE}"
            f":offset={off:.2f}[x{k}]")
        cur = f"x{k}"
    filters.append(f"[{cur}]fade=t=in:st=0:d=0.6,fade=t=out:st=59:d=1,"
                   "format=yuv420p[vout]")
    return ";".join(filters)


def assemble_video():
    out = os.path.join(OUT, "video.mp4")
    graph = video_filtergraph() + ";" + audio_filter() + "[aout]"
    cmd = (["ffmpeg", "-y"] + video_inputs() +
           ["-filter_complex", graph,
            "-map", "[vout]", "-map", "[aout]",
            "-t", "60", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    run(cmd)
    print("video:", out, flush=True)


def main():
    render_shots()
    assemble_video()


if __name__ == "__main__":
    main()
