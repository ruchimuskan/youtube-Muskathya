from __future__ import annotations

import re
from pathlib import Path

from app.config import get_settings
from app.utils.hindi_text import split_subtitle_chunks

CLUE_HIGHLIGHT_WORDS = (
    "चोर",
    "झूठ",
    "सच",
    "बेगुनाह",
    "सबूत",
    "बारिश",
    "अंधेरा",
    "ताला",
    "कोड",
    "बर्फ",
    "चाय",
    "पन्ना",
    "पाँच सेकंड",
    "5 सेकंड",
    "सही जवाब",
)


def format_srt_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_ass_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def _highlight_clues_ass(text: str) -> str:
    """Highlight detective clue keywords in bright yellow inside ASS subtitles."""
    out = text
    for kw in CLUE_HIGHLIGHT_WORDS:
        if kw in out:
            out = re.sub(
                re.escape(kw),
                r"{\\c&H00FFFF&}" + kw + r"{\\c&HFFFFFF&}",
                out,
            )
    return out


class SubtitleGenerator:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _scene_text(self, scene: dict) -> str:
        parts = []
        if scene.get("narration"):
            parts.append(scene["narration"])
        for d in scene.get("dialogue") or []:
            line = (d.get("line") or "").strip()
            if line:
                parts.append(f"{d.get('character')}: {line}")
        return " ".join(parts).strip()

    def build_from_story(
        self,
        story: dict,
        scene_durations: list[tuple[int, float]],
        path: Path,
        *,
        use_ass: bool = True,
        aspect_ratio: str = "16:9",
    ) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        scenes_by_num = {s.get("scene_number"): s for s in story.get("scenes", [])}
        is_short = aspect_ratio == "9:16" or bool(story.get("is_short"))
        max_chars = 26 if is_short else self.settings.subtitle_max_chars
        highlight_clues = story.get("content_category_id") == "detective_riddle"

        cues: list[tuple[float, float, str]] = []
        cursor = 0.0
        for scene_num, duration in scene_durations:
            scene = scenes_by_num.get(scene_num, {})
            text = self._scene_text(scene)
            if not text:
                cursor += duration
                continue
            chunks = split_subtitle_chunks(text, max_chars=max_chars, max_lines=2)
            if not chunks:
                cursor += duration
                continue
            slice_dur = duration / len(chunks)
            for chunk in chunks:
                start = cursor
                end = cursor + slice_dur
                cues.append((start, end, chunk))
                cursor = end

        if use_ass:
            return self._write_ass(
                cues,
                path.with_suffix(".ass"),
                aspect_ratio=("9:16" if is_short else aspect_ratio),
                highlight_clues=highlight_clues,
            )
        return self._write_srt(cues, path)

    def _write_srt(self, cues: list[tuple[float, float, str]], path: Path) -> Path:
        lines: list[str] = []
        for i, (start, end, text) in enumerate(cues, start=1):
            lines.extend(
                [
                    str(i),
                    f"{format_srt_time(start)} --> {format_srt_time(end)}",
                    text.replace("\n", " "),
                    "",
                ]
            )
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def _write_ass(
        self,
        cues: list[tuple[float, float, str]],
        path: Path,
        *,
        aspect_ratio: str = "16:9",
        highlight_clues: bool = False,
    ) -> Path:
        font = self._resolve_font()
        is_vertical = aspect_ratio == "9:16"
        play_x, play_y = (1080, 1920) if is_vertical else (1920, 1080)
        font_size = 58 if is_vertical else 48
        margin_lr = 60 if is_vertical else 80
        margin_v = 220 if is_vertical else 56
        bold = -1 if is_vertical else 0
        outline = 4 if is_vertical else 3

        header = f"""[Script Info]
Title: Hindi Story
ScriptType: v4.00+
PlayResX: {play_x}
PlayResY: {play_y}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hindi,{font},{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,{bold},0,0,0,100,100,0,0,1,{outline},1,2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        events = []
        for start, end, text in cues:
            safe = _highlight_clues_ass(text) if highlight_clues else text
            safe = safe.replace("\n", "\\N")
            events.append(
                f"Dialogue: 0,{format_ass_time(start)},{format_ass_time(end)},Hindi,,0,0,0,,{safe}"
            )
        path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
        return path

    def _resolve_font(self) -> str:
        custom = self.settings.subtitle_font_path
        if custom.exists():
            return custom.stem
        for candidate in (
            "/System/Library/Fonts/Supplemental/NotoSansDevanagari-Bold.ttf",
            "/System/Library/Fonts/Supplemental/NotoSansDevanagari-Regular.ttf",
            "/System/Library/Fonts/KohinoorDevanagari-Regular.ttf",
            "/Library/Fonts/Arial Unicode.ttf",
        ):
            if Path(candidate).exists():
                return Path(candidate).stem
        return "Arial Unicode MS"
