#!/usr/bin/env python3
"""Astral Age — an original 48-second vertical pilot, drawn and scored by code.

Every pixel and every sample is generated here: nebula skies, chrome
geometry, glowing sigils, a hooded traveller and its chrome tetra companion,
plus a slow synth-pad score. No stock, no borrowed art, music or characters.

Usage: python3 make_video.py [output.mp4]
Requires Pillow, numpy and ffmpeg on PATH.
"""
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280            # output frame
CW, CH = 864, 1536          # scene canvas (camera crops inside it)
FPS = 20
SCENE_SEC = 6
SCENES = 8
DURATION = SCENE_SEC * SCENES

# 80s New Age palette: deep indigo, magenta nebula, cyan chrome, gold sigils
INK = (8, 6, 32)
VIOLET = (58, 28, 110)
MAGENTA = (196, 52, 150)
PINK = (255, 128, 196)
CYAN = (96, 224, 255)
TEAL = (40, 200, 190)
GOLD = (255, 205, 92)
CREAM = (255, 240, 214)
CHROME_HI = (235, 248, 255)
CHROME_MID = (150, 190, 220)
CHROME_LO = (52, 78, 120)


def font(size, bold=True):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for name in names:
        if os.path.exists(name):
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def sky(top, mid, bottom):
    """Vertical airbrushed gradient."""
    img = Image.new("RGB", (CW, CH))
    px = np.zeros((CH, CW, 3), dtype=np.uint8)
    for y in range(CH):
        t = y / CH
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bottom, (t - 0.5) * 2)
        px[y, :, :] = c
    return Image.fromarray(px)


def nebula(img, seed, colours, blobs=46):
    """Soft coloured gas clouds, screen-blended by hand."""
    rng = random.Random(seed)
    layer = Image.new("RGB", (CW, CH), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(blobs):
        x, y = rng.uniform(-100, CW + 100), rng.uniform(-60, CH * 0.85)
        r = rng.uniform(70, 330)
        c = rng.choice(colours)
        d.ellipse([x - r, y - r * 0.55, x + r, y + r * 0.55],
                  fill=tuple(int(v * rng.uniform(0.25, 0.6)) for v in c))
    layer = layer.filter(ImageFilter.GaussianBlur(70))
    return Image.fromarray(np.clip(
        np.asarray(img).astype(int) + np.asarray(layer).astype(int), 0, 255
    ).astype(np.uint8))


def stars(d, seed, n=420, ymax=CH):
    rng = random.Random(seed)
    for _ in range(n):
        x, y = rng.uniform(0, CW), rng.uniform(0, ymax)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        c = rng.choice([CREAM, CYAN, PINK, (255, 255, 255)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        if r == 3:  # sparkle cross on the brightest
            d.line([x - 9, y, x + 9, y], fill=c, width=1)
            d.line([x, y - 9, x, y + 9], fill=c, width=1)


def glow_dot(img, x, y, r, colour, strength=0.85):
    layer = Image.new("RGB", (CW, CH), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([x - r, y - r, x + r, y + r],
              fill=tuple(int(v * strength) for v in colour))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.7))
    return Image.fromarray(np.clip(
        np.asarray(img).astype(int) + np.asarray(layer).astype(int), 0, 255
    ).astype(np.uint8))


def planet(d, cx, cy, r, base, band, ring=True):
    """Banded gas giant with a chrome-lit limb and optional ring."""
    for i in range(r, 0, -4):
        t = i / r
        shade = lerp(band, base, t)
        # offset each disc toward the light so the limb falls into shadow
        d.ellipse([cx - i + (r - i) * 0.35, cy - i, cx + i + (r - i) * 0.35, cy + i],
                  fill=shade)
    rng = random.Random(int(cx + cy))
    for _ in range(9):  # horizontal cloud bands clipped roughly to the disc
        yy = cy + rng.uniform(-0.75, 0.75) * r
        half = math.sqrt(max(0.0, r * r - (yy - cy) ** 2)) * 0.92
        d.line([cx - half, yy, cx + half, yy + rng.uniform(-6, 6)],
               fill=lerp(band, CREAM, 0.35), width=rng.randint(3, 9))
    if ring:
        for k, wdt in enumerate((16, 8, 4)):
            rr = r * (1.55 + k * 0.22)
            d.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30],
                  start=8, end=172, fill=lerp(GOLD, PINK, k / 3), width=wdt)
            d.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30],
                  start=188, end=352, fill=lerp(CYAN, CREAM, k / 3), width=wdt)


