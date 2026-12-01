from __future__ import annotations

import json
import logging
from typing import Any

from app.ai.providers import LLMRouter
from app.content.categories import get_category

logger = logging.getLogger(__name__)

GENRE_VISUAL_PROFILES: dict[str, dict[str, str]] = {
    "suspense": {
        "lighting": "dramatic chiaroscuro rim lighting, razor-sharp edge light, deep cold blue and charcoal shadows",
        "atmosphere": "tense, breathless, high psychological suspense, intense eye reflections",
        "color_palette": "deep midnight blue, slate, charcoal, and warm piercing amber highlights",
    },
    "mystery": {
        "lighting": "volumetric moonlight shafts through thick atmospheric mist, dramatic lantern glow in shadows",
        "atmosphere": "eerie curiosity, ancient secrets, shadowy silhouette, hidden physical clues",
        "color_palette": "smoky teal, moody cyan, dark stone grey, and glowing brass lantern gold",
    },
    "horror": {
        "lighting": "harsh macabre moonlight, deep pitch-black shadows, eerie cold rim lighting",
        "atmosphere": "chilling dread, dark Indian architecture, sudden shock, terrifying revelation",
        "color_palette": "cold desaturated midnight blue, deep black, and ominous crimson accents",
    },
    "emotional": {
        "lighting": "warm soft natural cinematic window light, gentle rim lighting catching glistening tears",
        "atmosphere": "raw heartfelt emotional confrontation, poignant heartbreak, intimate Indian family drama",
        "color_palette": "warm amber, soft terracotta, deep earthy wood tones, and gentle gold",
    },
    "family": {
        "lighting": "authentic Indian home lighting, dramatic depth of field between foreground and background characters",
        "atmosphere": "emotional confrontation, shattered trust, shocked family member in background",
        "color_palette": "rich natural warm Indian palette, golden hour highlights, textured fabrics",
    },
    "thriller": {
        "lighting": "stark high-contrast noir lighting, razor-sharp highlights, extreme visual tension",
        "atmosphere": "heart-pounding danger, dramatic betrayal unmasked, breathless urgency",
        "color_palette": "high contrast, deep carbon black, cold steel blue, and vibrant crimson",
    },
    "motivational": {
        "lighting": "epic golden dawn backlight, hopeful rim light, sunbeams piercing through storm clouds",
        "atmosphere": "unbreakable human determination, hard-earned triumph, sweat and resilience",
        "color_palette": "golden sunrise amber, rich saffron, warm earthy terracotta",
    },
    "moral": {
        "lighting": "warm golden-hour cinematic lighting with deep emotional contrast and expressive rim light",
        "atmosphere": "high-stakes moral dilemma, honest Indian setting, poignant realization",
        "color_palette": "warm amber gold, deep indigo shadows, natural rich skin tones",
    },
    "village": {
        "lighting": "golden sunset dust rays and lantern glow over authentic rural Indian courtyard",
        "atmosphere": "grounded rural drama, ancestral land tension, expressive rustic realism",
        "color_palette": "earthy ochre, deep forest shadows, warm lantern gold",
    },
    "royal": {
        "lighting": "grand palace torchlight and golden volumetric sunbeams through carved sandstone arches",
        "atmosphere": "epic historical palace intrigue, royal crowns, regal tension and majesty",
        "color_palette": "imperial gold, deep ruby crimson, sandstone amber, midnight shadow",
    },
    "kids": {
        "lighting": "vibrant magical golden storybook sunlight with sparkling forest fireflies and soft rim light",
        "atmosphere": "joyful colorful 3D Pixar-style Indian woodland wonder, expressive cute animal heroes",
        "color_palette": "lush emerald green, warm sunshine yellow, sky teal, rich storybook vibrancy",
    },
    "folk": {
        "lighting": "sacred temple oil-lamp glow and dramatic moonlight beams through ancient stone pillars",
        "atmosphere": "timeless Indian folklore mystique, divine reverence, dramatic cultural grandeur",
        "color_palette": "deep saffron gold, twilight indigo, warm bronze and sandalwood",
    },
}

