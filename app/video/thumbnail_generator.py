from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from app.utils.devanagari_render import (
    devanagari_font_path,
    draw_devanagari_outlined,
    shaped_text_width,
)

logger = logging.getLogger(__name__)

YOUTUBE_THUMB_SIZE = (1280, 720)

TEXT_PALETTE = {
    "gold": (255, 238, 130),
    "white": (255, 255, 255),
    "red": (255, 100, 90),
}

TEXT_GRADIENT_BOTTOM = {
    "gold": (255, 165, 20),
    "white": (205, 215, 230),
    "red": (210, 22, 22),
}


def _apply_poster_scrim(img: Image.Image, height: int) -> Image.Image:
    """Apply smooth atmospheric dark gradient strongest at lower-left so typography pops
    while leaving right-side hero faces and YouTube's bottom-right timestamp unobstructed."""
    w, h = img.size
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(scrim)
    top_y = max(0, h - height - 110)
    span = max(1, h - top_y)
    for y in range(top_y, h):
        t = (y - top_y) / span
        alpha = int(218 * (t ** 1.45))
        draw.line([(0, y), (w, y)], fill=(5, 7, 12, alpha))

    left_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lg_draw = ImageDraw.Draw(left_glow)
    lg_draw.ellipse([(-260, h - height - 120), (880, h + 180)], fill=(4, 6, 10, 145))
    left_glow = left_glow.filter(ImageFilter.GaussianBlur(radius=90))

    out = img.convert("RGBA")
    out.alpha_composite(scrim)
    out.alpha_composite(left_glow)
    return out


def _fit_headline_lines(
    headline: str, font_path: str, max_width: int
) -> tuple[list[str], int]:
    """Choose bold poster size (62..104px) and 1 or 2 balanced lines within max_width."""
    words = [w for w in headline.split() if w][:6]
    if not words:
        return [headline], 88
    text = " ".join(words)

    for size_px in (104, 94, 86, 78, 70, 62):
        if len(words) <= 2 and shaped_text_width(text, font_path, size_px) <= max_width:
            return [text], size_px
        if len(words) >= 3:
            if shaped_text_width(text, font_path, size_px) <= max_width and size_px >= 90:
                return [text], size_px
            best_split: tuple[float, list[str]] | None = None
            for idx in range(1, len(words)):
                l1 = " ".join(words[:idx])
                l2 = " ".join(words[idx:])
                w1 = shaped_text_width(l1, font_path, size_px)
                w2 = shaped_text_width(l2, font_path, size_px)
                if w1 <= max_width and w2 <= max_width:
                    diff = abs(w1 - w2)
                    if best_split is None or diff < best_split[0]:
                        best_split = (diff, [l1, l2])
            if best_split is not None:
                return best_split[1], size_px

    mid = max(1, len(words) // 2)
    lines = [" ".join(words[:mid]), " ".join(words[mid:])] if len(words) > 1 else [text]
    return [ln for ln in lines if ln], 58


class ThumbnailGenerator:
    def _baseline_y(self, top_y: int, size_px: int) -> int:
        """Map top anchor to FreeType baseline."""
        return top_y + int(size_px * 0.82)

    def apply_story_overlay(
        self,
        base_image: Path,
        headline: str,
        output_path: Path,
        *,
        suspense: str = "",
        text_scheme: str = "gold",
        accent_color: tuple[int, int, int] = (220, 28, 38),
    ) -> Path:
        """Movie-poster Hindi typography in lower-left safe zone (avoids YouTube badge & hero faces)."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fill = TEXT_PALETTE.get(text_scheme, TEXT_PALETTE["gold"])
        grad_bottom = TEXT_GRADIENT_BOTTOM.get(text_scheme, TEXT_GRADIENT_BOTTOM["gold"])

        headline = headline.replace("**", "").strip()[:56]
        suspense = suspense.replace("**", "").strip()[:42]

        with Image.open(base_image) as src:
            img = ImageOps.fit(
                src.convert("RGB"),
                YOUTUBE_THUMB_SIZE,
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.38),
            )

        img = ImageEnhance.Color(img).enhance(1.12)
        img = ImageEnhance.Contrast(img).enhance(1.08)

        font_path = devanagari_font_path()
        text_x = 60
        max_w = 800
        lines, head_size = _fit_headline_lines(headline, font_path, max_w)
        line_gap = int(head_size * 1.10)

        sub_size = 44 if suspense else 0
        if suspense:
            while sub_size > 30 and shaped_text_width(suspense, font_path, sub_size) > max_w:
                sub_size -= 4

        block_h = len(lines) * line_gap + (sub_size + 18 if suspense else 0)
        scrim_h = max(230, block_h + 70)
        rgba = _apply_poster_scrim(img, scrim_h)

        top_y = max(360, 720 - 44 - block_h)

        bar_layer = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
        bar_draw = ImageDraw.Draw(bar_layer)
        bar_draw.rounded_rectangle(
            [(38, top_y + 10), (46, top_y + block_h - 6)],
            radius=3,
            fill=accent_color + (240,),
        )
        rgba.alpha_composite(bar_layer)

        for idx, line in enumerate(lines):
            ly = top_y + idx * line_gap
            draw_devanagari_outlined(
                rgba,
                (text_x, self._baseline_y(ly, head_size)),
                line,
                head_size,
                fill,
                font_path=font_path,
                stroke_px=max(4, head_size // 19),
                gradient_bottom=grad_bottom,
            )

        if suspense:
            sy = top_y + len(lines) * line_gap + 10
            draw_devanagari_outlined(
                rgba,
                (text_x, self._baseline_y(sy, sub_size)),
                suspense,
                sub_size,
                (245, 248, 255),
                font_path=font_path,
                stroke_px=max(3, sub_size // 15),
                gradient_bottom=(210, 218, 232),
            )

        final_rgb = ImageEnhance.Contrast(rgba.convert("RGB")).enhance(1.04)
        final_rgb.save(output_path, quality=95)
        return output_path

    def generate_variants(
        self,
        base_image: Path,
        title: str,
        output_dir: Path,
        count: int = 3,
    ) -> list[Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        variants: list[Path] = []
        for i in range(count):
            out = output_dir / f"thumb_v{i + 1}.jpg"
            scheme = ("gold", "white", "red")[i % 3]
            self.apply_story_overlay(base_image, title, out, text_scheme=scheme)
            variants.append(out)
        return variants

    def pick_best(self, variants: list[Path]) -> Path:
        return variants[0] if variants else Path()
