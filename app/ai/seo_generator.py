from __future__ import annotations

import logging
from typing import Any

from app.ai.providers import LLMRouter

logger = logging.getLogger(__name__)


class SEOGenerator:
    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()

    def generate(self, story: dict[str, Any], language: str) -> dict[str, Any]:
        research = story.get("research", {})
        hindi_rule = ""
        if language == "hi":
            hindi_rule = (
                "- recommended_title, title_variations, and description opening MUST be Hindi (Devanagari)\n"
                "- tags may mix Hindi and romanized Hindi keywords for search\n"
            )

        prompt = f"""Create YouTube SEO metadata for an original story video.
Language: {language}
Title: {story.get("title")}
Synopsis: {story.get("synopsis")}
Topic research: {research}

Rules:
{hindi_rule}
- Optimize for Indian YouTube search + suggested feed: curiosity titles, emotional keywords
- Natural keyword use, no stuffing; mix Hindi + common romanized search terms in tags
- 5 title variations (max 95 chars), pick one recommended — highest CTR without misleading
- Description: first 2 lines = hook + main keyword; then story promise; chapters if long-form
- 15-25 relevant tags
- Hashtags (3-8)
- Category ID (YouTube numeric string, e.g. 24 Entertainment)
- Playlist name suggestion

JSON schema:
{{
  "main_topic": "...",
  "keywords": ["..."],
  "long_tail_keywords": ["..."],
  "title_variations": ["..."],
  "recommended_title": "...",
  "description": "...",
  "tags": ["..."],
  "hashtags": ["..."],
  "category_id": "24",
  "playlist_suggestion": "...",
  "chapters": [{{"time": "00:00", "title": "..."}}]
}}"""

        try:
            response = self.llm.complete(prompt, system="Output JSON only.", json_mode=True)
            return self.llm.parse_json(response.text)
        except Exception as exc:
            logger.warning("SEO generation LLM failed (%s). Using procedural SEO.", exc)
            title = story.get("title") or "हिंदी प्रेरक और रहस्यमयी कहानी"
            return {
                "main_topic": title,
                "keywords": ["hindi story", "kahaniya", "moral stories in hindi", "hindi kahaniya"],
                "long_tail_keywords": ["heart touching hindi story", "best hindi kahani 2026", "suspense kahani"],
                "title_variations": [
                    f"{title} | दिल छू लेने वाली हिंदी कहानी",
                    f"{title} - सच्ची घटना पर आधारित",
                    f"ज़रूर सुनें: {title} | Hindi Kahaniya",
                    f"{title} (एक अनोखी दास्तान)",
                    f"कर्मों का हिसाब: {title}",
                ],
                "recommended_title": f"{title} | दिल छू लेने वाली हिंदी कहानी",
                "description": f"{title}\n\n{story.get('synopsis', 'एक दिलचस्प और दिल को छू लेने वाली हिंदी कहानी।')}\n\nअगर आपको यह कहानी पसंद आए तो लाइक और सब्सक्राइब ज़रूर करें!\n\n#HindiKahaniya #MoralStories #HindiStories",
                "tags": ["hindi kahaniya", "hindi stories", "moral story", "kahani", "hindi kahani", "story in hindi"],
                "hashtags": ["#HindiKahaniya", "#HindiStories", "#Kahani", "#MoralStories"],
                "category_id": "24",
                "playlist_suggestion": "सर्वश्रेष्ठ हिंदी कहानियाँ",
                "chapters": [{"time": "00:00", "title": "कहानी की शुरुआत"}, {"time": "02:30", "title": "रहस्य और मोड़"}, {"time": "05:00", "title": "सीख और अंत"}],
            }

    def generate_full_package(
        self,
        story: dict[str, Any],
        language: str,
        *,
        category_id: str,
        topic_research: dict[str, Any],
        thumbnail_text: str | None = None,
    ) -> dict[str, Any]:
        if category_id == "detective_riddle" or story.get("content_category_id") == "detective_riddle":
            return self._generate_detective_riddle_seo(
                story, thumbnail_text=thumbnail_text
            )

        base = self.generate(story, language)
        titles = base.get("title_variations") or []
        if len(titles) < 5:
            titles = titles + [base.get("recommended_title", "")] * (5 - len(titles))

        prompt = f"""You are a Hindi YouTube creative manager.
Category: {category_id}
Story title: {story.get("title")}
Synopsis: {story.get("synopsis")}
Research: {topic_research}
Thumbnail text: {thumbnail_text or ""}

Create promotional copy. Hindi Devanagari. No false claims. JSON:
{{
  "title_selection_reason": "...",
  "promotional_caption": "short social caption with curiosity",
  "pinned_comment": "one discussion question about the story",
  "hashtags_text": "#tag1 #tag2 ...",
  "seo_report": {{
    "primary_keyword": "...",
    "secondary_keywords": ["..."],
    "search_intent": "...",
    "audience_fit": "...",
    "competition_note": "..."
  }}
}}"""
        try:
            extra = self.llm.complete(prompt, system="Valid JSON only.", json_mode=True)
            extra_data = self.llm.parse_json(extra.text)
        except Exception as exc:
            logger.warning("Creative SEO LLM failed (%s). Using base SEO copy.", exc)
            extra_data = {
                "title_selection_reason": "High CTR emotional hook",
                "promotional_caption": f"सुनिए {story.get('title')} की यह अनोखी दास्तान...",
                "pinned_comment": "आपको इस कहानी में कौन सा पात्र सबसे अच्छा लगा? कमेंट में ज़रूर बताएं!",
                "hashtags_text": "#HindiKahaniya #HindiStories #StoriesInHindi",
                "seo_report": {
                    "primary_keyword": "hindi kahaniya",
                    "secondary_keywords": ["moral story", "hindi story"],
                    "search_intent": "Audience looking for emotional life lessons",
                    "audience_fit": "General Hindi storytelling audience",
                    "competition_note": "Authentic narrative structure",
                },
            }

        return {
            **base,
            "title_variations": titles[:5],
            "title_selection_reason": extra_data.get("title_selection_reason"),
            "promotional_caption": extra_data.get("promotional_caption"),
            "pinned_comment": extra_data.get("pinned_comment"),
            "hashtags_text": extra_data.get("hashtags_text"),
            "seo_report": extra_data.get("seo_report"),
            "selected_title": base.get("recommended_title"),
        }

    def _generate_detective_riddle_seo(
        self, story: dict[str, Any], *, thumbnail_text: str | None = None
    ) -> dict[str, Any]:
        """Dedicated curiosity-driven SEO metadata + internal answer storage for Detective Shorts."""
        riddle = story.get("riddle_spec") or {}
        sol = story.get("internal_solution") or {}
        arch = story.get("video_archetype") or riddle.get("video_archetype") or "truth_lie"
        sub_hi = riddle.get("sub_category_hi") or "जासूसी पहेली"
        suspects = riddle.get("suspects") or []
        n_susp = len(suspects)
        hashtags = [
            "#HindiRiddles",
            "#DetectiveRiddle",
            "#BrainTeaser",
            "#IQTest",
            "#Mystery",
            "#Paheli",
            "#Shorts",
        ]
        hashtags_text = " ".join(hashtags)
        if arch == "escape_door":
            titles = [
                "कौन सा दरवाज़ा आपको ज़िंदा बचाएगा? 🚪 #Shorts",
                "3 दरवाज़े, सिर्फ़ 1 सुरक्षित रास्ता! #Shorts",
                "5 सेकंड में सही दरवाज़ा चुनें! 🧠 #Shorts",
                story.get("title") or "एस्केप रूम पहेली सुलझाओ! #Shorts",
            ]
            pinned = "आप कौन सा दरवाज़ा चुनेंगे — 1, 2 या 3? वजह कमेंट में लिखिए! 🚪👇"
            default_thumb = "कौन सा दरवाज़ा?"
        elif arch == "iq_sequence":
            titles = [
                "99% लोग इस IQ पहेली में फेल! 🧠 #Shorts",
                "5 सेकंड में अगला नंबर बताओ! 🔢 #Shorts",
                "सिर्फ़ तेज़ दिमाग वाले ही पैटर्न तोड़ पाएंगे! ⚡ #Shorts",
                story.get("title") or "IQ टेस्ट चैलेंज! #Shorts",
            ]
            pinned = "सवालिया निशान की जगह कौन सा नंबर आएगा? A, B, C या D कमेंट में लिखें! 🧠👇"
            default_thumb = "अगला नंबर क्या?"
        else:
            count_lbl = n_susp or 3
            titles = [
                f"इन {count_lbl} में चोर कौन है? 🕵️ #Shorts",
                "सिर्फ एक इंसान झूठ बोल रहा है! #Shorts",
                "क्या आप 5 सेकंड में चोर पकड़ सकते हैं? 🔍 #Shorts",
                f"{sub_hi}: इस रहस्य को सुलझाकर दिखाओ! #Shorts",
                story.get("title") or "असली अपराधी पहचानो! 🧠 #Shorts",
            ]
            pinned = "आपका जवाब क्या है? A, B या C — नाम और वजह कमेंट में लिखिए! 🕵️👇"
            default_thumb = "चोर कौन है?"
        rec_title = story.get("title") or titles[0]
        synopsis = story.get("synopsis") or f"{riddle.get('location_hi', '')} का रहस्यमयी केस।"
        description = (
            f"{rec_title}\n\n"
            f"{synopsis}\n\n"
            "पहेली को ध्यान से समझिए और अपना जवाब कमेंट में लिखिए!\n\n"
            f"{hashtags_text}"
        )
        return {
            "main_topic": sub_hi,
            "keywords": [
                "hindi riddles",
                "detective riddle",
                "paheli in hindi",
                "brain teaser",
                "iq test hindi",
                "mystery shorts",
            ],
            "long_tail_keywords": [
                "chor kaun hai paheli",
                "hindi detective mystery shorts",
                "logical puzzle in hindi",
            ],
            "title_variations": titles,
            "recommended_title": rec_title[:95],
            "selected_title": rec_title[:95],
            "description": description,
            "tags": [
                "hindi riddles",
                "detective riddle",
                "paheli",
                "brain teaser",
                "iq test",
                "mystery shorts",
                "hindi mystery",
                "chor kaun hai",
                "shorts",
            ],
            "hashtags": hashtags,
            "hashtags_text": hashtags_text,
            "category_id": "24",
            "playlist_suggestion": "हिंदी जासूसी पहेलियाँ (Detective Riddles)",
            "pinned_comment": pinned,
            "thumbnail_headline": thumbnail_text or default_thumb,
            "title_selection_reason": "High-curiosity interactive detective challenge for Hindi Shorts",
            "promotional_caption": f"{rec_title} — क्या आप 5 सेकंड में पकड़ पाएंगे?",
            "internal_solution": {
                "correct_answer_id": sol.get("correct_answer_id"),
                "correct_answer_name": sol.get("correct_answer_name"),
                "logical_explanation_hi": sol.get("logical_explanation_hi"),
            },
            "seo_report": {
                "primary_keyword": "hindi riddles",
                "secondary_keywords": ["detective riddle", "paheli", "iq test"],
                "search_intent": "Interactive Hindi logic & detective puzzle Shorts",
                "audience_fit": "Hindi-speaking brain teaser & mystery viewers",
                "competition_note": "Mathematically validated single-answer riddle",
            },
        }