def chrome_pyramid(d, cx, base_y, w, h, flip=False):
    """Faceted chrome pyramid: bright left face, dark right, neon edge."""
    apex = (cx, base_y - h)
    left = (cx - w / 2, base_y)
    right = (cx + w / 2, base_y)
    mid = (cx + w * 0.08, base_y)
    d.polygon([apex, left, mid], fill=CHROME_HI)
    d.polygon([apex, mid, right], fill=CHROME_LO)
    d.polygon([apex, left, (cx - w * 0.18, base_y - h * 0.34)],
              fill=lerp(CHROME_HI, PINK, 0.45))
    d.line([apex, left], fill=CYAN, width=3)
    d.line([apex, right], fill=MAGENTA, width=3)
    d.line([left, right], fill=GOLD, width=2)


def crystal(d, cx, base_y, w, h, colour):
    tip = (cx, base_y - h)
    d.polygon([tip, (cx - w / 2, base_y), (cx, base_y)], fill=lerp(colour, CREAM, 0.45))
    d.polygon([tip, (cx, base_y), (cx + w / 2, base_y)], fill=lerp(colour, INK, 0.35))
    d.line([tip, (cx, base_y)], fill=CREAM, width=2)


def sigil(d, cx, cy, r, rot, colour=GOLD, width=4):
    """Rotating spell circle: rings, star polygon, geometric glyph ticks."""
    for rr, wdt in ((r, width), (r * 0.82, 2), (r * 0.58, 3)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=colour, width=wdt)
    pts = []
    for i in range(7):  # heptagram
        a = rot + i * 4 * math.pi / 7
        pts.append((cx + r * 0.82 * math.cos(a), cy + r * 0.82 * math.sin(a)))
    d.line(pts + [pts[0]], fill=colour, width=3, joint="curve")
    for i in range(24):  # glyph ticks between the outer rings
        a = -rot * 0.6 + i * math.pi / 12
        r1, r2 = r * 0.88, r * (0.97 if i % 3 else 0.92)
        d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
               fill=lerp(colour, CREAM, 0.4), width=3)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=CREAM)


def traveller(d, x, y, s, staff_tilt=0.0, cloak=(38, 30, 88), rim=CYAN):
    """The hooded traveller: layered cloak, void face, crystal staff.

    (x, y) is the ground point under the cloak; s is overall height in px.
    """
    bob = 0
    # flowing cloak, wider at the hem, swept to one side
    cloak_pts = [
        (x - 0.30 * s, y), (x - 0.24 * s, y - 0.52 * s),
        (x - 0.13 * s, y - 0.80 * s), (x, y - 0.94 * s),
        (x + 0.14 * s, y - 0.80 * s), (x + 0.22 * s, y - 0.50 * s),
        (x + 0.38 * s, y - 0.04 * s), (x + 0.16 * s, y),
        (x - 0.05 * s, y - 0.03 * s),
    ]
    d.polygon(cloak_pts, fill=cloak)
    # inner robe panel and gold trim
    d.polygon([(x - 0.10 * s, y), (x - 0.06 * s, y - 0.55 * s),
               (x + 0.05 * s, y - 0.55 * s), (x + 0.12 * s, y)],
              fill=lerp(cloak, MAGENTA, 0.45))
    d.line([(x - 0.30 * s, y), (x - 0.24 * s, y - 0.52 * s),
            (x - 0.13 * s, y - 0.80 * s)], fill=rim, width=max(2, int(s * 0.012)))
    d.line([(x - 0.28 * s, y - 0.02 * s), (x + 0.36 * s, y - 0.05 * s)],
            fill=GOLD, width=max(2, int(s * 0.014)))
    # diagonal sash with a small round clasp
    d.line([(x - 0.13 * s, y - 0.62 * s), (x + 0.13 * s, y - 0.50 * s)],
            fill=lerp(GOLD, MAGENTA, 0.35), width=max(3, int(s * 0.022)))
    d.ellipse([x - s * 0.028, y - 0.585 * s, x + s * 0.028, y - 0.53 * s],
              fill=GOLD, outline=CREAM, width=2)
    # hood: outer shell, dark face void, two star eyes
    hx, hy, hr = x, y - 0.86 * s, 0.155 * s
    d.pieslice([hx - hr, hy - hr, hx + hr, hy + hr * 1.25], 180, 360, fill=cloak)
    d.polygon([(hx - hr, hy), (hx + hr, hy), (hx + hr * 0.72, hy + hr * 1.5),
               (hx - hr * 0.72, hy + hr * 1.5)], fill=cloak)
    d.ellipse([hx - hr * 0.62, hy - hr * 0.72, hx + hr * 0.62, hy + hr * 0.85],
              fill=(6, 4, 24))
    for ex in (-0.28, 0.28):
        d.ellipse([hx + ex * hr - s * 0.016, hy - s * 0.02,
                   hx + ex * hr + s * 0.016, hy + s * 0.012], fill=CYAN)
    d.arc([hx - hr, hy - hr, hx + hr, hy + hr * 1.25], 190, 350,
          fill=rim, width=max(2, int(s * 0.012)))
    # staff with levitating crystal, tilted by staff_tilt radians
    sx = x + 0.38 * s
    top_x = sx + math.sin(staff_tilt) * 0.95 * s
    top_y = y - math.cos(staff_tilt) * 0.95 * s
    d.line([sx, y, top_x, top_y], fill=lerp(GOLD, INK, 0.25),
           width=max(3, int(s * 0.02)))
    crystal(d, top_x, top_y + 0.08 * s, 0.10 * s, 0.19 * s, CYAN)
    # sleeve reaching to the staff
    d.line([(x + 0.12 * s, y - 0.66 * s), (sx + (top_x - sx) * 0.35,
            y - 0.35 * s)], fill=cloak, width=max(4, int(s * 0.07)))
    return top_x, top_y - 0.14 * s


