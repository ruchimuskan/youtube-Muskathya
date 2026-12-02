"""3D-styled detective mystery visuals & Devanagari overlay compositor for 9:16 Shorts."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from app.utils.devanagari_render import (
    devanagari_font_path,
    draw_devanagari_outlined,
    shaped_text_width,
)

SHORT_SIZE = (1080, 1920)


def _latin_font(size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size_px)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str, default: tuple[int, int, int] = (230, 57, 70)) -> tuple[int, int, int]:
    h = (hex_color or "").lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except ValueError:
            pass
    return default


def _fast_blur(layer: Image.Image, radius: int) -> Image.Image:
    """Fast 1/4-res blur for large smooth spotlights/vignettes (identical visuals, ~20x faster)."""
    w, h = layer.size
    sw, sh = max(1, w // 4), max(1, h // 4)
    small = layer.resize((sw, sh), Image.Resampling.BILINEAR).filter(
        ImageFilter.GaussianBlur(radius=max(1, radius // 4))
    )
    return small.resize((w, h), Image.Resampling.BILINEAR)


def _draw_ascii_outlined(
    img: Image.Image,
    cx: int,
    y_top: int,
    text: str,
    size_px: int,
    fill: tuple[int, int, int],
    *,
    stroke_px: int = 3,
) -> None:
    """Draw pure ASCII/numeric text centered at cx using crisp system bold Latin font."""
    lfont = _latin_font(size_px)
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), text, font=lfont)
    tw = bb[2] - bb[0]
    x = int(cx - tw // 2 - bb[0])
    y = int(y_top - bb[1])
    for dx in range(-stroke_px, stroke_px + 1):
        for dy in range(-stroke_px, stroke_px + 1):
            if dx * dx + dy * dy <= stroke_px * stroke_px:
                d.text((x + dx, y + dy), text, font=lfont, fill=(10, 12, 18))
    d.text((x, y), text, font=lfont, fill=fill)


def _draw_stylized_character(
    canvas: Image.Image,
    cx: int,
    cy: int,
    scale: float,
    accent: tuple[int, int, int],
    *,
    is_female: bool = False,
    expression: str = "suspicious",
    seed: int = 0,
) -> None:
    """Draw a distinct 3D-shaded stylized character bust with varied hair, attire & skin tone."""
    glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    glow_r = int(225 * scale)
    gd.ellipse([cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r], fill=accent + (85,))
    glow_layer = _fast_blur(glow_layer, 60)
    canvas.alpha_composite(glow_layer)

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    skin_palette = [
        (228, 174, 136, 255),
        (206, 148, 108, 255),
        (184, 124, 86, 255),
        (238, 188, 152, 255),
    ]
    skin = skin_palette[seed % len(skin_palette)]
    coat_palette = [
        (24, 30, 44, 255),
        (48, 24, 32, 255),
        (22, 42, 40, 255),
        (42, 34, 24, 255),
    ]
    coat = coat_palette[seed % len(coat_palette)]
    hair_palette = [
        (24, 20, 24, 255),
        (46, 30, 22, 255),
        (18, 20, 32, 255),
        (68, 46, 34, 255),
    ]
    hair_col = hair_palette[(seed // 2) % len(hair_palette)]

    # Outfit style varies by seed % 3 (suit+tie, hoodie/jacket, turtleneck+coat)
    sh_w = int(195 * scale)
    sh_h = int(260 * scale)
    d.rounded_rectangle(
        [cx - sh_w, cy + int(75 * scale), cx + sh_w, cy + int(75 * scale) + sh_h],
        radius=int(80 * scale),
        fill=coat,
        outline=accent + (225,),
        width=max(3, int(5 * scale)),
    )
    outfit_style = seed % 3
    if outfit_style == 0:
        d.polygon(
            [
                (cx - int(45 * scale), cy + int(85 * scale)),
                (cx + int(45 * scale), cy + int(85 * scale)),
                (cx, cy + int(190 * scale)),
            ],
            fill=(228, 234, 244, 240),
        )
        d.polygon(
            [
                (cx - int(14 * scale), cy + int(100 * scale)),
                (cx + int(14 * scale), cy + int(100 * scale)),
                (cx + int(20 * scale), cy + int(220 * scale)),
                (cx, cy + int(245 * scale)),
                (cx - int(20 * scale), cy + int(220 * scale)),
            ],
            fill=accent + (245,),
        )
    elif outfit_style == 1:
        # Zipped jacket + scarf collar
        d.rounded_rectangle(
            [cx - int(72 * scale), cy + int(68 * scale), cx + int(72 * scale), cy + int(128 * scale)],
            radius=int(24 * scale),
            fill=accent + (235,),
        )
        d.line([(cx, cy + int(128 * scale)), (cx, cy + int(310 * scale))], fill=(210, 218, 232, 210), width=max(2, int(4 * scale)))
    else:
        # High turtleneck + blazer lapels
        d.rounded_rectangle(
            [cx - int(52 * scale), cy + int(62 * scale), cx + int(52 * scale), cy + int(115 * scale)],
            radius=int(18 * scale),
            fill=(32, 36, 48, 255),
            outline=accent + (200,),
            width=max(2, int(3 * scale)),
        )
        d.polygon([(cx - int(95 * scale), cy + int(85 * scale)), (cx - int(28 * scale), cy + int(185 * scale)), (cx - int(120 * scale), cy + int(235 * scale))], fill=accent + (185,))
        d.polygon([(cx + int(95 * scale), cy + int(85 * scale)), (cx + int(28 * scale), cy + int(185 * scale)), (cx + int(120 * scale), cy + int(235 * scale))], fill=accent + (185,))

    # Neck
    nw = int(32 * scale)
    d.rectangle([cx - nw, cy + int(35 * scale), cx + nw, cy + int(95 * scale)], fill=skin)

    head_r = int(95 * scale)
    if is_female:
        if seed % 2 == 0:
            # Long flowing hair
            d.ellipse(
                [cx - int(head_r * 1.28), cy - int(head_r * 1.16), cx + int(head_r * 1.28), cy + int(head_r * 1.05)],
                fill=hair_col,
            )
        else:
            # High bun + side locks
            d.ellipse([cx - int(48 * scale), cy - int(head_r * 1.52), cx + int(48 * scale), cy - int(head_r * 0.78)], fill=hair_col)
            d.ellipse([cx - int(head_r * 1.15), cy - int(head_r * 1.08), cx + int(head_r * 1.15), cy + int(head_r * 0.65)], fill=hair_col)

    # Head with 3D highlight
    d.ellipse(
        [cx - head_r, cy - int(head_r * 1.05), cx + head_r, cy + int(head_r * 0.9)],
        fill=skin,
        outline=(150, 102, 74, 255),
        width=max(2, int(3 * scale)),
    )

    # Distinct top hairstyle / detective hat
    hair_style = seed % 5
    if not is_female and hair_style == 2:
        # Fedora / detective hat
        d.ellipse([cx - int(head_r * 1.48), cy - int(head_r * 0.92), cx + int(head_r * 1.48), cy - int(head_r * 0.56)], fill=(34, 30, 42, 255), outline=accent + (220,), width=max(2, int(3 * scale)))
        d.rounded_rectangle([cx - int(head_r * 0.96), cy - int(head_r * 1.56), cx + int(head_r * 0.96), cy - int(head_r * 0.74)], radius=int(24 * scale), fill=(42, 38, 52, 255))
        d.rectangle([cx - int(head_r * 0.96), cy - int(head_r * 0.92), cx + int(head_r * 0.96), cy - int(head_r * 0.76)], fill=accent + (240,))
    elif not is_female and hair_style == 3:
        # Spiky stylized tuft
        pts = [
            (cx - int(head_r * 0.98), cy - int(head_r * 0.45)),
            (cx - int(head_r * 0.72), cy - int(head_r * 1.32)),
            (cx - int(head_r * 0.25), cy - int(head_r * 1.08)),
            (cx + int(head_r * 0.08), cy - int(head_r * 1.38)),
            (cx + int(head_r * 0.55), cy - int(head_r * 1.15)),
            (cx + int(head_r * 0.98), cy - int(head_r * 0.48)),
        ]
        d.polygon(pts, fill=hair_col)
    else:
        d.chord(
            [cx - int(head_r * 1.04), cy - int(head_r * 1.18), cx + int(head_r * 1.04), cy + int(head_r * 0.3)],
            start=185,
            end=355,
            fill=hair_col,
        )

    # Expressive eyes + suspicious brows
    eye_y = cy - int(15 * scale)
    eye_dx = int(36 * scale)
    ew = int(18 * scale)
    eh = int(12 * scale)
    for sign in (-1, 1):
        ex = cx + sign * eye_dx
        d.ellipse([ex - ew, eye_y - eh, ex + ew, eye_y + eh], fill=(250, 252, 255, 255))
        d.ellipse([ex - int(8 * scale), eye_y - int(8 * scale), ex + int(8 * scale), eye_y + int(8 * scale)], fill=(28, 32, 48, 255))
        d.ellipse([ex - int(3 * scale), eye_y - int(5 * scale), ex + int(1 * scale), eye_y - int(1 * scale)], fill=(255, 255, 255, 255))
        if expression == "questioning":
            dy1, dy2 = (-22, -28) if sign == -1 else (-28, -22)
        else:
            dy1, dy2 = (-26, -18) if sign == -1 else (-18, -26)
        d.line(
            [(ex - ew, eye_y + int(dy1 * scale)), (ex + ew, eye_y + int(dy2 * scale))],
            fill=(22, 18, 22, 255),
            width=max(3, int(6 * scale)),
        )

    # Optional mustache for some male suspects
    if not is_female and (seed % 4 == 1):
        d.arc([cx - int(30 * scale), cy + int(16 * scale), cx + int(30 * scale), cy + int(38 * scale)], start=190, end=350, fill=hair_col, width=max(3, int(6 * scale)))

    # Mouth expression
    my = cy + int(42 * scale)
    if expression == "speaking":
        d.ellipse([cx - int(20 * scale), my - int(8 * scale), cx + int(20 * scale), my + int(12 * scale)], fill=(120, 48, 52, 255))
    else:
        d.arc([cx - int(22 * scale), my - int(10 * scale), cx + int(22 * scale), my + int(12 * scale)], start=10, end=170, fill=(115, 58, 52, 255), width=max(3, int(4 * scale)))

    if seed % 3 == 2:
        for sign in (-1, 1):
            ex = cx + sign * eye_dx
            d.rounded_rectangle(
                [ex - int(24 * scale), eye_y - int(16 * scale), ex + int(24 * scale), eye_y + int(16 * scale)],
                radius=int(6 * scale),
                outline=(235, 200, 110, 230),
                width=max(2, int(3 * scale)),
            )

    layer = layer.filter(ImageFilter.GaussianBlur(radius=0.5))
    canvas.alpha_composite(layer)


_DOOR_THEME_COLORS: dict[str, tuple[int, int, int]] = {
    "fire": (255, 102, 34),
    "robbers": (220, 52, 72),
    "lions": (245, 175, 48),
    "gas": (72, 220, 95),
    "acid": (150, 238, 45),
    "laser": (255, 40, 88),
    "ice": (72, 208, 255),
    "wires": (255, 210, 45),
    "crocs": (52, 185, 130),
    "glass": (110, 215, 255),
    "pit": (148, 86, 220),
    "snakes": (95, 215, 105),
    "stone": (255, 138, 52),
    "swamp": (110, 178, 72),
    "spikes": (235, 65, 85),
}


def _draw_escape_door_panel(
    canvas: Image.Image,
    cx: int,
    cy: int,
    dw: int,
    dh: int,
    door_num: int,
    theme: str,
    *,
    spotlight: bool = True,
) -> None:
    """Draw a dramatic 3D arched vault door with glowing atmospheric threshold & bold number."""
    glow_col = _DOOR_THEME_COLORS.get(theme, (245, 175, 55))
    if spotlight:
        g = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        gd.ellipse([cx - dw, cy - dh // 2 - 40, cx + dw, cy + dh // 2 + 70], fill=glow_col + (95,))
        canvas.alpha_composite(_fast_blur(g, 55))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = cx - dw // 2, cy - dh // 2, cx + dw // 2, cy + dh // 2

    # Outer metallic doorway frame
    d.rounded_rectangle([x0 - 16, y0 - 16, x1 + 16, y1 + 10], radius=max(24, dw // 6), fill=(26, 30, 44, 255), outline=glow_col + (245,), width=max(4, dw // 36))
    # Heavy door leaf
    d.rounded_rectangle([x0, y0, x1, y1], radius=max(18, dw // 8), fill=(44, 38, 42, 255), outline=(185, 155, 105, 220), width=max(3, dw // 48))
    # Recessed industrial panels
    pad = max(16, dw // 11)
    d.rounded_rectangle([x0 + pad, y0 + int(dh * 0.24), x1 - pad, y0 + int(dh * 0.56)], radius=12, fill=(28, 26, 34, 235), outline=glow_col + (155,), width=3)
    d.rounded_rectangle([x0 + pad, y0 + int(dh * 0.62), x1 - pad, y1 - pad], radius=12, fill=(24, 24, 32, 235), outline=glow_col + (155,), width=3)

    # Bottom glowing hazard seepage under door crack
    d.rectangle([x0 + 8, y1 - 12, x1 - 8, y1 + 8], fill=glow_col + (235,))

    # Circular gold/bronze knob & keypad
    kr = max(10, dw // 18)
    d.ellipse([x1 - pad - kr * 2, cy - kr, x1 - pad, cy + kr], fill=(245, 200, 90, 255), outline=(90, 60, 20, 255), width=3)

    # Number medallion at upper door face
    mr = max(28, dw // 5)
    my = y0 + int(dh * 0.14)
    d.ellipse([cx - mr, my - mr, cx + mr, my + mr], fill=(12, 16, 28, 248), outline=glow_col + (255,), width=max(4, dw // 42))
    canvas.alpha_composite(layer)
    _draw_ascii_outlined(canvas, cx, my - int(mr * 0.62), str(door_num), max(34, int(mr * 1.18)), (255, 240, 175), stroke_px=3)


def _draw_iq_sequence_board(
    canvas: Image.Image,
    cx: int,
    cy: int,
    bw: int,
    bh: int,
    tokens: list[str],
    *,
    highlight_idx: int | None = None,
) -> None:
    """Draw a glowing cyber-noir sequence grid with crisp ASCII numbers & '?' target."""
    if not tokens:
        tokens = ["2", "6", "12", "20", "?"]

    g = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.rounded_rectangle([cx - bw // 2 - 20, cy - bh // 2 - 20, cx + bw // 2 + 20, cy + bh // 2 + 20], radius=36, fill=(45, 210, 245, 65))
    canvas.alpha_composite(_fast_blur(g, 48))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bx0, by0, bx1, by1 = cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=28, fill=(10, 18, 36, 238), outline=(56, 216, 248, 240), width=5)

    n = len(tokens)
    gap = 14
    tile_w = max(72, int((bw - 48 - gap * (n - 1)) / n))
    tile_h = min(bh - 36, int(tile_w * 1.18))
    total_w = n * tile_w + (n - 1) * gap
    start_x = cx - total_w // 2
    ty0 = cy - tile_h // 2

    for i, tok in enumerate(tokens):
        tx0 = start_x + i * (tile_w + gap)
        tx1 = tx0 + tile_w
        is_q = tok.strip() == "?"
        is_hl = (highlight_idx is not None and i in (highlight_idx, highlight_idx + 1))
        fill_col = (195, 36, 48, 245) if is_q else ((22, 68, 92, 245) if is_hl else (18, 32, 58, 240))
        out_col = (255, 222, 95, 255) if (is_q or is_hl) else (68, 212, 245, 220)
        d.rounded_rectangle([tx0, ty0, tx1, ty0 + tile_h], radius=16, fill=fill_col, outline=out_col, width=4)

    canvas.alpha_composite(layer)

    font_sz = max(36, min(68, int(tile_w * 0.56)))
    for i, tok in enumerate(tokens):
        tx_mid = start_x + i * (tile_w + gap) + tile_w // 2
        is_q = tok.strip() == "?"
        col = (255, 240, 130) if is_q else (240, 252, 255)
        _draw_ascii_outlined(canvas, tx_mid, cy - int(font_sz * 0.54), str(tok), font_sz, col, stroke_px=3)


def _draw_crime_prop_scene(
    canvas: Image.Image,
    w: int,
    h: int,
    arch: str,
    accent: tuple[int, int, int],
) -> None:
    """Render distinctive crime-scene visual props for locked_room / observation_clue / forensic_alibi."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if arch == "locked_room":
        # Massive steel vault safe door + glowing keyhole spotlight
        sx0, sy0, sx1, sy1 = w // 2 - 220, int(h * 0.28), w // 2 + 220, int(h * 0.62)
        d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=40, fill=(28, 36, 48, 245), outline=(230, 195, 95, 240), width=8)
        d.ellipse([w // 2 - 110, int(h * 0.36), w // 2 + 110, int(h * 0.52)], fill=(18, 24, 34, 255), outline=(72, 220, 185, 255), width=8)
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            d.line([(w // 2, int(h * 0.44)), (w // 2 + int(95 * math.cos(rad)), int(h * 0.44 + 95 * math.sin(rad)))], fill=(245, 200, 90, 230), width=10)
    elif arch == "forensic_alibi":
        # Ticking forensic pocket watch / shattered timeline clock
        cx, cy = w // 2, int(h * 0.44)
        d.ellipse([cx - 185, cy - 185, cx + 185, cy + 185], fill=(22, 26, 42, 245), outline=(245, 190, 75, 255), width=12)
        d.ellipse([cx - 150, cy - 150, cx + 150, cy + 150], outline=accent + (220,), width=4)
        for ang in range(0, 360, 30):
            rad = math.radians(ang)
            d.line([(cx + int(125 * math.cos(rad)), cy + int(125 * math.sin(rad))), (cx + int(146 * math.cos(rad)), cy + int(146 * math.sin(rad)))], fill=(255, 235, 165, 230), width=5)
        d.line([(cx, cy), (cx + 75, cy - 95)], fill=(255, 85, 85, 255), width=10)
        d.line([(cx, cy), (cx - 105, cy - 35)], fill=(255, 235, 175, 255), width=8)
    else:
        # Observation clue: yellow crime scene tape stripes + glowing magnifying spotlight
        d.polygon([(0, int(h * 0.56)), (w, int(h * 0.48)), (w, int(h * 0.52)), (0, int(h * 0.60))], fill=(245, 198, 42, 230))
        d.polygon([(0, int(h * 0.34)), (w, int(h * 0.39)), (w, int(h * 0.43)), (0, int(h * 0.38))], fill=(245, 198, 42, 180))
        mx, my = w // 2 + 80, int(h * 0.43)
        d.ellipse([mx - 140, my - 140, mx + 140, my + 140], fill=(100, 215, 255, 65), outline=(255, 210, 90, 250), width=14)
        d.line([(mx + 95, my + 95), (mx + 225, my + 245)], fill=(175, 118, 52, 255), width=28)
    canvas.alpha_composite(layer)


_ARCHETYPE_PALETTES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    # (top_bg, bottom_bg, default_accent)
    "escape_door": ((22, 10, 14), (58, 22, 18), (255, 132, 48)),
    "iq_sequence": ((6, 16, 36), (14, 48, 72), (56, 218, 250)),
    "locked_room": ((8, 22, 22), (18, 46, 40), (72, 218, 175)),
    "observation_clue": ((22, 16, 8), (52, 38, 18), (248, 198, 52)),
    "forensic_alibi": ((16, 10, 28), (44, 20, 48), (235, 78, 102)),
    "truth_lie": ((8, 12, 26), (24, 30, 54), (245, 175, 55)),
}


def create_detective_scene_art(
    scene: dict[str, Any],
    story: dict[str, Any],
    out: Path,
    size: tuple[int, int] = SHORT_SIZE,
) -> Path:
    """Create a rich, atmospheric 3D-styled detective mystery illustration tailored per archetype (no text)."""
    w, h = size
    beat = scene.get("story_beat", "hook")
    overlay = scene.get("overlay") or {}
    riddle = story.get("riddle_spec") or {}
    arch = overlay.get("archetype") or story.get("video_archetype") or riddle.get("video_archetype") or "truth_lie"
    suspects = riddle.get("suspects") or []

    top, bot, default_acc = _ARCHETYPE_PALETTES.get(arch, _ARCHETYPE_PALETTES["truth_lie"])
    if beat == "answer_reveal":
        bot = (16, 48, 32) if arch in ("escape_door", "iq_sequence") else (38, 16, 24)

    im = Image.new("RGB", (w, h), top)
    draw = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(h - 1, 1)
        c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)

    rgba = im.convert("RGBA")

    # Dramatic volumetric spotlight cone
    spot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spot)
    accent = _hex_to_rgb(overlay.get("accent_hex", ""), default_acc)
    sd.polygon([(w // 2 - 95, 0), (w // 2 + 95, 0), (w - 40, h), (40, h)], fill=accent + (46,))
    sd.ellipse([w // 2 - 360, int(h * 0.22), w // 2 + 360, int(h * 0.68)], fill=accent + (72,))
    spot = _fast_blur(spot, 65)
    rgba.alpha_composite(spot)

    # Architectural floor perspective / cyber grid per archetype
    bg_arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ad = ImageDraw.Draw(bg_arch)
    if arch == "iq_sequence":
        for gx in range(0, w + 90, 90):
            ad.line([(gx, 0), (gx, h)], fill=(56, 216, 248, 28), width=2)
        for gy in range(0, h + 90, 90):
            ad.line([(0, gy), (w, gy)], fill=(56, 216, 248, 28), width=2)
    else:
        ad.rectangle([0, int(h * 0.68), w, h], fill=(12, 14, 22, 200))
        ad.line([(0, int(h * 0.68)), (w, int(h * 0.68))], fill=accent + (115,), width=4)
        for gx in range(-200, w + 250, 180):
            ad.line([(w // 2, int(h * 0.52)), (gx, h)], fill=accent + (45,), width=2)
    rgba.alpha_composite(bg_arch)

    # Scene-specific central subject
    if arch == "escape_door":
        doors = overlay.get("doors") or riddle.get("door_cards") or []
        if beat == "door_option":
            dnum = int(overlay.get("door_num", 1))
            dtheme = overlay.get("door_theme", "fire")
            _draw_escape_door_panel(rgba, w // 2, int(h * 0.48), 440, 680, dnum, dtheme, spotlight=True)
        elif beat == "question_countdown":
            for i in range(3):
                dc = doors[i] if i < len(doors) else {"door_num": i + 1, "theme": "fire"}
                cx = int(w * (i + 1) / 4)
                _draw_escape_door_panel(rgba, cx, 825, 240, 350, dc.get("door_num", i + 1), dc.get("theme", "fire"), spotlight=True)
        elif beat == "answer_reveal":
            ans_name = riddle.get("correct_answer_name", "")
            ans_num = int(ans_name.split()[-1]) if ans_name and ans_name.split()[-1].isdigit() else 1
            dc = next((d for d in doors if d.get("door_num") == ans_num), {"theme": "lions"})
            _draw_escape_door_panel(rgba, w // 2, int(h * 0.50), 460, 720, ans_num, dc.get("theme", "lions"), spotlight=True)
        else:
            for i in range(3):
                dc = doors[i] if i < len(doors) else {"door_num": i + 1, "theme": "fire"}
                cx = int(w * (i + 1) / 4)
                _draw_escape_door_panel(rgba, cx, int(h * 0.48), 275, 480, dc.get("door_num", i + 1), dc.get("theme", "fire"), spotlight=True)
    elif arch == "iq_sequence":
        tokens = overlay.get("tokens") or riddle.get("sequence_tokens") or ["2", "6", "12", "20", "?"]
        if beat == "setup":
            _draw_iq_sequence_board(rgba, w // 2, int(h * 0.48), 960, 260, tokens)
        elif beat == "clue_hint":
            step_idx = int(overlay.get("step_index", 0))
            _draw_iq_sequence_board(rgba, w // 2, int(h * 0.42), 960, 250, tokens, highlight_idx=step_idx)
        elif beat == "question_countdown":
            _draw_iq_sequence_board(rgba, w // 2, 835, 960, 215, tokens)
        elif beat == "answer_reveal":
            ans_val = str(riddle.get("correct_answer_name") or "?")
            solved_tokens = [ans_val if t == "?" else t for t in tokens]
            _draw_iq_sequence_board(rgba, w // 2, int(h * 0.52), 960, 260, solved_tokens, highlight_idx=len(solved_tokens) - 2)
        else:
            _draw_iq_sequence_board(rgba, w // 2, int(h * 0.50), 960, 260, tokens)
    elif beat == "suspect_statement":
        sname = overlay.get("suspect_name", "")
        sp_meta = next((s for s in suspects if s.get("name") == sname), {})
        is_fem = sp_meta.get("gender") == "female"
        seed = int.from_bytes(hashlib.sha256(sname.encode("utf-8")).digest()[:2], "big")
        _draw_stylized_character(rgba, w // 2, int(h * 0.44), 1.45, accent, is_female=is_fem, expression="speaking", seed=seed)
    elif beat in ("question_countdown", "comment_challenge"):
        count = max(2, min(4, len(suspects) or 3))
        xs = [int(w * (i + 1) / (count + 1)) for i in range(count)]
        for i, cx in enumerate(xs):
            sp = suspects[i] if i < len(suspects) else {}
            col = _hex_to_rgb(sp.get("accent_hex", ""), default_acc)
            seed = int.from_bytes(hashlib.sha256((sp.get("name") or f"s{i}").encode("utf-8")).digest()[:2], "big")
            _draw_stylized_character(
                rgba,
                cx,
                int(h * 0.44),
                0.78 if count >= 4 else 0.90,
                col,
                is_female=(sp.get("gender") == "female"),
                expression="suspicious",
                seed=seed,
            )
    elif beat == "answer_reveal":
        ans_name = riddle.get("correct_answer_name", "")
        sp_meta = next((s for s in suspects if s.get("name") == ans_name), {})
        col = _hex_to_rgb(sp_meta.get("accent_hex", ""), (235, 55, 65))
        seed = int.from_bytes(hashlib.sha256(ans_name.encode("utf-8")).digest()[:2], "big")
        _draw_stylized_character(
            rgba,
            w // 2,
            int(h * 0.44),
            1.5,
            col,
            is_female=(sp_meta.get("gender") == "female"),
            expression="questioning",
            seed=seed,
        )
    elif arch in ("locked_room", "observation_clue", "forensic_alibi") and beat == "setup":
        _draw_crime_prop_scene(rgba, w, h, arch, accent)
    else:
        _draw_stylized_character(rgba, int(w * 0.36), int(h * 0.48), 1.25, accent, expression="questioning", seed=2)
        _draw_crime_prop_scene(rgba, w, h, arch if arch != "truth_lie" else "observation_clue", accent)

    # Vignette + subtle film grain
    vig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.rectangle([0, 0, w, h], fill=(0, 0, 0, 155))
    vd.ellipse([40, 120, w - 40, h - 120], fill=(0, 0, 0, 0))
    vig = _fast_blur(vig, 55)
    rgb = Image.alpha_composite(rgba, vig).convert("RGB")
    grain = Image.effect_noise((w, h), 7).convert("RGB")
    rgb = ImageChops.blend(rgb, grain, alpha=0.04)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.12)

    out.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out, format="PNG", optimize=True)
    return out


def _wrap_text(text: str, font_path: str, size_px: int, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if shaped_text_width(cand, font_path, size_px) <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _draw_centered_text(
    img: Image.Image,
    y_top: int,
    text: str,
    size_px: int,
    fill: tuple[int, int, int],
    *,
    font_path: str,
    gradient_bottom: tuple[int, int, int] | None = None,
) -> None:
    tw = shaped_text_width(text, font_path, size_px)
    x = max(32, int((img.size[0] - tw) // 2))
    baseline_y = y_top + int(size_px * 0.82)
    draw_devanagari_outlined(
        img,
        (x, baseline_y),
        text,
        size_px,
        fill,
        font_path=font_path,
        stroke_px=max(3, size_px // 18),
        gradient_bottom=gradient_bottom,
    )


def _draw_labeled_option_text(
    img: Image.Image,
    y_top: int,
    label_text: str,
    size_px: int,
    fill: tuple[int, int, int],
    *,
    font_path: str,
    gradient_bottom: tuple[int, int, int] | None = None,
) -> None:
    """Render mixed 'A. मिया' or pure ASCII 'A. 42' cleanly with zero glyph boxes."""
    if not any("\u0900" <= ch <= "\u097f" for ch in label_text):
        _draw_ascii_outlined(img, img.size[0] // 2, y_top, label_text.strip(), size_px, fill, stroke_px=3)
        return
    parts = label_text.strip().split(" ", 1)
    if len(parts) == 2 and parts[0][0].isascii():
        prefix, hindi_part = parts[0], parts[1]
        lfont = _latin_font(size_px)
        pb = lfont.getbbox(prefix)
        pw = (pb[2] - pb[0]) + int(size_px * 0.28)
        hw = shaped_text_width(hindi_part, font_path, size_px)
        total_w = pw + hw
        start_x = max(40, int((img.size[0] - total_w) // 2))
        d = ImageDraw.Draw(img)
        for dx, dy in ((-2, 2), (2, 2), (-2, -2), (2, -2)):
            d.text((start_x + dx, y_top + dy), prefix, font=lfont, fill=(10, 12, 18))
        d.text((start_x, y_top), prefix, font=lfont, fill=fill)
        draw_devanagari_outlined(
            img,
            (int(start_x + pw), y_top + int(size_px * 0.82)),
            hindi_part,
            size_px,
            fill,
            font_path=font_path,
            stroke_px=max(3, size_px // 18),
            gradient_bottom=gradient_bottom,
        )
    else:
        _draw_centered_text(
            img, y_top, label_text, size_px, fill, font_path=font_path, gradient_bottom=gradient_bottom
        )


def composite_scene_overlay(
    base_image: Path,
    scene: dict[str, Any],
    out: Path,
    *,
    countdown_num: int | None = None,
) -> Path:
    """Composite crisp animated-style Devanagari UI cards, speech bubbles & countdowns onto 1080x1920."""
    overlay = scene.get("overlay") or {}
    otype = overlay.get("type", "")
    arch = overlay.get("archetype", "truth_lie")
    font_path = devanagari_font_path()

    with Image.open(base_image) as src:
        rgba = src.convert("RGBA").resize(SHORT_SIZE, Image.Resampling.LANCZOS)

    w, h = rgba.size
    ui = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ui)

    badge_txt = overlay.get("badge") or overlay.get("clue_text") or ""
    if otype == "statement" and overlay.get("suspect_name"):
        accent = _hex_to_rgb(overlay.get("accent_hex", ""), (245, 175, 55))
        pill_w, pill_h = 540, 108
        px0 = (w - pill_w) // 2
        py0 = 135
        d.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=28, fill=(14, 18, 32, 235), outline=accent + (255,), width=5)
        rgba.alpha_composite(ui)
        _draw_labeled_option_text(
            rgba,
            py0 + 22,
            f"{overlay.get('suspect_id', '')}. {overlay.get('suspect_name', '')}".strip(),
            56,
            (255, 240, 150),
            font_path=font_path,
            gradient_bottom=(255, 185, 45),
        )

        bubble = (overlay.get("bubble_text") or "").strip()
        if bubble:
            ui2 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d2 = ImageDraw.Draw(ui2)
            b_lines = _wrap_text(bubble, font_path, 46, w - 180)[:4]
            bh = max(160, len(b_lines) * 62 + 70)
            by0 = 1140
            d2.rounded_rectangle([65, by0, w - 65, by0 + bh], radius=34, fill=(250, 252, 255, 242), outline=accent + (255,), width=6)
            d2.polygon([(w // 2 - 28, by0), (w // 2 + 28, by0), (w // 2, by0 - 38)], fill=(250, 252, 255, 242))
            rgba.alpha_composite(ui2)
            for idx, ln in enumerate(b_lines):
                lw = shaped_text_width(ln, font_path, 46)
                lx = max(90, int((w - lw) // 2))
                ly = by0 + 34 + idx * 62 + int(46 * 0.82)
                draw_devanagari_outlined(
                    rgba,
                    (lx, ly),
                    ln,
                    46,
                    (20, 24, 38),
                    font_path=font_path,
                    stroke_px=0,
                    stroke_color=(250, 252, 255),
                )
    elif otype == "door_detail":
        dtheme = overlay.get("door_theme", "fire")
        accent = _DOOR_THEME_COLORS.get(dtheme, (255, 165, 55))
        pill_w, pill_h = 560, 108
        px0 = (w - pill_w) // 2
        py0 = 135
        d.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=28, fill=(18, 14, 24, 238), outline=accent + (255,), width=5)
        short_lbl = (overlay.get("short_label") or "").strip()
        if short_lbl:
            d.rounded_rectangle([110, 1280, w - 110, 1396], radius=28, fill=(14, 18, 30, 238), outline=accent + (255,), width=5)
        rgba.alpha_composite(ui)
        _draw_labeled_option_text(
            rgba,
            py0 + 22,
            f"{overlay.get('door_id', '')}. {overlay.get('door_label', '')}".strip(),
            54,
            (255, 240, 155),
            font_path=font_path,
            gradient_bottom=(255, 175, 45),
        )
        if short_lbl:
            _draw_labeled_option_text(rgba, 1304, short_lbl, 52, (255, 255, 255), font_path=font_path)
    elif otype == "iq_hint":
        accent = (56, 218, 250)
        if badge_txt:
            d.rounded_rectangle([150, 135, w - 150, 240], radius=26, fill=(10, 22, 44, 235), outline=accent + (245,), width=5)
        bubble = (overlay.get("bubble_text") or "").strip()
        if bubble:
            b_lines = _wrap_text(bubble, font_path, 44, w - 180)[:4]
            bh = max(150, len(b_lines) * 60 + 68)
            by0 = 1140
            d.rounded_rectangle([65, by0, w - 65, by0 + bh], radius=32, fill=(12, 26, 52, 240), outline=accent + (255,), width=5)
            rgba.alpha_composite(ui)
            if badge_txt:
                _draw_labeled_option_text(rgba, 158, badge_txt, 46, (165, 245, 255), font_path=font_path)
            for idx, ln in enumerate(b_lines):
                _draw_centered_text(rgba, by0 + 32 + idx * 60, ln, 44, (245, 250, 255), font_path=font_path)
        else:
            rgba.alpha_composite(ui)
            if badge_txt:
                _draw_labeled_option_text(rgba, 158, badge_txt, 46, (165, 245, 255), font_path=font_path)
    elif otype == "question_countdown":
        options: list[str] = overlay.get("options") or []
        is_compact = arch in ("iq_sequence", "escape_door")
        start_y = 1045 if not is_compact else 1040
        step_y = 102 if not is_compact else 94
        opt_h = 84 if not is_compact else 78
        for idx, opt in enumerate(options[:4]):
            oy = start_y + idx * step_y
            d.rounded_rectangle([120, oy, w - 120, oy + opt_h], radius=22, fill=(14, 18, 34, 232), outline=(255, 215, 80, 240), width=4)
        d.ellipse([w // 2 - 86, 115, w // 2 + 86, 287], fill=(210, 28, 38, 245), outline=(255, 225, 110, 255), width=6)
        rgba.alpha_composite(ui)

        _draw_ascii_outlined(rgba, w // 2, 138, "?", 114, (255, 255, 255), stroke_px=4)
        for idx, opt in enumerate(options[:4]):
            oy = start_y + idx * step_y + (13 if is_compact else 16)
            _draw_labeled_option_text(rgba, oy, opt, 46 if is_compact else 48, (255, 245, 200), font_path=font_path)

        if countdown_num is not None:
            c_ui = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            cd = ImageDraw.Draw(c_ui)
            cx, cy = w // 2, 465 if is_compact else 540
            r = 140 if is_compact else 148
            cd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(12, 14, 26, 235), outline=(255, 65, 65, 255), width=12)
            sweep = int(360 * (countdown_num / 5.0))
            cd.arc([cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14], start=-90, end=-90 + sweep, fill=(255, 215, 65, 255), width=14)
            rgba.alpha_composite(c_ui)
            _draw_ascii_outlined(rgba, cx, cy - 80, str(countdown_num), 144 if is_compact else 152, (255, 235, 110), stroke_px=5)
    elif otype == "answer_reveal":
        ans_lbl = overlay.get("answer_label") or ""
        d.rounded_rectangle([90, 150, w - 90, 310], radius=30, fill=(18, 130, 62, 240), outline=(255, 230, 120, 255), width=6)
        rgba.alpha_composite(ui)
        ans_name = ans_lbl.split(" ", 1)[-1] if " " in ans_lbl else ans_lbl
        _draw_labeled_option_text(rgba, 185, f"सही जवाब: {ans_name}", 56, (255, 255, 255), font_path=font_path)
    elif otype == "comment_challenge":
        cta = overlay.get("cta_text") or "कमेंट में अपना जवाब दें!"
        d.rounded_rectangle([90, 165, w - 90, 315], radius=30, fill=(195, 32, 42, 235), outline=(255, 225, 110, 255), width=5)
        rgba.alpha_composite(ui)
        _draw_centered_text(rgba, 198, cta, 50, (255, 242, 160), font_path=font_path)
    elif otype in ("hook", "clue", "doors_overview", "iq_board") and badge_txt:
        d.rounded_rectangle([110, 135, w - 110, 245], radius=26, fill=(16, 20, 38, 230), outline=(255, 205, 65, 245), width=5)
        rgba.alpha_composite(ui)
        _draw_labeled_option_text(rgba, 160, badge_txt, 46, (255, 235, 120), font_path=font_path)

    out.parent.mkdir(parents=True, exist_ok=True)
    rgba.convert("RGB").save(out, format="PNG", optimize=True)
    return out
