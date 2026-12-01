from __future__ import annotations

import logging
from typing import Any

from app.ai.providers import LLMRouter
from app.ai.story_seed_engine import StoryHistoryRegistry, build_seed_topic, pick_unique_seed
from app.content.categories import get_category
from app.database import Repository, session_scope
from app.youtube.recent_uploads import fetch_recent_youtube_uploads

logger = logging.getLogger(__name__)

GENRES = [
    "emotional",
    "moral",
    "mystery",
    "suspense",
    "horror",
    "motivational",
    "family",
    "children",
]


class TopicResearcher:
    """Suggests original, non-repeating story topics using combinatorial seeds & history."""

    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()

    def suggest_topic(
        self,
        language: str,
        genre: str,
        is_short: bool,
        avoid_topics: list[str] | None = None,
        *,
        category_id: str | None = None,
        topic_hint: str | None = None,
    ) -> dict[str, Any]:
        cat_id = category_id or genre or "moral"
        lessons: list[str] = []
        with session_scope() as session:
            for row in Repository(session).get_recent_lessons(15):
                lessons.append(f"[{row.category}] {row.lesson}")

        history = StoryHistoryRegistry()
        avoid: list[str] = list(avoid_topics or [])
        for t in history.known_titles():
            if t and t not in avoid:
                avoid.append(t)
        if not avoid_topics:
            for vid in fetch_recent_youtube_uploads(30):
                t = vid.get("title")
                if t and t not in avoid:
                    avoid.append(t)

        seed = pick_unique_seed(cat_id, external_titles=avoid, history=history)
        cat_obj = get_category(cat_id)

        prompt = f"""You are an elite Indian thriller novelist, Bollywood screenplay strategist, and high-retention YouTube content creator.
Language: {language}
Category: {cat_id} ({cat_obj.name_hi})
Genre: {genre}
Format: {"YouTube Short (under 60s narration)" if is_short else "Long-form (6-12 min narration)"}

MANDATORY UNIQUE STORY UNIVERSE SEED (MUST BUILD AROUND THIS EXACT SETTING, CHARACTERS & OBJECT — NEVER DEFAULT TO राघव/राहुल/माया/रोहन OR REPEAT PAST STORIES):
- Setting: {seed.setting_hi}
- Lead Character: {seed.protagonist_name} ({seed.protagonist_role_hi})
- Companion: {seed.companion_name} ({seed.companion_role_hi})
- Antagonist/Suspect: {seed.antagonist_name} ({seed.antagonist_role_hi})
- Catalyst Clue/Object: {seed.catalyst_object_hi}
- Conflict & Stakes: {seed.conflict_stake_hi}
- Weather/Time: {seed.time_weather_hi}
- Twist Direction: {seed.twist_hook_hi}

STRICT PROHIBITION - REJECT GENERIC CONCEPTS:
- NO repeated poor girl/rich boy love stories.
- NO generic mother-son sacrifice melodrama.
- NO predictable village moral lectures.
- NO repetitive ghost/daayan stories.
- NO stories where everything is obvious from the start.

CONCEPT EVALUATION CRITERIA:
1. Originality (fresh Indian setting and unique dilemma)
2. Curiosity & Cold Hook (first 10 seconds shock factor)
3. Suspense (escalating tension every 30-45s)
4. Emotional impact (relatable characters with believable stakes)
5. Twist potential (foreshadowed, mind-bending resolution)
6. Thumbnail potential (high click-through-rate visual intrigue)

Past lessons from this channel (apply them):
{chr(10).join(lessons) if lessons else "None yet."}

Titles/topics to AVOID (already used recently — NEVER repeat or paraphrase):
{", ".join(avoid[:20]) if avoid else "None specified."}

User topic hint (incorporate if set): {topic_hint or "none"}

Respond with JSON only:
{{
  "main_topic": "Gripping unique Hindi title/concept incorporating the seed setting/object",
  "audience_hook": "Shocking 0-10 second opening incident or dialogue",
  "conflict_and_stakes": "Central dilemma and what the characters stand to lose",
  "planned_twist": "Unexpected but logical plot reversal with planted clues",
  "search_intent": "Why viewers are drawn to this theme",
  "content_gap": "What makes this different from generic YouTube stories",
  "suggested_keywords": ["...", "..."],
  "thumbnail_idea": "Intense visual moment for thumbnail",
  "uniqueness_note": "Why this is original and addictive"
}}"""

        try:
            response = self.llm.complete(
                prompt,
                system="You are an elite Indian story creator and YouTube retention specialist. Output valid JSON only. 100% original, unpredictable concepts only.",
                json_mode=True,
            )
            parsed = self.llm.parse_json(response.text)
            main_t = (parsed.get("main_topic") or "").strip()
            if not main_t or history.is_duplicate(main_t, parsed.get("conflict_and_stakes", ""), external_titles=avoid):
                short_place = seed.setting_hi.split(" का ")[0].split(" की ")[0].split(" के ")[0].strip()
                short_obj = seed.catalyst_object_hi.split(" और ")[0].strip()
                parsed["main_topic"] = f"{short_place} का अनसुलझा सच: {short_obj} ({seed.protagonist_name})"
            parsed["story_seed"] = seed.to_dict()
            return parsed
        except Exception as exc:
            logger.warning("Topic research LLM failed: %s. Using unique seed-driven topic.", exc)
            return build_seed_topic(
                cat_id,
                seed,
                topic_hint=topic_hint,
                external_titles=avoid,
                history=history,
            )
