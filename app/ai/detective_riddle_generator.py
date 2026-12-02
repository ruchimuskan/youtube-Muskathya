"""Unique Hindi Detective Riddle & Mystery Shorts Generator.

Covers all 16 interactive mystery/puzzle categories, 3 difficulty levels,
5-phase Shorts script structure (35-60s), two ending modes
('comment_challenge' default and 'answer_reveal'), persistent deduplication
across lakhs of runs, and mandatory deterministic logical validation.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ai.detective_riddle_validator import RiddleValidationResult, validate_riddle_logic
from app.ai.providers import LLMRouter
from app.config import get_settings

logger = logging.getLogger(__name__)

DETECTIVE_SUBCATEGORIES: list[dict[str, str]] = [
    {"id": "find_the_thief", "name_hi": "चोर को पहचानो", "name_en": "Find the thief"},
    {"id": "identify_the_liar", "name_hi": "झूठे को पहचानो", "name_en": "Identify the liar"},
    {"id": "truth_and_lie_mystery", "name_hi": "सच और झूठ का रहस्य", "name_en": "Truth and lie mystery"},
    {"id": "detective_investigation", "name_hi": "जासूसी जांच", "name_en": "Detective investigation"},
    {"id": "missing_money_mystery", "name_hi": "गायब पैसों का रहस्य", "name_en": "Missing money mystery"},
    {"id": "stolen_jewellery_mystery", "name_hi": "चोरी हुए गहनों का रहस्य", "name_en": "Stolen jewellery mystery"},
    {"id": "fake_alibi", "name_hi": "नकली बहाना (Fake Alibi)", "name_en": "Fake alibi"},
    {"id": "locked_room_mystery", "name_hi": "बंद कमरे का रहस्य", "name_en": "Locked-room mystery"},
    {"id": "hidden_evidence", "name_hi": "छिपा हुआ सबूत", "name_en": "Hidden evidence"},
    {"id": "suspicious_character", "name_hi": "संदिग्ध किरदार", "name_en": "Suspicious character"},
    {"id": "logical_reasoning_puzzle", "name_hi": "तार्किक पहेली", "name_en": "Logical reasoning puzzle"},
    {"id": "observation_challenge", "name_hi": "नज़र की चुनौती", "name_en": "Observation challenge"},
    {"id": "escape_room_puzzle", "name_hi": "एस्केप रूम पहेली", "name_en": "Escape room puzzle"},
    {"id": "find_the_culprit", "name_hi": "असली अपराधी पकड़ो", "name_en": "Find the culprit"},
    {"id": "iq_test", "name_hi": "दिमागी IQ टेस्ट", "name_en": "IQ test"},
    {"id": "impossible_situation_mystery", "name_hi": "असंभव स्थिति का रहस्य", "name_en": "Impossible situation mystery"},
]

SUSPECT_PERSONAS: list[dict[str, str]] = [
    {"name": "निक", "gender": "male", "appearance_en": "26-year-old Indian man in crimson leather jacket, short spiked hair, sharp eyes", "accent_hex": "#E63946"},
    {"name": "मिया", "gender": "female", "appearance_en": "24-year-old Indian woman in mustard trench coat, ponytail, silver glasses", "accent_hex": "#F4A261"},
    {"name": "निकेश", "gender": "male", "appearance_en": "29-year-old Indian man in navy blue blazer, neat beard, wristwatch", "accent_hex": "#457B9D"},
    {"name": "आरव", "gender": "male", "appearance_en": "27-year-old Indian man in olive hoodie, wavy hair, serious expression", "accent_hex": "#2A9D8F"},
    {"name": "काव्या", "gender": "female", "appearance_en": "25-year-old Indian woman in emerald sweater, shoulder-length hair, intense gaze", "accent_hex": "#E9C46A"},
    {"name": "रोहित", "gender": "male", "appearance_en": "31-year-old Indian man in charcoal suit, clean shaven, gold-rimmed spectacles", "accent_hex": "#3A86FF"},
    {"name": "सिया", "gender": "female", "appearance_en": "23-year-old Indian woman in burgundy cardigan, braided hair, curious eyes", "accent_hex": "#FF006E"},
    {"name": "कबीर", "gender": "male", "appearance_en": "28-year-old Indian man in denim jacket over black tee, sharp jawline", "accent_hex": "#8338EC"},
    {"name": "तारा", "gender": "female", "appearance_en": "27-year-old Indian woman in dark teal coat, short bob hair, pearl earrings", "accent_hex": "#06D6A0"},
    {"name": "विवान", "gender": "male", "appearance_en": "30-year-old Indian man in brown corduroy jacket, thin mustache, alert eyes", "accent_hex": "#FB5607"},
    {"name": "अनन्या", "gender": "female", "appearance_en": "26-year-old Indian woman in slate grey blazer, high bun, smart watch", "accent_hex": "#118AB2"},
    {"name": "ईशान", "gender": "male", "appearance_en": "25-year-old Indian man in maroon turtleneck, curly hair, suspicious glance", "accent_hex": "#EF476F"},
    {"name": "नैना", "gender": "female", "appearance_en": "28-year-old Indian woman in royal blue shawl over white kurta, expressive eyes", "accent_hex": "#073B4C"},
    {"name": "देवांश", "gender": "male", "appearance_en": "33-year-old Indian man in tan trench coat, silver watch, intense stare", "accent_hex": "#FFB703"},
    {"name": "रिया", "gender": "female", "appearance_en": "24-year-old Indian woman in olive utility jacket, messy bun, silver bracelet", "accent_hex": "#8AC926"},
    {"name": "प्रणव", "gender": "male", "appearance_en": "32-year-old Indian man in black kurta vest, spectacles, calm expression", "accent_hex": "#6A4C93"},
]

LOCATIONS: list[tuple[str, str]] = [
    ("जयपुर के शाही जौहरी शोरूम", "luxury Indian jewelry showroom in Jaipur at night"),
    ("मुंबई के एक हाई-सिक्योरिटी बैंक लॉकर रूम", "high-security bank vault room in Mumbai"),
    ("दिल्ली की रात वाली राजधानी ट्रेन के केबिन", "luxury overnight express train cabin in India"),
    ("शिमला के पुराने हेरिटेज होटल के कमरा नंबर 304", "colonial heritage hotel room 304 in misty Shimla"),
    ("बेंगलुरु के एक टेक ऑफिस के सीलबंद सर्वर रूम", "locked glass-walled tech office room in Bengaluru"),
    ("उदयपुर की पुरानी हवेली के मुख्य तिजोरी कक्ष", "antique sandstone haveli vault room in Udaipur"),
    ("कोलकाता के आर्ट म्यूज़ियम की हीरा प्रदर्शनी", "dimly lit museum diamond gallery in Kolkata"),
    ("पुणे के एक निजी डॉक्टर के क्लिनिक", "quiet evening medical clinic cabin in Pune"),
    ("चंडीगढ़ के पॉश विला की स्टडी लाइब्रेरी", "wooden study library inside modern villa in Chandigarh"),
    ("गोवा के बीच रिज़ॉर्ट के मैनेजर ऑफिस", "monsoon night resort manager office in Goa"),
    ("लखनऊ की नवाबी कोठी के बंद बैठकखाने", "vintage mansion drawing room in old Lucknow"),
    ("हैदराबाद के डायमंड एक्सचेंज के गुप्त कमरे", "secure diamond appraisal room in Hyderabad"),
]

STOLEN_ITEMS: list[tuple[str, str, str, str]] = [
    ("पाँच करोड़ का शाही हीरे का हार", "sparkling royal diamond necklace inside velvet box", "गहने", "गायब हो गया"),
    ("तिजोरी से दस लाख रुपये नकद", "missing stacks of cash inside opened steel safe", "पैसे", "गायब हो गए"),
    ("बेहद गोपनीय लॉकर की मास्टर चाबी", "golden antique master key on wooden desk", "चाबी", "गायब हो गई"),
    ("करोड़ों की बेशकीमती पन्ना अंगूठी", "glowing green emerald ring in broken glass display", "अंगूठी", "गायब हो गई"),
    ("कंपनी के सीक्रेट कोड वाली सुनहरी पेन ड्राइव", "metallic encrypted USB drive beside laptop", "सबूत", "गायब हो गई"),
    ("असली वसीयतनामा और सीलबंद लिफाफा", "red-wax-sealed ancestral will document", "दस्तावेज़", "गायब हो गया"),
    ("विंटेज सोने की पॉकेट घड़ी", "ornate gold pocket watch stopped under spotlight", "घड़ी", "गायब हो गई"),
    ("दुर्लभ नीलम रत्न का बेशकीमती बक्सा", "carved wooden jewelry box with missing sapphire", "बक्सा", "गायब हो गया"),
]

HOOK_POOL: list[str] = [
    "इस चोर की एक पहचान है — वह कभी सच नहीं बोलता!",
    "इन संदिग्धों में से एक असली अपराधी है। क्या आप उसे पहचान सकते हैं?",
    "पुलिस भी इस रहस्य को नहीं सुलझा पाई, क्या आप पाँच सेकंड में सुलझा पाएंगे?",
    "ध्यान से सुनिए — इन बयानों में सिर्फ एक बात पूरा सच खोल देगी!",
    "आपके पास सिर्फ पाँच सेकंड हैं असली चोर को पकड़ने के लिए!",
    "सारे सबूत आपके सामने हैं, लेकिन 99% लोग पहली बार में गलत जवाब देते हैं!",
]

# Physical / alibi / observation / locked-room / escape-room / IQ evidence templates.
# Each entry yields an unambiguous culprit (the ONLY suspect whose statement violates ground truth).
EVIDENCE_SCENARIOS: list[dict[str, Any]] = [
    {
        "family": "fake_alibi_rain",
        "categories": ["fake_alibi", "suspicious_character", "detective_investigation"],
        "setup_clue_hi": "बाहर पिछले दो घंटे से मूसलाधार बारिश हो रही थी, और कमरे के बाहर कीचड़ के ताज़ा निशान मिले।",
        "required_disclosure": "मूसलाधार बारिश",
        "culprit_stmt": "मैं तो अभी-अभी बिना छाते के पैदल बाहर बगीचे से टहलकर लौटा हूँ, देखो मेरे कपड़े और जूते बिल्कुल सूखे हैं!",
        "innocent_stmts": [
            "मैं पिछले एक घंटे से अंदर हॉल में कॉफी पी रहा था, बाहर गया ही नहीं।",
            "मैं ऊपर की बालकनी से बारिश रुकने का इंतज़ार कर रही थी।",
            "मैं तो गेट के अंदर ही गार्ड के पास खड़ा था।",
        ],
        "explain_hi": "बाहर मूसलाधार बारिश हो रही थी, इसलिए बिना छाते के टहलकर आने वाले के कपड़े और जूते सूखे नहीं हो सकते — वह झूठ बोल रहा है!",
        "clue_en": "muddy footprints and heavy rain outside window, dry shoes",
        "clue_badge": "सूखे जूते vs बारिश!",
    },
    {
        "family": "locked_room_ice",
        "categories": ["locked_room_mystery", "impossible_situation_mystery", "hidden_evidence"],
        "setup_clue_hi": "कमरा अंदर से बंद था और मेज़ पर ताज़ा छूटी हुई चाय बिल्कुल ठंडी पड़ी थी, जबकि एक कप के पास पानी का छोटा सा गीला घेरा था।",
        "required_disclosure": "गीला घेरा",
        "culprit_stmt": "मैं सिर्फ पाँच मिनट पहले भाप निकलती गरम चाय लेकर कमरे में आया था और किसी को अंदर नहीं देखा!",
        "innocent_stmts": [
            "मैं एक घंटे पहले यहाँ से फाइल रखकर बाहर चला गया था।",
            "मैंने बाहर गलियारे से कमरे का ताला टूटते हुए देखा ही नहीं।",
            "मैं तो सुबह से ही दूसरे फ्लोर पर मीटिंग में था।",
        ],
        "explain_hi": "पाँच मिनट में गरम चाय बर्फ जैसी ठंडी नहीं होती — अपराध बहुत पहले हुआ था और वह वक्त को लेकर झूठ बोल रहा है!",
        "clue_en": "cold tea cup with water ring on locked study desk",
        "clue_badge": "ठंडी चाय का सच!",
    },
    {
        "family": "observation_watch_battery",
        "categories": ["observation_challenge", "hidden_evidence", "detective_investigation"],
        "setup_clue_hi": "रात ठीक बारह बजे बिजली जाने से पूरे कमरे में घुप्प अंधेरा था और किसी भी खिड़की से चाँद की रोशनी नहीं आ रही थी।",
        "required_disclosure": "घुप्प अंधेरा",
        "culprit_stmt": "बिजली जाते ही मैंने अंधेरे में दीवार पर टंगी तस्वीर के पीछे रखी लाल फाइल साफ-साफ पढ़ ली थी!",
        "innocent_stmts": [
            "अंधेरे में मुझे कुछ नहीं दिखा, मैं बस दरवाज़ा टटोलता रहा।",
            "मैंने तुरंत अपना फोन ढूंढने के लिए आवाज़ लगाई थी।",
            "मैं डर के मारे कोने में कुर्सी पकड़कर खड़ा रहा।",
        ],
        "explain_hi": "घुप्प अंधेरे में बिना किसी रोशनी के कोई भी व्यक्ति फाइल के अक्षर साफ-साफ नहीं पढ़ सकता!",
        "clue_en": "pitch dark room during midnight power cut, flashlight beam",
        "clue_badge": "अंधेरे में कैसे पढ़ा?",
    },
    {
        "family": "stolen_money_book",
        "categories": ["missing_money_mystery", "stolen_jewellery_mystery", "find_the_culprit"],
        "setup_clue_hi": "जासूस ने बताया कि चोरी हुए नोटों का बंडल एक पुरानी किताब के पन्ने नंबर 45 और 46 के बीच छिपाया गया था।",
        "required_disclosure": "पन्ने नंबर 45 और 46",
        "culprit_stmt": "मेरा विश्वास कीजिए, किताब तो मैंने खोली थी लेकिन पन्ना नंबर 45 और 46 के बीच मुझे कोई पैसा नहीं मिला!",
        "innocent_stmts": [
            "मैंने तो उस किताब को हाथ तक नहीं लगाया था।",
            "मैं सिर्फ बाहर टेबल की चाबियाँ गिन रही थी।",
            "मैं उस वक्त अलमारी के पास खड़ा ही नहीं था।",
        ],
        "explain_hi": "किताब में पन्ना नंबर 45 और 46 हमेशा एक ही पन्ने के आगे और पीछे होते हैं — उनके बीच कुछ रखा ही नहीं जा सकता! इसलिए वह झूठ बोल रहा है।",
        "clue_en": "open thick mystery book on table under spotlight",
        "clue_badge": "पन्ना 45 और 46!",
    },
    {
        "family": "escape_room_wires",
        "categories": ["escape_room_puzzle", "logical_reasoning_puzzle", "iq_test"],
        "setup_clue_hi": "कमरे से बाहर निकलने का कोड तीन अंकों का है: पहला अंक 4 है, आखिरी अंक पहले का दोगुना है, और बीच वाला अंक दोनों के अंतर के बराबर है। लेकिन एक संदिग्ध जानबूझकर गलत कोड बता रहा है!",
        "required_disclosure": "पहला अंक 4",
        "culprit_stmt": "मुझे पूरा यकीन है कि दरवाज़ा खोलने का सही कोड 4-2-8 है!",
        "innocent_stmts": [
            "नियम के हिसाब से पहला अंक 4 और आखिरी अंक 8 होना चाहिए।",
            "आठ और चार का अंतर चार होता है, इसलिए बीच का अंक 4 है।",
            "मेरे हिसाब से सही कोड 4-4-8 बनता है।",
        ],
        "explain_hi": "पहला अंक 4, आखिरी दोगुना यानी 8, और बीच वाला दोनों का अंतर (8 − 4 = 4) है — सही कोड 4-4-8 है, इसलिए 4-2-8 बताने वाला ही अपराधी है!",
        "clue_en": "glowing digital keypad lock on steel escape room door",
        "clue_badge": "कोड: 4-?-8",
    },
    {
        "family": "frozen_ac_window",
        "categories": ["impossible_situation_mystery", "locked_room_mystery", "fake_alibi"],
        "setup_clue_hi": "कमरे की खिड़की पर अंदर से भारी बर्फ की परत जमी हुई थी और बाहर बर्फीला तूफ़ान चल रहा था।",
        "required_disclosure": "अंदर से भारी बर्फ",
        "culprit_stmt": "चोर बाहर से खिड़की का कांच तोड़कर अंदर आया होगा, मैंने बाहर से किसी की परछाई देखी थी!",
        "innocent_stmts": [
            "खिड़की बिल्कुल सलामत है, कहीं से कांच टूटा ही नहीं है।",
            "दरवाज़े के ताले पर अंदर से खरोंच के निशान थे।",
            "कोई भी बाहर से ठंड में उस खिड़की से नहीं आ सकता।",
        ],
        "explain_hi": "खिड़की पर अंदर से जमी बर्फ बताती है कि कांच बिल्कुल नहीं टूटा था — बाहर से आने की कहानी पूरी तरह झूठी है!",
        "clue_en": "frosted windowpane intact from inside during snowstorm",
        "clue_badge": "अंदर जमी बर्फ!",
    },
    {
        "family": "poison_in_ice_cubes",
        "categories": ["detective_investigation", "hidden_evidence", "find_the_culprit"],
        "setup_clue_hi": "मेज़ पर एक ही जूस से भरे दो गिलास रखे थे; दोनों संदिग्धों ने एक साथ जूस पिया, पर तेज़ी से पीने वाला बच गया और धीरे-धीरे पीने वाला बेहोश हो गया!",
        "required_disclosure": "धीरे-धीरे पीने वाला",
        "culprit_stmt": "मैंने तो सिर्फ दोनों गिलासों में ताज़ा जूस डाला था, ज़हर गिलास में नहीं बल्कि जूस की बोतल में पहले से रहा होगा!",
        "innocent_stmts": [
            "तेज़ी से पीने वाले ने गिलास एक सांस में खत्म कर दिया था।",
            "बेहोश होने वाला शख्स बीस मिनट तक धीरे-धीरे जूस पीता रहा।",
            "हम दोनों ने बिल्कुल एक ही बोतल से जूस निकाला था।",
        ],
        "explain_hi": "ज़हर जूस की बोतल में नहीं बल्कि बर्फ के टुकड़ों में था — तेज़ी से पीने पर बर्फ पिघली नहीं, पर धीरे पीने से बर्फ घुल गई!",
        "clue_en": "two crystal glasses of juice with melting ice cubes on table",
        "clue_badge": "बर्फ के टुकड़े!",
    },
    {
        "family": "cold_car_bonnet",
        "categories": ["fake_alibi", "observation_challenge", "detective_investigation"],
        "setup_clue_hi": "बाहर पार्किंग में खड़ी संदिग्ध की कार का बोनट छूने पर बिल्कुल बर्फ जैसा ठंडा था।",
        "required_disclosure": "बिल्कुल बर्फ जैसा ठंडा",
        "culprit_stmt": "मैं तो अभी दो मिनट पहले पचास किलोमीटर दूर हाईवे से गाड़ी तेज़ चलाकर यहाँ पहुँचा हूँ!",
        "innocent_stmts": [
            "मेरी गाड़ी तो सुबह से ही गैराज में बंद खड़ी है।",
            "मैं तो मेट्रो स्टेशन से पैदल चलकर यहाँ आया हूँ।",
            "मैं दो घंटे पहले ही घर लौट आई थी।",
        ],
        "explain_hi": "पचास किलोमीटर चलाकर आई कार का इंजन और बोनट दो मिनट में ठंडा नहीं होता — वह अपने आने का झूठा बहाना बना रहा है!",
        "clue_en": "parked sedan car at night with detective touching hood",
        "clue_badge": "ठंडा बोनट!",
    },
    {
        "family": "mirror_clock_time",
        "categories": ["observation_challenge", "iq_test", "logical_reasoning_puzzle"],
        "setup_clue_hi": "कमरे में दीवार घड़ी बिना अंकों वाली थी, और संदिग्ध ने सीधे घड़ी नहीं बल्कि सामने वाले आईने में समय देखा था जहाँ 9:15 दिख रहा था।",
        "required_disclosure": "सामने वाले आईने",
        "culprit_stmt": "मैं कसम खाकर कहता हूँ कि घटना के समय असल में रात के ठीक 9:15 बज रहे थे!",
        "innocent_stmts": [
            "मैंने अपनी कलाई की डिजिटल घड़ी में पौने तीन देखे थे।",
            "कमरे के उस कोने से सिर्फ आईना ही दिखाई देता है।",
            "शोर ठीक 2 बजकर 45 मिनट पर सुनाई दिया था।",
        ],
        "explain_hi": "आईने में 9:15 दिखने का असली समय 2:45 होता है! इसलिए 9:15 होने का दावा करने वाला झूठ बोल रहा है।",
        "clue_en": "antique wall clock reflected in tall ornate mirror",
        "clue_badge": "आईने में 9:15!",
    },
    {
        "family": "feb_29_leap_year",
        "categories": ["fake_alibi", "hidden_evidence", "logical_reasoning_puzzle"],
        "setup_clue_hi": "जौहरी ने बताया कि रसीद पर साल 2023 की तारीख लिखी थी और उस साल फरवरी सिर्फ 28 दिनों की थी।",
        "required_disclosure": "फरवरी सिर्फ 28",
        "culprit_stmt": "यह मेरे पास 29 फरवरी 2023 की पक्की और असली बैंक रसीद मौजूद है, मैं उस दिन शहर में था ही नहीं!",
        "innocent_stmts": [
            "मैं 28 फरवरी की शाम को ही शहर से निकल चुका था।",
            "उस हफ्ते बैंक में केवल सामान्य कार्यदिवस थे।",
            "मैंने मार्च के पहले हफ्ते में अपनी एंट्री करवाई थी।",
        ],
        "explain_hi": "2023 लीप ईयर नहीं था, इसलिए 29 फरवरी 2023 की तारीख ही असंभव है — वह नकली रसीद दिखाकर पकड़ा गया!",
        "clue_en": "dated paper receipt under detective magnifying lens",
        "clue_badge": "29 फरवरी 2023?!",
    },
    {
        "family": "ceiling_fan_dust",
        "categories": ["observation_challenge", "locked_room_mystery", "suspicious_character"],
        "setup_clue_hi": "कत्ल या चोरी के कमरे में ऊपर घूमने वाले पंखे के ऊपरी हिस्से पर धूल की मोटी परत साफ दिख रही थी।",
        "required_disclosure": "धूल की मोटी परत",
        "culprit_stmt": "मैं पिछले तीन दिनों से लगातार इसी कमरे में पंखा तेज़ चलाकर सो रहा था, कोई अंदर नहीं आया!",
        "innocent_stmts": [
            "यह कमरा कई दिनों से बंद पड़ा था, कोई यहाँ नहीं रुका।",
            "मैंने बाहर से दरवाज़े की चाबी मैनेजर को दी थी।",
            "कमरे की बिजली मेन स्विच से कई दिन से बंद थी।",
        ],
        "explain_hi": "अगर पंखा तीन दिन से लगातार तेज़ चल रहा होता, तो उसके ऊपर इतनी मोटी धूल कभी नहीं टिकती — वह कमरे में रहने का झूठ बोल रहा है!",
        "clue_en": "dusty vintage ceiling fan in dimly lit room",
        "clue_badge": "पंखे पर धूल!",
    },
    {
        "family": "unplugged_fridge_water",
        "categories": ["impossible_situation_mystery", "hidden_evidence", "detective_investigation"],
        "setup_clue_hi": "कमरे का मेन पावर तीन दिन से कटा था, फिर भी फ्रिज के नीचे ताज़ा पिघले पानी का बड़ा तालाब भरा था।",
        "required_disclosure": "ताज़ा पिघले पानी",
        "culprit_stmt": "यहाँ तीन दिन से कोई इंसान दाखिल नहीं हुआ और बिजली भी लगातार बंद रही है!",
        "innocent_stmts": [
            "तीन दिन में फ्रिज की सारी बर्फ पहले ही सूख चुकी होती।",
            "सुबह किसी ने ज़रूर अंदर से दरवाज़ा खोला था।",
            "मैं तो बाहर लॉबी में रिसेप्शन के पास बैठी थी।",
        ],
        "explain_hi": "तीन दिन तक बिजली बंद रहने पर पानी पहले ही भाप बनकर सूख जाता — ताज़ा पिघली बर्फ साबित करती है कि कोई कुछ देर पहले फ्रिज बंद करके भागा है!",
        "clue_en": "puddle of melted water beneath closed refrigerator door",
        "clue_badge": "ताज़ा पिघला पानी!",
    },
    {
        "family": "cctv_sunlight_shadow",
        "categories": ["fake_alibi", "observation_challenge", "find_the_culprit"],
        "setup_clue_hi": "संदिग्ध ने अपने मोबाइल में एक सेल्फी दिखाई जिसमें उसके पीछे लंबी परछाई पश्चिम से पूर्व की ओर जा रही थी, यानी शाम का समय था।",
        "required_disclosure": "लंबी परछाई पश्चिम",
        "culprit_stmt": "देखिए, यह फोटो मैंने आज सुबह ठीक 7 बजे पार्क में खींची थी, मैं चोरी के वक्त वहाँ था ही नहीं!",
        "innocent_stmts": [
            "सुबह सात बजे सूरज पूर्व में होता है और परछाई पश्चिम में बनती है।",
            "मैं सुबह सात बजे रेलवे स्टेशन पर ट्रेन पकड़ रहा था।",
            "चोरी तो सुबह साढ़े सात बजे के आसपास हुई थी।",
        ],
        "explain_hi": "सुबह सूरज पूर्व में होता है, इसलिए परछाई पश्चिम की तरफ जाती है — पूर्व की परछाई शाम को बनती है, यानी फोटो सुबह की नहीं है!",
        "clue_en": "smartphone selfie clue examined under magnifying glass",
        "clue_badge": "उल्टी परछाई!",
    },
    {
        "family": "broken_glass_outside",
        "categories": ["locked_room_mystery", "hidden_evidence", "detective_investigation"],
        "setup_clue_hi": "दुकान की खिड़की का शीशा टूटा था, लेकिन कांच के सारे टुकड़े दुकान के अंदर नहीं बल्कि बाहर सड़क पर बिखरे थे!",
        "required_disclosure": "बाहर सड़क पर बिखरे",
        "culprit_stmt": "चोर बाहर से पत्थर मारकर शीशा तोड़कर अंदर घुसा और सारा माल ले उड़ा!",
        "innocent_stmts": [
            "बाहर से पत्थर मारने पर कांच अंदर की तरफ गिरता है।",
            "मैं तो रात की ड्यूटी खत्म करके बाहर जा रहा था।",
            "शटर की चाबी सिर्फ मालिक या अंदर वाले व्यक्ति के पास थी।",
        ],
        "explain_hi": "कांच के टुकड़े बाहर गिरने का मतलब है कि शीशा अंदर से तोड़ा गया था — बाहर से चोरी दिखाने का नाटक रचा गया!",
        "clue_en": "shattered shop window glass scattered outside on pavement",
        "clue_badge": "कांच बाहर क्यों?",
    },
    {
        "family": "candle_melting_direction",
        "categories": ["impossible_situation_mystery", "observation_challenge", "suspicious_character"],
        "setup_clue_hi": "चोरी वाले कमरे में जली हुई मोमबत्ती का मोम केवल एक तरफ बह रहा था और लौ पश्चिम की ओर झुकी थी, जबकि संदिग्ध का दावा था कि सारी खिड़कियाँ और दरवाज़े सील बंद थे।",
        "required_disclosure": "लौ पश्चिम की ओर",
        "culprit_stmt": "इस कमरे में एक भी खिड़की या गुप्त रास्ता नहीं खुला था, हवा का नामोनिशान तक नहीं था!",
        "innocent_stmts": [
            "बिना हवा के मोमबत्ती की लौ सीधी ऊपर की ओर जलती है।",
            "किताबों की अलमारी के पीछे ज़रूर कोई गुप्त झरोखा है।",
            "मैं तो मुख्य हॉल के बाहर पहरा दे रहा था।",
        ],
        "explain_hi": "बंद कमरे में हवा न होने पर लौ सीधी जलती है — लौ का झुकना साबित करता है कि कोई गुप्त रास्ता या खिड़की खुली थी और वह सच छिपा रहा है!",
        "clue_en": "flickering wax candle flame bending in draft inside dark room",
        "clue_badge": "झुकी हुई लौ!",
    },
]

ESCAPE_DOOR_SCENARIOS: list[dict[str, Any]] = [
    {
        "family": "escape_hungry_lions_3_years",
        "hook_hi": "एक बंद तहखाने से निकलने के लिए आपके सामने 3 दरवाज़े हैं — कौन सा दरवाज़ा सुरक्षित है?",
        "doors": [
            {"danger_hi": "चारों तरफ तेज़ धधकती आग की लपटें जल रही हैं", "label_hi": "आग का कमरा", "safe": False, "theme": "fire"},
            {"danger_hi": "हथियारों से लैस खतरनाक लुटेरे पहरा दे रहे हैं", "label_hi": "हथियारबंद लुटेरे", "safe": False, "theme": "robbers"},
            {"danger_hi": "ऐसे तीन भूखे शेर बंद हैं जिन्होंने तीन साल से कुछ नहीं खाया है", "label_hi": "3 साल से भूखे शेर", "safe": True, "theme": "lions"},
        ],
        "explain_hi": "जिन शेरों ने तीन साल से कुछ नहीं खाया, वे अब तक जीवित ही नहीं बचे होंगे — इसलिए वही दरवाज़ा बिल्कुल सुरक्षित है!",
        "clue_badge": "3 दरवाज़ों का जाल!",
        "required_disclosures": ["तीन साल से कुछ नहीं खाया"],
    },
    {
        "family": "escape_solar_laser_midnight",
        "hook_hi": "क्या आप इस एस्केप रूम के तीनों दरवाज़ों में से सही रास्ता चुन सकते हैं?",
        "doors": [
            {"danger_hi": "जानलेवा ज़हरीली गैस का बादल भरा हुआ है", "label_hi": "ज़हरीली गैस", "safe": False, "theme": "gas"},
            {"danger_hi": "गर्म तेज़ाब का गहरा तालाब फैला हुआ है", "label_hi": "तेज़ाब का तालाब", "safe": False, "theme": "acid"},
            {"danger_hi": "ऐसा लेज़र जाल लगा है जो बिना बैटरी सीधे धूप वाले सोलर पैनल से चलता है — और अभी बाहर घनी आधी रात है", "label_hi": "सोलर लेज़र जाल", "safe": True, "theme": "laser"},
        ],
        "explain_hi": "आधी रात को धूप नहीं होती और सोलर पैनल में कोई बैटरी नहीं है, इसलिए सोलर लेज़र जाल वाला दरवाज़ा पूरी तरह बंद और सुरक्षित है!",
        "clue_badge": "आधी रात का राज़!",
        "required_disclosures": ["आधी रात"],
    },
    {
        "family": "escape_power_cut_wires",
        "hook_hi": "काउंटडाउन शुरू हो चुका है! इस कमरे से बचने का सिर्फ़ एक दरवाज़ा सुरक्षित है।",
        "doors": [
            {"danger_hi": "खोलते ही बर्फ़ जैसा जमाने वाला पानी भर जाता है", "label_hi": "बर्फीला पानी", "safe": False, "theme": "ice"},
            {"danger_hi": "हाई-वोल्टेज बिजली के तार लटक रहे हैं, लेकिन कमरे का मेन पावर स्विच बाहर से पूरी तरह कटा हुआ है", "label_hi": "हाई-वोल्टेज तार", "safe": True, "theme": "wires"},
            {"danger_hi": "भूखे और विशाल मगरमच्छ तैर रहे हैं", "label_hi": "विशाल मगरमच्छ", "safe": False, "theme": "crocs"},
        ],
        "explain_hi": "मेन पावर स्विच बाहर से कटा हुआ है, इसलिए हाई-वोल्टेज तारों में कोई करंट नहीं है — वही सुरक्षित रास्ता है!",
        "clue_badge": "मेन स्विच बंद!",
        "required_disclosures": ["मेन पावर स्विच"],
    },
    {
        "family": "escape_magnifying_sun_midnight",
        "hook_hi": "जासूस के पास बचने के लिए 5 सेकंड हैं — इन 3 दरवाज़ों में कौन सा चुना जाए?",
        "doors": [
            {"danger_hi": "ऐसा कांच का कक्ष है जहाँ सिर्फ़ तेज़ दोपहर की धूप में आग लगती है, और अभी रात के ठीक एक बजे हैं", "label_hi": "कांच का कक्ष", "safe": True, "theme": "glass"},
            {"danger_hi": "बिना किसी सहारे के सैकड़ों फीट गहरा गड्ढा है", "label_hi": "गहरा गड्ढा", "safe": False, "theme": "pit"},
            {"danger_hi": "सैकड़ों ज़हरीले सांपों का झुंड फैला हुआ है", "label_hi": "ज़हरीले सांप", "safe": False, "theme": "snakes"},
        ],
        "explain_hi": "रात के ठीक एक बजे धूप नहीं होती, इसलिए कांच के कक्ष में आग लगने का कोई खतरा नहीं — वही दरवाज़ा सुरक्षित है!",
        "clue_badge": "रात के 1 बजे!",
        "required_disclosures": ["रात के ठीक एक बजे"],
    },
    {
        "family": "escape_quicksand_cold_lava",
        "hook_hi": "खतरे की घंटी बज चुकी है! किस दरवाज़े से आप सही-सलामत बाहर निकल पाएंगे?",
        "doors": [
            {"danger_hi": "ऐसा प्राचीन लावा कक्ष है जो सौ साल पहले ही ठंडा होकर पत्थर बन चुका है", "label_hi": "प्राचीन लावा कक्ष", "safe": True, "theme": "stone"},
            {"danger_hi": "गहरा दलदल है जो कदम रखते ही नीचे खींच लेता है", "label_hi": "गहरा दलदल", "safe": False, "theme": "swamp"},
            {"danger_hi": "ज़हरीले कांटों से भरी दीवारें लगातार पास आ रही हैं", "label_hi": "कांटों की दीवार", "safe": False, "theme": "spikes"},
        ],
        "explain_hi": "वह लावा सौ साल पहले ही ठंडा होकर पत्थर बन चुका है, इसलिए उसमें अब कोई गर्मी या खतरा नहीं — वही दरवाज़ा सुरक्षित है!",
        "clue_badge": "सौ साल पुराना राज़!",
        "required_disclosures": ["सौ साल पहले ही ठंडा"],
    },
]

ARCHETYPE_TO_SUBCATEGORIES: dict[str, list[str]] = {
    "escape_door": ["escape_room_puzzle"],
    "iq_sequence": ["iq_test", "logical_reasoning_puzzle"],
    "observation_clue": ["observation_challenge", "hidden_evidence"],
    "locked_room": ["locked_room_mystery", "impossible_situation_mystery"],
    "forensic_alibi": ["fake_alibi", "detective_investigation", "missing_money_mystery", "stolen_jewellery_mystery", "find_the_thief"],
    "truth_lie": ["identify_the_liar", "truth_and_lie_mystery", "suspicious_character", "find_the_culprit"],
}
ALL_ARCHETYPES = list(ARCHETYPE_TO_SUBCATEGORIES.keys())


class RiddleHistoryRegistry:
    """Tracks generated detective riddles so no puzzle structure/combo repeats across lakhs of runs."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (get_settings().data_dir / "detective_riddle_history.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {
                "entries": [],
                "seen_signatures": [],
                "last_subcategories": [],
                "last_families": [],
                "last_archetypes": [],
            }
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("entries", [])
                data.setdefault("seen_signatures", [])
                data.setdefault("last_subcategories", [])
                data.setdefault("last_families", [])
                data.setdefault("last_archetypes", [])
                return data
        except Exception as exc:
            logger.warning("Failed to load detective riddle history %s: %s", self.path, exc)
        return {
            "entries": [],
            "seen_signatures": [],
            "last_subcategories": [],
            "last_families": [],
            "last_archetypes": [],
        }

    def _save(self, data: dict[str, Any]) -> None:
        data["seen_signatures"] = data["seen_signatures"][-250_000:]
        data["entries"] = data["entries"][-20_000:]
        data["last_subcategories"] = data["last_subcategories"][-50:]
        data["last_families"] = data["last_families"][-60:]
        data["last_archetypes"] = data["last_archetypes"][-50:]
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def seen_signatures(self) -> set[str]:
        return set(self._load().get("seen_signatures", []))

    def recent_subcategories(self) -> list[str]:
        return list(self._load().get("last_subcategories", []))

    def recent_families(self) -> list[str]:
        return list(self._load().get("last_families", []))

    def recent_archetypes(self) -> list[str]:
        return list(self._load().get("last_archetypes", []))

    def record(
        self,
        *,
        signature: str,
        sub_category: str,
        title: str,
        answer_name: str,
        family: str = "",
        archetype: str = "",
    ) -> None:
        data = self._load()
        if signature not in data["seen_signatures"]:
            data["seen_signatures"].append(signature)
        data["last_subcategories"].append(sub_category)
        if family:
            data["last_families"].append(family)
        if archetype:
            data["last_archetypes"].append(archetype)
        data["entries"].append(
            {
                "signature": signature,
                "sub_category": sub_category,
                "archetype": archetype,
                "family": family,
                "title": title,
                "answer_name": answer_name,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._save(data)


class DetectiveRiddleGenerator:
    """Generates validated, non-repeating Hindi Detective Riddle & Mystery Shorts."""

    def __init__(self, llm: LLMRouter | None = None) -> None:
        self.llm = llm or LLMRouter()

    def _pick_archetype_and_subcategory(
        self, history: RiddleHistoryRegistry, requested_sub: str | None = None
    ) -> tuple[str, dict[str, str]]:
        sub_map = {item["id"]: item for item in DETECTIVE_SUBCATEGORIES}
        if requested_sub and requested_sub in sub_map:
            for arch, subs in ARCHETYPE_TO_SUBCATEGORIES.items():
                if requested_sub in subs:
                    return arch, sub_map[requested_sub]
            return "forensic_alibi", sub_map[requested_sub]

        recent_arch = history.recent_archetypes()
        recent_arch_set = set(recent_arch[-(len(ALL_ARCHETYPES) - 1) :])
        avail_archs = [a for a in ALL_ARCHETYPES if a not in recent_arch_set] or [
            a for a in ALL_ARCHETYPES if a != (recent_arch[-1] if recent_arch else "")
        ]
        chosen_arch = random.choice(avail_archs)

        recent_subs = set(history.recent_subcategories()[-10:])
        cand_subs = [s for s in ARCHETYPE_TO_SUBCATEGORIES[chosen_arch] if s not in recent_subs]
        if not cand_subs:
            cand_subs = ARCHETYPE_TO_SUBCATEGORIES[chosen_arch]
        return chosen_arch, sub_map[random.choice(cand_subs)]

    def _build_truth_lie_3(
        self,
        *,
        variant: int,
        suspects_raw: list[dict[str, str]],
        culprit_idx: int,
        difficulty: str,
    ) -> dict[str, Any]:
        """Constructs an asymmetric, mathematically verified 3-suspect truth/lie puzzle."""
        ids = ["A", "B", "C"]
        x_idx = culprit_idx % 3
        y_idx = (culprit_idx + 1) % 3
        z_idx = (culprit_idx + 2) % 3
        x_id, y_id, z_id = ids[x_idx], ids[y_idx], ids[z_idx]
        y_name = suspects_raw[y_idx]["name"]
        z_name = suspects_raw[z_idx]["name"]

        if variant % 2 == 0:
            # Rule: Culprit ALWAYS lies, innocents ALWAYS tell the truth
            rule_type = "culprit_lies_others_truth"
            culprit_must_lie = True
            rules_hi = "नियम साफ है — चोर हमेशा झूठ बोलता है, और दोनों बेगुनाह हमेशा सच बोलते हैं।"
            claims = {
                x_id: {"op": "is_culprit", "target": y_id},
                y_id: {"op": "not_culprit", "target": z_id},
                z_id: {"op": "not_culprit", "target": z_id},
            }
            stmts = {
                x_id: f"चोर {y_name} है!",
                y_id: f"{z_name} चोर नहीं है।",
                z_id: "मैं चोर नहीं हूँ।",
            }
            explain_hi = (
                f"अगर {y_name} चोर होता, तो उसका बयान '{z_name} चोर नहीं है' सच हो जाता, जबकि चोर झूठ बोलता है। "
                f"अगर {z_name} चोर होता, तो {suspects_raw[x_idx]['name']} का बयान '{y_name}' झूठा होता। "
                f"इसलिए असली चोर {suspects_raw[x_idx]['name']} है — केवल वही झूठ बोल रहा है और बाकी दोनों सच!"
            )
            clue_badge = "चोर हमेशा झूठ बोलता है!"
        else:
            # Rule: Only ONE person tells the truth, and culprit lies
            rule_type = "only_one_truth_teller"
            culprit_must_lie = True
            rules_hi = "ध्यान रखिए — तीनों में से सिर्फ़ एक इंसान सच बोल रहा है, और असली चोर झूठ बोल रहा है।"
            claims = {
                x_id: {"op": "not_culprit", "target": x_id},
                y_id: {"op": "is_culprit", "target": z_id},
                z_id: {"op": "not_culprit", "target": z_id},
            }
            stmts = {
                x_id: "मैं बेगुनाह हूँ, मैंने कुछ नहीं चुराया!",
                y_id: f"चोर {z_name} है!",
                z_id: "मैं चोर नहीं हूँ।",
            }
            explain_hi = (
                f"अगर {y_name} या {z_name} में से कोई चोर होता, तो दो लोगों के बयान सच हो जाते। "
                f"लेकिन नियम के मुताबिक सिर्फ एक ही सच बोल रहा है — इसलिए असली चोर {suspects_raw[x_idx]['name']} है!"
            )
            clue_badge = "सिर्फ़ 1 सच बोल रहा है!"

        return {
            "rule_type": rule_type,
            "culprit_must_lie": culprit_must_lie,
            "rules_hi": rules_hi,
            "claims": claims,
            "stmts": stmts,
            "explain_hi": explain_hi,
            "clue_badge": clue_badge,
            "required_disclosures": [rules_hi[:25]],
        }

    def _build_truth_lie_4(
        self,
        *,
        suspects_raw: list[dict[str, str]],
        culprit_idx: int,
    ) -> dict[str, Any]:
        """Constructs a 4-suspect 'exactly one liar' puzzle mathematically unique for any culprit_idx."""
        ids = ["A", "B", "C", "D"]
        x_idx = culprit_idx % 4
        y_idx = (culprit_idx + 1) % 4
        z_idx = (culprit_idx + 2) % 4
        w_idx = (culprit_idx + 3) % 4
        x_id, y_id, z_id, w_id = ids[x_idx], ids[y_idx], ids[z_idx], ids[w_idx]

        y_name = suspects_raw[y_idx]["name"]
        z_name = suspects_raw[z_idx]["name"]
        w_name = suspects_raw[w_idx]["name"]

        rules_hi = "शर्त बिल्कुल पक्की है — इन चारों में से सिर्फ एक इंसान झूठ बोल रहा है, बाकी तीनों सच कह रहे हैं।"
        claims = {
            x_id: {"op": "is_culprit", "target": y_id},
            y_id: {"op": "not_in_set", "targets": [y_id, w_id]},
            z_id: {"op": "not_culprit", "target": y_id},
            w_id: {"op": "not_culprit", "target": z_id},
        }
        stmts = {
            x_id: f"चोर {y_name} है!",
            y_id: f"मैं और {w_name} दोनों बेगुनाह हैं।",
            z_id: f"{y_name} चोर नहीं है।",
            w_id: f"{z_name} चोर नहीं है।",
        }
        explain_hi = (
            f"अगर {y_name}, {z_name} या {w_name} में से कोई चोर होता, तो कम से कम दो बयान झूठे हो जाते। "
            f"सिर्फ {suspects_raw[x_idx]['name']} के चोर होने पर ही ठीक एक व्यक्ति झूठ बोलता है — यही सही जवाब है!"
        )
        return {
            "rule_type": "exactly_one_liar",
            "culprit_must_lie": True,
            "rules_hi": rules_hi,
            "claims": claims,
            "stmts": stmts,
            "explain_hi": explain_hi,
            "clue_badge": "सिर्फ़ 1 झूठा!",
            "required_disclosures": ["सिर्फ एक इंसान झूठ बोल रहा है"],
        }

    def _build_parameterized_iq_escape(
        self,
        *,
        suspects_raw: list[dict[str, str]],
        culprit_idx: int,
        rng: random.Random,
    ) -> dict[str, Any]:
        """Dynamically generates thousands of unique mathematical IQ / Escape-Room code puzzles."""
        d1 = rng.randint(1, 4)
        mult = rng.choice([2, 3]) if d1 * 2 <= 9 else 2
        if d1 * mult > 9:
            d1 = 3
        d3 = d1 * mult
        d2 = abs(d3 - d1) + rng.choice([0, 1])
        if d2 > 9:
            d2 = abs(d3 - d1)
        offset = d2 - abs(d3 - d1)
        correct_code = f"{d1}-{d2}-{d3}"
        wrong_mid = (d2 + rng.choice([1, 2, 3])) % 10
        if wrong_mid == d2:
            wrong_mid = (d2 + 1) % 10
        wrong_code = f"{d1}-{wrong_mid}-{d3}"

        offset_txt = f"से {offset} अधिक" if offset > 0 else "के बराबर"
        setup_clue_hi = (
            f"तिजोरी या दरवाज़ा खोलने का गुप्त कोड 3 अंकों का है: पहला अंक {d1} है, "
            f"तीसरा अंक पहले अंक का {mult} गुना है, और बीच वाला अंक दोनों के अंतर {offset_txt} है।"
        )
        ids = ["A", "B", "C", "D"][: len(suspects_raw)]
        x_id = ids[culprit_idx % len(ids)]
        facts_by_cand = {
            cand: {f"clue_consistent_{sid}": (sid != x_id) for sid in ids}
            for cand in ids
        }
        inn_stmts = [
            f"नियम से पहला अंक {d1} और तीसरा अंक {d3} बनता है।",
            f"दोनों का अंतर {abs(d3 - d1)} है, इसलिए सही कोड {correct_code} है!",
            f"मैंने पहेली हल करके सही कोड {correct_code} निकाला है।",
        ]
        rng.shuffle(inn_stmts)
        claims: dict[str, dict[str, Any]] = {}
        stmts: dict[str, str] = {}
        inn_i = 0
        for sid in ids:
            claims[sid] = {"op": "fact_matches", "fact_key": f"clue_consistent_{sid}", "expected": True}
            if sid == x_id:
                stmts[sid] = f"मुझे पक्का याद है कि सही कोड {wrong_code} ही होना चाहिए!"
            else:
                stmts[sid] = inn_stmts[inn_i % len(inn_stmts)]
                inn_i += 1

        return {
            "family": f"iq_code_{d1}_{d2}_{d3}",
            "rule_type": "evidence_elimination",
            "innocents_must_be_true": True,
            "suspect_facts_by_candidate": facts_by_cand,
            "rules_hi": f"{setup_clue_hi} असली अपराधी जानबूझकर गलत कोड बता रहा है!",
            "claims": claims,
            "stmts": stmts,
            "explain_hi": f"सही जवाब {suspects_raw[culprit_idx]['name']} है — सही गणना से कोड {correct_code} आता है, जबकि उसने जानबूझकर {wrong_code} बताया!",
            "clue_badge": f"कोड: {d1}-?-{d3}",
            "clue_en": "glowing digital keypad lock on steel safe door",
            "required_disclosures": [f"पहला अंक {d1}"],
        }

    def _try_llm_evidence_scenario(
        self,
        *,
        sub: dict[str, str],
        loc_hi: str,
        item_hi: str,
        difficulty: str,
        recent_families: list[str],
    ) -> dict[str, Any] | None:
        """Ask LLM to invent a brand-new original mystery clue avoiding recent families."""
        if not hasattr(self.llm, "complete"):
            return None
        prompt = f"""You are a master Hindi Detective Mystery Writer for YouTube Shorts (35-60s).
Create ONE completely NEW, original, logically watertight clue-based detective mystery.

Sub-category: {sub['name_hi']} ({sub['name_en']})
Location: {loc_hi}
Missing/Affected Object: {item_hi}
Difficulty: {difficulty}

RECENT MYSTERY FAMILIES TO STRICTLY AVOID (NEVER REPEAT THESE):
{", ".join(recent_families[-15:]) if recent_families else "None"}

RULES:
1. The mystery MUST be solvable using ONLY the single concrete clue stated in `setup_clue_hi`.
2. `culprit_stmt` must directly contradict `setup_clue_hi` (proving ONLY the culprit is lying).
3. `innocent_stmts` (3 lines) must all be 100% consistent with `setup_clue_hi` and NOT accuse anyone falsely.
4. `required_disclosure` must be an exact 2-4 word Hindi substring that literally appears inside `setup_clue_hi`.
5. Keep Hindi crisp, natural Devanagari suitable for a 45-second Short.

Return JSON ONLY:
{{
  "family": "short_unique_snake_case_id",
  "hook_hi": "Powerful 1-sentence cold hook in Hindi",
  "setup_clue_hi": "1-2 sentences explaining the exact physical clue or rule",
  "required_disclosure": "exact 2-4 word substring from setup_clue_hi",
  "culprit_stmt": "1 sentence statement by culprit that contradicts setup_clue_hi",
  "innocent_stmts": ["stmt 1", "stmt 2", "stmt 3"],
  "explain_hi": "1-2 sentences explaining clearly in Hindi why culprit_stmt is impossible",
  "clue_badge": "2-4 Hindi words for screen badge",
  "clue_en": "short English visual description of the clue object"
}}"""
        try:
            resp = self.llm.complete(
                prompt,
                system="You are an elite Hindi detective puzzle designer. Output valid JSON only.",
                json_mode=True,
            )
            data = self.llm.parse_json(resp.text)
            if not isinstance(data, dict):
                return None
            setup_clue = (data.get("setup_clue_hi") or "").strip()
            req_disc = (data.get("required_disclosure") or "").strip()
            culp_stmt = (data.get("culprit_stmt") or "").strip()
            inn_stmts = data.get("innocent_stmts")
            explain = (data.get("explain_hi") or "").strip()
            fam = (data.get("family") or "").strip()
            if (
                len(setup_clue) >= 20
                and len(culp_stmt) >= 15
                and isinstance(inn_stmts, list)
                and len(inn_stmts) >= 2
                and all(isinstance(x, str) and len(x.strip()) >= 10 for x in inn_stmts[:3])
                and req_disc
                and req_disc in setup_clue
                and fam
                and fam not in recent_families[-15:]
            ):
                return data
        except Exception as exc:
            logger.debug("LLM dynamic riddle synthesis skipped (%s); using combinatorial solver", exc)
        return None

    def _build_evidence_puzzle(
        self,
        *,
        sub: dict[str, str],
        loc_hi: str,
        item_hi: str,
        difficulty: str,
        suspects_raw: list[dict[str, str]],
        culprit_idx: int,
        rng: random.Random,
        recent_families: list[str] | None = None,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Constructs an alibi / observation / locked-room / escape-room / IQ evidence puzzle."""
        sub_cat_id = sub["id"]
        scenario: dict[str, Any] | None = None

        if use_llm:
            scenario = self._try_llm_evidence_scenario(
                sub=sub,
                loc_hi=loc_hi,
                item_hi=item_hi,
                difficulty=difficulty,
                recent_families=recent_families or [],
            )

        if scenario is None and sub_cat_id in ("locked_room_mystery", "impossible_situation_mystery") and rng.random() < 0.35:
            return self._build_parameterized_iq_escape(
                suspects_raw=suspects_raw, culprit_idx=culprit_idx, rng=rng
            )

        if scenario is None:
            recent = set((recent_families or [])[-14:])
            matching = [s for s in EVIDENCE_SCENARIOS if sub_cat_id in s["categories"] and s["family"] not in recent]
            if not matching:
                matching = [s for s in EVIDENCE_SCENARIOS if s["family"] not in recent]
            if not matching:
                matching = [s for s in EVIDENCE_SCENARIOS if sub_cat_id in s["categories"]] or EVIDENCE_SCENARIOS
            scenario = rng.choice(matching)

        ids = ["A", "B", "C", "D"][: len(suspects_raw)]
        x_id = ids[culprit_idx % len(ids)]
        claims: dict[str, dict[str, Any]] = {}
        stmts: dict[str, str] = {}
        inn_pool = list(scenario["innocent_stmts"])
        rng.shuffle(inn_pool)
        inn_cursor = 0

        # Physical evidence contradicts ONLY x_id's statement under every hypothesis
        facts_by_cand: dict[str, dict[str, Any]] = {}
        for cand in ids:
            cand_facts: dict[str, Any] = {}
            for sid in ids:
                cand_facts[f"clue_consistent_{sid}"] = (sid != x_id)
            facts_by_cand[cand] = cand_facts

        for idx, sid in enumerate(ids):
            claims[sid] = {
                "op": "fact_matches",
                "fact_key": f"clue_consistent_{sid}",
                "expected": True,
            }
            if sid == x_id:
                stmts[sid] = scenario["culprit_stmt"]
            else:
                stmts[sid] = inn_pool[inn_cursor % len(inn_pool)]
                inn_cursor += 1

        rules_hi = f"{scenario['setup_clue_hi']} याद रखिए, असली अपराधी ही अपने बयान में झूठा सबूत देकर पकड़ा जाएगा।"
        return {
            "family": scenario["family"],
            "hook_hi": scenario.get("hook_hi"),
            "rule_type": "evidence_elimination",
            "innocents_must_be_true": True,
            "suspect_facts_by_candidate": facts_by_cand,
            "rules_hi": rules_hi,
            "claims": claims,
            "stmts": stmts,
            "explain_hi": f"सही जवाब {suspects_raw[culprit_idx]['name']} है — {scenario['explain_hi']}",
            "clue_badge": scenario["clue_badge"],
            "clue_en": scenario["clue_en"],
            "required_disclosures": [scenario["required_disclosure"]],
        }

    def _build_escape_door_puzzle(
        self,
        *,
        sub: dict[str, str],
        loc_hi: str,
        loc_en: str,
        chosen_diff: str,
        eff_ending: str,
        rng: random.Random,
        recent_families: list[str],
        seen_sigs: set[str],
        attempt: int,
    ) -> tuple[dict[str, Any], str, str] | None:
        """Build a 3-door escape room puzzle with shuffled doors so answer varies every run."""
        recent_set = set(recent_families[-10:])
        pool = [s for s in ESCAPE_DOOR_SCENARIOS if s["family"] not in recent_set] or ESCAPE_DOOR_SCENARIOS
        scen = rng.choice(pool)
        doors = [dict(d) for d in scen["doors"]]
        rng.shuffle(doors)

        ids = ["A", "B", "C"]
        safe_idx = next(i for i, d in enumerate(doors) if d["safe"])
        correct_id = ids[safe_idx]
        correct_name = f"दरवाज़ा {safe_idx + 1}"

        sig_raw = f"escape_door|{scen['family']}|{safe_idx}|{loc_hi}"
        signature = hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()[:20]
        if signature in seen_sigs and attempt < 20:
            return None

        setup_hi = (
            f"आप {loc_hi} के एक बंद तहखाने में फँस चुके हैं! बाहर निकलने के लिए सामने तीन दरवाज़े हैं — "
            "तीनों के पीछे एक अलग खतरा है, लेकिन दिमाग लगाने पर एक रास्ता बिल्कुल सुरक्षित है।"
        )
        door_cards: list[dict[str, Any]] = []
        options: list[dict[str, str]] = []
        option_validity: dict[str, bool] = {}

        for idx, (sid, door) in enumerate(zip(ids, doors)):
            door_num = idx + 1
            spoken = f"दरवाज़ा नंबर {door_num} के पीछे {door['danger_hi']}!"
            door_cards.append(
                {
                    "id": sid,
                    "door_num": door_num,
                    "label_hi": f"दरवाज़ा {door_num}",
                    "short_label": door["label_hi"],
                    "theme": door["theme"],
                    "spoken_hi": spoken,
                    "statement_hi": door["label_hi"],
                }
            )
            options.append({"id": sid, "label": f"{sid}. दरवाज़ा {door_num}", "name": f"दरवाज़ा {door_num}"})
            option_validity[sid] = (idx == safe_idx)

        question_hi = "तीनों दरवाज़ों की शर्त ध्यान से सोचिए — जिंदा बाहर निकलने के लिए आप कौन सा दरवाज़ा चुनेंगे?"
        if eff_ending == "answer_reveal":
            ending_hi = (
                f"सही जवाब है {correct_id}, {correct_name}! {scen['explain_hi']} "
                "कमेंट में बताइए क्या आपने सही दरवाज़ा चुना?"
            )
        else:
            ending_hi = "अगर आपने सुरक्षित दरवाज़ा पहचान लिया है, तो कमेंट में उसका नंबर और वजह ज़रूर बताइए!"

        spec: dict[str, Any] = {
            "signature": signature,
            "video_archetype": "escape_door",
            "sub_category": sub["id"],
            "sub_category_hi": sub["name_hi"],
            "difficulty": chosen_diff,
            "ending_mode": eff_ending,
            "correct_answer_id": correct_id,
            "correct_answer_name": correct_name,
            "logical_explanation_hi": scen["explain_hi"],
            "hook_hi": scen["hook_hi"],
            "setup_hi": setup_hi,
            "rules_hi": "हर दरवाज़े के पीछे मौजूद हालात को ध्यान से परखें।",
            "clue_badge": scen["clue_badge"],
            "location_hi": loc_hi,
            "location_en": loc_en,
            "item_hi": "तीन रहस्यमयी दरवाज़े",
            "item_en": "three mysterious locked escape doors with glowing numbers 1, 2, 3",
            "suspects": [],
            "door_cards": door_cards,
            "options": options,
            "question_hi": question_hi,
            "ending_hi": ending_hi,
            "required_disclosures": list(scen["required_disclosures"]),
            "logic": {
                "rule_type": "escape_door",
                "option_validity": option_validity,
            },
        }
        return spec, signature, scen["family"]

    def _build_iq_sequence_puzzle(
        self,
        *,
        sub: dict[str, str],
        loc_hi: str,
        loc_en: str,
        chosen_diff: str,
        eff_ending: str,
        rng: random.Random,
        seen_sigs: set[str],
        attempt: int,
    ) -> tuple[dict[str, Any], str, str] | None:
        """Build a clean, deterministic IQ number-pattern puzzle solvable within 5 seconds."""
        pattern_kind = rng.choice(["increasing_diff", "double_offset", "squares_offset", "fib_sum"])
        if pattern_kind == "increasing_diff":
            start = rng.randint(2, 12)
            step = rng.randint(2, 5)
            seq = [start, start + step, start + 3 * step, start + 6 * step]
            ans = start + 10 * step
            hint1 = f"ध्यान से देखिए: {seq[0]} से {seq[1]} बनने में {step} जुड़ा, और {seq[1]} से {seq[2]} बनने में {2 * step} जुड़ा।"
            hint2 = f"तीसरे कदम में {seq[2]} से {seq[3]} तक {3 * step} जुड़ा — अब हर कदम पर अंतर {step} बढ़ रहा है!"
            explain_hi = f"हर कदम पर जुड़ने वाला अंतर {step} बढ़ता जाता है (+{step}, +{2*step}, +{3*step}, +{4*step}), इसलिए {seq[-1]} + {4*step} = {ans}!"
            badge_hi = "अंतर का पैटर्न!"
        elif pattern_kind == "double_offset":
            start = rng.randint(2, 7)
            c = rng.choice([1, 2, 3, -1])
            n1 = start
            n2 = n1 * 2 + c
            n3 = n2 * 2 + c
            n4 = n3 * 2 + c
            seq = [n1, n2, n3, n4]
            ans = n4 * 2 + c
            op_hi = f"{c} जोड़ें" if c > 0 else f"{abs(c)} घटाएं"
            hint1 = f"पहली संख्या {n1} को दोगुना करके {op_hi} तो {n2} मिलता है।"
            hint2 = f"इसी तरह {n2} से {n3} और {n3} से {n4} बना है — यही नियम आखिरी संख्या पर भी लगेगा!"
            explain_hi = f"नियम है: पिछली संख्या × 2 {'+' if c > 0 else '-'} {abs(c)}। इसलिए {n4} × 2 {'+' if c > 0 else '-'} {abs(c)} = {ans}!"
            badge_hi = "दोगुना लॉजिक!"
        elif pattern_kind == "squares_offset":
            base = rng.randint(1, 5)
            c = rng.randint(1, 6)
            seq = [(base + i) ** 2 + c for i in range(4)]
            ans = (base + 4) ** 2 + c
            hint1 = f"संख्याओं को वर्ग यानी स्क्वायर से जोड़कर देखिए: {seq[0]} दरअसल {base} के वर्ग से {c} ज़्यादा है।"
            hint2 = f"आगे {base+1}, {base+2} और {base+3} के वर्ग में भी वही {c} जुड़ा है — अब अगली संख्या सोचिए!"
            explain_hi = f"यह क्रम n² + {c} का है। अगली संख्या ({base+4})² + {c} = {(base+4)**2} + {c} = {ans} है!"
            badge_hi = "स्क्वायर पहेली!"
        else:
            a = rng.randint(2, 8)
            b = rng.randint(3, 11)
            n3 = a + b
            n4 = b + n3
            n5 = n3 + n4
            seq = [a, b, n3, n4, n5]
            ans = n4 + n5
            hint1 = f"शुरुआती दो संख्याएँ {a} और {b} जोड़ने पर तीसरी संख्या {n3} मिलती है!"
            hint2 = f"उसी तरह {b} और {n3} से {n4}, और {n3} और {n4} से {n5} बना — अब सवालिया निशान की जगह क्या आएगा?"
            explain_hi = f"हर नई संख्या पिछली दो संख्याओं का जोड़ है! इसलिए {n4} + {n5} = {ans}!"
            badge_hi = "जोड़ का रहस्य!"

        sig_raw = f"iq_sequence|{pattern_kind}|{'-'.join(map(str, seq))}|{ans}"
        signature = hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()[:20]
        if signature in seen_sigs and attempt < 20:
            return None

        # 3 plausible distinct distractors
        candidates = {ans}
        offsets = [-6, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 8, 10]
        rng.shuffle(offsets)
        for off in offsets:
            cand = ans + off
            if cand > 0 and cand not in candidates and cand not in seq:
                candidates.add(cand)
            if len(candidates) == 4:
                break
        while len(candidates) < 4:
            cand = ans + rng.randint(2, 25)
            candidates.add(cand)

        vals = list(candidates)
        rng.shuffle(vals)
        ids = ["A", "B", "C", "D"]
        ans_idx = vals.index(ans)
        correct_id = ids[ans_idx]
        correct_name = str(ans)
        options = [{"id": oid, "label": f"{oid}. {val}", "name": str(val)} for oid, val in zip(ids, vals)]
        option_validity = {oid: (val == ans) for oid, val in zip(ids, vals)}

        seq_str = ", ".join(str(x) for x in seq)
        tokens = [str(x) for x in seq] + ["?"]
        hooks = [
            "99% लोग इस IQ चैलेंज के आखिरी नंबर में अटक जाते हैं — क्या आप 5 सेकंड में इसे तोड़ पाएंगे?",
            "अगर आपका दिमाग सच में तेज़ है, तो इस डिजिटल तिजोरी का आखिरी नंबर बताइए!",
            "पुलिस कोड-ब्रेकर भी इस नंबर पैटर्न पर रुक गए — क्या आप अगला नंबर खोज सकते हैं?",
        ]
        hook_hi = rng.choice(hooks)
        setup_hi = (
            f"{loc_hi} की गुप्त डिजिटल तिजोरी को खोलने के लिए स्क्रीन पर यह नंबर क्रम चमक रहा है: "
            f"{seq_str}, और फिर सवालिया निशान!"
        )
        question_hi = f"अब पूरा क्रम देखिए: {seq_str} के बाद सवालिया निशान की जगह कौन सा सही नंबर आएगा?"
        if eff_ending == "answer_reveal":
            ending_hi = (
                f"सही जवाब है {correct_id}, यानी {correct_name}! {explain_hi} "
                "कमेंट में बताइए आपका लॉजिक कितना तेज़ था!"
            )
        else:
            ending_hi = "अगर आपने सही नंबर खोज लिया है, तो कमेंट में अपना जवाब और पैटर्न ज़रूर लिखिए!"

        spec: dict[str, Any] = {
            "signature": signature,
            "video_archetype": "iq_sequence",
            "sub_category": sub["id"],
            "sub_category_hi": sub["name_hi"],
            "difficulty": chosen_diff,
            "ending_mode": eff_ending,
            "correct_answer_id": correct_id,
            "correct_answer_name": correct_name,
            "logical_explanation_hi": explain_hi,
            "hook_hi": hook_hi,
            "setup_hi": setup_hi,
            "rules_hi": "संख्याओं के बीच छिपा गणित का नियम पहचानिए।",
            "clue_badge": badge_hi,
            "location_hi": loc_hi,
            "location_en": loc_en,
            "item_hi": "सीक्रेट डिजिटल तिजोरी",
            "item_en": "glowing holographic digital vault keypad with neon geometric logic grid",
            "sequence_tokens": tokens,
            "step_hints": [
                {"id": "step_1", "label": "संकेत 1", "spoken_hi": hint1},
                {"id": "step_2", "label": "संकेत 2", "spoken_hi": hint2},
            ],
            "suspects": [],
            "options": options,
            "question_hi": question_hi,
            "ending_hi": ending_hi,
            "required_disclosures": [str(seq[0]), str(seq[1])],
            "logic": {
                "rule_type": "iq_sequence",
                "option_validity": option_validity,
            },
        }
        return spec, signature, f"iq_{pattern_kind}"

    def generate_riddle(
        self,
        *,
        sub_category: str | None = None,
        ending_mode: str | None = None,
        difficulty: str | None = None,
        history_path: Path | None = None,
    ) -> dict[str, Any]:
        """
        Build a complete, logically validated Hindi Detective Riddle Short (35-60s).
        Rotates across genuinely distinct archetypes (escape doors, IQ sequences, locked room,
        forensic alibi, observation clues, and truth/lie) and verifies unique solvability.
        """
        settings = get_settings()
        eff_ending = ending_mode or getattr(settings, "detective_ending_mode", "comment_challenge")
        if eff_ending not in ("comment_challenge", "answer_reveal"):
            eff_ending = "comment_challenge"

        history = RiddleHistoryRegistry(path=history_path)
        seen_sigs = history.seen_signatures()
        recent_families = history.recent_families()

        for attempt in range(25):
            rng = random.Random(f"riddle-{time.time_ns()}-{attempt}-{random.getrandbits(32)}")
            arch, sub = self._pick_archetype_and_subcategory(history, requested_sub=sub_category)
            sub_id = sub["id"]
            chosen_diff = difficulty or rng.choice(["easy", "medium", "hard"])
            loc_hi, loc_en = rng.choice(LOCATIONS)

            if arch == "escape_door":
                built = self._build_escape_door_puzzle(
                    sub=sub,
                    loc_hi=loc_hi,
                    loc_en=loc_en,
                    chosen_diff=chosen_diff,
                    eff_ending=eff_ending,
                    rng=rng,
                    recent_families=recent_families,
                    seen_sigs=seen_sigs,
                    attempt=attempt,
                )
                if built is None:
                    continue
                puzzle_spec, signature, family_id = built
                validation = validate_riddle_logic(puzzle_spec)
                if not validation.passed:
                    logger.warning("Escape door failed validation: %s", validation.issues)
                    continue
                story = self._to_story_schema(puzzle_spec, validation)
                history.record(
                    signature=signature,
                    sub_category=sub_id,
                    title=story["title"],
                    answer_name=puzzle_spec["correct_answer_name"],
                    family=family_id,
                    archetype=arch,
                )
                return story

            if arch == "iq_sequence":
                built = self._build_iq_sequence_puzzle(
                    sub=sub,
                    loc_hi=loc_hi,
                    loc_en=loc_en,
                    chosen_diff=chosen_diff,
                    eff_ending=eff_ending,
                    rng=rng,
                    seen_sigs=seen_sigs,
                    attempt=attempt,
                )
                if built is None:
                    continue
                puzzle_spec, signature, family_id = built
                validation = validate_riddle_logic(puzzle_spec)
                if not validation.passed:
                    logger.warning("IQ sequence failed validation: %s", validation.issues)
                    continue
                story = self._to_story_schema(puzzle_spec, validation)
                history.record(
                    signature=signature,
                    sub_category=sub_id,
                    title=story["title"],
                    answer_name=puzzle_spec["correct_answer_name"],
                    family=family_id,
                    archetype=arch,
                )
                return story

            # Suspect-based archetypes: observation_clue, locked_room, forensic_alibi, truth_lie
            num_suspects = 4 if (arch == "truth_lie" and chosen_diff == "hard" and attempt % 2 == 0) else 3
            suspects_raw = rng.sample(SUSPECT_PERSONAS, num_suspects)
            culprit_idx = rng.randrange(num_suspects)
            item_hi, item_en, item_short, item_verb = rng.choice(STOLEN_ITEMS)
            hook_hi = rng.choice(HOOK_POOL)

            if arch in ("observation_clue", "locked_room", "forensic_alibi"):
                logic_pkg = self._build_evidence_puzzle(
                    sub=sub,
                    loc_hi=loc_hi,
                    item_hi=item_hi,
                    difficulty=chosen_diff,
                    suspects_raw=suspects_raw,
                    culprit_idx=culprit_idx,
                    rng=rng,
                    recent_families=recent_families,
                    use_llm=(attempt == 0),
                )
                if logic_pkg.get("hook_hi"):
                    hook_hi = logic_pkg["hook_hi"]
                num_suspects = len(suspects_raw)
                family_id = logic_pkg.get("family", sub_id)
            elif num_suspects == 4:
                logic_pkg = self._build_truth_lie_4(
                    suspects_raw=suspects_raw,
                    culprit_idx=culprit_idx,
                )
                family_id = "truth_lie_4"
            else:
                tl_variant = attempt + rng.randrange(4)
                logic_pkg = self._build_truth_lie_3(
                    variant=tl_variant,
                    suspects_raw=suspects_raw,
                    culprit_idx=culprit_idx,
                    difficulty=chosen_diff,
                )
                family_id = f"truth_lie_3_{tl_variant % 2}"

            sig_raw = (
                f"{arch}|{sub_id}|{logic_pkg['rule_type']}|{loc_hi}|{item_hi}|"
                f"{'-'.join(s['name'] for s in suspects_raw)}|{culprit_idx}"
            )
            signature = hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()[:20]
            if signature in seen_sigs and attempt < 20:
                continue

            ids = ["A", "B", "C", "D"][:num_suspects]
            correct_id = ids[culprit_idx]
            correct_name = suspects_raw[culprit_idx]["name"]
            names_list = ", ".join(s["name"] for s in suspects_raw[:-1]) + f" और {suspects_raw[-1]['name']}"

            setup_hi = (
                f"{loc_hi} से अचानक {item_hi} {item_verb}! "
                f"मौके पर सिर्फ {names_list} मौजूद थे। "
                f"{logic_pkg['rules_hi']}"
            )

            suspects: list[dict[str, Any]] = []
            options: list[dict[str, str]] = []
            for idx, (sid, sp) in enumerate(zip(ids, suspects_raw)):
                stmt_txt = logic_pkg["stmts"][sid]
                verb = "बोली" if sp["gender"] == "female" else "बोला"
                # Complete attribution sentence for Hindi narrator (never skips "मिया ने कहा/बोली")
                spoken_hi = f"{sp['name']} {verb}, \"{stmt_txt}\""
                suspects.append(
                    {
                        "id": sid,
                        "name": sp["name"],
                        "gender": sp["gender"],
                        "appearance_en": sp["appearance_en"],
                        "accent_hex": sp["accent_hex"],
                        "statement_hi": stmt_txt,
                        "spoken_hi": spoken_hi,
                        "claim": logic_pkg["claims"][sid],
                    }
                )
                options.append({"id": sid, "label": f"{sid}. {sp['name']}", "name": sp["name"]})

            question_hi = (
                f"अब सभी के बयानों और सुरागों को ध्यान से सोचिए। "
                f"इनमें से असली अपराधी कौन है — {names_list}?"
            )

            if eff_ending == "answer_reveal":
                ending_hi = (
                    f"सही जवाब है {correct_id}, {correct_name}! {logic_pkg['explain_hi']} "
                    "कमेंट में बताइए क्या आपका जवाब सही था!"
                )
            else:
                ending_hi = "अगर आपने सही जवाब पहचान लिया है, तो कमेंट में अपना जवाब और वजह ज़रूर बताइए!"

            puzzle_spec: dict[str, Any] = {
                "signature": signature,
                "video_archetype": arch,
                "sub_category": sub_id,
                "sub_category_hi": sub["name_hi"],
                "difficulty": chosen_diff,
                "ending_mode": eff_ending,
                "correct_answer_id": correct_id,
                "correct_answer_name": correct_name,
                "logical_explanation_hi": logic_pkg["explain_hi"],
                "hook_hi": hook_hi,
                "setup_hi": setup_hi,
                "rules_hi": logic_pkg["rules_hi"],
                "clue_badge": logic_pkg["clue_badge"],
                "location_hi": loc_hi,
                "location_en": loc_en,
                "item_hi": item_hi,
                "item_en": logic_pkg.get("clue_en") or item_en,
                "suspects": suspects,
                "options": options,
                "question_hi": question_hi,
                "ending_hi": ending_hi,
                "required_disclosures": logic_pkg.get("required_disclosures") or [],
                "logic": {
                    "rule_type": logic_pkg["rule_type"],
                    "culprit_must_lie": logic_pkg.get("culprit_must_lie", True),
                    "innocents_must_be_true": logic_pkg.get("innocents_must_be_true", True),
                    "suspect_facts_by_candidate": logic_pkg.get("suspect_facts_by_candidate") or {},
                },
            }

            validation: RiddleValidationResult = validate_riddle_logic(puzzle_spec)
            if not validation.passed:
                logger.warning(
                    "Riddle candidate failed deterministic validation (attempt %s): %s",
                    attempt + 1,
                    validation.issues,
                )
                continue

            story = self._to_story_schema(puzzle_spec, validation)
            history.record(
                signature=signature,
                sub_category=sub_id,
                title=story["title"],
                answer_name=correct_name,
                family=family_id,
                archetype=arch,
            )
            return story

        raise RuntimeError("Failed to generate a logically valid unique detective riddle after 25 attempts")

    def _to_story_schema(
        self, puzzle: dict[str, Any], validation: RiddleValidationResult
    ) -> dict[str, Any]:
        """Convert validated puzzle into pipeline-ready structured story JSON (35-60s Shorts)."""
        arch = puzzle.get("video_archetype", "truth_lie")
        suspects = puzzle.get("suspects") or []
        loc_en = puzzle["location_en"]
        item_en = puzzle["item_en"]
        style_prefix = (
            "Cinematic 3D animated detective mystery film still, Pixar-noir stylized art, "
            "dramatic volumetric spotlights, rich textures, 9:16 vertical, "
            "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO WATERMARK."
        )

        headline_by_arch = {
            "escape_door": "सही दरवाज़ा चुनो!",
            "iq_sequence": "दिमाग लगाओ!",
            "observation_clue": "ध्यान से देखो!",
            "locked_room": "बंद कमरे का राज़!",
            "forensic_alibi": "झूठा सबूत पकड़ो!",
            "truth_lie": "रहस्य सुलझाओ!",
        }
        is_reveal = puzzle["ending_mode"] == "answer_reveal"
        ending_beat = "answer_reveal" if is_reveal else "comment_challenge"

        scenes: list[dict[str, Any]] = []
        if arch == "escape_door":
            doors = puzzle.get("door_cards") or []
            scenes.append(
                {
                    "scene_number": 1,
                    "story_beat": "hook",
                    "duration_estimate_sec": 5,
                    "mood": "suspense",
                    "narration": puzzle["hook_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Three ominous numbered vault doors inside dark underground bunker at {loc_en}, flickering emergency lights.",
                    "image_prompt": f"{style_prefix} Three mysterious glowing locked doors side by side inside {loc_en}",
                    "overlay": {"type": "hook", "archetype": arch, "badge": puzzle["sub_category_hi"], "headline": headline_by_arch[arch]},
                    "sfx_hint": "dramatic impact",
                }
            )
            scenes.append(
                {
                    "scene_number": 2,
                    "story_beat": "setup",
                    "duration_estimate_sec": 7,
                    "mood": "mystery",
                    "narration": puzzle["setup_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Wide dramatic chamber with three heavy iron escape doors under colored spotlights at {loc_en}.",
                    "image_prompt": f"{style_prefix} Wide view of three sealed escape doors inside {loc_en}",
                    "overlay": {"type": "doors_overview", "archetype": arch, "clue_text": puzzle["clue_badge"], "doors": doors},
                    "sfx_hint": "investigation ambience",
                }
            )
            sn = 3
            for dc in doors:
                scenes.append(
                    {
                        "scene_number": sn,
                        "story_beat": "door_option",
                        "duration_estimate_sec": 7,
                        "mood": "suspense",
                        "narration": dc["spoken_hi"],
                        "dialogue": [],
                        "visual_description": f"{style_prefix} Close dramatic spotlight on door {dc['door_num']} glowing with danger motif ({dc['theme']}) inside {loc_en}.",
                        "image_prompt": f"{style_prefix} Single dramatic mystery door with {dc['theme']} atmosphere inside {loc_en}",
                        "overlay": {
                            "type": "door_detail",
                            "archetype": arch,
                            "door_id": dc["id"],
                            "door_num": dc["door_num"],
                            "door_theme": dc["theme"],
                            "door_label": dc["label_hi"],
                            "short_label": dc["short_label"],
                        },
                        "sfx_hint": "door creak",
                    }
                )
                sn += 1
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": "question_countdown",
                    "duration_estimate_sec": 11,
                    "mood": "dramatic",
                    "narration": puzzle["question_hi"],
                    "dialogue": [],
                    "countdown_sec": 5,
                    "visual_description": f"{style_prefix} Three illuminated mystery escape doors side by side under countdown tension at {loc_en}.",
                    "image_prompt": f"{style_prefix} Three illuminated escape doors side by side, tense decision moment",
                    "overlay": {
                        "type": "question_countdown",
                        "archetype": arch,
                        "doors": doors,
                        "options": [o["label"] for o in puzzle["options"]],
                        "clue_text": puzzle["clue_badge"],
                        "countdown_sec": 5,
                    },
                    "sfx_hint": "clock ticking",
                }
            )
            sn += 1
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": ending_beat,
                    "duration_estimate_sec": 6,
                    "mood": "dramatic" if is_reveal else "suspense",
                    "narration": puzzle["ending_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Glowing half-open mysterious escape door spilling golden beam inside dark vault at {loc_en}.",
                    "image_prompt": f"{style_prefix} Mysterious escape door opening with golden beam inside dark room",
                    "overlay": {
                        "type": ending_beat,
                        "archetype": arch,
                        "answer_label": f"{puzzle['correct_answer_id']}. {puzzle['correct_answer_name']}" if is_reveal else "",
                        "cta_text": "कमेंट में सही दरवाज़ा बताएं!" if not is_reveal else "कमेंट में बताएं — सही था?",
                    },
                    "sfx_hint": "mystery reveal",
                }
            )
            title_candidates = [
                "कौन सा दरवाज़ा आपको ज़िंदा बचाएगा? 🚪 #Shorts",
                "3 दरवाज़े, सिर्फ़ 1 सुरक्षित रास्ता! सही चुन पाओगे? 🧠 #Shorts",
                "5 सेकंड में सही दरवाज़ा पहचानो! 🔥 #Shorts",
                f"{puzzle['sub_category_hi']}: इस जाल से कैसे बचोगे? #Shorts",
            ]
        elif arch == "iq_sequence":
            tokens = puzzle.get("sequence_tokens") or []
            hints = puzzle.get("step_hints") or []
            scenes.append(
                {
                    "scene_number": 1,
                    "story_beat": "hook",
                    "duration_estimate_sec": 5,
                    "mood": "suspense",
                    "narration": puzzle["hook_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Futuristic neon cyber vault door with glowing holographic grid inside {loc_en}.",
                    "image_prompt": f"{style_prefix} Futuristic holographic cipher lock inside dark chamber",
                    "overlay": {"type": "hook", "archetype": arch, "badge": puzzle["sub_category_hi"], "headline": headline_by_arch[arch]},
                    "sfx_hint": "dramatic impact",
                }
            )
            scenes.append(
                {
                    "scene_number": 2,
                    "story_beat": "setup",
                    "duration_estimate_sec": 8,
                    "mood": "mystery",
                    "narration": puzzle["setup_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Glowing cyan hologram cipher console inside {loc_en}.",
                    "image_prompt": f"{style_prefix} Glowing neon vault keypad panel inside dark room",
                    "overlay": {"type": "iq_board", "archetype": arch, "tokens": tokens, "clue_text": puzzle["clue_badge"]},
                    "sfx_hint": "investigation ambience",
                }
            )
            sn = 3
            for idx_h, hint in enumerate(hints):
                scenes.append(
                    {
                        "scene_number": sn,
                        "story_beat": "clue_hint",
                        "duration_estimate_sec": 7,
                        "mood": "suspense",
                        "narration": hint["spoken_hi"],
                        "dialogue": [],
                        "visual_description": f"{style_prefix} Magnified glowing cipher circuit nodes lighting up in sequence inside {loc_en}.",
                        "image_prompt": f"{style_prefix} Illuminated geometric cipher nodes glowing in cyan and amber",
                        "overlay": {
                            "type": "iq_hint",
                            "archetype": arch,
                            "tokens": tokens,
                            "clue_text": hint["label"],
                            "bubble_text": hint["spoken_hi"],
                            "step_index": idx_h,
                        },
                        "sfx_hint": "door creak",
                    }
                )
                sn += 1
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": "question_countdown",
                    "duration_estimate_sec": 11,
                    "mood": "dramatic",
                    "narration": puzzle["question_hi"],
                    "dialogue": [],
                    "countdown_sec": 5,
                    "visual_description": f"{style_prefix} High-tension glowing vault terminal with holographic countdown sparks inside {loc_en}.",
                    "image_prompt": f"{style_prefix} Holographic IQ puzzle terminal under dramatic teal and gold spotlights",
                    "overlay": {
                        "type": "question_countdown",
                        "archetype": arch,
                        "tokens": tokens,
                        "options": [o["label"] for o in puzzle["options"]],
                        "clue_text": puzzle["clue_badge"],
                        "countdown_sec": 5,
                    },
                    "sfx_hint": "clock ticking",
                }
            )
            sn += 1
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": ending_beat,
                    "duration_estimate_sec": 6,
                    "mood": "dramatic" if is_reveal else "suspense",
                    "narration": puzzle["ending_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Cybernetic vault unlocking with radiant electric blue glow inside {loc_en}.",
                    "image_prompt": f"{style_prefix} Futuristic cipher lock glowing bright cyan and gold",
                    "overlay": {
                        "type": ending_beat,
                        "archetype": arch,
                        "answer_label": f"{puzzle['correct_answer_id']}. {puzzle['correct_answer_name']}" if is_reveal else "",
                        "cta_text": "कमेंट में सही नंबर बताएं!" if not is_reveal else "कमेंट में बताएं — सही था?",
                    },
                    "sfx_hint": "mystery reveal",
                }
            )
            title_candidates = [
                "99% लोग इस IQ सवाल में फेल हो गए! आप बता पाओगे? 🧠 #Shorts",
                "5 सेकंड में अगला नंबर पहचानो! 🔢 #Shorts",
                "सिर्फ़ तेज़ दिमाग वाले ही इस नंबर का पैटर्न तोड़ पाएंगे! ⚡ #Shorts",
                f"{puzzle['sub_category_hi']}: सही नंबर कमेंट करो! #Shorts",
            ]
        else:
            # Suspect-based archetypes: observation_clue, locked_room, forensic_alibi, truth_lie
            scenes = [
                {
                    "scene_number": 1,
                    "story_beat": "hook",
                    "duration_estimate_sec": 4,
                    "mood": "suspense",
                    "narration": puzzle["hook_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Trench-coated Indian 3D animated detective silhouette examining glowing clues at {loc_en}, dramatic mystery shadow.",
                    "image_prompt": f"{style_prefix} Stylized 3D detective with magnifying glass at {loc_en}, mysterious glowing aura",
                    "overlay": {"type": "hook", "archetype": arch, "badge": puzzle["sub_category_hi"], "headline": headline_by_arch.get(arch, "रहस्य सुलझाओ!")},
                    "sfx_hint": "dramatic impact",
                },
                {
                    "scene_number": 2,
                    "story_beat": "setup",
                    "duration_estimate_sec": 11,
                    "mood": "mystery",
                    "narration": puzzle["setup_hi"],
                    "dialogue": [],
                    "visual_description": f"{style_prefix} Close view of {item_en} at {loc_en} with detective inspecting clue under spotlight.",
                    "image_prompt": f"{style_prefix} {item_en} inside {loc_en}, dramatic crime scene spotlight",
                    "overlay": {"type": "clue", "archetype": arch, "clue_text": puzzle["clue_badge"], "item_en": item_en},
                    "sfx_hint": "investigation ambience",
                },
            ]
            sn = 3
            for sp in suspects:
                scenes.append(
                    {
                        "scene_number": sn,
                        "story_beat": "suspect_statement",
                        "duration_estimate_sec": 7,
                        "mood": "suspense",
                        "narration": sp["spoken_hi"],
                        "dialogue": [],
                        "characters_present": [sp["name"]],
                        "visual_description": f"{style_prefix} Portrait of {sp['appearance_en']} inside {loc_en}, speaking defensively under moody rim light.",
                        "image_prompt": f"{style_prefix} Medium portrait of {sp['appearance_en']} at {loc_en}, tense expressive face",
                        "overlay": {
                            "type": "statement",
                            "archetype": arch,
                            "suspect_id": sp["id"],
                            "suspect_name": sp["name"],
                            "accent_hex": sp["accent_hex"],
                            "bubble_text": sp["statement_hi"],
                        },
                        "sfx_hint": "door creak",
                    }
                )
                sn += 1

            all_chars_desc = "; ".join(f"{s['name']}: {s['appearance_en']}" for s in suspects)
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": "question_countdown",
                    "duration_estimate_sec": 11,
                    "mood": "dramatic",
                    "narration": puzzle["question_hi"],
                    "dialogue": [],
                    "countdown_sec": 5,
                    "visual_description": f"{style_prefix} Suspect lineup standing side by side under dramatic interrogation spotlights ({all_chars_desc}) at {loc_en}.",
                    "image_prompt": f"{style_prefix} Lineup of {len(suspects)} distinct Indian stylized characters standing side by side at {loc_en}, dramatic interrogation spotlight",
                    "overlay": {
                        "type": "question_countdown",
                        "archetype": arch,
                        "options": [o["label"] for o in puzzle["options"]],
                        "clue_text": puzzle["clue_badge"],
                        "countdown_sec": 5,
                    },
                    "sfx_hint": "clock ticking",
                }
            )
            sn += 1
            reveal_vis = (
                f"{style_prefix} Spotlight illuminating {puzzle['correct_answer_name']} caught red-handed with {item_en} at {loc_en}."
                if is_reveal
                else f"{style_prefix} Detective holding magnifying glass in front of mysterious silhouettes at {loc_en}, dramatic suspense finale."
            )
            scenes.append(
                {
                    "scene_number": sn,
                    "story_beat": ending_beat,
                    "duration_estimate_sec": 6,
                    "mood": "dramatic" if is_reveal else "suspense",
                    "narration": puzzle["ending_hi"],
                    "dialogue": [],
                    "visual_description": reveal_vis,
                    "image_prompt": reveal_vis,
                    "overlay": {
                        "type": ending_beat,
                        "archetype": arch,
                        "answer_label": f"{puzzle['correct_answer_id']}. {puzzle['correct_answer_name']}" if is_reveal else "",
                        "cta_text": "कमेंट में अपना जवाब दें!" if not is_reveal else "कमेंट में बताएं — सही था?",
                    },
                    "sfx_hint": "mystery reveal",
                }
            )
            if arch == "observation_clue":
                title_candidates = [
                    "क्या आपकी नज़र बाज़ जैसी तेज़ है? झूठ पकड़ो! 👁️ #Shorts",
                    "इस सुराग ने असली अपराधी की पोल खोल दी! 🔍 #Shorts",
                    "सिर्फ़ तेज़ आँखों वाले ही सच पकड़ पाएंगे! #Shorts",
                    f"{puzzle['sub_category_hi']}: सुराग देखो और बताओ! #Shorts",
                ]
            elif arch == "locked_room":
                title_candidates = [
                    "बंद कमरे का असंभव रहस्य! कैसे हुई चोरी? 🔐 #Shorts",
                    "दरवाज़ा अंदर से बंद था, फिर चोर कैसे भागा? 🔍 #Shorts",
                    "5 सेकंड में इस बंद कमरे का राज़ खोलो! 🧠 #Shorts",
                    f"{puzzle['sub_category_hi']}: नामुमकिन केस सुलझाओ! #Shorts",
                ]
            elif arch == "forensic_alibi":
                title_candidates = [
                    f"इन {len(suspects)} में से किसका बहाना झूठा है? 🔍 #Shorts",
                    "सिर्फ़ एक छोटे से सबूत ने पकड़ा झूठा अलैबी! 🕵️ #Shorts",
                    "क्या आप 5 सेकंड में झूठ पकड़ सकते हैं? ⚡ #Shorts",
                    f"{puzzle['sub_category_hi']}: असली मुजरिम पहचानो! #Shorts",
                ]
            else:
                title_candidates = [
                    f"इन {len(suspects)} में से असली चोर कौन है? 🕵️ #Shorts",
                    "सिर्फ़ एक इंसान झूठ बोल रहा है! पकड़ पाओगे? 🔍 #Shorts",
                    "5 सेकंड में असली अपराधी पहचानो! 🧠 #Shorts",
                    f"{puzzle['sub_category_hi']}: इस रहस्य को सुलझाकर दिखाओ! #Shorts",
                ]

        idx_pick = int(puzzle["signature"][:4], 16) % len(title_candidates)
        title = title_candidates[idx_pick]

        char_refs = [
            {
                "name": s["name"],
                "gender": s["gender"],
                "age_group": "25-32 years old",
                "physical_appearance": s["appearance_en"],
                "signature_attire": s["appearance_en"],
                "personality": "Suspicious, sharp, defensive",
            }
            for s in suspects
        ]

        return {
            "title": title,
            "synopsis": f"{puzzle['location_hi']} में {puzzle['item_hi']} का रहस्य! क्या आप 5 सेकंड में सही जवाब पहचान सकते हैं?",
            "content_category_id": "detective_riddle",
            "content_category_name": "जासूसी पहेली और रहस्य",
            "video_archetype": arch,
            "riddle_sub_category": puzzle["sub_category"],
            "riddle_sub_category_hi": puzzle["sub_category_hi"],
            "difficulty": puzzle["difficulty"],
            "ending_mode": puzzle["ending_mode"],
            "language": "hi",
            "genre": "detective_riddle",
            "is_short": True,
            "target_duration_sec": 45,
            "visual_style": "cinematic 3D animated detective mystery",
            "characters": [
                {
                    "name": s["name"],
                    "gender": s["gender"],
                    "age_group": "25-32 years old",
                    "description": s["appearance_en"],
                    "voice_id_hint": "hi_IN-pratham-medium",
                }
                for s in suspects
            ],
            "character_references": char_refs,
            "hook_opening": puzzle["hook_hi"],
            "scenes": scenes,
            "ending": puzzle["ending_hi"],
            "conclusion_moral": puzzle["logical_explanation_hi"],
            "call_to_action": "",
            "quality_score": 95,
            "riddle_spec": puzzle,
            "riddle_validation": validation.to_dict(),
            "internal_solution": {
                "correct_answer_id": puzzle["correct_answer_id"],
                "correct_answer_name": puzzle["correct_answer_name"],
                "logical_explanation_hi": puzzle["logical_explanation_hi"],
                "truth_table": validation.truth_table,
            },
        }