def tetra(d, x, y, r, rot):
    """Chrome tetrahedron companion with a glowing eye."""
    pts = [(x + r * math.cos(rot + i * 2 * math.pi / 3),
            y + r * math.sin(rot + i * 2 * math.pi / 3)) for i in range(3)]
    d.polygon(pts, fill=CHROME_MID)
    d.polygon([pts[0], pts[1], (x, y)], fill=CHROME_HI)
    d.polygon([pts[1], pts[2], (x, y)], fill=CHROME_LO)
    d.line(pts + [pts[0]], fill=CYAN, width=3, joint="curve")
    d.ellipse([x - r * 0.16, y - r * 0.16, x + r * 0.16, y + r * 0.16], fill=PINK)
    d.ellipse([x - r * 0.06, y - r * 0.06, x + r * 0.06, y + r * 0.06], fill=CREAM)


def ridge(d, base_y, colour, seed, amp=70):
    rng = random.Random(seed)
    pts = [(0, CH)]
    x = 0
    while x < CW:
        pts.append((x, base_y + rng.uniform(-amp, amp)))
        x += rng.uniform(60, 150)
    pts += [(CW, base_y), (CW, CH)]
    d.polygon(pts, fill=colour)
    d.line(pts[1:-1], fill=lerp(colour, CYAN, 0.55), width=3)


def title_card(d, main, sub, y):
    f1, f2 = font(82), font(34, bold=False)
    for text, f, yy, c in ((main, f1, y, CREAM), (sub, f2, y + 118, CYAN)):
        box = d.textbbox((0, 0), text, font=f)
        d.text(((CW - (box[2] - box[0])) / 2, yy), text, font=f, fill=c,
               stroke_width=2, stroke_fill=INK)


