"""The sample Short: a hand-written script, so no API key is needed to render it."""
from studio.models import Line, Script, Shot

HOOK = ("horrified screaming peasant woman, wide eyes, messy hair under white headscarf, brown dress, arms flung up "
        "mid-dance, medieval village street, frightened villagers watching in background")
P = {
    "hook": HOOK,
    "turn": "frightened exhausted peasant woman with wide fearful eyes, brown medieval dress, spinning and dancing out of "
            "control, crowd of shocked medieval villagers behind her, dark stormy sky",
    "city": "aerial view of a walled medieval town beside a river, steep timber-framed rooftops, one huge gothic cathedral "
            "with a single tall spire, sunset",
    "feet": "low angle close-up of two bare dirty feet of a medieval peasant woman stepping on dusty cobblestones, hem of "
            "ragged brown dress swirling",
    "crowd": "large crowd of medieval peasants dancing frantically in a town square, arms in the air, seen from above",
    "doctor": "grim medieval physician in black robe and cap holding an old book, dark candlelit council chamber",
    "stage": "medieval drummer beating a large drum on a raised wooden platform, torches, crowd of peasants with raised "
             "arms dancing below, night",
    "fall": "exhausted medieval peasant man sitting slumped against a stone wall, sweating",
    "empty": "empty medieval town square at blue dawn, fog, one abandoned leather shoe on the cobblestones",
    "rye": "old parchment manuscript and dark ears of rye grain on a wooden table beside a candle, macro",
}


def line(say, captions, *shots):
    return Line(say=say, captions=captions, shots=[Shot(caption_index=i, image_prompt=P[p]) for i, p in shots])


script = Script(
    title="वो औरत नाचती रही... और 400 लोग जुड़ गए 😨",
    description="जुलाई 1518, स्ट्रासबर्ग: डांसिंग प्लेग की असली घटना। दृश्य AI से बनाए गए हैं।",
    tags=["history", "dancing plague", "1518", "रहस्य"],
    takeaway="गलत वजह मान लेने से इलाज ही बीमारी बढ़ा सकता है",
    mood="tense",
    lines=[
        line("एक औरत सड़क पर नाचने लगी, और फिर रुक ही नहीं पाई!",
             ["एक औरत", "सड़क पर", "नाचने लगी", "और फिर रुक", "ही नहीं पाई!"], (0, "hook"), (3, "turn")),
        line("साल पंद्रह सौ अठारह। शहर, स्ट्रासबर्ग।", ["साल 1518", "शहर: स्ट्रासबर्ग"], (0, "city")),
        line("वो कई दिन तक लगातार नाचती रही।", ["वो कई दिन तक", "लगातार", "नाचती रही"], (0, "feet")),
        line("फिर दूसरे लोग भी जुड़ने लगे। कहते हैं, एक महीने में क़रीब चार सौ लोग नाच रहे थे!",
             ["फिर दूसरे लोग भी", "जुड़ने लगे", "कहते हैं, एक महीने में", "क़रीब 400 लोग", "नाच रहे थे!"],
             (0, "turn"), (2, "crowd")),
        line("हकीमों ने क्या इलाज बताया? और नाचो!", ["हकीमों ने क्या", "इलाज बताया?", "और नाचो!"], (0, "doctor")),
        line("शहर ने स्टेज बनवाया, और संगीतकार भी बुला लिए।",
             ["शहर ने", "स्टेज बनवाया", "और संगीतकार भी", "बुला लिए"], (0, "stage")),
        line("पर हालत और बिगड़ गई। लोग थककर गिरने लगे।",
             ["पर हालत", "और बिगड़ गई", "लोग थककर", "गिरने लगे"], (0, "crowd"), (2, "fall")),
        line("वजह? शायद सामूहिक तनाव। पक्का कोई नहीं जानता।",
             ["वजह?", "शायद सामूहिक तनाव", "पक्का कोई", "नहीं जानता"], (0, "rye"), (2, "empty")),
        line("पर सबक साफ़ है। गलत वजह मान लो, तो इलाज ही बीमारी बढ़ा देता है।",
             ["पर सबक साफ़ है", "गलत वजह मान लो", "तो इलाज ही", "बीमारी बढ़ा देता है!"], (0, "doctor"), (2, "fall")),
        line("आप होते, तो क्या करते?", ["आप होते", "तो क्या करते?"], (0, "hook")),
    ])