ANALYSIS_SCHEMA = """
{
  "best_scene_number": 1,
  "focal_moment_en": "one vivid sentence describing the exact peak turning point or shocking discovery",
  "genre_style": "suspense | mystery | horror | emotional | family | thriller | motivational | moral | village | royal | kids | folk",
  "lead_character": {
    "name": "character name",
    "position": "right foreground",
    "facial_expression": "intense shocked expression with wide eyes | glistening tears of betrayal | fierce determination",
    "pose_action": "holding a glowing brass lantern | gripping a wax-sealed letter with trembling hands",
    "appearance_en": "exact physical description matching story character sheet"
  },
  "supporting_element": {
    "description": "mysterious silhouette standing in shadowy doorway | shocked relative in background",
    "position": "upper-left midground"
  },
  "key_story_object": "exact physical object from story (brass lantern, yellowed letter, broken silver locket)",
  "environment_background": "authentic specific Indian location from the story",
  "camera_framing": "cinematic medium close-up, 35mm anamorphic lens, rule of thirds, shallow depth of field",
  "hindi_headline": "2-5 words high curiosity Devanagari hook",
  "hindi_suspense": "optional 2-4 words supporting Devanagari phrase"
}
"""


class StoryThumbnailAnalyzer:
    """
    Analyzes the complete story to direct a high-CTR, ChatGPT-quality Bollywood movie poster thumbnail.
    Derives character placement, story-specific visual anchors, cinematic lighting, and mobile-optimized copy.
    """

    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()

    def analyze(self, story: dict[str, Any], category_id: str) -> dict[str, Any]:
        category = get_category(category_id)
        story_blob = json.dumps(
            {
                "title": story.get("title"),
                "synopsis": story.get("synopsis"),
                "hook_opening": story.get("hook_opening"),
                "ending": story.get("ending"),
                "conclusion_moral": story.get("conclusion_moral"),
                "story_seed": story.get("story_seed") or (story.get("research") or {}).get("story_seed"),
                "characters": story.get("characters") or story.get("character_references"),
                "scenes": [
                    {
                        "scene_number": s.get("scene_number"),
                        "story_beat": s.get("story_beat"),
                        "mood": s.get("mood"),
                        "narration": s.get("narration"),
                        "visual_description": s.get("visual_description"),
                    }
                    for s in (story.get("scenes") or [])
                ],
            },
            ensure_ascii=False,
        )[:15_000]

        prompt = f"""You are an elite Bollywood Movie Poster Art Director and YouTube CTR Optimization Specialist.

Analyze this COMPLETE Hindi story and plan ONE cinematic, ChatGPT/DALL-E-3-grade movie-poster thumbnail concept.

Story Category: {category.name_hi} ({category.name_en})
Audience: {category.audience}
Story JSON:
{story_blob}

CRITICAL ART DIRECTION RULES:
1. Identify the single most dramatic, shocking, emotional, or mysterious turning point in the story (often the twist, climax, or key discovery, NOT a generic static scene).
2. Lead character must have ultra-realistic Indian facial features (or vibrant 3D Pixar-style animal/child hero if category is kids_animal), authentic skin/fur texture, catchlights in eyes, and intense, genuine emotional expression.
3. Composition: Position the main character close-up cleanly in the RIGHT foreground facing slightly left/toward camera, the secondary mystery/conflict element or opposing character in the UPPER-LEFT midground, and keep dark misty atmospheric negative space in the LOWER-LEFT corner for poster typography.
4. Key story object: Must be an exact tangible object from the story narration (lantern, sealed letter, brass watch, wooden strongbox, old photograph).
5. Lighting: Dramatic Bollywood poster lighting matching the story category/genre. Never force dark horror lighting onto warm emotional, moral, or kids stories.
6. NO TEXT in the artwork: The art prompt must request zero text, zero letters, zero watermarks.
7. hindi_headline: 2 to 5 words Devanagari Hindi curiosity hook specific to THIS story's conflict (never repeat generic clichés).

Return JSON matching schema:
{ANALYSIS_SCHEMA}
"""
        data: dict[str, Any]
        try:
            response = self.llm.complete(
                prompt,
                system="You are a master Bollywood movie poster art director. Output valid JSON only.",
                json_mode=True,
            )
            data = self.llm.parse_json(response.text)
        except Exception as exc:
            logger.warning("Thumbnail analyzer LLM failed: %s. Using story-grounded concept.", exc)
            data = self._procedural_fallback(story, category_id)

        data["category_id"] = category_id
        data["story_title"] = story.get("title")
        data["genre_profile"] = self._resolve_genre_profile(
            story.get("genre") or data.get("genre_style") or category_id
        )
        data["art_prompt_en"] = self.build_detailed_poster_prompt(story, data, category_id=category_id)

        logger.info(
            "Thumbnail analysis complete: scene=%s object=%s headline=%s",
            data.get("best_scene_number"),
            data.get("key_story_object"),
            data.get("hindi_headline"),
        )
        return data

    def _resolve_genre_profile(self, genre_hint: str) -> dict[str, str]:
        hint = genre_hint.lower()
        if "kids" in hint or "animal" in hint or "children" in hint:
            return GENRE_VISUAL_PROFILES["kids"]
        if "raja" in hint or "royal" in hint or "fantasy" in hint:
            return GENRE_VISUAL_PROFILES["royal"]
        if "folk" in hint or "myth" in hint:
            return GENRE_VISUAL_PROFILES["folk"]
        if "horror" in hint or "ghost" in hint or "bhoot" in hint or "haveli" in hint:
            return GENRE_VISUAL_PROFILES["horror"]
        if "motivat" in hint or "inspir" in hint or "prerna" in hint:
            return GENRE_VISUAL_PROFILES["motivational"]
        if "emotion" in hint or "sad" in hint or "heart" in hint:
            return GENRE_VISUAL_PROFILES["emotional"]
        if "family" in hint or "parivar" in hint or "rishte" in hint:
            return GENRE_VISUAL_PROFILES["family"]
        if "moral" in hint or "life_lesson" in hint:
            return GENRE_VISUAL_PROFILES["moral"]
        if "village" in hint:
            return GENRE_VISUAL_PROFILES["village"]
        if "thrill" in hint or "action" in hint:
            return GENRE_VISUAL_PROFILES["thriller"]
        if "myster" in hint or "rahasya" in hint:
            return GENRE_VISUAL_PROFILES["mystery"]
        for k, prof in GENRE_VISUAL_PROFILES.items():
            if k in hint:
                return prof
        return GENRE_VISUAL_PROFILES["suspense"]

    def build_detailed_poster_prompt(
        self,
        story: dict[str, Any],
        analysis: dict[str, Any],
        *,
        category_id: str | None = None,
    ) -> str:
        """
        Constructs a ChatGPT/DALL-E-3-grade Bollywood poster prompt
        suitable for OpenAI gpt-image-1 / DALL-E 3 and Cloudflare Flux/SDXL.
        """
        cid = category_id or analysis.get("category_id") or story.get("content_category_id") or ""
        lead = analysis.get("lead_character") or {}
        char_name = lead.get("name") or "lead protagonist"
        char_desc = lead.get("appearance_en") or "expressive Indian features with textured clothing"
        char_pos = lead.get("position") or "right foreground"
        char_expr = lead.get("facial_expression") or "shocked and intense expression"
        char_pose = lead.get("pose_action") or "holding key story clue with intense focus"

        support = analysis.get("supporting_element") or {}
        supp_desc = support.get("description") or "mysterious shadowy silhouette in background"
        supp_pos = support.get("position") or "upper-left midground"

        key_obj = analysis.get("key_story_object") or "revealing story artifact"
        env = analysis.get("environment_background") or "authentic atmospheric Indian setting"
        framing = analysis.get("camera_framing") or "cinematic 35mm photograph, medium close-up, rule of thirds"

        genre_prof = analysis.get("genre_profile") or self._resolve_genre_profile(
            cid or story.get("genre", "suspense")
        )
        lighting = genre_prof["lighting"]
        atmosphere = genre_prof["atmosphere"]
        palette = genre_prof["color_palette"]

        if cid == "kids_animal":
            style_header = "Vibrant 3D Pixar-style animated Bollywood movie poster artwork."
            realism_footer = (
                "Rich storybook textures, sparkling expressive eyes, warm magical depth of field, ultra-detailed 8k. "
            )
        else:
            style_header = "Ultra-realistic cinematic Bollywood movie poster photograph."
            realism_footer = (
                "Hyperrealistic skin pores and textures, lifelike catchlights in eyes, 35mm anamorphic lens bokeh, "
                "high dynamic range editorial cinema color grade, 8k resolution. "
            )

        prompt = (
            f"{style_header} {framing}. "
            f"In the {char_pos}, {char_name}: {char_desc}, {char_expr}, {char_pose}. "
            f"In the {supp_pos}, {supp_desc}. "
            f"Focal story object: {key_obj}. "
            f"Environment: {env}. "
            f"Lighting: {lighting}. "
            f"Atmosphere: {atmosphere}. "
            f"Color grading: {palette}. "
            f"{realism_footer}"
            "Keep clean dark misty negative space in the lower-left foreground for balanced poster composition. "
            "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO TYPOGRAPHY, NO WATERMARKS, NO BORDERS."
        )
        return prompt[:3800]

    def _procedural_fallback(self, story: dict[str, Any], category_id: str) -> dict[str, Any]:
        """High-grade story-grounded concept when LLM is unavailable."""
        chars = story.get("character_references") or story.get("characters") or []
        first_char = chars[0] if chars else {}
        name = first_char.get("name", "नायक")
        desc = (
            first_char.get("physical_appearance")
            or first_char.get("description")
            or "28-year-old Indian protagonist with expressive eyes and traditional/casual attire"
        )

        scenes = story.get("scenes") or []
        climax_idx = min(len(scenes) - 1, max(0, int(len(scenes) * 0.65))) if scenes else 0
        peak_scene = scenes[climax_idx] if scenes else {}
        research = story.get("research") if isinstance(story.get("research"), dict) else {}
        seed = (
            story.get("story_seed")
            if isinstance(story.get("story_seed"), dict)
            else (research.get("story_seed") if isinstance(research.get("story_seed"), dict) else {})
        )

        focal_moment = (
            peak_scene.get("visual_description")
            or research.get("thumbnail_idea")
            or "Lead character discovering the decisive hidden evidence"
        )
        env_bg = (
            seed.get("setting_en")
            or peak_scene.get("visual_description")
            or "authentic atmospheric Indian setting"
        )
        key_obj = seed.get("catalyst_object_en") or "crucial revealing clue"
        comp_desc = seed.get("companion_appearance_en") or "dark shadowy figure looming in upper-left doorway"

        from app.creative.hindi_thumbnail_copy import derive_story_curiosity_hook

        hook = derive_story_curiosity_hook(story)

        return {
            "best_scene_number": peak_scene.get("scene_number") or 1,
            "focal_moment_en": focal_moment,
            "genre_style": story.get("genre") or category_id,
            "lead_character": {
                "name": name,
                "position": "right foreground",
                "facial_expression": "wide expressive eyes, intense emotional reaction, sharp focus",
                "pose_action": f"holding {key_obj} in dramatic rim light",
                "appearance_en": desc,
            },
            "supporting_element": {
                "description": comp_desc,
                "position": "upper-left midground",
            },
            "key_story_object": key_obj,
            "environment_background": env_bg,
            "camera_framing": "cinematic medium close-up, 35mm anamorphic lens still, shallow depth of field",
            "hindi_headline": hook,
            "hindi_suspense": "",
        }
