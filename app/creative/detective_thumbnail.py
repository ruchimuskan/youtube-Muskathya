"""Cinematic 3-suspect detective mystery thumbnail generator (never reveals answer)."""
from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from app.creative.hindi_thumbnail_copy import sanitize_hindi
from app.creative.thumbnail_paths import canonical_thumbnail_path, story_thumbnail_in_workdir
from app.creative.thumbnail_qc import validate_thumbnail
from app.images.cloudflare_image import CloudflareImageGenerator, CloudflareImageQuotaExceeded
from app.images.detective_visuals import (
    _draw_ascii_outlined,
    _draw_crime_prop_scene,
    _draw_escape_door_panel,
    _draw_iq_sequence_board,
    _draw_stylized_character,
    _hex_to_rgb,
)
from app.images.openai_image import OpenAIImageGenerator
from app.video.thumbnail_generator import ThumbnailGenerator, YOUTUBE_THUMB_SIZE

logger = logging.getLogger(__name__)

DETECTIVE_HEADLINE_POOL = [
    "चोर कौन है?",
    "कौन बोल रहा है झूठ?",
    "असली अपराधी पहचानो!",
]

DETECTIVE_HEADLINE_BY_ARCH: dict[str, list[str]] = {
    "escape_door": ["कौन सा दरवाज़ा?", "सही रास्ता चुनो!", "बचने का राज़!"],
    "iq_sequence": ["अगला नंबर क्या?", "99% लोग फेल!", "दिमाग लगाओ!"],
    "observation_clue": ["ध्यान से देखो!", "झूठ पकड़ो!", "सुराग पहचानो!"],
    "locked_room": ["बंद कमरे का राज़!", "चोरी कैसे हुई?", "असंभव रहस्य!"],
    "forensic_alibi": ["कौन बोल रहा है झूठ?", "असली अपराधी पहचानो!", "झूठा बहाना!"],
    "truth_lie": ["चोर कौन है?", "कौन बोल रहा है झूठ?", "असली अपराधी पहचानो!"],
}


