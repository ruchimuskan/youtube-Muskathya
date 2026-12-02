from __future__ import annotations

import logging
import random
from collections import Counter
from dataclasses import dataclass
from typing import Any

from app.ai.providers import LLMRouter
from app.ai.story_seed_engine import StoryHistoryRegistry, pick_unique_seed
from app.content.categories import CATEGORIES, get_category
from app.content.category_config import load_category_config
from app.database import Repository, session_scope
from sqlalchemy import desc, select
from app.database.models import StoryProject, VideoPerformanceSnapshot
from app.youtube.recent_uploads import fetch_recent_youtube_uploads, infer_category_from_video

logger = logging.getLogger(__name__)


@dataclass
class CategorySelection:
    category_id: str
    category_name_hi: str
    legacy_genre: str
    format_mode: str
    target_duration_sec: int
    is_short: bool
    min_scenes: int
    max_scenes: int
    visual_style: str
    selection_reason: str
    topic_research: dict[str, Any]


class CategorySelector:
    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()
        self.config = load_category_config()
        self._yt_uploads_cache: list[dict[str, str]] | None = None

    def _recent_youtube_uploads(self) -> list[dict[str, str]]:
        if self._yt_uploads_cache is None:
            self._yt_uploads_cache = fetch_recent_youtube_uploads(50)
        return self._yt_uploads_cache

    def _recent_category_history(
        self, enabled: list[str], limit: int = 12
    ) -> tuple[Counter[str], list[str]]:
        """Returns (counts, ordered_recent_categories) from local DB + YouTube uploads."""
        counts: Counter[str] = Counter()
        ordered: list[str] = []
        with session_scope() as session:
            rows = list(
                session.scalars(select(StoryProject).order_by(desc(StoryProject.created_at)).limit(limit))
            )
            for row in rows:
                sj = row.story_json or {}
                cid = sj.get("content_category_id") or row.genre
                if cid in CATEGORIES:
                    counts[cid] += 1
                    ordered.append(cid)

        for vid in self._recent_youtube_uploads():
            cid = infer_category_from_video(vid, enabled)
            if cid:
                counts[cid] += 1
                ordered.append(cid)
        return counts, ordered

    def _recent_category_counts(self, limit: int = 12) -> Counter[str]:
        counts, _ = self._recent_category_history(list(CATEGORIES.keys()), limit=limit)
        return counts

    def _performance_by_genre(self) -> dict[str, float]:
        """Lightweight: average views per category when analytics snapshots exist."""
        scores: dict[str, list[float]] = {}
        try:
            with session_scope() as session:
                stories = {
                    s.id: (s.story_json or {}).get("content_category_id", s.genre)
                    for s in session.scalars(select(StoryProject)).all()
                }
                from app.database.models import VideoAsset

                for snap in session.scalars(select(VideoPerformanceSnapshot)).all():
                    asset = session.get(VideoAsset, snap.video_asset_id)
                    if not asset or not asset.story_id:
                        continue
                    cid = stories.get(asset.story_id, "moral")
                    views = float((snap.metrics or {}).get("views", 0))
                    scores.setdefault(cid, []).append(views)
        except Exception as exc:
            logger.debug("Performance by genre skipped: %s", exc)
        return {k: (sum(v) / len(v) if v else 0) for k, v in scores.items()}

    def _weighted_choice(self, enabled: list[str], weights: dict[str, float]) -> str:
        recent, ordered_recent = self._recent_category_history(enabled)
        perf = self._performance_by_genre()

        exclude_n = min(len(enabled) - 1, 4)
        recent_block: set[str] = set()
        for cid in ordered_recent:
            if cid in enabled and cid not in recent_block:
                recent_block.add(cid)
                if len(recent_block) >= exclude_n:
                    break

        pool = [c for c in enabled if c not in recent_block] or enabled
        adjusted: dict[str, float] = {}
        for cid in pool:
            base = weights.get(cid, get_category(cid).default_weight)
            penalty = 0.5 ** recent.get(cid, 0)
            boost = 1.0 + min(perf.get(cid, 0) / 10_000.0, 0.25)
            adjusted[cid] = max(base * penalty * boost, 0.01)
        ids = list(adjusted.keys())
        probs = [adjusted[i] for i in ids]
        return random.choices(ids, weights=probs, k=1)[0]

    def _resolve_format(self, format_override: str | None = None) -> tuple[str, int, int, bool, int, int]:
        from app.content.categories import format_duration_range
        from app.config import get_settings

        settings = get_settings()
        if format_override in ("short", "long", "extended"):
            mode = format_override
        else:
            mode = self.config.get("video_format_mode", "long")
            if settings.shorts_ratio > 0 and random.random() < settings.shorts_ratio:
                mode = "short"
            if mode == "auto":
                mode = random.choices(["long", "extended", "short"], weights=[0.7, 0.2, 0.1], k=1)[0]
        lo, hi, min_sc, max_sc = format_duration_range(mode)
        if mode == "short":
            return mode, random.randint(lo, hi), 1, True, min_sc, max_sc
        # Respect global min/max from settings but guard against min > max crash
        eff_lo = max(lo, settings.video_min_duration_sec if mode == "long" else lo)
        eff_hi = min(hi, settings.video_max_duration_sec if mode == "long" else hi)
        if eff_lo > eff_hi:
            # settings min/max inconsistent with format range — use format range directly
            eff_lo, eff_hi = lo, hi
        target = random.randint(eff_lo, eff_hi)
        return mode, target, 1, False, min_sc, max_sc

    def select(
        self,
        *,
        topic_hint: str | None = None,
        format_mode: str | None = None,
        category_override: str | None = None,
    ) -> CategorySelection:
        fmt_mode, duration, aspect_dummy, is_short, min_sc, max_sc = self._resolve_format(format_mode)
        manual = category_override or self.config.get("manual_category_id")
        enabled = [c for c in (self.config.get("enabled_categories") or []) if c in CATEGORIES]
        if not is_short:
            enabled = [c for c in enabled if c != "detective_riddle"]
        if not enabled:
            enabled = ["moral"]

        weights = self.config.get("category_weights") or {}
        if manual and manual in CATEGORIES:
            category_id = manual
            reason = f"Selected category: {manual}"
        elif self.config.get("auto_category_selection", True):
            category_id = self._weighted_choice(enabled, weights)
            recent = dict(self._recent_category_counts())
            reason = (
                f"Auto-selected {category_id} using distribution weights, "
                f"recent mix {recent}, avoiding over-repeat."
            )
        else:
            category_id = enabled[0]
            reason = "Auto selection off; using first enabled category."

        category = get_category(category_id)
        if category_id == "detective_riddle":
            fmt_mode, is_short = "short", True
            duration = 45
            min_sc, max_sc = 5, 8
        visual = self.config.get("visual_style_override") or category.visual_style

        if category_id == "detective_riddle":
            topic = {"main_topic": topic_hint or "जासूसी पहेली और रहस्य", "search_intent": "Detective Riddle Shorts"}
        else:
            topic = self._research_topic(category_id, category.legacy_genre, is_short, topic_hint)
        reason += f" Topic: {topic.get('main_topic', '')}. Intent: {topic.get('search_intent', '')}"

        with session_scope() as session:
            Repository(session).audit(
                "category_selected",
                "content",
                category_id,
                {"reason": reason, "topic": topic},
            )

        return CategorySelection(
            category_id=category_id,
            category_name_hi=category.name_hi,
            legacy_genre=category.legacy_genre,
            format_mode=fmt_mode,
            target_duration_sec=duration,
            is_short=is_short,
            min_scenes=min_sc,
            max_scenes=max_sc,
            visual_style=visual,
            selection_reason=reason,
            topic_research=topic,
        )

    def _research_topic(
        self, category_id: str, genre: str, is_short: bool, topic_hint: str | None = None
    ) -> dict[str, Any]:
        from app.ai.topic_researcher import TopicResearcher

        yt_titles = [v.get("title", "") for v in self._recent_youtube_uploads() if v.get("title")]
        researcher = TopicResearcher(self.llm)
        return researcher.suggest_topic(
            language="hi",
            genre=genre,
            is_short=is_short,
            avoid_topics=yt_titles,
            category_id=category_id,
            topic_hint=topic_hint,
        )
