from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from PIL import Image

from app.ai.detective_riddle_generator import DETECTIVE_SUBCATEGORIES, DetectiveRiddleGenerator
from app.ai.detective_riddle_validator import validate_riddle_logic
from app.ai.seo_generator import SEOGenerator
from app.creative.thumbnail_engine import ThumbnailEngine
from app.images.detective_visuals import composite_scene_overlay, create_detective_scene_art
from app.video.detective_sfx import synthesize_countdown_tick_wav, synthesize_impact_wav
from app.video.subtitle_generator import SubtitleGenerator


def test_all_16_subcategories_generate_and_pass_logic_validation(tmp_path: Path):
    gen = DetectiveRiddleGenerator(llm=MagicMock())
    hist = tmp_path / "riddle_history.json"
    assert len(DETECTIVE_SUBCATEGORIES) == 16

    for sub in DETECTIVE_SUBCATEGORIES:
        story = gen.generate_riddle(
            sub_category=sub["id"],
            ending_mode="comment_challenge",
            history_path=hist,
        )
        assert story["content_category_id"] == "detective_riddle"
        assert story["is_short"] is True
        assert story["ending_mode"] == "comment_challenge"
        res = validate_riddle_logic(story["riddle_spec"])
        assert res.passed, f"{sub['id']} failed validation: {res.issues}"
        assert len(res.valid_solutions) == 1
        assert res.valid_solutions[0] == story["internal_solution"]["correct_answer_id"]


def test_validator_rejects_ambiguous_and_unsolvable_puzzles():
    # Ambiguous: both A and B could be culprit ("X accuses Y, Y accuses X")
    ambiguous = {
        "correct_answer_id": "A",
        "ending_mode": "comment_challenge",
        "hook_hi": "चोर कौन है?",
        "setup_hi": "कमरे से हार चोरी हुआ।",
        "rules_hi": "चोर झूठ बोलता है, बाकी सच।",
        "question_hi": "असली चोर कौन है?",
        "ending_hi": "कमेंट में बताइए।",
        "suspects": [
            {"id": "A", "name": "निक", "claim": {"op": "is_culprit", "target": "B"}, "spoken_hi": "निक बोला, चोर मिया है।"},
            {"id": "B", "name": "मिया", "claim": {"op": "is_culprit", "target": "A"}, "spoken_hi": "मिया बोली, चोर निक है।"},
            {"id": "C", "name": "निकेश", "claim": {"op": "not_culprit", "target": "C"}, "spoken_hi": "निकेश बोला, मैं चोर नहीं हूँ।"},
        ],
        "options": [{"id": "A", "label": "A. निक"}, {"id": "B", "label": "B. मिया"}, {"id": "C", "label": "C. निकेश"}],
        "logic": {"rule_type": "culprit_lies_others_truth"},
    }
    res_amb = validate_riddle_logic(ambiguous)
    assert res_amb.passed is False
    assert len(res_amb.valid_solutions) == 2

    # Unsolvable: everyone claims "I am not the thief" under culprit_lies_others_truth -> 0 valid solutions?
    # Wait: if A lies ("I am not thief") and B,C tell truth ("I am not thief"), ALL 3 are valid!
    # Unsolvable example: everyone says "A is culprit" -> nobody can be culprit because A would tell truth or B,C would lie!
    unsolvable = {
        **ambiguous,
        "suspects": [
            {"id": "A", "name": "निक", "claim": {"op": "is_culprit", "target": "A"}, "spoken_hi": "निक बोला, मैं चोर हूँ।"},
            {"id": "B", "name": "मिया", "claim": {"op": "is_culprit", "target": "B"}, "spoken_hi": "मिया बोली, मैं चोर हूँ।"},
            {"id": "C", "name": "निकेश", "claim": {"op": "is_culprit", "target": "C"}, "spoken_hi": "निकेश बोला, मैं चोर हूँ।"},
        ],
    }
    res_zero = validate_riddle_logic(unsolvable)
    assert res_zero.passed is False
    assert len(res_zero.valid_solutions) == 0


def test_riddle_uniqueness_and_both_ending_modes(tmp_path: Path):
    gen = DetectiveRiddleGenerator(llm=MagicMock())
    hist = tmp_path / "riddle_history.json"
    sigs: set[str] = set()
    answers: set[str] = set()
    subcats: set[str] = set()

    for i in range(40):
        mode = "answer_reveal" if i % 4 == 0 else "comment_challenge"
        story = gen.generate_riddle(ending_mode=mode, history_path=hist)
        spec = story["riddle_spec"]
        sigs.add(spec["signature"])
        answers.add(spec["correct_answer_id"])
        subcats.add(spec["sub_category"])
        if mode == "answer_reveal":
            assert spec["correct_answer_name"] in story["ending"]
        else:
            assert "कमेंट" in story["ending"]
            assert f"सही जवाब {spec['correct_answer_name']}" not in story["ending"]

    assert len(sigs) == 40
    assert len(answers) >= 3
    assert len(subcats) >= 10


