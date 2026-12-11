"""Scenery painted by code (no AI, no photos, no copyright): used as video
backgrounds when the user gives no images.

    paint_scene(kind, palette_seed, size) -> PIL.Image

Kinds: sunset_mountains, night_moon, ocean_dawn, desert_dunes, forest_mist,
starfield, lotus_lake. Each style picks kinds and colours that fit its mood.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 2400, 1350          # painted a bit larger than 1080p so slow zooms stay sharp

PALETTES = {   # sky top, sky horizon, glow, far land, near land
    "warm": [(40, 30, 80), (250, 150, 90), (255, 220, 150), (120, 70, 90), (45, 25, 45)],
    "rose": [(30, 40, 90), (230, 130, 150), (255, 210, 200), (110, 80, 120), (40, 30, 60)],
    "night": [(5, 10, 30), (30, 50, 100), (230, 235, 255), (25, 35, 70), (8, 12, 25)],
    "dawn": [(60, 90, 150), (250, 200, 160), (255, 245, 220), (70, 100, 140), (25, 45, 70)],
    "desert": [(70, 110, 170), (250, 190, 120), (255, 235, 190), (200, 130, 70), (120, 60, 30)],
    "forest": [(90, 120, 130), (200, 210, 190), (240, 245, 230), (70, 100, 90), (25, 45, 35)],
    "candy": [(120, 190, 255), (255, 200, 230), (255, 250, 200), (120, 200, 140), (70, 160, 90)],
}

STYLE_SCENES = {
    "relaxing": (["sunset_mountains", "ocean_dawn", "forest_mist", "lotus_lake", "night_moon"], ["rose", "dawn", "forest", "warm"]),
    "meditation": (["lotus_lake", "night_moon", "starfield", "forest_mist", "sunset_mountains"], ["night", "warm", "dawn", "rose"]),
    "kids": (["sunset_mountains", "ocean_dawn", "forest_mist", "lotus_lake"], ["candy"]),
    "adventure": (["ocean_dawn", "sunset_mountains", "night_moon", "starfield"], ["warm", "night", "dawn"]),
    "fusion": (["desert_dunes", "sunset_mountains", "night_moon", "desert_dunes"], ["desert", "warm", "night"]),
    "village": (["sunset_mountains", "forest_mist", "lotus_lake", "ocean_dawn"], ["dawn", "forest", "warm"]),
    "fantasy": (["night_moon", "forest_mist", "starfield", "sunset_mountains"], ["night", "forest", "warm"]),
    "shiva": (["night_moon", "sunset_mountains", "starfield", "lotus_lake", "night_moon"], ["night", "dawn", "warm"]),
    "song": (["sunset_mountains", "ocean_dawn", "night_moon", "forest_mist"], ["rose", "warm", "dawn", "night"]),
}


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _sky(img, top, horizon, horizon_y):
    px = np.zeros((H, W, 3), np.float32)
    t = np.clip(np.arange(H) / horizon_y, 0, 1) ** 1.4
    for c in range(3):
        px[:, :, c] = (top[c] + (horizon[c] - top[c]) * t)[:, None]
    img.paste(Image.fromarray(px.astype(np.uint8)))


def _ridge(rng, base_y, rough, n=9):
    """Mountain/dune outline by midpoint displacement."""
    pts = [base_y + rng.uniform(-rough, rough), base_y + rng.uniform(-rough, rough)]
    for _ in range(n):
        new = []
        for a, b in zip(pts, pts[1:]):
            new += [a, (a + b) / 2 + rng.uniform(-rough, rough)]
        new.append(pts[-1])
        pts = new
        rough *= 0.55
    xs = np.linspace(0, W, len(pts))
    return list(zip(xs, pts))


def _land(draw, outline, colour):
    draw.polygon(outline + [(W, H), (0, H)], fill=colour)


def _glow(img, cx, cy, r, colour, strength=0.6):
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(10, 0, -1):
        rr = r * k / 3
        c = tuple(int(v * strength * (1 - k / 11)) for v in colour)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=c)
    layer = layer.filter(ImageFilter.GaussianBlur(r))
    return Image.fromarray(np.clip(np.asarray(img, np.int16) + np.asarray(layer, np.int16), 0, 255).astype(np.uint8))


def _stars(draw, rng, count, max_y):
    for _ in range(count):
        x, y = rng.uniform(0, W), rng.uniform(0, max_y) ** 1.0
        r = rng.choice([1, 1, 1, 2, 2, 3])
        v = rng.randint(170, 255)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, min(255, v + 20)))


def paint_scene(kind: str, seed: int = 0, palette: str | None = None) -> Image.Image:
    rng = random.Random(seed)
    pal = PALETTES[palette or rng.choice(list(PALETTES))]
    top, horizon, glow, far, near = pal
    horizon_y = int(H * rng.uniform(0.55, 0.68))
    img = Image.new("RGB", (W, H))
    _sky(img, top, horizon, horizon_y)
    d = ImageDraw.Draw(img)

    if kind in ("night_moon", "starfield") or palette == "night":
        _stars(d, rng, 500 if kind == "starfield" else 250, horizon_y)
    if kind != "starfield":
        cx, cy = rng.uniform(0.25, 0.75) * W, horizon_y - rng.uniform(0.12, 0.35) * H
        r = rng.uniform(55, 95)
        img = _glow(img, cx, cy, r * 2.2, glow, 0.7)
        d = ImageDraw.Draw(img)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(glow, (255, 255, 255), 0.4))
    else:   # a soft band of the milky way
        band = Image.new("L", (W, H), 0)
        ImageDraw.Draw(band).polygon([(0, H * 0.7), (W * 0.2, 0), (W * 0.45, 0), (W * 0.25, H * 0.7)], fill=60)
        band = band.filter(ImageFilter.GaussianBlur(120))
        img = Image.composite(Image.new("RGB", (W, H), (200, 190, 255)), img, band)
        d = ImageDraw.Draw(img)

    if kind in ("sunset_mountains", "night_moon", "starfield", "forest_mist"):
        _land(d, _ridge(rng, horizon_y - 120, 160), _mix(far, horizon, 0.35))
        _land(d, _ridge(rng, horizon_y + 10, 110), far)
        _land(d, _ridge(rng, horizon_y + 160, 70), near)
        if kind == "forest_mist":
            for _ in range(70):                                   # pine silhouettes
                x = rng.uniform(0, W)
                base = H - rng.uniform(0, 120)
                h = rng.uniform(140, 320)
                d.polygon([(x, base - h), (x - h * 0.22, base), (x + h * 0.22, base)], fill=_mix(near, (0, 0, 0), 0.3))
            mist = Image.new("RGB", (W, H), _mix(horizon, (255, 255, 255), 0.4))
            mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).rectangle((0, horizon_y - 60, W, horizon_y + 220), fill=90)
            img = Image.composite(mist, img, mask.filter(ImageFilter.GaussianBlur(80)))
    elif kind in ("ocean_dawn", "lotus_lake"):
        water_top = horizon_y
        if kind == "ocean_dawn":
            _land(d, _ridge(rng, horizon_y - 60, 70), _mix(far, horizon, 0.3))
        for y in range(water_top, H, 3):                          # water with reflected light
            t = (y - water_top) / (H - water_top)
            c = _mix(_mix(horizon, top, 0.3), _mix(top, (0, 0, 0), 0.4), t)
            d.line([(0, y), (W, y)], fill=c, width=3)
        for _ in range(260):
            y = rng.uniform(water_top, H)
            x = W * 0.5 + rng.gauss(0, W * 0.08 * (1 + (y - water_top) / H))
            ln = rng.uniform(20, 120)
            d.line([(x - ln, y), (x + ln, y)], fill=_mix(glow, horizon, 0.3), width=2)
        if kind == "lotus_lake":
            for _ in range(rng.randint(3, 6)):                    # lotus pads and flowers
                x, y = rng.uniform(0.1, 0.9) * W, rng.uniform(water_top + 120, H - 60)
                s = rng.uniform(40, 90) * (y / H)
                d.ellipse((x - s * 2, y - s * 0.5, x + s * 2, y + s * 0.5), fill=(40, 90, 60))
                for k in range(7):
                    a = math.pi * (0.15 + 0.7 * k / 6)
                    px, py = x + math.cos(a) * s * 0.9, y - s * 0.3 - math.sin(a) * s
                    d.polygon([(x, y - s * 0.3), (px - s * 0.25, py + s * 0.4), (px, py), (px + s * 0.25, py + s * 0.4)],
                              fill=(245, 170, 190))
    elif kind == "desert_dunes":
        for i, base in enumerate((horizon_y + 20, horizon_y + 170, horizon_y + 330)):
            col = _mix(far, near, i / 2)
            _land(d, _ridge(rng, base, 90 - i * 15, n=6), col)
        for _ in range(rng.randint(2, 4)):                        # saguaro cacti
            x, base = rng.uniform(0.05, 0.95) * W, H - rng.uniform(40, 160)
            h = rng.uniform(180, 330)
            c = _mix(near, (0, 0, 0), 0.45)
            d.rounded_rectangle((x - 18, base - h, x + 18, base), 18, fill=c)
            for side in (-1, 1):
                ay = base - h * rng.uniform(0.4, 0.65)
                d.rounded_rectangle((min(x, x + side * 70), ay - 14, max(x, x + side * 70), ay + 14), 14, fill=c)
                d.rounded_rectangle((x + side * 70 - 14, ay - h * 0.3, x + side * 70 + 14, ay + 14), 14, fill=c)
    # gentle vignette
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse((-W * 0.2, -H * 0.3, W * 1.2, H * 1.3), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(220))
    img = Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), v)
    return img


def scenes_for(style: str, count: int, seed: int) -> list[Image.Image]:
    kinds, palettes = STYLE_SCENES.get(style, STYLE_SCENES["song"])
    rng = random.Random(seed)
    out = []
    for i in range(count):
        out.append(paint_scene(kinds[i % len(kinds)], seed * 100 + i, rng.choice(palettes)))
    return out
