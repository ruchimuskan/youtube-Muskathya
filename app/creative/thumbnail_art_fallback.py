from __future__ import annotations

import hashlib
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from app.content.categories import get_category

YOUTUBE_THUMB_SIZE = (1280, 720)

_CATEGORY_PALETTES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    # (sky_top, sky_horizon, accent_glow)
    "moral": ((12, 16, 36), (48, 36, 52), (255, 175, 65)),
    "horror_mystery": ((6, 8, 18), (28, 18, 36), (235, 65, 55)),
    "emotional_family": ((20, 14, 28), (64, 38, 54), (255, 175, 115)),
    "inspirational": ((10, 22, 42), (34, 58, 86), (255, 155, 55)),
    "raja_rani_fantasy": ((22, 10, 14), (66, 28, 22), (245, 195, 75)),
    "kids_animal": ((14, 36, 62), (48, 92, 126), (255, 215, 100)),
    "village_life": ((9, 18, 16), (34, 42, 26), (245, 160, 60)),
    "folk_mythology": ((18, 12, 38), (58, 32, 26), (255, 155, 55)),
    "suspense_thriller": ((5, 7, 16), (40, 14, 22), (240, 55, 55)),
    "fantasy_adventure": ((8, 22, 40), (24, 66, 82), (110, 220, 235)),
    "life_lessons": ((12, 20, 38), (44, 46, 64), (245, 185, 95)),
    "indian_folk": ((18, 14, 10), (54, 34, 22), (240, 170, 70)),
    "mythology_inspired": ((18, 12, 38), (58, 32, 26), (255, 150, 50)),
}


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    im = Image.new("RGB", size, top)
    draw = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(h - 1, 1)
        color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=color)
    return im


def _soft_glow(
    layer: Image.Image, center: tuple[int, int], radius: int, color: tuple[int, int, int], alpha: int
) -> None:
    d = ImageDraw.Draw(layer, "RGBA")
    cx, cy = center
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color + (alpha,))


def create_story_fallback_art(category_id: str, out: Path) -> Path:
    """Painterly atmospheric cinema poster when AI image gen is unavailable."""
    get_category(category_id)
    top_col, hor_col, accent = _CATEGORY_PALETTES.get(
        category_id, ((7, 10, 20), (24, 38, 56), (245, 125, 40))
    )
    seed_int = int.from_bytes(hashlib.sha256(category_id.encode("utf-8")).digest()[:4], "big")
    rng = random.Random(seed_int)

    w, h = YOUTUBE_THUMB_SIZE
    im = _gradient(YOUTUBE_THUMB_SIZE, top_col, hor_col).convert("RGBA")

    # 1. Volumetric moon / dawn sky halo + dramatic warm lantern/doorway glow on right
    moon_x = rng.randint(240, 500)
    moon_y = rng.randint(120, 210)
    sky_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    _soft_glow(sky_glow, (moon_x, moon_y), 240, (140, 175, 220), 55)
    _soft_glow(sky_glow, (moon_x, moon_y), 95, (205, 225, 250), 90)
    _soft_glow(sky_glow, (moon_x, moon_y), 32, (235, 245, 255), 145)

    lamp_x = 950 if seed_int % 2 == 0 else 870
    lamp_y = rng.randint(255, 355)
    _soft_glow(sky_glow, (lamp_x, lamp_y), 230, accent, 85)
    _soft_glow(sky_glow, (lamp_x, lamp_y), 80, (255, 215, 135), 145)
    sky_glow = sky_glow.filter(ImageFilter.GaussianBlur(radius=48))
    im.alpha_composite(sky_glow)

    # 2. Distant blurred architecture / trees depth silhouette
    bg_sil = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bg_sil)
    arch_x = 180 + (seed_int % 140)
    bd.polygon(
        [
            (0, h),
            (0, 420),
            (arch_x - 80, 410),
            (arch_x, 240),
            (arch_x + 90, 200),
            (arch_x + 170, 250),
            (arch_x + 250, 415),
            (720, 445),
            (840, 210),
            (1160, 210),
            (1220, 410),
            (w, 420),
            (w, h),
        ],
        fill=(6, 7, 12, 225),
    )
    bd.rounded_rectangle([lamp_x - 55, 190, lamp_x + 55, h], radius=40, fill=accent + (105,))
    for side_x, sign in ((60, 1), (1220, -1)):
        bd.line([(side_x, h), (side_x + sign * 80, 360), (side_x + sign * 190, 180)], fill=(4, 5, 10, 235), width=22)
        bd.line([(side_x + sign * 80, 360), (side_x + sign * 240, 270)], fill=(4, 5, 10, 220), width=12)
    bg_sil = bg_sil.filter(ImageFilter.GaussianBlur(radius=9))
    im.alpha_composite(bg_sil)

    # 3. Foreground silhouette figure positioned on right third (leaves lower-left clear for text)
    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    fig_x = 920 + rng.randint(-35, 35)
    fd.polygon(
        [
            (fig_x - 140, h),
            (fig_x - 95, 430),
            (fig_x - 45, 325),
            (fig_x, 295),
            (fig_x + 45, 325),
            (fig_x + 95, 430),
            (fig_x + 145, h),
        ],
        fill=(4, 5, 9, 250),
    )
    fg = fg.filter(ImageFilter.GaussianBlur(radius=5))
    if category_id in ("horror_mystery", "suspense_thriller"):
        ed = ImageDraw.Draw(fg)
        ed.ellipse([fig_x - 20, 342, fig_x - 10, 349], fill=(235, 245, 255, 225))
        ed.ellipse([fig_x + 10, 342, fig_x + 20, 349], fill=(235, 245, 255, 225))
    im.alpha_composite(fg)

    # 4. Multi-layer volumetric drifting fog
    fog = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fgd = ImageDraw.Draw(fog)
    for _ in range(14):
        fx = rng.randint(-120, w)
        fy = rng.randint(430, h + 20)
        rx = rng.randint(180, 420)
        ry = rng.randint(45, 110)
        fgd.ellipse([fx - rx, fy - ry, fx + rx, fy + ry], fill=(120, 150, 180, rng.randint(18, 42)))
    fog = fog.filter(ImageFilter.GaussianBlur(radius=42))
    im.alpha_composite(fog)

    # 5. Subtle rain streaks + vignette + organic film grain
    rain = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rain)
    for _ in range(90):
        rx0 = rng.randint(0, w)
        ry0 = rng.randint(0, h)
        rlen = rng.randint(25, 65)
        rd.line([(rx0, ry0), (rx0 - 8, ry0 + rlen)], fill=(195, 215, 235, rng.randint(14, 34)), width=1)
    im.alpha_composite(rain)

    vignette = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    vd.rectangle([0, 0, w, h], fill=(0, 0, 0, 195))
    vd.ellipse([120, 40, w - 120, h - 40], fill=(0, 0, 0, 0))
    vignette = vignette.filter(ImageFilter.GaussianBlur(radius=95))
    im = Image.alpha_composite(im, vignette).convert("RGB")

    grain = Image.effect_noise((w, h), 8).convert("RGB")
    im = ImageChops.blend(im, grain, alpha=0.045)
    im = ImageEnhance.Contrast(im).enhance(1.16)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, format="PNG", optimize=True)
    return out
