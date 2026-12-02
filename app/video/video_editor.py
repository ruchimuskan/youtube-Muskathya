from __future__ import annotations

import logging
import subprocess
import wave
from pathlib import Path

from app.config import get_settings
from app.utils.media_bins import probe_media_json, resolve_ffmpeg_bin
from app.video.audio_mixer import AudioMixer
from app.video.motion_presets import zoompan_filter
from app.video.subtitle_generator import SubtitleGenerator
from app.voice.dialogue_manager import AudioSegment

logger = logging.getLogger(__name__)


def _wav_sample_rate(path: Path, default: int = 22050) -> int:
    try:
        with wave.open(str(path), "rb") as wf:
            return wf.getframerate() or default
    except Exception:
        return default


class VideoEditor:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.subtitles = SubtitleGenerator()
        self.mixer = AudioMixer()
        self._ffmpeg = resolve_ffmpeg_bin(self.settings)

    def _concat_audio(
        self, segments: list[AudioSegment], work_dir: Path
    ) -> tuple[Path, list[tuple[int, float]]]:
        list_file = work_dir / "audio_list.txt"
        scene_durations: list[tuple[int, float]] = []
        lines = []
        for seg in segments:
            lines.append(f"file '{seg.path.resolve()}'")
            scene_durations.append((seg.scene_number, seg.duration_sec))
        list_file.write_text("\n".join(lines), encoding="utf-8")

        merged = work_dir / "narration_full.wav"
        cmd = [
            self._ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:a",
            "pcm_s16le",
            str(merged),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return merged, scene_durations

    def _build_slideshow(
        self,
        images: list[Path],
        segment_plan: list[tuple[int, float]],
        work_dir: Path,
        aspect_ratio: str,
        *,
        countdown_scene: dict | None = None,
        countdown_raw_art: Path | None = None,
    ) -> Path:
        scene_totals: dict[int, float] = {}
        for sn, dur in segment_plan:
            if sn > 0:
                scene_totals[sn] = scene_totals.get(sn, 0.0) + dur

        size = "1080x1920" if aspect_ratio == "9:16" else "1920x1080"
        fps = self.settings.video_fps
        fade = self.settings.scene_crossfade_sec
        video_parts: list[Path] = []

        for idx, img in enumerate(images):
            sn = int(img.stem.split("_")[1])
            dur = max(scene_totals.get(sn, 3.0), 1.5)
            motion = zoompan_filter(size, dur, fps, idx)
            fade_out_st = max(dur - fade, 0.1)
            vf = f"{motion},format=yuv420p,fade=t=in:st=0:d={fade},fade=t=out:st={fade_out_st}:d={fade}"

            part = work_dir / f"part_{sn}.mp4"
            cmd = [
                self._ffmpeg,
                "-y",
                "-loop",
                "1",
                "-i",
                str(img),
                "-vf",
                vf,
                "-t",
                str(dur),
                "-r",
                str(fps),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                str(part),
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            video_parts.append(part)

            # Insert 5-second animated countdown frames right after the question scene
            if (
                countdown_scene
                and sn == countdown_scene.get("scene_number")
                and countdown_raw_art
                and countdown_raw_art.exists()
            ):
                from app.images.detective_visuals import composite_scene_overlay

                c_sec = int(countdown_scene.get("countdown_sec") or 5)
                for num in range(c_sec, 0, -1):
                    frame_png = work_dir / f"countdown_{num}.png"
                    composite_scene_overlay(
                        countdown_raw_art, countdown_scene, frame_png, countdown_num=num
                    )
                    c_part = work_dir / f"part_countdown_{num}.mp4"
                    c_motion = zoompan_filter(size, 1.0, fps, num)
                    subprocess.run(
                        [
                            self._ffmpeg,
                            "-y",
                            "-loop",
                            "1",
                            "-i",
                            str(frame_png),
                            "-vf",
                            f"{c_motion},format=yuv420p",
                            "-t",
                            "1.0",
                            "-r",
                            str(fps),
                            "-c:v",
                            "libx264",
                            "-preset",
                            "medium",
                            "-crf",
                            "20",
                            "-pix_fmt",
                            "yuv420p",
                            str(c_part),
                        ],
                        check=True,
                        capture_output=True,
                    )
                    video_parts.append(c_part)

        concat_list = work_dir / "video_concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in video_parts),
            encoding="utf-8",
        )
        silent_video = work_dir / "silent_slideshow.mp4"
        subprocess.run(
            [
                self._ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(silent_video),
            ],
            check=True,
            capture_output=True,
        )
        return silent_video

    def _mix_detective_sfx(
        self,
        base_audio: Path,
        story: dict,
        scene_durations: list[tuple[int, float]],
        work_dir: Path,
    ) -> Path:
        """Mix synthesized suspense bed, impact boom, suspect stings, and reveal chime."""
        from app.video.detective_sfx import (
            synthesize_door_creak_wav,
            synthesize_impact_wav,
            synthesize_investigation_bed_wav,
            synthesize_mystery_reveal_wav,
        )

        sr = _wav_sample_rate(base_audio)
        bed_wav = synthesize_investigation_bed_wav(work_dir / "sfx_bed.wav", duration=12.0, sample_rate=sr)
        impact_wav = synthesize_impact_wav(work_dir / "sfx_impact.wav", sample_rate=sr)
        creak_wav = synthesize_door_creak_wav(work_dir / "sfx_creak.wav", sample_rate=sr)
        reveal_wav = synthesize_mystery_reveal_wav(work_dir / "sfx_reveal.wav", sample_rate=sr)

        scenes_by_num = {s.get("scene_number"): s for s in story.get("scenes", [])}
        cursor_ms = 0
        suspect_delays_ms: list[int] = []
        reveal_delay_ms = 0
        for sn, dur in scene_durations:
            beat = (scenes_by_num.get(sn) or {}).get("story_beat", "")
            if beat == "suspect_statement":
                suspect_delays_ms.append(cursor_ms)
            elif beat in ("answer_reveal", "comment_challenge"):
                reveal_delay_ms = cursor_ms
            cursor_ms += int(dur * 1000)

        out = work_dir / "narration_detective_sfx.wav"
        inputs = [
            "-i", str(base_audio),
            "-stream_loop", "-1", "-i", str(bed_wav),
            "-i", str(impact_wav),
            "-i", str(reveal_wav),
        ]
        filters = [
            "[0:a]volume=1.05[narr]",
            "[1:a]volume=0.12[bed]",
            "[2:a]volume=0.32[imp]",
            f"[3:a]adelay={reveal_delay_ms}|{reveal_delay_ms},volume=0.38[rev]",
        ]
        mix_labels = ["[narr]", "[bed]", "[imp]", "[rev]"]
        idx_in = 4
        for idx_s, d_ms in enumerate(suspect_delays_ms[:4]):
            inputs.extend(["-i", str(creak_wav)])
            lbl = f"s{idx_s}"
            filters.append(f"[{idx_in}:a]adelay={d_ms}|{d_ms},volume=0.22[{lbl}]")
            mix_labels.append(f"[{lbl}]")
            idx_in += 1

        filters.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[aout]"
        )
        subprocess.run(
            [
                self._ffmpeg,
                "-y",
                *inputs,
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[aout]",
                "-c:a",
                "pcm_s16le",
                str(out),
            ],
            check=True,
            capture_output=True,
        )
        return out

    def _subtitle_filter(self, sub_path: Path) -> str:
        esc = str(sub_path.resolve()).replace("\\", "\\\\").replace(":", "\\:")
        font_dir = self.settings.subtitle_font_path.parent.resolve()
        if sub_path.suffix.lower() == ".ass":
            return f"subtitles='{esc}':fontsdir='{font_dir}'"
        return f"subtitles='{esc}'"

    def render(
        self,
        story: dict,
        images: list[Path],
        audio_segments: list[AudioSegment],
        work_dir: Path,
        output_path: Path,
        *,
        aspect_ratio: str = "16:9",
        srt_path: Path | None = None,
    ) -> Path:
        work_dir.mkdir(parents=True, exist_ok=True)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        is_detective = story.get("content_category_id") == "detective_riddle"
        countdown_scene = next(
            (s for s in story.get("scenes", []) if s.get("story_beat") == "question_countdown"),
            None,
        )

        effective_segments = list(audio_segments)
        countdown_raw_art: Path | None = None
        if is_detective and countdown_scene and effective_segments:
            from app.video.detective_sfx import synthesize_countdown_tick_wav

            q_sn = countdown_scene.get("scene_number")
            c_sec = int(countdown_scene.get("countdown_sec") or 5)
            sr = _wav_sample_rate(effective_segments[0].path)
            tick_wav = synthesize_countdown_tick_wav(
                work_dir / "countdown_tick.wav", seconds=c_sec, sample_rate=sr
            )
            new_segs: list[AudioSegment] = []
            inserted = False
            for seg in effective_segments:
                new_segs.append(seg)
                if seg.scene_number == q_sn and not inserted:
                    new_segs.append(AudioSegment(tick_wav, float(c_sec), -abs(int(q_sn)), "countdown"))
                    inserted = True
            effective_segments = new_segs

            # Find raw background art for the question scene
            q_img = next((p for p in images if p.stem == f"scene_{int(q_sn):03d}"), None)
            if q_img:
                raw_cand = q_img.parent / f"scene_{int(q_sn):03d}_raw.png"
                countdown_raw_art = raw_cand if raw_cand.exists() else q_img

        merged_audio, scene_durations = self._concat_audio(effective_segments, work_dir)
        if is_detective:
            final_audio = self._mix_detective_sfx(merged_audio, story, scene_durations, work_dir)
        else:
            final_audio = self.mixer.mix_narration_with_bgm(merged_audio, work_dir, story)

        silent = self._build_slideshow(
            images,
            scene_durations,
            work_dir,
            aspect_ratio,
            countdown_scene=countdown_scene if is_detective else None,
            countdown_raw_art=countdown_raw_art,
        )

        sub_base = srt_path or work_dir / "subtitles" / "subtitles_hi"
        sub_base.parent.mkdir(parents=True, exist_ok=True)
        ass_path = self.subtitles.build_from_story(
            story, scene_durations, sub_base, use_ass=True, aspect_ratio=aspect_ratio
        )
        self.subtitles.build_from_story(
            story,
            scene_durations,
            sub_base.with_suffix(".srt"),
            use_ass=False,
            aspect_ratio=aspect_ratio,
        )

        vf = self._subtitle_filter(ass_path)
        cmd = [
            self._ffmpeg,
            "-y",
            "-i",
            str(silent),
            "-i",
            str(final_audio),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-r",
            str(self.settings.video_fps),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(output_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return output_path

    def probe(self, video_path: Path) -> dict:
        return probe_media_json(self.settings, video_path)
