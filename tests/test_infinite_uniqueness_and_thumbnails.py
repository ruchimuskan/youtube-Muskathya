from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image, ImageDraw

from app.ai.story_generator import StoryGenerationRequest, StoryGenerator
from app.ai.story_seed_engine import StoryHistoryRegistry, pick_unique_seed
from app.ai.vague_sentence_detector import VagueSentenceDetector
from app.content.categories import all_category_ids
from app.content.category_selector import CategorySelector
from app.creative.thumbnail_character_bible import THUMB_NEGATIVE_EXTRA
from app.creative.thumbnail_engine import ThumbnailEngine
from app.images.cloudflare_image import CloudflareImageGenerator, CloudflareImageQuotaExceeded
from app.images.openai_image import OpenAIImageGenerator


def _make_sample_png_bytes(w: int = 1024, h: int = 1024) -> bytes:
    im = Image.effect_noise((w, h), 40).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rectangle([w // 3, h // 5, 2 * w // 3, 4 * h // 5], fill=(210, 145, 75))
    d.line([0, 0, w, h], fill=(240, 210, 120), width=12)
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_story_seed_engine_all_12_categories_unique(tmp_path: Path):
    reg = StoryHistoryRegistry(path=tmp_path / "history.json")
    seen_ids: set[str] = set()
    all_cats = all_category_ids()
    assert len(all_cats) >= 12

    for cid in all_cats:
        for _ in range(15):
            seed = pick_unique_seed(cid, history=reg)
            assert seed.seed_id not in seen_ids
            seen_ids.add(seed.seed_id)
            reg.record(title=f"{cid}-{seed.seed_id}", category_id=cid, seed_id=seed.seed_id)

    assert len(seen_ids) == len(all_cats) * 15


def test_story_history_registry_detects_exact_and_jaccard_duplicates(tmp_path: Path):
    reg = StoryHistoryRegistry(path=tmp_path / "history.json")
    reg.record(
        title="जैसलमेर हवेली का अनसुलझा सच: ताँबे का ताबीज़",
        category_id="horror_mystery",
        synopsis="आधी रात को जैसलमेर की पुरानी हवेली में ताँबे का ताबीज़ मिला।",
        seed_id="horror_mystery:0-1-2-3-4-5-6-7",
    )

    assert reg.is_duplicate("जैसलमेर हवेली का अनसुलझा सच: ताँबे का ताबीज़", include_db=False)
    assert reg.is_duplicate("जैसलमेर हवेली का अनसुलझा सच ताँबे का ताबीज़!", include_db=False)
    assert reg.is_duplicate(
        "पूरी तरह से अलग नई कहानी",
        external_titles=["पूरी तरह से अलग नई कहानी"],
        include_db=False,
    )
    assert not reg.is_duplicate(
        "बनारस के घाट की पुरानी पुस्तकशाला का ईमानदार फैसला",
        include_db=False,
    )


def test_consecutive_fallback_stories_never_repeat(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "app.ai.story_seed_engine.StoryHistoryRegistry.__init__",
        lambda self, path=None: (
            setattr(self, "path", tmp_path / "story_history.json")
            or self.path.parent.mkdir(parents=True, exist_ok=True)
        ),
    )
    mock_llm = MagicMock()
    mock_llm.complete.side_effect = RuntimeError("Offline LLM")

    gen = StoryGenerator(llm=mock_llm)
    titles: list[str] = []
    seed_ids: list[str] = []
    protagonists: set[str] = set()
    vague = VagueSentenceDetector()

    categories = ["moral", "horror_mystery", "horror_mystery", "village_life", "suspense_thriller", "emotional_family"]
    for cid in categories:
        req = StoryGenerationRequest(
            language="hi",
            genre=cid,
            target_duration_sec=360,
            is_short=False,
            category_id=cid,
        )
        story = gen.generate(req)
        titles.append(story["title"])
        seed_ids.append(story["seed_id"])
        protagonists.add(story["characters"][0]["name"])
        assert len(vague.audit_story(story)) == 0
        # Verify per-scene narration lines are not duplicates
        narrs = [s["narration"] for s in story["scenes"]]
        assert len(narrs) == len(set(narrs))

    assert len(set(titles)) == len(categories), f"Repeated titles: {titles}"
    assert len(set(seed_ids)) == len(categories), f"Repeated seeds: {seed_ids}"
    assert len(protagonists) >= 3, f"Expected diverse protagonists, got {protagonists}"


def test_category_selector_avoids_repeating_recent_categories(monkeypatch):
    selector = CategorySelector(llm=MagicMock())
    monkeypatch.setattr(
        selector,
        "_recent_category_history",
        lambda enabled, limit=12: ({"horror_mystery": 5, "moral": 4}, ["horror_mystery", "moral"]),
    )
    chosen = {selector._weighted_choice(["horror_mystery", "moral", "village_life", "kids_animal"], {}) for _ in range(10)}
    assert chosen.issubset({"village_life", "kids_animal"})


def test_thumbnail_engine_mythology_negative_prompt_isolation(tmp_path: Path):
    mock_llm = MagicMock()
    mock_llm.parse_json.side_effect = RuntimeError("offline")
    engine = ThumbnailEngine(llm=mock_llm)
    engine.openai_images = MagicMock()
    engine.openai_images.is_available.return_value = False
    engine.images = MagicMock()
    engine.images.is_available.return_value = True

    def fake_cf_generate(prompt, out, size, **kwargs):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(_make_sample_png_bytes(size[0], size[1]))
        return out

    engine.images.generate.side_effect = fake_cf_generate

    normal_story = {
        "story_project_id": 101,
        "title": "बनारस की पुस्तकशाला का सच",
        "genre": "moral",
        "characters": [{"name": "सिद्धार्थ", "description": "36-year-old teacher in linen kurta"}],
        "scenes": [{"scene_number": 1, "narration": "सिद्धार्थ ने पुरानी किताब खोली।"}],
    }
    engine.generate(normal_story, "moral", None, tmp_path / "normal", count=2)
    # Single base AI image call for 2 variants (not 2x calls)
    assert engine.images.generate.call_count == 1
    neg_used = engine.images.generate.call_args[1]["negative_prompt"]
    assert "ordinary humans" not in neg_used
    assert "realistic photograph" not in neg_used

    engine.images.generate.reset_mock()
    shiva_story = {
        "story_project_id": 102,
        "title": "शिव जी का गणेश को दिया अनमोल उपहार",
        "characters": [{"name": "शिव जी"}, {"name": "गणेश"}],
        "scenes": [{"scene_number": 1, "narration": "कैलाश पर्वत पर दिव्य प्रकाश फैला।"}],
    }
    engine.generate(shiva_story, "folk_mythology", None, tmp_path / "myth", count=1)
    assert engine.images.generate.call_args[1]["negative_prompt"] == THUMB_NEGATIVE_EXTRA


def test_openai_gpt_image_1_and_dalle3_aspect_crop(tmp_path: Path):
    gen = OpenAIImageGenerator()
    gen.settings.openai_api_key = "test-openai-key"

    b64 = base64.b64encode(_make_sample_png_bytes(1024, 1024)).decode("utf-8")
    resp_200 = MagicMock()
    resp_200.status_code = 200
    resp_200.json.return_value = {"data": [{"b64_json": b64}]}
    resp_200.raise_for_status.return_value = None

    with patch("httpx.Client") as mock_client_cls:
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = resp_200
        mock_client_cls.return_value = client

        out1 = tmp_path / "gpt_img.png"
        gen.generate("cinematic poster", out1, (1280, 720), model="gpt-image-1")
        payload1 = client.post.call_args[1]["json"]
        assert payload1["size"] == "1536x1024"
        assert "response_format" not in payload1
        with Image.open(out1) as im:
            assert im.size == (1280, 720)

        out2 = tmp_path / "dalle3.png"
        gen.generate("cinematic poster", out2, (1280, 720), model="dall-e-3")
        payload2 = client.post.call_args[1]["json"]
        assert payload2["size"] == "1792x1024"
        assert payload2["quality"] == "hd"
        assert payload2["response_format"] == "b64_json"


def test_cloudflare_flux_omits_seed_and_raises_on_neuron_quota(tmp_path: Path):
    gen = CloudflareImageGenerator()
    gen.settings.cloudflare_account_id = "acc"
    gen.settings.cloudflare_api_token = "tok"
    gen.settings.cloudflare_image_model = "@cf/black-forest-labs/flux-1-schnell"

    resp_429 = MagicMock()
    resp_429.status_code = 429
    resp_429.text = "You have used up your daily free allocation of neurons"

    with patch("httpx.Client") as mock_client_cls:
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = resp_429
        mock_client_cls.return_value = client

        try:
            gen.generate("poster", tmp_path / "q.png", (1280, 720), seed=1234)
            assert False, "Expected CloudflareImageQuotaExceeded"
        except CloudflareImageQuotaExceeded:
            pass


def test_movie_poster_thumbnail_render_and_qc(tmp_path: Path):
    mock_llm = MagicMock()
    mock_llm.parse_json.side_effect = RuntimeError("offline")
    engine = ThumbnailEngine(llm=mock_llm)
    engine.openai_images = MagicMock()
    engine.openai_images.is_available.return_value = False
    engine.images = MagicMock()
    engine.images.is_available.return_value = False

    for idx, (cid, title) in enumerate(
        [
            ("horror_mystery", "जैसलमेर हवेली का अनसुलझा रहस्य: ताँबे का ताबीज़"),
            ("moral", "बनारस की पुस्तकशाला का ईमानदार फैसला"),
            ("kids_animal", "नन्हा गज्जू और जादुई जंगल का झरना"),
            ("raja_rani_fantasy", "मेवाड़ दुर्ग का गुप्त शिलालेख"),
        ]
    ):
        story = {
            "story_project_id": 200 + idx,
            "title": title,
            "genre": cid,
            "characters": [{"name": "नायक", "description": "Indian lead"}],
            "scenes": [{"scene_number": 1, "narration": "कहानी की रोचक शुरुआत।"}],
        }
        variants, concepts, best = engine.generate(story, cid, None, tmp_path / cid, count=3)
        assert len(variants) == 3
        assert best.exists()
        assert all(c["qc_passed"] for c in concepts), concepts
        with Image.open(best) as im:
            assert im.size == (1280, 720)