# ---------------------------------------------------------------- scenes
def scene_bg(i):
    if i == 0:      # opening: traveller on a crystal ridge, ringed planet
        img = nebula(sky(INK, VIOLET, (24, 10, 54)), 11, [MAGENTA, VIOLET, TEAL])
        d = ImageDraw.Draw(img); stars(d, 12)
        planet(d, 600, 430, 230, (96, 52, 150), PINK)
        planet(d, 150, 250, 62, (40, 120, 140), CYAN, ring=False)
        ridge(d, 1180, (26, 18, 64), 13)
        ridge(d, 1330, (16, 12, 44), 14)
        for cx, h in ((90, 260), (170, 170), (740, 300), (800, 190)):
            crystal(d, cx, 1420, 90, h, TEAL)
        return img
    if i == 1:      # chrome geometry gate over a nebula sea
        img = nebula(sky((10, 8, 44), (44, 20, 96), (70, 16, 80)), 21,
                     [MAGENTA, CYAN, VIOLET])
        d = ImageDraw.Draw(img); stars(d, 22)
        planet(d, 430, 360, 150, (60, 90, 170), CYAN)
        chrome_pyramid(d, 200, 1080, 420, 560)
        chrome_pyramid(d, 660, 1080, 420, 560)
        chrome_pyramid(d, 430, 900, 300, 380)
        ridge(d, 1120, (20, 14, 52), 23, amp=36)
        for k in range(7):  # reflection streaks on the sea
            yy = 1180 + k * 46
            d.line([80 + k * 30, yy, CW - 80 - k * 30, yy],
                   fill=lerp(MAGENTA, CYAN, k / 7), width=3)
        return img
    if i == 2:      # casting: giant sigil behind the traveller
        img = nebula(sky(INK, (40, 16, 88), (16, 8, 44)), 31, [VIOLET, MAGENTA])
        d = ImageDraw.Draw(img); stars(d, 32)
        planet(d, 720, 240, 84, (120, 60, 160), PINK, ring=False)
        ridge(d, 1240, (22, 16, 58), 33)
        for cx, h in ((70, 200), (800, 240), (730, 150)):
            crystal(d, cx, 1400, 80, h, MAGENTA)
        return img
    if i == 3:      # crystal forest, floating islands
        img = nebula(sky((8, 20, 52), (24, 60, 96), (40, 16, 76)), 41,
                     [TEAL, CYAN, MAGENTA])
        d = ImageDraw.Draw(img); stars(d, 42)
        planet(d, 180, 330, 120, (44, 140, 150), TEAL)
        for cx, cy, w in ((180, 760, 300), (620, 620, 360), (430, 920, 280)):
            d.polygon([(cx - w / 2, cy), (cx + w / 2, cy), (cx, cy + w * 0.55)],
                      fill=(30, 26, 74))
            d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=TEAL, width=4)
            crystal(d, cx - w * 0.22, cy, 60, 190, CYAN)
            crystal(d, cx + w * 0.18, cy, 46, 130, PINK)
        ridge(d, 1300, (18, 14, 50), 43)
        return img
    if i == 4:      # eclipse close-up
        img = nebula(sky((6, 4, 30), (52, 20, 92), (90, 24, 84)), 51,
                     [MAGENTA, GOLD, VIOLET], blobs=34)
        d = ImageDraw.Draw(img); stars(d, 52)
        planet(d, 432, 520, 300, (30, 22, 70), (70, 44, 120), ring=False)
        d.ellipse([432 - 308, 520 - 308, 432 + 308, 520 + 308],
                  outline=GOLD, width=7)
        d.ellipse([432 - 330, 520 - 330, 432 + 330, 520 + 330],
                  outline=PINK, width=3)
        ridge(d, 1260, (14, 10, 40), 53)
        return img
    if i == 5:      # portal vortex
        img = nebula(sky(INK, VIOLET, (12, 8, 40)), 61, [CYAN, MAGENTA, TEAL])
        d = ImageDraw.Draw(img); stars(d, 62, n=520)
        ridge(d, 1320, (18, 12, 48), 63)
        for cx, h in ((90, 220), (780, 260)):
            crystal(d, cx, 1440, 84, h, CYAN)
        return img
    if i == 6:      # chrome temple city under aurora
        img = nebula(sky((8, 26, 58), (30, 70, 100), (52, 22, 84)), 71,
                     [TEAL, CYAN, VIOLET])
        d = ImageDraw.Draw(img); stars(d, 72, n=300)
        for k in range(5):  # aurora ribbons
            pts = [(x, 240 + k * 54 + 70 * math.sin(x / 190 + k)) for x in range(0, CW, 24)]
            d.line(pts, fill=lerp(TEAL, MAGENTA, k / 5), width=13)
        planet(d, 700, 300, 76, (90, 60, 160), PINK)
        for cx, w, h in ((140, 240, 620), (360, 300, 820), (600, 260, 700),
                         (780, 200, 520)):
            chrome_pyramid(d, cx, 1240, w, h)
        d.rectangle([0, 1240, CW, CH], fill=(16, 12, 44))
        d.line([(0, 1240), (CW, 1240)], fill=GOLD, width=4)
        return img
    # finale: supernova sigil, traveller returns
    img = nebula(sky(INK, (64, 26, 110), (30, 10, 60)), 81,
                 [MAGENTA, GOLD, CYAN], blobs=54)
    d = ImageDraw.Draw(img); stars(d, 82, n=560)
    planet(d, 150, 300, 96, (110, 56, 150), PINK)
    planet(d, 720, 420, 64, (44, 130, 150), CYAN, ring=False)
    ridge(d, 1200, (24, 16, 60), 83)
    ridge(d, 1360, (14, 10, 42), 84)
    for cx, h in ((80, 240), (790, 280), (700, 170)):
        crystal(d, cx, 1440, 88, h, GOLD)
    return img


