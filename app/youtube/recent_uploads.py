from __future__ import annotations

import logging
import os
import re
from typing import Any

from app.content.categories import CATEGORIES

logger = logging.getLogger(__name__)


def fetch_recent_youtube_uploads(max_results: int = 25) -> list[dict[str, str]]:
    """
    Fetch recent uploaded video titles/descriptions from the connected YouTube channel.
    Non-fatal: returns [] immediately if OAuth is unavailable, offline, or in tests.
    """
    if os.getenv("PYTEST_CURRENT_TEST"):
        return []
    try:
        import google_auth_httplib2
        import httplib2
        from googleapiclient.discovery import build
        from app.youtube.oauth import YouTubeOAuth

        oauth = YouTubeOAuth()
        if not oauth._token_path().exists():
            return []
        creds = oauth.load_credentials()
        if not creds or creds.expired:
            return []

        authed_http = google_auth_httplib2.AuthorizedHttp(creds, http=httplib2.Http(timeout=6))
        yt = build("youtube", "v3", http=authed_http, cache_discovery=False)
        ch = yt.channels().list(part="contentDetails", mine=True).execute()
        items = ch.get("items") or []
        if not items:
            return []
        uploads_id = items[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        if not uploads_id:
            return []

        results: list[dict[str, str]] = []
        page_token: str | None = None
        while len(results) < max_results:
            batch_size = min(50, max_results - len(results))
            pl = (
                yt.playlistItems()
                .list(
                    part="snippet",
                    playlistId=uploads_id,
                    maxResults=max(1, batch_size),
                    pageToken=page_token,
                )
                .execute()
            )
            for it in pl.get("items") or []:
                sn = it.get("snippet") or {}
                vid = (sn.get("resourceId") or {}).get("videoId") or ""
                title = (sn.get("title") or "").strip()
                desc = (sn.get("description") or "").strip()
                if title:
                    results.append(
                        {
                            "video_id": vid,
                            "title": title,
                            "description": desc,
                            "published_at": sn.get("publishedAt") or "",
                        }
                    )
            page_token = pl.get("nextPageToken")
            if not page_token:
                break
        return results
    except Exception as exc:
        logger.debug("Skipping YouTube recent uploads lookup: %s", exc)
        return []


def infer_category_from_video(
    video: dict[str, Any], enabled_categories: list[str] | None = None
) -> str | None:
    """Infer content category_id from an uploaded video's title/description."""
    text = f"{video.get('title', '')}\n{video.get('description', '')}"
    lower = text.lower()
    allowed = set(enabled_categories or CATEGORIES.keys())

    m = re.search(r"(?:\[category:|#cat_)([a-z0-9_]+)", lower)
    if m and m.group(1) in allowed:
        return m.group(1)

    for cid in allowed:
        cat = CATEGORIES.get(cid)
        if not cat:
            continue
        if cat.name_hi in text:
            return cid
        en_norm = (
            cat.name_en.lower()
            .replace("&", "")
            .replace("stories", "")
            .replace("mystery", "")
            .strip()
        )
        if cid.replace("_", " ") in lower or (len(en_norm) >= 6 and en_norm in lower):
            return cid

    keyword_map = {
        "horror_mystery": ("हवेली", "haveli", "भयानक", "खौफ", "भूत", "horror", "परछाई"),
        "suspense_thriller": ("सस्पेंस", "थ्रिलर", "राज़", "thriller", "suspense", "साजिश"),
        "moral": ("सीख", "नैतिक", "moral", "ईमानदारी"),
        "emotional_family": ("परिवार", "माँ", "पिता", "रिश्त", "family", "emotional"),
        "inspirational": ("प्रेरणा", "संघर्ष", "सफलता", "motivational"),
        "raja_rani_fantasy": ("राजा", "रानी", "महल", "सिंहासन", "king", "palace"),
        "kids_animal": ("बच्च", "जंगल", "शेर", "हाथी", "चिड़िया", "kids"),
        "village_life": ("गाँव", "सरपंच", "खेत", "किसान", "village"),
        "folk_mythology": ("पौराणिक", "लोक कथा", "मंदिर", "ऋषि"),
        "fantasy_adventure": ("जादुई", "सफ़र", "द्वीप", "खजाना", "adventure"),
        "life_lessons": ("ज़िंदगी", "रिश्ते", "दोस्ती", "करियर"),
        "indian_folk": ("लोक", "चौपाल", "दादी", "कथा"),
    }
    for cid, kws in keyword_map.items():
        if cid in allowed and any(k in lower for k in kws):
            return cid
    return None