def test_detective_visuals_sfx_subtitles_and_thumbnail(tmp_path: Path):
    gen = DetectiveRiddleGenerator(llm=MagicMock())
    story = gen.generate_riddle(
        sub_category="fake_alibi",
        ending_mode="comment_challenge",
        history_path=tmp_path / "hist.json",
    )

    # Visuals + overlay + countdown frame
    raw = create_detective_scene_art(story["scenes"][2], story, tmp_path / "raw.png")
    comp = composite_scene_overlay(raw, story["scenes"][2], tmp_path / "comp.png")
    q_scene = next(s for s in story["scenes"] if s["story_beat"] == "question_countdown")
    q_raw = create_detective_scene_art(q_scene, story, tmp_path / "q_raw.png")
    q_cd = composite_scene_overlay(q_raw, q_scene, tmp_path / "q_cd5.png", countdown_num=5)
    with Image.open(comp) as im1, Image.open(q_cd) as im2:
        assert im1.size == (1080, 1920)
        assert im2.size == (1080, 1920)

    # Synthesized SFX
    tick = synthesize_countdown_tick_wav(tmp_path / "tick.wav", seconds=5, sample_rate=22050)
    imp = synthesize_impact_wav(tmp_path / "imp.wav", sample_rate=22050)
    assert tick.exists() and tick.stat().st_size > 50_000
    assert imp.exists() and imp.stat().st_size > 10_000

    # 9:16 Subtitles with yellow clue highlighting
    durs = [(s["scene_number"], 4.0) for s in story["scenes"]]
    ass_path = SubtitleGenerator().build_from_story(
        story, durs, tmp_path / "sub", use_ass=True, aspect_ratio="9:16"
    )
    ass_txt = ass_path.read_text(encoding="utf-8")
    assert "PlayResX: 1080" in ass_txt
    assert "PlayResY: 1920" in ass_txt

    # Thumbnail never reveals answer
    engine = ThumbnailEngine(llm=MagicMock())
    engine.openai_images = MagicMock()
    engine.openai_images.is_available.return_value = False
    engine.images = MagicMock()
    engine.images.is_available.return_value = False
    variants, concepts, best = engine.generate(story, "detective_riddle", None, tmp_path / "thumb", count=2)
    assert len(variants) == 2
    assert best.exists()
    assert all(c["qc_passed"] for c in concepts)
    ans_name = story["internal_solution"]["correct_answer_name"]
    assert ans_name not in (concepts[0].get("hindi_headline") or "")

    # SEO metadata
    seo = SEOGenerator(llm=MagicMock()).generate_full_package(
        story, "hi", category_id="detective_riddle", topic_research={}, thumbnail_text=concepts[0]["hindi_headline"]
    )
    assert "#Shorts" in seo["recommended_title"]
    assert "#HindiRiddles" in seo["hashtags"]
    assert seo["internal_solution"]["correct_answer_name"] == ans_name


def test_daily_short_upload_quota_separate_from_long_quota():
    from unittest.mock import patch
    from app.youtube.upload_queue import can_upload_today

    with patch("app.youtube.upload_queue.Repository") as mock_repo_cls:
        repo = MagicMock()
        repo.uploads_today_count.side_effect = lambda format_mode=None: 1 if format_mode == "long" else 0
        mock_repo_cls.return_value = repo

        assert can_upload_today(format_mode="long") is False
        assert can_upload_today(format_mode="short") is True


def test_llm_dynamic_riddle_synthesis_and_comment_cta(tmp_path: Path):
    import json

    mock_llm = MagicMock()
    payload = {
        "family": "custom_passport_ink_2026",
        "hook_hi": "इस पासपोर्ट के एक शब्द ने पूरा सच खोल दिया!",
        "setup_clue_hi": "टेबल पर मिली डायरी की स्याही अभी भी गीली थी, जबकि आरोपी दो दिन पहले शहर छोड़ चुका था।",
        "required_disclosure": "स्याही अभी भी गीली",
        "culprit_stmt": "मैंने यह पन्ना तीन दिन पहले लिखकर मेज़ पर छोड़ा था!",
        "innocent_stmts": [
            "मैं सुबह से बाहर गार्डन में टहल रहा था।",
            "मैंने इस कमरे की डायरी को छुआ भी नहीं।",
            "मैं तो दोपहर बाद ऑफिस पहुँची थी।",
        ],
        "explain_hi": "तीन दिन पुरानी स्याही कभी गीली नहीं रहती, इसलिए वह झूठ बोल रहा है!",
        "clue_badge": "गीली स्याही का राज़!",
        "clue_en": "open diary with fresh wet fountain pen ink on desk",
    }
    mock_llm.complete.return_value = MagicMock(text=json.dumps(payload, ensure_ascii=False))
    mock_llm.parse_json.return_value = payload

    gen = DetectiveRiddleGenerator(llm=mock_llm)
    story = gen.generate_riddle(
        sub_category="hidden_evidence",
        ending_mode="comment_challenge",
        history_path=tmp_path / "hist.json",
    )
    assert "गीली स्याही का राज़" in story["scenes"][1]["overlay"]["clue_text"]
    assert "कमेंट में अपना जवाब" in story["ending"]
    assert "कमेंट में अपना जवाब दें" in story["scenes"][-1]["overlay"]["cta_text"]
    assert validate_riddle_logic(story["riddle_spec"]).passed


