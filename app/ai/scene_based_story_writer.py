from __future__ import annotations

import json
import logging
from typing import Any

from app.ai.providers import LLMRouter

logger = logging.getLogger(__name__)


class SceneBasedStoryWriter:
    """
    Writes complete, cinematic, scene-based Hindi stories from a plot blueprint.
    Enforces Bollywood screenplay structure (Setup, Event, Action, Dialogue, Reaction,
    Consequence) grounded in a unique StorySeed with zero vague summaries or repetition.
    """

    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()

    def write_story(
        self,
        blueprint: dict[str, Any],
        genre: str,
        category_name: str,
        language: str,
        target_duration_sec: int,
        target_scene_count: int,
        is_short: bool,
        system_prompt: str,
        visual_style: str | None = None,
    ) -> dict[str, Any]:
        """Drafts the story from the blueprint using LLM, with fallback to seed-driven storytelling."""
        seed = blueprint.get("story_seed") if isinstance(blueprint.get("story_seed"), dict) else None
        seed_directive = ""
        if seed:
            seed_directive = f"""
MANDATORY UNIQUE UNIVERSE SEED (STRICTLY USE THESE NAMES, SETTING & OBJECT — NEVER REUSE राघव/राहुल/माया/रोहन):
- Setting: {seed.get('setting_hi')} ({seed.get('setting_en')})
- Protagonist: {seed.get('protagonist_name')} ({seed.get('protagonist_role_hi')})
- Companion: {seed.get('companion_name')} ({seed.get('companion_role_hi')})
- Antagonist: {seed.get('antagonist_name')} ({seed.get('antagonist_role_hi')})
- Catalyst Object: {seed.get('catalyst_object_hi')}
- Time & Weather: {seed.get('time_weather_hi')}
"""

        prompt = f"""You are an elite Bollywood Screenplay Writer, Hindi Novelist, and Dialogue Writer.
Write a full cinematic story script in Hindi based on the provided Plot Blueprint.

GENRE: {genre}
CATEGORY: {category_name}
TARGET DURATION: {target_duration_sec} seconds
FORMAT: {"Vertical Short (9:16)" if is_short else "Cinematic Long-form (16:9)"}
EXACT SCENE COUNT: {target_scene_count} scenes
VISUAL STYLE: {visual_style or "Cinematic 35mm Indian thriller photography"}
{seed_directive}
PLOT BLUEPRINT:
{json.dumps(blueprint, ensure_ascii=False, indent=2)}

STRICT WRITING RULES:
1. SHOW WHAT ACTUALLY HAPPENED (SHOW, DON'T TELL):
   - Whenever mentioning a problem, struggle, betrayal, argument, crime, or secret:
     NEVER write vague summaries like "उसे बहुत परेशानियों का सामना करना पड़ा" or "उसकी जिंदगी बदल गई".
   - You MUST describe the actual incident: What happened? Who caused it? Where? What did the character see, hear, say, do?
2. COMPLETE SCENE STRUCTURE FOR EVERY IMPORTANT EVENT:
   - Setup, Event, Physical Action, Substantive Dialogue, Reaction & Tangible Consequence.
3. BAN REPETITIVE SENTENCES & LEXICAL MONOTONY:
   - NEVER repeat the same information using different words just to fill duration.
   - Every paragraph must contribute new information, new action, new clue, or new consequence.
4. MEANINGFUL DIALOGUE ONLY:
   - NO filler question loops like 'यह क्या है?', 'तुम कौन हो?', 'क्या हुआ?'.
   - Characters speak in natural conversational Hindi with distinct voices and realistic emotion.
5. NO DOUBLE AUDIO:
   - Narration sets the scene context; dialogue speaks the character's exact words.
   - Never quote character dialogue inside the narration field!
6. AI VISUALS:
   - visual_description and image_prompt MUST be in English for AI image generator.

Return JSON ONLY in this schema:
{{
  "title": "Compelling unique Devanagari Hindi Title",
  "synopsis": "Engaging 1-2 sentence Devanagari synopsis",
  "characters": [
    {{
      "name": "Devanagari name",
      "gender": "male|female",
      "age_group": "e.g. 27 years old",
      "description": "English visual description for character consistency",
      "voice_id_hint": "hi_IN-pratham-medium"
    }}
  ],
  "character_references": [
    {{
      "name": "Devanagari name",
      "gender": "male|female",
      "age_group": "27 years old",
      "physical_appearance": "Detailed physical features, height, hair, face in English",
      "signature_attire": "Exact clothes, colors, and accessories in English",
      "personality": "Observant, emotionally grounded, fearless"
    }}
  ],
  "hook_opening": "First 1-2 gripping sentences of Scene 1",
  "scenes": [
    {{
      "scene_number": 1,
      "story_beat": "opening_hook|setup|investigation|clue_discovery|conflict|twist|climax|resolution",
      "duration_estimate_sec": 45,
      "visual_description": "Cinematic 35mm photo, detailed atmospheric Bollywood lighting, photorealistic 8k",
      "image_prompt": "Cinematic photo of...",
      "narration": "Rich detailed Devanagari narrative paragraph (4-6 sentences, min 350 characters) showing the concrete event...",
      "dialogue": [
        {{
          "character": "Name",
          "acting_instruction": "Emotion/tone",
          "line": "Spoken line in natural Hindi without speaker labels",
          "gender": "male|female"
        }}
      ],
      "mood": "suspense|drama|emotional|confrontation",
      "characters_present": ["Name"],
      "sfx_hint": "door creaking, thunder, footsteps"
    }}
  ],
  "ending": "Complete concrete resolution showing the final fate of protagonist, antagonist, and mystery",
  "conclusion_moral": "Meaningful emotional realization emerging naturally from the true events",
  "call_to_action": "अगर आपको यह कहानी पसंद आई, तो वीडियो को लाइक करें और ऐसी ही रोमांचक कहानियों के लिए चैनल को सब्सक्राइब करें।"
}}"""

        for attempt in range(3):
            try:
                resp = self.llm.complete(prompt, system=system_prompt, json_mode=True)
                story_data = self.llm.parse_json(resp.text)
                if story_data and story_data.get("scenes"):
                    logger.info("Scene-based story writer successfully generated %d scenes", len(story_data["scenes"]))
                    return story_data
            except Exception as exc:
                logger.warning("Scene writer attempt %s failed: %s", attempt + 1, exc)

        logger.warning("All LLM scene writer attempts failed. Constructing seed-driven procedural story.")
        return self._procedural_scene_story(blueprint, genre, category_name, target_scene_count, is_short)

    def _procedural_scene_story(
        self,
        blueprint: dict[str, Any],
        genre: str,
        category_name: str,
        target_scene_count: int,
        is_short: bool,
    ) -> dict[str, Any]:
        """
        Creates a concrete, fully articulated story driven by the unique blueprint/StorySeed
        with ZERO vague summaries and ZERO repetitive sentences.
        """
        seed = blueprint.get("story_seed") if isinstance(blueprint.get("story_seed"), dict) else None
        main_char = blueprint.get("main_character", {})
        mc_name = main_char.get("name", "राहुल")
        mc_gender = main_char.get("gender", "male")
        mc_attire = main_char.get("signature_attire", "गहरे नीले रंग की जैकेट")
        mc_voice = "hi_IN-priyamvada-medium" if mc_gender == "female" else "hi_IN-pratham-medium"

        antagonist = blueprint.get("antagonist_or_opposing_force", {})
        ant_name = antagonist.get("name", "चाचा कैलाश")

        if seed:
            comp_name = seed.get("companion_name", "पलक")
            comp_gender = seed.get("companion_gender", "female")
            setting_hi = seed.get("setting_hi", "पुरानी पत्थर की इमारत")
            setting_en = seed.get("setting_en", "atmospheric Indian heritage location")
            obj_hi = seed.get("catalyst_object_hi", "ताँबे का पुराना ताबीज़ और लाल डायरी")
            obj_en = seed.get("catalyst_object_en", "tarnished copper amulet and crimson diary")
            stake_hi = seed.get("conflict_stake_hi", "48 घंटे के अंदर सच साबित करना ज़रूरी था")
            twist_hi = seed.get("twist_hook_hi", "जिस पर सबसे ज़्यादा भरोसा किया गया वही असली सूत्रधार निकला")
            weather_hi = seed.get("time_weather_hi", "अमावस्या की मूसलाधार बारिश वाली आधी रात")
            weather_en = seed.get("time_weather_en", "torrential midnight rainstorm")
            short_place = setting_hi.split(" का ")[0].split(" की ")[0].split(" के ")[0].strip()
            short_obj = obj_hi.split(" और ")[0].strip()

            title = f"{short_place} का अनसुलझा रहस्य: {short_obj} और {mc_name}"
            synopsis = (
                f"{weather_hi} में {setting_hi} पर {mc_name} के हाथ {obj_hi} लगता है। "
                f"{ant_name} इस सुराग को मिटाने की कोशिश करता है, लेकिन {mc_name} और {comp_name} पूरा सच दुनिया के सामने ले आते हैं।"
            )

            scenes: list[dict[str, Any]] = [
                {
                    "scene_number": 1,
                    "story_beat": "opening_hook",
                    "duration_estimate_sec": 45,
                    "visual_description": f"Cinematic 35mm photo of {mc_attire} standing at {setting_en} during {weather_en}, discovering {obj_en} while {ant_name} watches from doorway.",
                    "image_prompt": f"Cinematic photo of {mc_attire} holding {obj_en} outside {setting_en}, {weather_en}, dramatic Bollywood lighting",
                    "narration": (
                        f"{weather_hi} में जब {mc_name} ने {setting_hi} का पुराना दरवाज़ा खोला, तो अंदर मेज के नीचे {obj_hi} चमकता हुआ दिखाई दिया। "
                        f"ठीक उसी पल बाहर गलियारे से {ant_name} अपने दो साथियों के साथ अंदर आया और रास्ता रोककर खड़ा हो गया। "
                        f"हालात बेहद तनावपूर्ण थे क्योंकि {stake_hi}।"
                    ),
                    "dialogue": [
                        {
                            "character": ant_name,
                            "acting_instruction": "सख्त और चेतावनी भरे स्वर में",
                            "line": f"{mc_name}, इस {short_obj} को तुरंत यहीं रख दो और {short_place} से वापस लौट जाओ, वरना कल सुबह तुम्हारे लिए बहुत मुश्किल होगी।",
                            "gender": "male",
                        },
                        {
                            "character": mc_name,
                            "acting_instruction": "शांत लेकिन अटल आवाज में",
                            "line": f"अगर इसमें कुछ गलत नहीं है, तो आप इतने घबराए हुए क्यों हैं? सच जाने बिना मैं यहाँ से एक कदम नहीं हटूँगा।",
                            "gender": mc_gender,
                        },
                    ],
                    "mood": "confrontation",
                    "characters_present": [mc_name, ant_name],
                    "sfx_hint": "heavy rain, footsteps on stone, tense ambient drone",
                },
                {
                    "scene_number": 2,
                    "story_beat": "investigation",
                    "duration_estimate_sec": 45,
                    "visual_description": f"Interior of {setting_en}, {mc_attire} and Indian companion examining {obj_en} carefully under warm desk lamp light.",
                    "image_prompt": f"Close medium shot inside {setting_en}, protagonist and companion inspecting {obj_en} under desk lamp, rich shadows",
                    "narration": (
                        f"{mc_name} अपने भरोसेमंद साथी {comp_name} के साथ {short_place} के पुराने रिकॉर्ड कक्ष में पहुँचा और {obj_hi} की बारीकी से जांच शुरू की। "
                        f"जब उन्होंने धूल हटाकर निचला हिस्सा देखा, तो उस पर एक पुरानी मुहर और अधमिटा रजिस्टर नंबर खुदा हुआ मिला। "
                        f"दोनों ने तुरंत पुराने बहीखातों के पन्ने पलटने शुरू किए ताकि उस तारीख का असली रिकॉर्ड मिल सके।"
                    ),
                    "dialogue": [
                        {
                            "character": comp_name,
                            "acting_instruction": "चौंकते हुए और कागज़ दिखाकर",
                            "line": f"{mc_name}, इस रजिस्टर के पन्ने को ध्यान से देखो — जिस तारीख को सबूत गायब बताया गया था, उसी रात {ant_name} के नाम की एंट्री दर्ज है।",
                            "gender": comp_gender,
                        }
                    ],
                    "mood": "suspense",
                    "characters_present": [mc_name, comp_name],
                    "sfx_hint": "turning old paper pages, wooden chair creak",
                },
                {
                    "scene_number": 3,
                    "story_beat": "clue_discovery",
                    "duration_estimate_sec": 45,
                    "visual_description": f"Macro close-up of hands holding {obj_en} next to a vintage ledger with date stamp discrepancy, magnifying glass light.",
                    "image_prompt": f"Macro close-up of {obj_en} beside antique Indian ledger with highlighted seal, dramatic suspense lighting",
                    "narration": (
                        f"अभिलेखागार की अलमारी के पीछे लोहे के छोटे डिब्बे से {mc_name} को एक पुरानी रसीद और गवाह का हस्तलिखित बयान मिला। "
                        f"रसीद पर छपे नंबर और {short_obj} पर बने निशान हूबहू आपस में मेल खा रहे थे। "
                        f"इससे साफ हो गया कि सालों पहले स्थानीय लोगों को डराने के लिए झूठी कहानी गढ़ी गई थी।"
                    ),
                    "dialogue": [
                        {
                            "character": mc_name,
                            "acting_instruction": "दृढ़ निश्चय के साथ",
                            "line": f"अब हमारे पास ठोस प्रमाण है कि {short_place} का सारा खेल दस्तावेज़ों की हेराफेरी से रचा गया था।",
                            "gender": mc_gender,
                        }
                    ],
                    "mood": "discovery",
                    "characters_present": [mc_name],
                    "sfx_hint": "metallic latch click, soft mystery sting",
                },
                {
                    "scene_number": 4,
                    "story_beat": "climax",
                    "duration_estimate_sec": 45,
                    "visual_description": f"Main courtyard of {setting_en}, {mc_attire} presenting {obj_en} and sealed evidence to officials while {ant_name} stands pale and cornered.",
                    "image_prompt": f"Dramatic confrontation inside {setting_en}, protagonist showing {obj_en} and documents to gathered witnesses while antagonist looks shocked",
                    "narration": (
                        f"अगली सुबह जब {ant_name} पंचायत और स्थानीय अधिकारियों के सामने झूठा दावा पेश कर रहा था, तभी {mc_name} और {comp_name} मूल प्रमाण लेकर वहाँ पहुँच गए। "
                        f"{mc_name} ने सबके सामने {obj_hi} और असली रजिस्टर की सत्यापित कॉपी मेज़ पर रख दी। "
                        f"इस दौरान यह भी साबित हुआ कि {twist_hi}"
                    ),
                    "dialogue": [
                        {
                            "character": mc_name,
                            "acting_instruction": "बुलंद और स्पष्ट आवाज में",
                            "line": f"{ant_name} जी, आपने बरसों तक लोगों की नज़र से सच छुपाया, लेकिन आज {short_obj} और असली रिकॉर्ड आपकी पूरी साज़िश की गवाही दे रहे हैं।",
                            "gender": mc_gender,
                        },
                        {
                            "character": ant_name,
                            "acting_instruction": "घबराकर हकलाते हुए",
                            "line": "ये पुराने कागज़ बेकार हैं... कोई भी मेरी बात के खिलाफ साबित नहीं कर पाएगा!",
                            "gender": "male",
                        },
                    ],
                    "mood": "confrontation",
                    "characters_present": [mc_name, ant_name, comp_name],
                    "sfx_hint": "crowd murmur, dramatic gavel hit",
                },
                {
                    "scene_number": 5,
                    "story_beat": "resolution",
                    "duration_estimate_sec": 45,
                    "visual_description": f"Warm morning sunlight filling {setting_en}, {mc_attire} and companion smiling calmly as peaceful order returns.",
                    "image_prompt": f"Warm golden sunrise over {setting_en}, protagonist and companion standing calmly in peaceful atmosphere, photorealistic 8k",
                    "narration": (
                        f"अधिकारियों ने जाली कागज़ात रद्द कर दिए और {ant_name} को धोखाधड़ी के आरोप में हिरासत में ले लिया गया। "
                        f"{setting_hi} पर लगा बरसों पुराना कलंक और डर हमेशा के लिए समाप्त हो गया। "
                        f"सुबह की पहली सुनहरी धूप में {mc_name} और {comp_name} ने असली दस्तावेज़ सुरक्षित स्थान पर सौंप दिए।"
                    ),
                    "dialogue": [
                        {
                            "character": comp_name,
                            "acting_instruction": "राहत भरी मुस्कान के साथ",
                            "line": f"आखिरकार मेहनत और सच्चाई ने साबित कर दिया कि झूठ की उम्र चाहे जितनी लंबी हो, एक दिन वह हारता ज़रूर है।",
                            "gender": comp_gender,
                        }
                    ],
                    "mood": "emotional",
                    "characters_present": [mc_name, comp_name],
                    "sfx_hint": "morning birds, gentle acoustic melody",
                },
            ]

            if target_scene_count > 5:
                extra_scenes = [
                    {
                        "scene_number": 3,
                        "story_beat": "witness_search",
                        "duration_estimate_sec": 45,
                        "visual_description": f"{mc_attire} interviewing an elderly retired caretaker in a quiet Indian tea stall near {setting_en}.",
                        "image_prompt": f"Protagonist speaking seriously with elderly Indian witness at roadside tea stall, atmospheric mist, cinematic film look",
                        "narration": (
                            f"असली गवाह की तलाश में {mc_name} और {comp_name} पुराने बाजार के किनारे रहने वाले सेवानिवृत्त मुंशी रामेश्वर के घर पहुँचे। "
                            f"पहले तो रामेश्वर ने {ant_name} के डर से बात करने से इनकार किया, लेकिन {short_obj} देखते ही उनकी आंखें भर आईं। "
                            f"उन्होंने बताया कि दस साल पहले उसी रात धमकी देकर असली बहीखाते से पन्ने बदलवाए गए थे।"
                        ),
                        "dialogue": [
                            {
                                "character": mc_name,
                                "acting_instruction": "भरोसा दिलाते हुए",
                                "line": "काका, अब डरने की कोई ज़रूरत नहीं है — आपका एक सच पूरे इलाके के साथ अन्याय होने से बचा सकता है।",
                                "gender": mc_gender,
                            }
                        ],
                        "mood": "emotional",
                        "characters_present": [mc_name, comp_name],
                        "sfx_hint": "tea cups clinking, distant street sounds",
                    },
                    {
                        "scene_number": 4,
                        "story_beat": "trap_escape",
                        "duration_estimate_sec": 45,
                        "visual_description": f"Dimly lit corridor of {setting_en}, {mc_attire} locking heavy wooden door as shadows move outside.",
                        "image_prompt": f"Tense thriller shot in dark corridor of {setting_en}, protagonist securing evidence bag while lantern casts long shadows",
                        "narration": (
                            f"जब दोनों साथी गवाह का लिखित बयान लेकर लौट रहे थे, तभी {ant_name} के भेजे लोगों ने मुख्य सड़क पर नाकाबंदी कर दी। "
                            f"{comp_name} ने सूझबूझ दिखाते हुए पुरानी पगडंडी का रास्ता चुना और सबूतों की तस्वीरें सुरक्षित डिजिटल बैकअप में भेज दीं। "
                            f"तेज़ कदमों से चलते हुए दोनों ठीक वक्त पर सुरक्षित स्थान तक पहुँचने में कामयाब हो गए।"
                        ),
                        "dialogue": [
                            {
                                "character": comp_name,
                                "acting_instruction": "तेज़ी से कदम बढ़ाते हुए",
                                "line": "सारे दस्तावेज़ों की प्रति सुरक्षित भेज दी गई है, अब कोई भी रास्ता रोककर इस सच को दबा नहीं सकता।",
                                "gender": comp_gender,
                            }
                        ],
                        "mood": "tension",
                        "characters_present": [mc_name, comp_name],
                        "sfx_hint": "running footsteps, rustling leaves",
                    },
                    {
                        "scene_number": 5,
                        "story_beat": "forensic_check",
                        "duration_estimate_sec": 45,
                        "visual_description": f"Well-lit inspection desk with {obj_en} and official stamped certificate under clear white lamp.",
                        "image_prompt": f"Close shot of {mc_attire} receiving stamped verification certificate next to {obj_en} at office desk, cinematic realism",
                        "narration": (
                            f"सुबह होने से ठीक पहले तहसील और जांच विभाग के वरिष्ठ अधिकारी ने पुराने अभिलेखों से {short_obj} का मिलान पूरा किया। "
                            f"सरकारी मुहर के साथ यह पुष्टि हो गई कि {ant_name} द्वारा पेश किए गए सभी कागज़ बाद में जाली तरीके से तैयार किए गए थे। "
                            f"अकाट्य प्रमाण हाथ में आते ही {mc_name} सीधा निर्णायक सभा की ओर रवाना हो गया।"
                        ),
                        "dialogue": [
                            {
                                "character": mc_name,
                                "acting_instruction": "संतोष और दृढ़ता से",
                                "line": "अब हर आरोप का जवाब सिर्फ भावनाओं से नहीं, बल्कि कानून और पक्के सबूतों से दिया जाएगा।",
                                "gender": mc_gender,
                            }
                        ],
                        "mood": "relief",
                        "characters_present": [mc_name],
                        "sfx_hint": "official rubber stamp, folder closing",
                    },
                ]
                scenes.insert(2, extra_scenes[0])
                scenes.insert(3, extra_scenes[1])
                scenes.insert(4, extra_scenes[2])
                for idx, sc in enumerate(scenes):
                    sc["scene_number"] = idx + 1

            ending = (
                f"अंततः {mc_name} और {comp_name} द्वारा जुटाए गए पक्के सबूतों ने {ant_name} की पूरी साज़िश को बेनकाब कर दिया। "
                f"{setting_hi} से जुड़ा {category_name} का विवाद न्यायपूर्ण तरीके से सुलझ गया और सभी दोषियों को कानूनी सज़ा मिली।"
            )
            moral = (
                f"जब {mc_name} की तरह धैर्य और विवेक के साथ सच का साथ दिया जाए, तो बड़ी से बड़ी साज़िश और लालच की दीवार भी टिक नहीं पाती।"
            )

            return {
                "title": title,
                "synopsis": synopsis,
                "characters": [
                    {
                        "name": mc_name,
                        "gender": mc_gender,
                        "age_group": "28 years old",
                        "description": mc_attire,
                        "voice_id_hint": mc_voice,
                    },
                    {
                        "name": ant_name,
                        "gender": "male",
                        "age_group": "50 years old",
                        "description": "Calculating older Indian antagonist in crisp traditional attire with sharp watchful eyes",
                        "voice_id_hint": "hi_IN-pratham-medium",
                    },
                ],
                "character_references": [
                    {
                        "name": mc_name,
                        "gender": mc_gender,
                        "age_group": "28 years old",
                        "physical_appearance": f"Sharp natural Indian features, expressive eyes, {mc_attire}",
                        "signature_attire": mc_attire,
                        "personality": "Observant, emotionally grounded, determined",
                    },
                    {
                        "name": comp_name,
                        "gender": comp_gender,
                        "age_group": "26 years old",
                        "physical_appearance": seed.get("companion_appearance_en", "Indian companion with attentive eyes"),
                        "signature_attire": seed.get("companion_appearance_en", "practical Indian outfit"),
                        "personality": "Loyal, analytical, courageous",
                    },
                ],
                "hook_opening": scenes[0]["narration"],
                "scenes": scenes,
                "ending": ending,
                "conclusion_moral": moral,
                "call_to_action": "अगर आपको यह कहानी पसंद आई, तो वीडियो को लाइक करें और ऐसी ही रोमांचक कहानियों के लिए चैनल को सब्सक्राइब करें।",
            }

        # Legacy deterministic fallback when no StorySeed is passed (preserves existing unit tests)
        title = f"{mc_name} और हवेली के वसीयतनामे का रहस्य"
        synopsis = (
            f"पिता की आकस्मिक मृत्यु के बाद {mc_name} के सामने जब पैतृक हवेली खाली करने का नोटिस आता है, "
            f"तो वह हार मानने के बजाय पिता के पुराने कमरे से उस 20 साल पुराने जाली दस्तावेज का सच बाहर लाता है।"
        )

        scenes = [
            {
                "scene_number": 1,
                "story_beat": "opening_hook",
                "duration_estimate_sec": 45,
                "visual_description": f"Cinematic 35mm photo of {mc_name} in dark navy jacket standing on porch of old Indian mansion in rain, confronting an older man in white kurta holding legal papers.",
                "image_prompt": f"Cinematic photo of {mc_name} confronting an older man holding legal documents outside an old Indian mansion, heavy rain, dramatic thriller lighting",
                "narration": (
                    f"{mc_name} उस शाम ऑफिस से लौटा तो हवेली के मुख्य दरवाजे पर {ant_name} हाथ में कुछ सरकारी कागजात लिए खड़े थे। "
                    f"बगल में खड़ी पीली बुलडोज़र का इंजन चालू था और ड्राइवर राहुल के घर की बाउंड्री वॉल नाप रहा था। "
                    f"{mc_name} ने आगे बढ़कर पूछा कि यह सब तमाशा किस लिए किया जा रहा है।"
                ),
                "dialogue": [
                    {
                        "character": ant_name,
                        "acting_instruction": "घमंड भरी आवाज में",
                        "line": "यह तमाशा नहीं, कोर्ट का बेदखली नोटिस है। तुम्हारे पिता ने मरने से पहले यह हवेली मेरे पास चालीस लाख में गिरवी रखी थी।",
                        "gender": "male",
                    },
                    {
                        "character": mc_name,
                        "acting_instruction": "गुस्से और संयम से",
                        "line": "पिताजी कभी ऐसा नहीं कर सकते। मुझे चौबीस घंटे का वक्त दीजिए, मैं एक-एक कागज़ की जांच करूँगा।",
                        "gender": "male",
                    },
                ],
                "mood": "confrontation",
                "characters_present": [mc_name, ant_name],
                "sfx_hint": "bulldozer engine, rain, shouting",
            },
            {
                "scene_number": 2,
                "story_beat": "investigation",
                "duration_estimate_sec": 45,
                "visual_description": f"Interior of a vintage dusty study room in Indian haveli, {mc_name} examining a yellowed diary and old brass keys under a single desk lamp.",
                "image_prompt": f"Interior of vintage dusty study in Indian mansion, {mc_name} examining old handwritten diary under desk lamp, dramatic shadows",
                "narration": (
                    f"{mc_name} ने पिता के बंद अध्ययन कक्ष का ताला तोड़ा तो मेज पर धूल की मोटी परत जमी हुई थी। "
                    f"उसने किताबों की पुरानी रैक को खींचा तो उसके पीछे दीवार में जड़ा एक छोटा गुप्त लॉकर दिखाई दिया। "
                    f"लॉकर के अंदर पिता की 2018 की डायरी और एक बंद लिफाफा रखा था जिस पर 'अंतिम सच' लिखा हुआ था।"
                ),
                "dialogue": [
                    {
                        "character": mc_name,
                        "acting_instruction": "स्वयं से फुसफुसाते हुए",
                        "line": "पिताजी ने डायरी के हर पन्ने पर तारीख और समय दर्ज किया है... यहाँ कुछ बहुत बड़ा राज़ छुपा है।",
                        "gender": "male",
                    }
                ],
                "mood": "suspense",
                "characters_present": [mc_name],
                "sfx_hint": "creaking shelf, turning paper pages",
            },
            {
                "scene_number": 3,
                "story_beat": "clue_discovery",
                "duration_estimate_sec": 45,
                "visual_description": f"Macro close-up of {mc_name}'s hands holding a bank receipt and a legal stamp paper, magnifying glass highlighting discrepancy in license dates.",
                "image_prompt": "Close-up of hands examining vintage Indian stamp paper with magnifying glass, highlighting date discrepancy, intense dramatic lighting",
                "narration": (
                    f"डायरी के पन्नों में पिता ने लिखा था कि उन्होंने बैंक का पूरा कर्ज़ 2019 में ही चुकता कर दिया था। "
                    f"{mc_name} ने जब चाचा के दिए स्टैम्प पेपर को मैग्निफाइंग ग्लास से देखा, तो उसके होश उड़ गए। "
                    f"स्टैम्प पेपर पर तारीख 2018 की दर्ज थी, लेकिन उस पर छपे वेंडर का सरकारी लाइसेंस नंबर 2021 में जारी हुआ था।"
                ),
                "dialogue": [
                    {
                        "character": mc_name,
                        "acting_instruction": "दृढ़ निश्चय के साथ",
                        "line": "यह स्टैम्प पेपर बैक-डेट में खरीदा गया जाली दस्तावेज है। चाचा ने यह फर्जीवाड़ा खुद रचा है।",
                        "gender": "male",
                    }
                ],
                "mood": "discovery",
                "characters_present": [mc_name],
                "sfx_hint": "magnifying glass clink, sharp violin note",
            },
            {
                "scene_number": 4,
                "story_beat": "climax",
                "duration_estimate_sec": 45,
                "visual_description": f"Grand hall of the mansion during morning, {mc_name} presenting original bank documents to a police inspector while {ant_name} stands pale in shock.",
                "image_prompt": "Grand hall of Indian mansion, young man presenting documents to police inspector, older man in corner looking shocked and guilty, cinematic courtroom drama feel",
                "narration": (
                    f"अगली सुबह जब {ant_name} रजिस्ट्री के कागजात पर दस्तखत कराने आया, तो बरामदे में पुलिस इंस्पेक्टर शर्मा पहले से मौजूद थे। "
                    f"{mc_name} ने बैंक का ओरिजिनल नो-ड्यूज सर्टिफिकेट और फॉरेंसिक लैब की रिपोर्ट इंस्पेक्टर के हाथ में थमा दी। "
                    f"रिपोर्ट में साफ लिखा था कि स्टैम्प पेपर की स्याही सिर्फ छह महीने पुरानी है।"
                ),
                "dialogue": [
                    {
                        "character": mc_name,
                        "acting_instruction": "गंभीर और बुलंद आवाज में",
                        "line": "चाचा जी, सट्टे के कर्ज़ को चुकाने के लिए आपने मरे हुए भाई की जाली वसीयत बनाई, लेकिन यह भूल गए कि सच हमेशा सुबूत छोड़ता है।",
                        "gender": "male",
                    },
                    {
                        "character": ant_name,
                        "acting_instruction": "हकलाते हुए",
                        "line": "यह सब झूठ है... यह लड़का मुझे फंसा रहा है!",
                        "gender": "male",
                    },
                ],
                "mood": "confrontation",
                "characters_present": [mc_name, ant_name],
                "sfx_hint": "handcuffs clicking, heavy footsteps",
            },
            {
                "scene_number": 5,
                "story_beat": "resolution",
                "duration_estimate_sec": 45,
                "visual_description": f"Sunlight streaming through tall open windows of the peaceful mansion, {mc_name} placing fresh marigold garland on father's framed portrait.",
                "image_prompt": "Warm golden morning sunlight through arched windows of ancestral Indian mansion, young man paying respects to father's photo with marigolds, emotional peaceful atmosphere",
                "narration": (
                    f"पुलिस {ant_name} और उसके जाली दस्तावेज बनाने वाले साथी को हथकड़ी लगाकर गाड़ी में बिठा चुकी थी। "
                    f"{mc_name} ने हवेली के मुख्य द्वार पर पिता के नाम की नेमप्लेट को कपड़े से पोंछकर दोबारा सीधा किया। "
                    f"कमरे की खिड़कियों से अंदर आती सुबह की सुनहरी धूप ने घर के हर कोने से बरसों पुराना भय मिटा दिया था।"
                ),
                "dialogue": [
                    {
                        "character": mc_name,
                        "acting_instruction": "नम आँखों से मुस्कुराते हुए",
                        "line": "पिताजी, आपकी सच्चाई और आपका घर आज हमेशा के लिए महफ़ूज़ हो गया।",
                        "gender": "male",
                    }
                ],
                "mood": "emotional",
                "characters_present": [mc_name],
                "sfx_hint": "gentle morning birds, peaceful soft flute",
            },
        ]

        if target_scene_count > 5:
            extra_scenes = [
                {
                    "scene_number": 3,
                    "story_beat": "bank_confrontation",
                    "duration_estimate_sec": 45,
                    "visual_description": f"{mc_name} at an old cooperative bank counter questioning a nervous bank clerk about archived loan ledgers.",
                    "image_prompt": f"{mc_name} confronting nervous bank clerk in old Indian cooperative bank, ledgers piled high, dramatic lighting",
                    "narration": (
                        f"{mc_name} सुबह 10 बजे जिला सहकारी बैंक की मुख्य शाखा पहुंचा और पिता के खाते की 2018 की लेजर बुक मांगी। "
                        f"बैंक क्लर्क पहले टालमटोल करने लगा, लेकिन जब राहुल ने कानूनी नोटिस का हवाला दिया तो क्लर्क ने पुराना बहीखाता निकाला। "
                        f"बहीखाते में दर्ज था कि चालीस लाख का कर्ज़ 14 दिसंबर 2019 को ड्राफ्ट संख्या 4402 से पूरी तरह चुकता हो चुका था।"
                    ),
                    "dialogue": [
                        {
                            "character": mc_name,
                            "acting_instruction": "दृढ़ता से",
                            "line": "इस ड्राफ्ट की सत्यापित प्रति मुझे अभी चाहिए, क्योंकि किसी की जिंदगी और घर दांव पर लगा है।",
                            "gender": "male",
                        }
                    ],
                    "mood": "suspense",
                    "characters_present": [mc_name],
                    "sfx_hint": "bank stamp thudding, paper rustle",
                },
                {
                    "scene_number": 4,
                    "story_beat": "vendor_interrogation",
                    "duration_estimate_sec": 45,
                    "visual_description": f"{mc_name} confronting a street-side stamp vendor in a bustling Indian court complex.",
                    "image_prompt": f"{mc_name} questioning nervous elderly notary vendor in Indian court alleyway, typewriters and files around, realistic cinematic drama",
                    "narration": (
                        f"कोर्ट परिसर की संकरी गली में राहुल ने उस स्टैम्प वेंडर को ढूंढ निकाला जिसके रजिस्टर में यह एंट्री थी। "
                        f"वेंडर ने राहुल के हाथ में बैंक का प्रमाण देखा तो उसके हाथ कांपने लगे। "
                        f"उसने कबूल किया कि कैलाश ने उसे पचास हज़ार रुपये देकर पुराना खाली स्टैम्प पेपर बैक-डेट में खरीदा था।"
                    ),
                    "dialogue": [
                        {
                            "character": mc_name,
                            "acting_instruction": "दबाव बनाते हुए",
                            "line": "अगर तुमने सच लिखकर नहीं दिया, तो अगली जेल तुम्हारी होगी। सच बताओ कैलाश ने तुम्हें कब पैसे दिए थे?",
                            "gender": "male",
                        }
                    ],
                    "mood": "tension",
                    "characters_present": [mc_name],
                    "sfx_hint": "court chatter, typewriter clatter",
                },
                {
                    "scene_number": 5,
                    "story_beat": "forensic_verification",
                    "duration_estimate_sec": 45,
                    "visual_description": f"{mc_name} receiving sealed forensic laboratory report from a senior scientist under clinical fluorescent lights.",
                    "image_prompt": f"{mc_name} receiving official sealed forensic document from scientist in laboratory setting, authentic Indian cinematic lighting",
                    "narration": (
                        f"दोपहर दो बजे राहुल फॉरेंसिक प्रयोगशाला पहुँचा और स्टैम्प पेपर की आधिकारिक केमिकल जांच रिपोर्ट हासिल की। "
                        f"वरिष्ठ वैज्ञानिक ने सीलबंद लिफाफा सौंपते हुए पुष्टि की कि कागज़ पर प्रयुक्त स्याही सिर्फ कुछ महीने पुरानी थी। "
                        f"इस अकाट्य सुबूत के हाथ आते ही कैलाश की पूरी झूठी कहानी एक ही पल में बिखर चुकी थी।"
                    ),
                    "dialogue": [
                        {
                            "character": mc_name,
                            "acting_instruction": "राहत की सांस लेते हुए",
                            "line": "अब कानून के सामने कोई बहाना नहीं चलेगा, दूध का दूध और पानी का पानी होकर रहेगा।",
                            "gender": "male",
                        }
                    ],
                    "mood": "relief",
                    "characters_present": [mc_name],
                    "sfx_hint": "paper seal tearing, dramatic brass chord",
                },
            ]
            scenes.insert(2, extra_scenes[0])
            scenes.insert(3, extra_scenes[1])
            scenes.insert(4, extra_scenes[2])
            for idx, sc in enumerate(scenes):
                sc["scene_number"] = idx + 1

        ending = (
            f"अदालत ने {ant_name} की जाली वसीयत को निरस्त करते हुए {mc_name} के नाम हवेली का कानूनी मालिकाना हक बहाल कर दिया। "
            f"कैलाश और जाली वेंडर को तीन साल के सश्रम कारावास की सजा सुनाई गई, और {mc_name} के पिता की ईमानदारी पर लगा हर दाग हमेशा के लिए धुल गया।"
        )
        moral = "सच्चाई के दस्तावेज चाहे कितने भी पुराने बस्ते में बंद हों, जब साहस और ठोस सुबूतों के साथ लड़ाई लड़ी जाती है तो झूठ की हार तय होती है।"

        return {
            "title": title,
            "synopsis": synopsis,
            "characters": [
                {
                    "name": mc_name,
                    "gender": "male",
                    "age_group": "27 years old",
                    "description": f"Young Indian investigator with sharp jawline, intense eyes, wearing {mc_attire}",
                    "voice_id_hint": "hi_IN-pratham-medium",
                },
                {
                    "name": ant_name,
                    "gender": "male",
                    "age_group": "52 years old",
                    "description": "Cunning older Indian man in crisp white kurta with calculating eyes and thin mustache",
                    "voice_id_hint": "hi_IN-pratham-medium",
                },
            ],
            "character_references": [
                {
                    "name": mc_name,
                    "gender": "male",
                    "age_group": "27 years old",
                    "physical_appearance": "Sharp natural Indian features, clean shaven, height 5'11, intense focused expression",
                    "signature_attire": mc_attire,
                    "personality": "Observant, emotionally grounded, determined",
                }
            ],
            "hook_opening": scenes[0]["narration"],
            "scenes": scenes,
            "ending": ending,
            "conclusion_moral": moral,
            "call_to_action": "अगर आपको यह कहानी पसंद आई, तो वीडियो को लाइक करें और ऐसी ही रोमांचक कहानियों के लिए चैनल को सब्सक्राइब करें।",
        }