def draw_scene(img, i, t):
    """Animated layer for scene i at local time t in [0, 1)."""
    d = ImageDraw.Draw(img, "RGBA")
    pulse = 0.5 + 0.5 * math.sin(t * math.pi * 4)
    if i == 0:
        sigil(d, 600, 430, 330 + 14 * pulse, t * 0.7, colour=(255, 205, 92, 150), width=3)
        tx, ty = traveller(d, 400, 1400 + 6 * math.sin(t * 6.28), 780, staff_tilt=0.10)
        tetra(d, 640, 760 + 26 * math.sin(t * 12.56), 54, t * 3.2)
        if t > 0.35:
            title_card(d, "ASTRAL AGE", "one minute of star magic", 90)
    elif i == 1:
        sigil(d, 430, 560, 250, -t * 1.1, colour=(96, 224, 255, 190))
        traveller(d, 432, 1470, 470, staff_tilt=0.10)
        tetra(d, 140 + 580 * t, 700 - 190 * math.sin(t * math.pi), 46, t * 6.0)
        for k in range(5):
            x = 430 + 300 * math.cos(t * 6.28 + k * 1.257)
            y = 560 + 300 * math.sin(t * 6.28 + k * 1.257)
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=GOLD)
    elif i == 2:
        sigil(d, 432, 640, 360 + 18 * pulse, t * 1.6, colour=(255, 205, 92, 235), width=6)
        sigil(d, 432, 640, 210, -t * 2.4, colour=(96, 224, 255, 220), width=4)
        tx, ty = traveller(d, 400, 1420, 720, staff_tilt=-0.16 + 0.1 * math.sin(t * 6.28))
        for k in range(14):  # rising sparks
            x = 432 + 330 * math.cos(k * 2.4 + t * 3)
            y = 1300 - ((t * 900 + k * 97) % 900)
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=lerp(GOLD, PINK, k / 14))
        d.line([tx, ty, 432, 640], fill=(255, 240, 214, 200), width=5)
    elif i == 3:
        traveller(d, 430, 1010 + 8 * math.sin(t * 6.28), 430, staff_tilt=0.08)
        tetra(d, 640, 700 + 34 * math.sin(t * 9.4), 58, t * 4.0)
        for k in range(10):
            x = (k * 173 + t * 260) % CW
            y = 300 + (k * 131) % 800 + 24 * math.sin(t * 6.28 + k)
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(140, 255, 230, 220))
    elif i == 4:
        for k in range(12):  # corona rays
            a = k * math.pi / 6 + t * 0.5
            r1, r2 = 345, 430 + 60 * math.sin(t * 12.56 + k)
            d.line([432 + r1 * math.cos(a), 520 + r1 * math.sin(a),
                    432 + r2 * math.cos(a), 520 + r2 * math.sin(a)],
                   fill=(255, 205, 92, 190), width=6)
        traveller(d, 432, 1460, 640, staff_tilt=0.22 * math.sin(t * 6.28))
        tetra(d, 660, 1080 + 22 * math.cos(t * 9.4), 44, -t * 5.0)
    elif i == 5:
        for k in range(6):  # spiral arms into the portal
            pts = []
            for j in range(60):
                a = k * 1.047 + j * 0.11 + t * 2.2
                r = 40 + j * 6.4
                pts.append((432 + r * math.cos(a), 640 + r * math.sin(a)))
            d.line(pts, fill=lerp(CYAN, MAGENTA, k / 6) + (215,), width=7)
        sigil(d, 432, 640, 150 + 26 * pulse, t * 2.8, colour=(255, 240, 214, 255), width=6)
        traveller(d, 300, 1460, 560, staff_tilt=0.30)
        tetra(d, 432 + 210 * math.cos(t * 6.28), 640 + 210 * math.sin(t * 6.28),
              40, t * 7.0)
    elif i == 6:
        x = 90 + 640 * t  # traveller crosses the temple causeway
        traveller(d, x, 1330 + 5 * math.sin(t * 25), 330, staff_tilt=0.06)
        tetra(d, x + 150, 1010 + 26 * math.sin(t * 12.56), 42, t * 5.0)
        sigil(d, 360, 430, 170, t * 0.9, colour=(96, 224, 255, 170), width=3)
    else:
        sigil(d, 432, 600, 390 + 22 * pulse, t * 1.3, colour=(255, 205, 92, 240), width=7)
        sigil(d, 432, 600, 250, -t * 2.0, colour=(255, 128, 196, 225), width=5)
        for k in range(16):
            a = k * math.pi / 8 + t * 0.8
            d.line([432 + 420 * math.cos(a), 600 + 420 * math.sin(a),
                    432 + 520 * math.cos(a), 600 + 520 * math.sin(a)],
                   fill=(255, 240, 214, 200), width=5)
        traveller(d, 400, 1440, 800, staff_tilt=-0.10)
        tetra(d, 660, 900 + 28 * math.sin(t * 12.56), 56, t * 4.4)
        if t > 0.3:
            title_card(d, "ASTRAL AGE", "the pilot begins", 84)
    return img