def test_archetype_rotation_produces_genuinely_different_video_types(tmp_path: Path):
    gen = DetectiveRiddleGenerator(llm=MagicMock())
    hist = tmp_path / "arch_history.json"
    archs: list[str] = []
    for _ in range(12):
        story = gen.generate_riddle(ending_mode="comment_challenge", history_path=hist)
        archs.append(story["video_archetype"])
        assert validate_riddle_logic(story["riddle_spec"]).passed

    # First 6 consecutive Shorts cover all 6 distinct video archetypes without repetition
    assert len(set(archs[:6])) == 6
    # Never two identical archetypes back-to-back
    for i in range(1, len(archs)):
        assert archs[i] != archs[i - 1]


def test_escape_door_and_iq_sequence_visuals_thumbnails_and_seo(tmp_path: Path):
    gen = DetectiveRiddleGenerator(llm=MagicMock())
    engine = ThumbnailEngine(llm=MagicMock())
    engine.openai_images = MagicMock()
    engine.openai_images.is_available.return_value = False
    engine.images = MagicMock()
    engine.images.is_available.return_value = False

    for sub_cat, expected_arch in (("escape_room_puzzle", "escape_door"), ("iq_test", "iq_sequence")):
        sub_dir = tmp_path / expected_arch
        story = gen.generate_riddle(
            sub_category=sub_cat,
            ending_mode="comment_challenge",
            history_path=sub_dir / "hist.json",
        )
        assert story["video_archetype"] == expected_arch
        assert story["riddle_spec"]["suspects"] == []
        res = validate_riddle_logic(story["riddle_spec"])
        assert res.passed, res.issues
        assert len(res.valid_solutions) == 1

        # Render setup + middle + question_countdown + ending frames
        for idx, sc in enumerate(story["scenes"]):
            raw = create_detective_scene_art(sc, story, sub_dir / f"raw_{idx}.png")
            cd_num = 4 if sc["story_beat"] == "question_countdown" else None
            comp = composite_scene_overlay(raw, sc, sub_dir / f"comp_{idx}.png", countdown_num=cd_num)
            with Image.open(comp) as im:
                assert im.size == (1080, 1920)

        variants, concepts, best = engine.generate(story, "detective_riddle", None, sub_dir / "thumb", count=1)
        assert best.exists()
        assert concepts[0]["qc_passed"], concepts[0]["qc_issues"]
        assert story["internal_solution"]["correct_answer_name"] not in concepts[0]["hindi_headline"]

        seo = SEOGenerator(llm=MagicMock()).generate_full_package(
            story, "hi", category_id="detective_riddle", topic_research={}, thumbnail_text=concepts[0]["hindi_headline"]
        )
        assert "0 में चोर" not in seo["recommended_title"]
        assert "चोर कौन" not in seo["recommended_title"]
        assert "#Shorts" in seo["recommended_title"]


def test_daily_short_1pm_schedule_and_immediate_dispatch():
    from unittest.mock import patch
    from app.config import get_settings
    from app.youtube.upload_dispatch import dispatch_youtube_upload

    get_settings.cache_clear()
    s = get_settings()
    assert s.daily_short_enabled is True
    assert s.daily_short_category_id == "detective_riddle"
    assert s.daily_short_run_hour == 13
    assert s.daily_short_run_minute == 0

    with patch("app.youtube.upload_dispatch.can_upload_today", return_value=True), patch(
        "app.youtube.upload_dispatch.YouTubeUploader"
    ) as mock_up_cls:
        mock_up = MagicMock()
        mock_up.upload_video.return_value = {"youtube_video_id": "abc123", "youtube_url": "https://youtu.be/abc123"}
        mock_up_cls.return_value = mock_up

        res = dispatch_youtube_upload(
            video_asset_id=21,
            video_path=Path("output/story_072/final/final_video.mp4"),
            thumbnail_path=Path("output/story_072/thumbnail/thumb_v1.jpg"),
            metadata={"title": "Test #Shorts", "description": "Desc", "tags": ["shorts"]},
            story_id=72,
            format_mode="short",
        )
        assert res["status"] == "uploaded"
        kwargs = mock_up.upload_video.call_args.kwargs
        assert kwargs["publish_at"] is None
        assert kwargs["format_mode"] == "short"




