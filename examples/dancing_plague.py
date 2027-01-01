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
    title="She danced for days... then 400 people joined her",
    description="Strasbourg, July 1518: the true story of the dancing plague.",
    tags=["history", "dancing plague", "1518", "strange history"],
    takeaway="Get the cause wrong and the cure can make things worse",
    mood="tense",
    lines=[
        line("A woman started dancing in the street. And she could not stop!",
             ["A woman", "started dancing", "in the street", "and she", "could not stop!"], (0, "hook"), (3, "turn")),
        line("The year is fifteen eighteen. The city, Strasbourg.", ["The year is 1518", "The city: Strasbourg"], (0, "city")),
        line("She kept dancing for days.", ["She kept", "dancing", "for days"], (0, "feet")),
        line("Then other people joined in. Within a month, reports say, as many as four hundred were dancing!",
             ["Then other people", "joined in", "Within a month,", "reports say", "as many as 400", "were dancing!"],
             (0, "turn"), (2, "crowd")),
        line("So what did the doctors prescribe? More dancing!",
             ["So what did", "the doctors prescribe?", "More dancing!"], (0, "doctor")),
        line("The city built them a stage, and even hired musicians.",
             ["The city built", "them a stage", "and even hired", "musicians"], (0, "stage")),
        line("It only got worse. People collapsed from exhaustion.",
             ["It only", "got worse", "People collapsed", "from exhaustion"], (0, "crowd"), (2, "fall")),
        line("The cause? Possibly mass stress. Nobody knows for sure.",
             ["The cause?", "Possibly mass stress", "Nobody knows", "for sure"], (0, "rye"), (2, "empty")),
        line("But the lesson is clear. Get the cause wrong, and the cure feeds the disease.",
             ["But the lesson is clear", "Get the cause wrong", "and the cure", "feeds the disease!"], (0, "doctor"), (2, "fall")),
        line("What would you have done?", ["What would you", "have done?"], (0, "hook")),
    ])