def camera(img, i, t):
    """Slow push-in / drift crop from the scene canvas to the output frame."""
    zoom = 1.0 + 0.10 * t if i % 2 == 0 else 1.10 - 0.10 * t
    w, h = int(W / zoom * 1.2), int(H / zoom * 1.2)
    w, h = min(w, CW), min(h, CH)
    cx = CW / 2 + (t - 0.5) * 46 * (1 if i % 3 else -1)
    cy = CH / 2 + (0.5 - t) * 34
    x0 = int(max(0, min(CW - w, cx - w / 2)))
    y0 = int(max(0, min(CH - h, cy - h / 2)))
    return img.crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.LANCZOS)


def synth_score(path):
    """Original synth-pad score: slow chords, sub pulse, bell arpeggio."""
    sr = 22050
    n = sr * DURATION
    t = np.arange(n) / sr
    audio = np.zeros((n, 2))
    chords = [  # A minor, F major, C major, G major, then up a step
        [110.00, 164.81, 261.63, 329.63],
        [87.31, 174.61, 261.63, 349.23],
        [130.81, 196.00, 261.63, 392.00],
        [98.00, 196.00, 293.66, 392.00],
        [110.00, 220.00, 329.63, 440.00],
        [87.31, 174.61, 349.23, 523.25],
        [130.81, 261.63, 392.00, 523.25],
        [110.00, 164.81, 329.63, 659.25],
    ]
    for ci, chord in enumerate(chords):
        start = int(ci * SCENE_SEC * sr)
        seg_t = t[: SCENE_SEC * sr]
        env = np.minimum(1, seg_t / 1.6) * np.minimum(1, (SCENE_SEC - seg_t) / 1.6)
        pad = np.zeros_like(seg_t)
        for f in chord:
            pad += np.sin(2 * np.pi * f * seg_t)
            pad += 0.45 * np.sin(2 * np.pi * f * 2.003 * seg_t)
            pad += 0.18 * np.sin(2 * np.pi * f * 3.01 * seg_t)
        pad *= env / len(chord)
        audio[start:start + len(seg_t), 0] += pad * 0.85
        audio[start:start + len(seg_t), 1] += np.roll(pad, 300) * 0.85
        for step in range(12):  # bell arpeggio over the pad
            f = chord[step % len(chord)] * 4
            bt = np.arange(int(sr * 0.9)) / sr
            bell = np.sin(2 * np.pi * f * bt) * np.exp(-bt * 4.5)
            at = start + int(step * 0.5 * sr)
            end = min(n, at + len(bell))
            audio[at:end, step % 2] += bell[: end - at] * 0.16
    audio *= np.minimum(1, t / 2.0)[:, None] * np.minimum(1, (DURATION - t) / 3.0)[:, None]
    audio = np.clip(audio / max(1e-9, np.abs(audio).max()) * 0.82, -1, 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "video.mp4"
    wav = out + ".score.wav"
    synth_score(wav)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", wav,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
        "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-t", str(DURATION), "-movflags", "+faststart", out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    backgrounds = [scene_bg(i) for i in range(SCENES)]
    total = FPS * DURATION
    for frame in range(total):
        scene = frame // (FPS * SCENE_SEC)
        t = (frame % (FPS * SCENE_SEC)) / (FPS * SCENE_SEC)
        img = draw_scene(backgrounds[scene].copy(), scene, t)
        # half-second crossfade into the next scene
        fade_start = 1 - 0.5 / SCENE_SEC
        if t > fade_start and scene + 1 < SCENES:
            nxt = draw_scene(backgrounds[scene + 1].copy(), scene + 1, 0.0)
            img = Image.blend(img, nxt, (t - fade_start) / (1 - fade_start))
        proc.stdin.write(camera(img, scene, t).tobytes())
        if frame % 120 == 0:
            print(f"frame {frame}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with {proc.returncode}")
    print(out)


if __name__ == "__main__":
    main()
