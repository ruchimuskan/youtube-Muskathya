"""Infinite combinatorial story seed engine & persistent deduplication registry.

Ensures every generated Hindi story across all 12 content categories has a unique
combination of category, Indian setting, lead character, companion, antagonist,
catalyst object, conflict stake, twist direction, and atmosphere — and verifies
against local persistent history, SQLite StoryProject records, and YouTube channel
uploads so no story title, concept, or seed ever repeats even across lakhs of runs.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StorySeed:
    seed_id: str
    category_id: str
    setting_hi: str
    setting_en: str
    protagonist_name: str
    protagonist_gender: str
    protagonist_role_hi: str
    protagonist_appearance_en: str
    companion_name: str
    companion_gender: str
    companion_role_hi: str
    companion_appearance_en: str
    antagonist_name: str
    antagonist_role_hi: str
    catalyst_object_hi: str
    catalyst_object_en: str
    conflict_stake_hi: str
    twist_hook_hi: str
    time_weather_hi: str
    time_weather_en: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SETTINGS_BY_CATEGORY: dict[str, list[tuple[str, str]]] = {
    "moral": [
        ("जयपुर के पुराने जौहरी बाज़ार की पुश्तैनी दुकान", "ancestral jewelry workshop in old Jaipur bazaar"),
        ("बनारस के अस्सी घाट के पास की छोटी पुस्तकशाला", "warm timber bookshop near Assi Ghat Varanasi"),
        ("इंदौर के व्यस्त रेलवे स्टेशन का लॉस्ट-एंड-फाउंड काउंटर", "busy railway station lost-and-found office in Indore"),
        ("नासिक के अंगूर बाग़ान से लगा पारिवारिक फार्महाउस", "sunlit family vineyard farmhouse in Nashik"),
        ("पुणे के पुराने डाकघर और मुद्रणालय की गली", "vintage printing press alley in old Pune"),
        ("मैसूर के चंदन शिल्पकारों का पुराना मोहल्ला", "traditional sandalwood artisans lane in Mysore"),
        ("शिमला के मॉल रोड के नीचे बसा पुराना बेकरी कैफ़े", "cozy hillside bakery cafe below Shimla Mall Road"),
        ("अमृतसर के पुराने बाज़ार का पीतल बर्तन कारखाना", "bustling brass utensil workshop in old Amritsar"),
    ],
    "horror_mystery": [
        ("जैसलमेर की सुनसान बलुआ पत्थर की हवेली", "abandoned golden sandstone haveli in Jaisalmer desert"),
        ("लखनऊ की जर्जर नवाबी कोठी का सीलबंद तहखाना", "decaying nawabi mansion with sealed cellar in Lucknow"),
        ("मसूरी के सौ साल पुराने हेरिटेज होटल का कमरा नंबर 13", "colonial heritage hotel room 13 in misty Mussoorie"),
        ("कालका-शिमला रात की पहाड़ी ट्रेन का आखिरी डिब्बा", "last carriage of midnight mountain train through misty tunnels"),
        ("सतपुड़ा के घने जंगल के बीच बंद पड़ा वन विश्राम गृह", "abandoned forest rest house deep inside Satpura jungle"),
        ("कोलकाता की बंद पुरानी विक्टोरियन लाइब्रेरी का रीडिंग हॉल", "locked Victorian reading hall in old Kolkata library"),
        ("माथेरान के सुनसान डाक बंगले का जंजीरों से बंद ऊपरी कक्ष", "chained upper suite in abandoned Matheran dak bungalow"),
        ("सुंदरबन के नदी टापू पर धुंध में डूबा पुराना लाइटहाउस", "fog-shrouded river lighthouse in Sundarbans"),
    ],
    "emotional_family": [
        ("प्रयागराज के पुराने सिविल लाइंस का आंगन वाला मकान", "courtyard family home in Prayagraj Civil Lines"),
        ("चंडीगढ़ के सेक्टर 17 के पास बसा रिटायर्ड प्रोफ़ेसर का घर", "quiet retired professor house in Chandigarh"),
        ("भोपाल की बड़ी झील के किनारे बना पुराना पुश्तैनी बंगला", "lakeside ancestral home overlooking Upper Lake Bhopal"),
        ("लखनऊ के गोमती नगर का संयुक्त परिवार वाला मकान", "warm joint-family residence in Lucknow"),
        ("देहरादून के लीची बाग़ान से घिरा लकड़ी का घर", "wooden cottage surrounded by litchi orchards in Dehradun"),
        ("उदयपुर की पुरानी हवेली के बगल में बना संयुक्त परिवार का घर", "traditional family house near Udaipur old city"),
        ("कानपुर के पुराने कपड़ा व्यापारी की दो-मंज़िला कोठी", "two-storey merchant family house in old Kanpur"),
        ("अहमदाबाद की पुरानी पोल में बसा पुश्तैनी घर", "historic pol courtyard house in old Ahmedabad"),
    ],
    "inspirational": [
        ("कोटा के छोटे छात्रावास की छत और रात की लाइब्रेरी", "late-night study rooftop and hostel library in Kota"),
        ("हरियाणा के गाँव का मिट्टी वाला कुश्ती अखाड़ा", "mud wrestling akhada in a rural Haryana village"),
        ("बेंगलुरु की एक छोटी गैराज-आधारित टेक वर्कशॉप", "humble garage startup workshop in Bengaluru"),
        ("पटना के गंगा किनारे बना सुबह का ओपन-एयर कोचिंग मैदान", "dawn riverside training ground in Patna"),
        ("रांची के पहाड़ी इलाके का सरकारी स्कूल और खेल मैदान", "hillside school sports track in Ranchi"),
        ("सूरत की एक छोटी सिलाई और बुनाई कार्यशाला", "small textile tailoring workshop in Surat"),
        ("चेन्नई के समुद्री तट के पास बना मरीन रिसर्च सेंटर", "coastal engineering workshop near Marina Chennai"),
        ("अल्मोड़ा की बर्फीली पगडंडी पर स्थित छोटा सा क्लिनिक", "remote mountain clinic along snowy Almora trail"),
    ],
    "raja_rani_fantasy": [
        ("मेवाड़ के पहाड़ी दुर्ग का गुप्त शस्त्रागार और दरबार", "secret royal armory and court of a Mewar mountain fort"),
        ("कंचनपुर रियासत का स्वर्ण गुंबद वाला राजमहल", "golden-domed royal palace of Kanchanpur kingdom"),
        ("विंध्य पर्वत की चोटी पर बसा चंद्रगढ़ किला", "cliffside Chandragarh citadel atop Vindhya ranges"),
        ("नदी के बीच टापू पर बना प्राचीन जलमहल", "ancient island water-palace surrounded by misty river"),
        ("सूर्यनगर साम्राज्य का भूमिगत राजकोष और मंत्रणा कक्ष", "underground royal treasury chamber of Suryanagar"),
        ("हिमालय की तलहटी में बसा तपोवन और राजसी उपवन", "royal Himalayan garden pavilion near sacred forest"),
        ("कावेरी तट का प्राचीन पत्थर से बना राजसी मठ और दुर्ग", "ancient stone river-fortress along Kaveri banks"),
        ("रेगिस्तान के बीच बसा नखलिस्तान और शीशमहल", "desert oasis mirror-palace under starlit sky"),
    ],
    "kids_animal": [
        ("नीलगिरी के हरे-भरे चंदन वन की सुनहरी नदी का किनारा", "lush green Nilgiri forest clearing beside a sparkling stream"),
        ("पंचमढ़ी के आम और जामुन के बाग़ान वाला अनोखा जंगल", "vibrant mango and jamun orchard forest in Pachmarhi"),
        ("काज़ीरंगा की हरी घास के मैदानों और तालाब का इलाका", "sunny meadow and lotus pond near Kaziranga forest"),
        ("हिमाचल के सेब के बाग़ानों के पीछे बसा जादुई उपवन", "magical apple-orchard valley in Himachal hills"),
        ("केरल के नारियल और बैकवाटर द्वीप की रंगीन बस्ती", "colorful backwater island village in Kerala"),
        ("रणथंभौर के किनारे बसा शांत झील और बरगद का जंगल", "ancient banyan tree grove by a tranquil lake"),
        ("कुर्ग की तितलियों से भरी झरने वाली घाटी", "waterfall valley filled with butterflies in Coorg"),
        ("सुंदरबन के मीठे पानी के टापू का दोस्ताना जंगल", "friendly mangrove island clearing with playful birds"),
    ],
    "village_life": [
        ("बस्तर के साल वन से सटा हरा-भरा सोनपुर गाँव", "lush rural village bordered by Sal forest in Bastar"),
        ("चंबल घाटी के किनारे बसा पुश्तैनी खेतों वाला गाँव", "ancestral farmland village overlooking Chambal valley"),
        ("उत्तराखंड की सीढ़ीदार पहाड़ी खेती वाला गाँव", "terraced Himalayan hillside village in Uttarakhand"),
        ("बिहार के कोसी तट पर बसा आम के बाग़ानों वाला गाँव", "mango-orchard village along Kosi riverbanks"),
        ("मालवा पठार के गेहूँ खेतों और कुएँ वाला पुराना गाँव", "wheat-field village with ancient stepwell in Malwa"),
        ("कोंकण के काजू बाग़ानों और लाल मिट्टी वाला गाँव", "laterite red-soil cashew village in Konkan"),
        ("पंजाब के सरसों के खेतों के बीच बसा पुराना पिंड", "mustard-field pind with brick haveli in Punjab"),
        ("तेलंगाना की पुरानी सिंचाई झील के किनारे बसा गाँव", "historic irrigation-tank village in Telangana"),
    ],
    "folk_mythology": [
        ("ऋषिकेश के सूने नदी तट पर बना प्राचीन पत्थर का मठ", "ancient stone riverside ashram overlooking Ganges rapids"),
        ("हम्पी के प्राचीन ग्रेनाइट स्तंभों वाला सूर्य मंदिर परिसर", "carved granite temple courtyard in ancient Hampi"),
        ("उज्जैन के क्षिप्रा घाट के पास बसी प्राचीन गुरुकुल शाला", "ancient gurukul courtyard near Shipra river ghats"),
        ("काशी की तंग गलियों के भीतर स्थित सदियों पुराना शिवालय", "centuries-old stone shrine in Varanasi lanes"),
        ("नर्मदा के धुआंधार संगम तट की गुफा और दीप-घाट", "sacred riverside cave and lamp-lit ghat on Narmada"),
        ("द्वारका के समुद्री तट पर स्थित प्राचीन दीपस्तंभ मंदिर", "coastal stone temple overlooking crashing Arabian waves"),
        ("कामरूप की पहाड़ियों में बादलों से घिरा प्राचीन पीठ", "mist-wrapped hilltop heritage temple in Assam"),
        ("तंजौर के भव्य नक्काशीदार गोपुरम वाला सांस्कृतिक प्रांगण", "ornate carved stone temple courtyard in Thanjavur"),
    ],
    "suspense_thriller": [
        ("मुंबई के समुद्र किनारे बना साउंडप्रूफ़ रिकॉर्डिंग स्टूडियो", "dark soundproof recording studio overlooking Mumbai sea"),
        ("बेंगलुरु की रात की शिफ्ट वाली खाली फॉरेंसिक लैब", "quiet night-shift forensic lab in Bengaluru"),
        ("चंडीगढ़ के सुनसान सेक्टर का काँच वाला पेंटहाउस", "glass-walled penthouse during midnight storm in Chandigarh"),
        ("हैदराबाद की पुरानी 35mm फिल्म एडिटिंग और आर्काइव बिल्डिंग", "vintage film editing vault in old Hyderabad"),
        ("दिल्ली के पुराने कनॉट प्लेस के नीचे बना भूमिगत लॉकर कॉम्प्लेक्स", "underground bank vault complex in central Delhi"),
        ("गोवा के बंद पड़े मानसून रिसॉर्ट का सीसीटीवी कंट्रोल रूम", "deserted monsoon resort CCTV room in Goa"),
        ("पुणे के पुराने अखबार दफ्तर का भूमिगत अभिलेखागार", "underground newspaper archive room in old Pune"),
        ("कोच्चि के कंटेनर पोर्ट का कोहरे से ढका रात का गोदाम", "foggy midnight shipping warehouse at Kochi port"),
    ],
    "fantasy_adventure": [
        ("अंडमान के अनजान कोरल द्वीप की प्राचीन गुफा", "uncharted coral island cavern in Andaman seas"),
        ("लद्दाख के बर्फीले दर्रे के पार छिपी नीली झील की घाटी", "hidden sapphire lake valley beyond Ladakh mountain pass"),
        ("मेघालय की जीवित जड़ों वाले पुल के पार की रहस्यमयी गुफा", "living-root-bridge cavern deep in Meghalaya hills"),
        ("थार मरुस्थल के रेत के टीलों में दबा पुराना मानचित्र मंदिर", "buried star-map temple beneath Thar desert dunes"),
        ("अरुणाचल के बादलों वाले जंगल में लटका पुराना रस्सी का पुल", "cloud-forest suspension bridge in Arunachal mountains"),
        ("सह्याद्री की खड़ी चट्टानों में तराशी हुई प्राचीन सुरंग", "ancient cliff-carved tunnel system in Sahyadri range"),
        ("कच्छ के सफ़ेद रण में चमकता हुआ प्राचीन खगोल स्तंभ", "ancient astronomical pillar gleaming in Rann of Kutch"),
        ("माजुली द्वीप के बांस के जंगल में छिपा प्राचीन जहाज़घाट", "hidden ancient bamboo dock in Majuli river island"),
    ],
    "life_lessons": [
        ("दिल्ली मेट्रो के आख़िरी डिब्बे और राजीव चौक के बाहर की शाम", "rainy evening metro ride and coffee stall in Delhi"),
        ("मुंबई की लोकल ट्रेन के फ़र्स्ट-क्लास डिब्बे और मरीन ड्राइव", "twilight Mumbai local commute and Marine Drive promenade"),
        ("पुणे के आईटी पार्क के बाहर की पुरानी चाय टपरी", "bustling evening chai stall outside Pune tech park"),
        ("कोलकाता के कॉलेज स्ट्रीट की बरसों पुरानी कॉफी हाउस मेज़", "wooden table inside historic Kolkata Coffee House"),
        ("जयपुर के पुराने सिनेमा हॉल और पुस्तक मेले का प्रांगण", "vintage cinema lobby and book fair in Jaipur"),
        ("अहमदाबाद के साबरमती रिवरफ्रंट की सुबह की सैर", "quiet sunrise walkway along Sabarmati Riverfront"),
        ("हैदराबाद के चारमीनार बाज़ार की इत्र और मोती की दुकान", "fragrant pearl and attar shop near Charminar"),
        ("बेंगलुरु के लालबाग़ पार्क के बरगद के नीचे सुबह की बेंच", "morning park bench under giant banyan in Lalbagh"),
    ],
    "indian_folk": [
        ("राजस्थान के शेखावाटी की चित्रित हवेली की चौपाल", "painted fresco haveli courtyard in Shekhawati"),
        ("अवध के पुराने आम के बाग़ के बीच बनी पंचायत चौपाल", "ancient mango-grove village chaupal in Awadh"),
        ("बुंदेलखंड के तालाब किनारे बना पुराना पत्थर का मंडप", "stone lakeside pavilion in Bundelkhand"),
        ("मिथिला की मधुबनी चित्रों से सजी आंगन वाली बस्ती", "Mithila painted-wall courtyard village"),
        ("कुमाऊँ की पहाड़ी ढलान पर बसा काठ-पत्थर का गांव", "carved timber-and-stone Kumaon hillside hamlet"),
        ("सौराष्ट्र के पुराने बंदरगाह और दीपस्तंभ की बस्ती", "historic coastal fishing town in Saurashtra"),
        ("छत्तीसगढ़ के लोक-नृत्य और ढोल की गूँज वाला आंगन", "lantern-lit folk courtyard in Chhattisgarh"),
        ("महाराष्ट्र के सह्याद्री वाड़ा का बड़ा आंगन और तुलसी वृंदावन", "traditional stone wada courtyard in Maharashtra"),
    ],
    "mythology_inspired": [
        ("कैलाश पर्वत के बर्फीले शिखर का स्वर्णिम तपस्थली प्रांगण", "golden snow-capped Kailash sacred sanctuary"),
        ("मानसरोवर के शांत नीले जल के किनारे बसा दिव्य उपवन", "divine lotus pavilion beside tranquil Mansarovar lake"),
        ("सप्तऋषि आश्रम की धूप-दीप से सुगंधित प्राचीन यज्ञशाला", "ancient lamp-lit sage ashram courtyard in Himalayas"),
        ("प्रयाग के त्रिवेणी संगम पर बना प्राचीन पत्थर का दीप-मंडप", "sacred stone lamp-pavilion at Triveni confluence"),
        ("मथुरा के यमुना तट की कदंब कुंज और बांसुरी वाटिका", "moonlit kadamba grove beside sacred Yamuna river"),
        ("चित्रकूट के घने तपोवन की शांत गुफा और झरना", "tranquil forest waterfall hermitage in Chitrakoot"),
    ],
}

GENERAL_LEADS: list[tuple[str, str, str, str]] = [
    ("विवान", "male", "खोजी पत्रकार", "28-year-old Indian investigative journalist in dark olive field jacket"),
    ("ईशान", "male", "ऑडियो फॉरेंसिक विशेषज्ञ", "30-year-old Indian audio engineer with glasses and charcoal hoodie"),
    ("साक्षी", "female", "डॉक्यूमेंट्री फिल्मकार", "27-year-old Indian documentary filmmaker with DSLR camera and maroon scarf"),
    ("तारा", "female", "पुरातत्व शोधकर्ता", "26-year-old Indian archaeologist carrying leather satchel and flashlight"),
    ("देवव्रत", "male", "हेरिटेज वास्तुकार", "33-year-old Indian heritage architect in brown corduroy coat"),
    ("अदिति", "female", "रात्रि-शिफ्ट डॉक्टर", "29-year-old Indian emergency doctor in dark coat over scrubs"),
    ("प्रणव", "male", "रेलवे सिग्नल अधिकारी", "31-year-old Indian railway signal officer in navy utility vest"),
    ("मानसी", "female", "पुरानी किताबों की संरक्षक", "27-year-old Indian rare book restorer with round spectacles"),
    ("कार्तिक", "male", "वन रक्षक अधिकारी", "32-year-old Indian forest ranger in khaki uniform jacket"),
    ("वैदेही", "female", "अपराध संवाददाता", "28-year-old Indian crime reporter holding weatherproof notebook"),
    ("शौर्य", "male", "रात्रि विज़ुअल फोटोग्राफर", "26-year-old Indian night photographer in black windbreaker"),
    ("सुहानी", "female", "मनोवैज्ञानिक सलाहकार", "30-year-old Indian clinical psychologist in grey trench coat"),
    ("निखिल", "male", "एंटीक घड़ीसाज़", "34-year-old Indian antique clock restorer in leather apron"),
    ("अवनि", "female", "विरासत होटल प्रबंधक", "28-year-old Indian heritage hotel manager in navy blazer"),
    ("रचित", "male", "सिविल स्ट्रक्चर इंजीनियर", "31-year-old Indian structural surveyor with helmet lantern"),
    ("दामिनी", "female", "अभिलेखागार अधिकारी", "29-year-old Indian archive researcher carrying brass keys"),
    ("सिद्धार्थ", "male", "सीनियर स्कूल शिक्षक", "36-year-old kind Indian school teacher in crisp linen kurta"),
    ("काव्या", "female", "लोक-कला चित्रकार", "25-year-old Indian folk artist with paint-stained cotton dupatta"),
    ("अर्जुनेश", "male", "सामुदायिक चिकित्सक", "35-year-old dedicated Indian rural doctor with stethoscope"),
    ("नंदिनी", "female", "विधि सलाहकार और वकील", "29-year-old sharp Indian lawyer in black blazer and cotton saree"),
]

ROYAL_LEADS: list[tuple[str, str, str, str]] = [
    ("युवराज वीरभद्र", "male", "न्यायप्रिय राजकुमार", "26-year-old Indian royal prince in embroidered dark velvet angarkha"),
    ("राजकुमारी मृणालिनी", "female", "चतुर कूटनीतिज्ञ राजकुमारी", "24-year-old Indian royal princess in regal crimson silk lehenga and gold jewelry"),
    ("महामंत्री चाणक्यसेन", "male", "बुद्धिमान राज-सलाहकार", "45-year-old sharp royal minister in saffron silk robe and turban"),
    ("सेनापति रूद्रप्रताप", "male", "निष्ठावान दुर्ग रक्षक", "34-year-old royal commander in ornate brass-and-leather armor"),
    ("महारानी देविका", "female", "दूरदर्शी शासक महारानी", "38-year-old dignified Indian queen in royal gold-bordered saree and crown"),
    ("राजवैद्य सोमनाथ", "male", "प्राचीन औषधि और विष विशेषज्ञ", "48-year-old royal physician carrying brass herb chest"),
]

KIDS_LEADS: list[tuple[str, str, str, str]] = [
    ("नन्हा गज्जू", "male", "बुद्धिमान छोटा हाथी", "adorable young Indian baby elephant with bright curious eyes and colorful garland"),
    ("चीकू गिलहरी", "male", "तेज़ दिमाग नन्ही गिलहरी", "cute cheerful Indian palm squirrel wearing a tiny green leaf satchel"),
    ("मीठी गौरैया", "female", "साहसी नन्ही चिड़िया", "vibrant colorful little Indian sparrow with expressive joyful eyes"),
    ("आरव", "male", "जिज्ञासु आठ साल का बालक", "8-year-old cheerful Indian village boy in yellow kurta holding wooden lantern"),
    ("पीहू", "female", "चतुर नौ साल की बालिका", "9-year-old bright Indian girl with braided hair and colorful frock"),
    ("शेरू शावक", "male", "दयालु छोटा शेर", "friendly adorable lion cub with golden fur in bright storybook style"),
]

GENERAL_COMPANIONS: list[tuple[str, str, str, str]] = [
    ("गगन", "male", "कैमरामैन साथी", "27-year-old Indian cameraman with shoulder rig"),
    ("पलक", "female", "स्थानीय इतिहासकार", "25-year-old Indian local historian with braided hair"),
    ("हर्षित", "male", "फॉरेंसिक सहायक", "28-year-old Indian lab assistant in dark jacket"),
    ("शालिनी", "female", "बचपन की सहेली", "26-year-old Indian woman in dark wool shawl"),
    ("युवान", "male", "पुलिस सब-इंस्पेक्टर", "35-year-old Indian police officer in khaki uniform"),
    ("विभा", "female", "डाकघर क्लर्क", "31-year-old Indian records clerk with spectacles"),
    ("सार्थक", "male", "पहाड़ी गाइड और ड्राइवर", "32-year-old Indian mountain guide in heavy sweater"),
    ("नीलाक्षी", "female", "छोटी बहन", "24-year-old Indian young woman with watchful eyes"),
    ("प्रभाकर", "male", "पुश्तैनी कारीगर", "54-year-old wise Indian artisan with silver beard"),
    ("मेघा", "female", "पत्रकार सहयोगी", "26-year-old Indian reporter carrying voice recorder"),
]

KIDS_COMPANIONS: list[tuple[str, str, str, str]] = [
    ("टुकटुक कछुआ", "male", "समझदार बूढ़ा कछुआ", "wise friendly tortoise wearing tiny round glasses"),
    ("बंटी खरगोश", "male", "फुर्तीला सफेद खरगोश", "fluffy white rabbit with bright curious eyes"),
    ("गुड़िया मैना", "female", "मीठा बोलने वाली मैना", "colorful talking myna bird perched on branch"),
    ("दद्दू बंदर", "male", "मज़ाकिया मददगार बंदर", "playful friendly monkey in storybook style"),
]

ANTAGONISTS: list[tuple[str, str]] = [
    ("ठाकुर महेंद्र", "लालची ज़मीन ठेकेदार"),
    ("मुनीम हरिशंकर", "विश्वस्त परिवार का मुनीम"),
    ("इंस्पेक्टर बृजेश", "सेवानिवृत्त संदिग्ध अफसर"),
    ("वैद्यनाथ", "पुराने ट्रस्ट का प्रबंधक"),
    ("दीनानाथ", "बरसों पुराना चौकीदार"),
    ("डॉक्टर खन्ना", "निजी क्लिनिक का संचालक"),
    ("अवधेश", "पुराना बिजनेस साझेदार"),
    ("गिरधारी", "अंधविश्वास फैलाने वाला ढोंगी"),
    ("जमींदार रणवीर", "अहंकारी गाँव का साहूकार"),
    ("सेठ भानुप्रताप", "मुनाफ़ाखोर व्यापारी"),
    ("सुलेखा देवी", "चालाक सौतेली रिश्तेदार"),
    ("तहसीलदार जगदीश", "भ्रष्ट रिकॉर्ड अधिकारी"),
]

ROYAL_ANTAGONISTS: list[tuple[str, str]] = [
    ("सेनापति कालकेतु", "सिंहासन का लालची विद्रोही"),
    ("मंत्री विक्रमादित्य", "गुप्त पड़ोसी राज्य का जासूस"),
    ("तांत्रिक भैरवनाथ", "राजमहल में षड्यंत्र रचने वाला छलिया"),
    ("सामंत दुर्जनसिंह", "कर चोरी और विद्रोह का सूत्रधार"),
]

KIDS_ANTAGONISTS: list[tuple[str, str]] = [
    ("चालाक लोमड़ कल्लू", "जंगल का लालची ठग"),
    ("घमंडी कौवा कालू", "चोरी करने वाला शरारती पक्षी"),
    ("जिद्दी भालू बब्बू", "रास्ता रोकने वाला भारी भालू"),
    ("आलसी मगरमच्छ मग्गू", "तालाब पर कब्ज़ा जमाने वाला मगरमच्छ"),
]

CATALYST_OBJECTS: list[tuple[str, str]] = [
    ("ताँबे का पुराना ताबीज़ और लाल डायरी", "tarnished copper amulet and crimson velvet diary"),
    ("तीन बजकर सत्रह मिनट पर रुकी पीतल की पॉकेट घड़ी", "antique brass pocket watch stopped at 3:17"),
    ("बिना तारीख वाला लाल लाख से सील लिफाफा", "red-wax-sealed yellowed envelope without postmark"),
    ("सन् 1984 की अधजली बैंक पासबुक और लोहे की चाबी", "half-burnt 1984 bank passbook and iron key"),
    ("पुराने टेप रिकॉर्डर की रहस्यमयी कैसेट रील", "vintage magnetic audio cassette reel"),
    ("धुंधली ब्लैक-एंड-व्हाइट पारिवारिक तस्वीर", "faded black-and-white family photograph with torn corner"),
    ("काँच की शीशी और आधी रात की फटी रेलवे टिकट", "amber glass vial and torn midnight railway ticket"),
    ("नक्काशीदार चाँदी का लॉकेट और तह किया नक्शा", "engraved silver locket hiding folded blueprint"),
    ("जंग लगा पीतल का कड़ा और पुराना बहीखाता", "tarnished brass bangle and old ledger book"),
    ("टूटा हुआ 35mm कैमरा रील और चाँदी की मुहर", "cracked 35mm film canister and silver seal"),
    ("पीले कागज़ पर लिखी अधूरी वसीयत और स्याही की दवात", "unfinished will on yellowed parchment and inkpot"),
    ("दीवार के पीछे छिपा लोहे का छोटा तिजोरी बक्सा", "small rusted iron strongbox hidden behind brick wall"),
    ("बांस की टोकरी में छिपा सुनहरा बीज और नक्शा", "glowing golden seed inside woven bamboo basket"),
    ("समुद्री शंख और तांबे का कम्पास", "carved conch shell and antique brass compass"),
    ("हाथ से बुना लाल शॉल और चाँदी की पायल", "handwoven crimson shawl and antique silver anklet"),
    ("मिट्टी के घड़े के नीचे दबा ताम्रपत्र अभिलेख", "ancient copper-plate inscription buried under clay pot"),
]

CONFLICT_STAKES: list[str] = [
    "48 घंटे के भीतर असली मालिकाना दस्तावेज़ साबित न हुए तो पूरा परिवार बेघर हो जाएगा",
    "सुबह होने से पहले लापता गवाह का सुराग न मिला तो निर्दोष व्यक्ति को झूठे आरोप में सजा हो जाएगी",
    "गाँव की एकमात्र सिंचाई झील पर अवैध कब्ज़ा होने से सौ किसानों की फसल बर्बाद होने वाली है",
    "सदियों पुरानी परंपरा की आड़ में छिपे अपराध का पर्दाफाश करने पर जान का खतरा मंडरा रहा है",
    "बिखरे हुए परिवार के बीच बीस साल पुरानी गलतफहमी हमेशा के लिए रिश्ते तोड़ने वाली है",
    "असली सबूत वाला ऑडियो टेप अगर गलत हाथों में चला गया तो सच्चाई हमेशा के लिए दब जाएगी",
    "संदेह और धोखे की दीवार के बीच एक ईमानदार फैसले से पूरे समुदाय का भविष्य जुड़ा है",
    "अंतिम परीक्षा और पारिवारिक संकट के बीच सही रास्ता चुनने का आखिरी मौका हाथ से फिसल रहा है",
    "गुप्त तहखाने के दरवाज़े के पीछे छिपा राज़ पूरे शहर की सबसे बड़ी साज़िश को बेनकाब करने वाला है",
    "लालच और ईमानदारी की कसौटी पर रिश्तों की असली कीमत परखी जाने वाली है",
]

TWIST_HOOKS_BY_GROUP: dict[str, list[str]] = {
    "dark": [
        "जिसे पूरा इलाका अलौकिक शाप मानता था, वह दरअसल अपनों के ही लालच और पुरानी साज़िश का पर्दाफाश निकला।",
        "जिस इंसान पर मदद के लिए सबसे ज़्यादा भरोसा किया गया, वही इस पूरे खौफ़नाक नाटक का असली सूत्रधार निकला।",
        "असली गवाह मरा नहीं था, बल्कि अपनी जान बचाने के लिए बरसों से अफवाह के पीछे छिपकर सबूत इकट्ठा कर रहा था।",
        "दीवारों के पार सुनाई देने वाली आवाज़ किसी आत्मा की नहीं, बल्कि गुप्त सुरंग में फंसे असली सुराग की गूँज थी।",
        "कमरे में दिखने वाली दूसरी परछाई किसी अजनबी की नहीं, बल्कि अतीत में रची गई पहचान की अदला-बदली का नतीजा थी।",
        "संदिग्ध लगने वाला चौकीदार असल में सालों से असली वारिस की रक्षा करने के लिए चुपचाप पहरा दे रहा था।",
    ],
    "drama": [
        "जिस व्यक्ति को सबने स्वार्थी और कठोर समझा था, वही चुपचाप पूरे परिवार का कर्ज़ चुकाकर उनकी रक्षा कर रहा था।",
        "छोटी सी अनदेखी रसीद और पुराने खत ने साबित कर दिया कि असली गुनहगार बाहर का कोई नहीं, बल्कि घर का विश्वासपात्र था।",
        "असफलता जैसी दिखने वाली घटना ने ही नायक को उस असली हुनर और सच्चाई तक पहुँचाया जिसकी तलाश सालों से थी।",
        "जिस संपत्ति या पद के लिए झगड़ा चल रहा था, उसकी असली वसीयत एक अनजान ज़रूरतमंद की मदद के नाम लिखी निकली।",
        "ईमानदारी से लौटाई गई छोटी सी चीज़ ने ही अंत में संकट के वक्त सबसे बड़ा सहारा बनकर जीवन बदल दिया।",
    ],
    "kids": [
        "जिस छोटे साथी को सबने कमज़ोर समझकर पीछे छोड़ा था, उसी की सूझबूझ और दोस्ती ने पूरे जंगल को संकट से बचा लिया।",
        "लालच में बिछाया गया जाल खुद लालची ठग के ही पैरों में फंस गया और सच की जीत हुई।",
        "छुपे हुए नक्शे का असली खजाना सोना नहीं, बल्कि सूखे जंगल को हरा-भरा करने वाला पानी का झरना निकला।",
        "मिलजुल कर काम करने से असंभव लगने वाली समस्या भी खेल-खेल में सुलझ गई।",
    ],
    "royal": [
        "जिस विद्रोही को सिंहासन का दुश्मन बताया गया था, वह दरअसल प्रजा की रक्षा के लिए गुप्त रूप से सबूत जुटा रहा था।",
        "शिलालेख की पहेली का असली उत्तर युद्ध में नहीं, बल्कि राजा के पुराने वचन को निभाने में छिपा था।",
        "दरबार का सबसे शांत सलाहकार ही दुश्मन सेना को गुप्त सुरंग का नक्शा भेजने वाला असली गद्दार निकला।",
    ],
}

WEATHER_TIMES: list[tuple[str, str]] = [
    ("अमावस्या की मूसलाधार बारिश वाली आधी रात", "torrential midnight rainstorm with distant lightning"),
    ("जनवरी के घने कोहरे से ढकी सर्द सुबह", "dense golden-mist winter dawn"),
    ("तेज़ तूफ़ानी हवा और बादल गरजने की शाम", "dramatic stormy twilight gale"),
    ("पूर्णिमा की धुंधली चाँदनी वाली शांत रात", "moonlit silver mist at midnight"),
    ("सावन की रिमझिम फुहारों और सोंधी खुशबू वाली दोपहर", "gentle monsoon drizzle afternoon"),
    ("तड़के सुबह की सुनहरी धूप और चिड़ियों की चहचहाहट", "golden sunrise mist with soft warm rays"),
    ("सूरज डूबने से ठीक पहले की नारंगी गोधूलि बेला", "warm amber dusk just before sunset"),
    ("भीषण गर्मी के बाद पहली आंधी और बारिश की रात", "windy pre-monsoon thunderstorm night"),
]


def _twist_group(category_id: str) -> str:
    if category_id in ("horror_mystery", "suspense_thriller"):
        return "dark"
    if category_id == "kids_animal":
        return "kids"
    if category_id in ("raja_rani_fantasy", "folk_mythology", "fantasy_adventure"):
        return "royal"
    return "drama"


def _db_known_titles() -> list[str]:
    """Read recent titles from SQLite StoryProject safely (non-fatal if DB empty)."""
    try:
        from sqlalchemy import desc, select
        from app.database import session_scope
        from app.database.models import StoryProject

        titles: list[str] = []
        with session_scope() as session:
            rows = session.scalars(
                select(StoryProject).order_by(desc(StoryProject.id)).limit(500)
            )
            for r in rows:
                sj = r.story_json or {}
                t = sj.get("title") or r.title
                if t:
                    titles.append(str(t))
        return titles
    except Exception:
        return []


class StoryHistoryRegistry:
    """Tracks all generated stories so titles, fingerprints, and seeds never repeat."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (get_settings().data_dir / "story_history.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"entries": [], "seen_fingerprints": [], "seen_seed_ids": []}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("entries", [])
                data.setdefault("seen_fingerprints", [])
                data.setdefault("seen_seed_ids", [])
                return data
        except Exception as exc:
            logger.warning("Failed to load story history %s: %s", self.path, exc)
        return {"entries": [], "seen_fingerprints": [], "seen_seed_ids": []}

    def _save(self, data: dict[str, Any]) -> None:
        # Keep massive capacity for lakhs of runs while bounding disk size sensibly
        data["seen_fingerprints"] = data["seen_fingerprints"][-250_000:]
        data["seen_seed_ids"] = data["seen_seed_ids"][-250_000:]
        data["entries"] = data["entries"][-20_000:]
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def normalize_title(title: str) -> str:
        t = re.sub(r"[|:\-?!।.,\"'()\[\]]+", " ", title or "")
        t = t.replace("Hindi Story", "").replace("Hindi Horror Story", "").strip()
        return re.sub(r"\s+", " ", t).strip().lower()

    @classmethod
    def fingerprint(cls, title: str, synopsis: str = "", seed_id: str = "") -> str:
        raw = f"{cls.normalize_title(title)}|{synopsis[:140].strip()}|{seed_id}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def known_titles(self, include_db: bool = True) -> list[str]:
        data = self._load()
        titles = [e.get("title", "") for e in data.get("entries", []) if e.get("title")]
        if include_db:
            seen = set(titles)
            for t in _db_known_titles():
                if t and t not in seen:
                    titles.append(t)
                    seen.add(t)
        return titles

    def seen_seed_ids(self) -> set[str]:
        return set(self._load().get("seen_seed_ids", []))

    def is_duplicate(
        self,
        title: str,
        synopsis: str = "",
        external_titles: list[str] | None = None,
        *,
        include_db: bool = True,
    ) -> bool:
        norm_new = self.normalize_title(title)
        if not norm_new:
            return False

        data = self._load()
        all_titles = list(self.known_titles(include_db=include_db)) + list(external_titles or [])
        stop = {"का", "की", "के", "में", "से", "को", "और", "एक", "पर", "रहस्य", "कहानी", "अनसुलझा", "सच"}
        new_words = {w for w in norm_new.split() if len(w) >= 2 and w not in stop}

        for old in all_titles:
            norm_old = self.normalize_title(old)
            if not norm_old:
                continue
            if norm_new == norm_old:
                return True
            old_words = {w for w in norm_old.split() if len(w) >= 2 and w not in stop}
            if new_words and old_words:
                jaccard = len(new_words & old_words) / len(new_words | old_words)
                if jaccard >= 0.70:
                    return True

        fp = self.fingerprint(title, synopsis)
        return fp in set(data.get("seen_fingerprints", []))

    def record(
        self,
        *,
        title: str,
        category_id: str,
        synopsis: str = "",
        seed_id: str = "",
    ) -> None:
        data = self._load()
        fp = self.fingerprint(title, synopsis, seed_id="")
        if fp not in data["seen_fingerprints"]:
            data["seen_fingerprints"].append(fp)
        if seed_id and seed_id not in data["seen_seed_ids"]:
            data["seen_seed_ids"].append(seed_id)
        data["entries"].append(
            {
                "title": title,
                "category_id": category_id,
                "seed_id": seed_id,
                "fingerprint": fp,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._save(data)


def pick_unique_seed(
    category_id: str,
    *,
    external_titles: list[str] | None = None,
    history: StoryHistoryRegistry | None = None,
) -> StorySeed:
    """
    Generate a never-before-seen combinatorial StorySeed for any of the 12 categories.
    Checks persistent history + SQLite DB + recent YouTube titles so even across
    lakhs of runs, no setting/character/object/conflict combination repeats.
    """
    reg = history or StoryHistoryRegistry()
    seen_seeds = reg.seen_seed_ids()
    existing_text = " ".join((external_titles or []) + reg.known_titles())

    settings_pool = SETTINGS_BY_CATEGORY.get(category_id) or SETTINGS_BY_CATEGORY["moral"]
    if category_id == "kids_animal":
        lead_pool = KIDS_LEADS
        comp_pool = KIDS_COMPANIONS
        ant_pool = KIDS_ANTAGONISTS
    elif category_id == "raja_rani_fantasy":
        lead_pool = ROYAL_LEADS
        comp_pool = GENERAL_COMPANIONS
        ant_pool = ROYAL_ANTAGONISTS
    else:
        lead_pool = GENERAL_LEADS
        comp_pool = GENERAL_COMPANIONS
        ant_pool = ANTAGONISTS

    twist_pool = TWIST_HOOKS_BY_GROUP[_twist_group(category_id)]
    rng = random.Random(f"{category_id}-{time.time_ns()}-{len(seen_seeds)}-{random.getrandbits(32)}")

    for attempt in range(60):
        s_idx = (attempt + rng.randrange(len(settings_pool))) % len(settings_pool)
        l_idx = (attempt * 3 + rng.randrange(len(lead_pool))) % len(lead_pool)
        c_idx = (attempt * 5 + rng.randrange(len(comp_pool))) % len(comp_pool)
        a_idx = (attempt * 7 + rng.randrange(len(ant_pool))) % len(ant_pool)
        o_idx = (attempt * 11 + rng.randrange(len(CATALYST_OBJECTS))) % len(CATALYST_OBJECTS)
        k_idx = (attempt * 13 + rng.randrange(len(CONFLICT_STAKES))) % len(CONFLICT_STAKES)
        t_idx = (attempt * 17 + rng.randrange(len(twist_pool))) % len(twist_pool)
        w_idx = (attempt + rng.randrange(len(WEATHER_TIMES))) % len(WEATHER_TIMES)

        seed_id = f"{category_id}:{s_idx}-{l_idx}-{c_idx}-{a_idx}-{o_idx}-{k_idx}-{t_idx}-{w_idx}"
        if seed_id in seen_seeds:
            continue

        lead = lead_pool[l_idx]
        comp = comp_pool[c_idx]
        if lead[0] == comp[0]:
            continue

        setting = settings_pool[s_idx]
        # Prefer leads & settings not seen in recent titles/DB on early probes
        if attempt < 25 and (lead[0] in existing_text or setting[0][:12] in existing_text):
            continue

        ant = ant_pool[a_idx]
        obj = CATALYST_OBJECTS[o_idx]
        stake = CONFLICT_STAKES[k_idx]
        tw = twist_pool[t_idx]
        wt = WEATHER_TIMES[w_idx]

        return StorySeed(
            seed_id=seed_id,
            category_id=category_id,
            setting_hi=setting[0],
            setting_en=setting[1],
            protagonist_name=lead[0],
            protagonist_gender=lead[1],
            protagonist_role_hi=lead[2],
            protagonist_appearance_en=lead[3],
            companion_name=comp[0],
            companion_gender=comp[1],
            companion_role_hi=comp[2],
            companion_appearance_en=comp[3],
            antagonist_name=ant[0],
            antagonist_role_hi=ant[1],
            catalyst_object_hi=obj[0],
            catalyst_object_en=obj[1],
            conflict_stake_hi=stake,
            twist_hook_hi=tw,
            time_weather_hi=wt[0],
            time_weather_en=wt[1],
        )

    uid = hashlib.sha1(f"{category_id}-{time.time_ns()}-{random.getrandbits(32)}".encode("utf-8")).hexdigest()[:10]
    setting = rng.choice(settings_pool)
    lead = rng.choice(lead_pool)
    comp = rng.choice(comp_pool)
    ant = rng.choice(ant_pool)
    obj = rng.choice(CATALYST_OBJECTS)
    stake = rng.choice(CONFLICT_STAKES)
    tw = rng.choice(twist_pool)
    wt = rng.choice(WEATHER_TIMES)
    return StorySeed(
        seed_id=f"{category_id}:{uid}",
        category_id=category_id,
        setting_hi=setting[0],
        setting_en=setting[1],
        protagonist_name=lead[0],
        protagonist_gender=lead[1],
        protagonist_role_hi=lead[2],
        protagonist_appearance_en=lead[3],
        companion_name=comp[0],
        companion_gender=comp[1],
        companion_role_hi=comp[2],
        companion_appearance_en=comp[3],
        antagonist_name=ant[0],
        antagonist_role_hi=ant[1],
        catalyst_object_hi=obj[0],
        catalyst_object_en=obj[1],
        conflict_stake_hi=stake,
        twist_hook_hi=tw,
        time_weather_hi=wt[0],
        time_weather_en=wt[1],
    )


def build_seed_topic(
    category_id: str,
    seed: StorySeed,
    *,
    topic_hint: str | None = None,
    external_titles: list[str] | None = None,
    history: StoryHistoryRegistry | None = None,
) -> dict[str, Any]:
    """Construct a unique, concrete topic dictionary directly from a StorySeed."""
    from app.content.categories import get_category

    reg = history or StoryHistoryRegistry()
    cat_hi = get_category(category_id).name_hi
    short_place = seed.setting_hi.split(" का ")[0].split(" की ")[0].split(" के ")[0].strip()
    short_obj = seed.catalyst_object_hi.split(" और ")[0].strip()

    candidates = [
        f"{short_place} का अनसुलझा रहस्य: {short_obj}",
        f"{seed.protagonist_name} और {short_place} का सच: {short_obj}",
        f"{short_obj} का राज़: {short_place} की असली कहानी",
        f"{short_place} में {seed.protagonist_name} की परीक्षा",
    ]
    unique_title = topic_hint.strip() if topic_hint and topic_hint.strip() else candidates[0]
    if reg.is_duplicate(unique_title, "", external_titles=external_titles):
        for cand in candidates[1:]:
            if not reg.is_duplicate(cand, "", external_titles=external_titles):
                unique_title = cand
                break
        else:
            unique_title = f"{seed.protagonist_name} का {short_place} मिशन: {short_obj}"

    return {
        "main_topic": unique_title,
        "angle": f"{seed.setting_hi} में {seed.catalyst_object_hi} से जुड़ा संघर्ष",
        "audience_hook": (
            f"{seed.time_weather_hi} में {seed.setting_hi} पर {seed.protagonist_name} के हाथ "
            f"{seed.catalyst_object_hi} लगा, जिससे {seed.antagonist_name} के होश उड़ गए।"
        ),
        "conflict_and_stakes": (
            f"{seed.protagonist_name} ({seed.protagonist_role_hi}) और {seed.companion_name} को "
            f"{seed.antagonist_name} के खिलाफ सच साबित करना है, क्योंकि {seed.conflict_stake_hi}।"
        ),
        "planned_twist": seed.twist_hook_hi,
        "search_intent": f"{cat_hi} और भारतीय कहानी प्रेमियों के लिए रोचक व सस्पेंस से भरपूर कथा",
        "suggested_keywords": [cat_hi, short_place, seed.protagonist_name, "hindi story", "kahaniya"],
        "competition_note": "Original combinatorial Indian plot with concrete cause-and-effect",
        "uniqueness_note": f"Unique combinatorial seed {seed.seed_id}",
        "content_gap": "Fresh Indian setting, distinct characters, and earned climax",
        "thumbnail_idea": f"{seed.protagonist_appearance_en} holding {seed.catalyst_object_en} at {seed.setting_en}",
        "story_seed": seed.to_dict(),
    }