def _render_detective_fallback_poster(story: dict[str, Any], out: Path) -> Path:
    """High-contrast 1280x720 archetype-specific detective mystery poster + '?' mark."""
    w, h = YOUTUBE_THUMB_SIZE
    riddle = story.get("riddle_spec") or {}
    arch = story.get("video_archetype") or riddle.get("video_archetype") or "truth_lie"
    suspects = (riddle.get("suspects") or [])[:3]

    bg_top = (14, 10, 18) if arch == "escape_door" else ((6, 16, 36) if arch == "iq_sequence" else (8, 12, 24))
    im = Image.new("RGB", (w, h), bg_top)
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(h - 1, 1)
        if arch == "escape_door":
            c = (int(20 + 38 * t), int(10 + 14 * t), int(14 + 14 * t))
        elif arch == "iq_sequence":
            c = (int(6 + 10 * t), int(16 + 30 * t), int(36 + 38 * t))
        else:
            c = (int(8 + 20 * t), int(12 + 12 * t), int(26 + 24 * t))
        d.line([(0, y), (w, y)], fill=c)

    rgba = im.convert("RGBA")

    spot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spot)
    if arch == "iq_sequence":
        sd.ellipse([440, 20, 1240, 560], fill=(45, 210, 245, 78))
        sd.ellipse([40, 90, 520, 520], fill=(245, 175, 55, 55))
    else:
        sd.ellipse([480, 30, 1220, 560], fill=(240, 65, 55, 72))
        sd.ellipse([60, 110, 520, 520], fill=(70, 145, 240, 55))
    spot = spot.resize((w // 4, h // 4), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=14)).resize((w, h), Image.Resampling.BILINEAR)
    rgba.alpha_composite(spot)

    if arch == "escape_door":
        doors = riddle.get("door_cards") or []
        xs = [645, 875, 1105]
        for idx, cx in enumerate(xs):
            dc = doors[idx] if idx < len(doors) else {"door_num": idx + 1, "theme": ["fire", "wires", "lions"][idx]}
            _draw_escape_door_panel(rgba, cx, 355, 190, 330, dc.get("door_num", idx + 1), dc.get("theme", "fire"), spotlight=True)
    elif arch == "iq_sequence":
        tokens = riddle.get("sequence_tokens") or ["2", "6", "12", "20", "?"]
        _draw_iq_sequence_board(rgba, 865, 335, 720, 205, tokens)
    else:
        if arch in ("locked_room", "observation_clue", "forensic_alibi"):
            _draw_crime_prop_scene(rgba, w, h, arch, (245, 185, 65))
        xs = [630, 865, 1100]
        for idx, cx in enumerate(xs):
            sp = suspects[idx] if idx < len(suspects) else {}
            col = _hex_to_rgb(sp.get("accent_hex", ""), [(230, 57, 70), (244, 162, 97), (69, 123, 157)][idx])
            seed = int.from_bytes(hashlib.sha256((sp.get("name") or f"t{idx}").encode("utf-8")).digest()[:2], "big")
            _draw_stylized_character(
                rgba,
                cx,
                345,
                0.92,
                col,
                is_female=(sp.get("gender") == "female"),
                expression="suspicious",
                seed=seed,
            )

    if arch != "escape_door":
        clue_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        cd = ImageDraw.Draw(clue_layer)
        cd.ellipse([195, 115, 365, 285], fill=(95, 195, 255, 55), outline=(255, 205, 80, 245), width=11)
        cd.line([(335, 255), (415, 355)], fill=(175, 115, 50, 255), width=18)
        rgba.alpha_composite(clue_layer)

    vig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.rectangle([0, 0, w, h], fill=(0, 0, 0, 165))
    vd.ellipse([90, 35, w - 70, h - 35], fill=(0, 0, 0, 0))
    vig = vig.resize((w // 4, h // 4), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=16)).resize((w, h), Image.Resampling.BILINEAR)
    rgb = Image.alpha_composite(rgba, vig).convert("RGB")
    grain = Image.effect_noise((w, h), 8).convert("RGB")
    rgb = ImageChops.blend(rgb, grain, alpha=0.04)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.16)

    out.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out, format="PNG", optimize=True)
    return out


def _overlay_question_mark(img_path: Path) -> None:
    """Stamp a bold glowing '?' mystery badge cleanly using crisp ASCII glyph."""
    with Image.open(img_path) as src:
        rgba = src.convert("RGBA")

    badge = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    cx, cy, r = 470, 150, 72
    bd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(215, 26, 38, 240), outline=(255, 225, 110, 255), width=6)
    rgba.alpha_composite(badge)

    _draw_ascii_outlined(rgba, cx, cy - 58, "?", 108, (255, 255, 255), stroke_px=4)
    rgba.convert("RGB").save(img_path, format="PNG", optimize=True)


def generate_detective_thumbnail(
    story: dict[str, Any],
    output_dir: Path,
    *,
    count: int = 3,
    openai_images: OpenAIImageGenerator | None = None,
    cf_images: CloudflareImageGenerator | None = None,
) -> tuple[list[Path], list[dict], Path]:
    """Generate high-contrast archetype-matched mystery thumbnail (never leaks answer)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    story_id = story.get("story_project_id")
    riddle = story.get("riddle_spec") or {}
    arch = story.get("video_archetype") or riddle.get("video_archetype") or "truth_lie"
    suspects = (riddle.get("suspects") or [])[:3]
    loc_en = riddle.get("location_en") or "dark luxury Indian room"
    item_en = riddle.get("item_en") or "missing diamond necklace clue"
    sig_num = int((riddle.get("signature") or "0")[:4], 16) if riddle.get("signature") else 0

    headlines = DETECTIVE_HEADLINE_BY_ARCH.get(arch, DETECTIVE_HEADLINE_POOL)
    headline = headlines[sig_num % len(headlines)]
    suspense = riddle.get("clue_badge") or "5 सेकंड में पहचानो!"

    if arch == "escape_door":
        prompt = (
            "Cinematic 3D animated Pixar-noir escape-room movie poster thumbnail, 16:9 widescreen. "
            f"Three mysterious illuminated iron doors glowing with different hazard lights side by side on the right inside {loc_en}, "
            "dramatic suspense beams, dark negative space in lower-left corner. "
            "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO WATERMARK."
        )[:1800]
    elif arch == "iq_sequence":
        prompt = (
            "Cinematic 3D animated futuristic cyber-noir IQ challenge poster thumbnail, 16:9 widescreen. "
            f"Glowing cyan holographic digital vault puzzle console with neon circuit tiles on the right inside {loc_en}, "
            "high-contrast moody teal and amber lighting, dark negative space in lower-left corner. "
            "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO WATERMARK."
        )[:1800]
    else:
        chars_en = "; ".join(f"{s.get('appearance_en', 'suspicious Indian character')}" for s in suspects)
        prompt = (
            "Cinematic 3D animated Pixar-noir detective mystery movie poster thumbnail, 16:9 widescreen. "
            f"Three distinct suspicious Indian characters standing in dramatic interrogation lineup on the right ({chars_en}), "
            "intense guilty and suspicious facial expressions, high-contrast dramatic rim lighting, "
            f"detective holding magnifying glass near {item_en} in {loc_en}. "
            "Keep dark misty negative space in lower-left corner. "
            "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO WATERMARK."
        )[:1800]

    base_art = output_dir / "thumb_art_base.png"
    art_source = "detective_3d_fallback"

    oa = openai_images or OpenAIImageGenerator()
    cf = cf_images or CloudflareImageGenerator()

    if oa.is_available():
        try:
            oa.generate(prompt, base_art, YOUTUBE_THUMB_SIZE)
            if base_art.exists() and base_art.stat().st_size > 55_000:
                art_source = "openai_chatgpt"
        except Exception as exc:
            logger.warning("OpenAI detective thumbnail failed: %s", exc)

    if art_source == "detective_3d_fallback" and cf.is_available():
        try:
            cf.generate(prompt, base_art, YOUTUBE_THUMB_SIZE)
            if base_art.exists() and base_art.stat().st_size > 55_000:
                art_source = "cloudflare_flux"
        except (CloudflareImageQuotaExceeded, Exception) as exc:
            logger.warning("Cloudflare detective thumbnail fallback (%s)", exc)

    if art_source == "detective_3d_fallback":
        _render_detective_fallback_poster(story, base_art)

    _overlay_question_mark(base_art)

    overlay = ThumbnailGenerator()
    variants: list[Path] = []
    concepts: list[dict] = []
    for i in range(max(1, min(count, 3))):
        art_p = output_dir / f"thumb_art_{i + 1}.png"
        shutil.copy(base_art, art_p)
        final = output_dir / f"thumb_v{i + 1}.jpg"
        scheme = ("gold", "white", "red")[i % 3]
        overlay.apply_story_overlay(
            art_p,
            headline,
            final,
            suspense=suspense,
            text_scheme=scheme,
            accent_color=(220, 28, 38),
        )
        qc = validate_thumbnail(final, analysis={"hindi_headline": headline}, expected_headline=headline)
        variants.append(final)
        concepts.append(
            {
                "variant": i + 1,
                "art_source": art_source,
                "hindi_headline": headline,
                "hindi_text": sanitize_hindi(headline),
                "hindi_suspense": sanitize_hindi(suspense),
                "art_prompt_en": prompt,
                "qc_passed": qc.passed,
                "qc_issues": qc.issues,
            }
        )

    best = variants[0]
    if story_id is not None:
        canonical = story_thumbnail_in_workdir(output_dir.parent, story_id)
        canonical.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(best, canonical)
        canonical_global = canonical_thumbnail_path(story_id)
        canonical_global.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(best, canonical_global)

    return variants, concepts, best
