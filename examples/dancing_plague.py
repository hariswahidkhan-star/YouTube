"""The sample Short: a hand-written script, so no API key is needed to render it."""
from studio.models import Line, Script, Shot

HOOK = ("horrified screaming peasant woman, wide eyes, messy hair under white headscarf, brown dress, arms flung up "
        "mid-dance, medieval village street, frightened villagers watching in background")
P = {
    "hook": HOOK,
    "face": "extreme close-up of an exhausted frightened peasant woman, messy hair, sweat, natural skin, dark street behind her",
    "sleep": "peasant woman asleep on a straw mat in a bare timber-framed room, pale dawn light from a small window, side view",
    "feet": "low close-up of a ragged brown skirt hem and worn leather shoes moving over dusty cobblestones",
    "city": "aerial view of a walled medieval town beside a river, steep timber-framed rooftops, one huge gothic cathedral "
            "with a single tall spire, sunset",
    "doctor": "grim medieval physician in black robe and cap holding an old book, dark candlelit council chamber",
    "band": "medieval lute player walking through a narrow street, peasants following behind him, late sun",
    "crowd": "large crowd of medieval peasants dancing frantically in a town square, arms in the air, seen from above",
    "fall": "exhausted medieval peasant man sitting slumped against a stone wall, sweating",
    "shrine": "two ox carts carrying weary peasants up a misty forest road toward a small stone chapel on a mountain",
    "shoes": "a pair of simple red leather medieval shoes on a stone altar step, candle light, macro",
    "empty": "empty medieval street at dawn, fog, a pair of abandoned shoes on the cobblestones",
}

M = {
    "hook": "A terrified medieval peasant woman dances wildly in a muddy street, her arms and skirt swinging, head thrown back, screaming. Villagers behind her step back.",
    "face": "Close-up of an exhausted frightened woman with messy hair, breathing heavily, her eyes darting, her head swaying side to side as she keeps moving.",
    "city": "Slow aerial flight over a medieval town with a cathedral spire at sunset, smoke rises from chimneys, clouds drift.",
    "feet": "Low close-up of a brown skirt hem swirling and feet stepping fast on dusty cobblestones, dust rises.",
    "crowd": "A huge crowd of medieval peasants in a town square sways and jumps, arms in the air, dust rising.",
    "doctor": "An old physician in a black robe looks down at a book, slowly turns a page and raises his eyes, candle flames flicker.",
    "band": "A medieval musician strums a lute while walking forward, people behind him clap and dance.",
    "fall": "An exhausted old man slumped against a stone wall breathes heavily, wipes his face, his head drops.",
    "empty": "Early morning fog drifts across an empty cobbled street with a pair of abandoned shoes in the foreground, slow push in.",
    "sleep": "A woman asleep on a straw mat in dawn light slowly opens her eyes, her fingers begin to twitch.",
    "shoes": "A hand gently ties the strap of a red leather shoe on a foot, candle light flickers, slow push in.",
    "shrine": "Ox carts full of tired peasants roll up a misty forest road toward a small stone chapel on a mountain.",
}


def line(say, captions, *shots):
    return Line(say=say, captions=captions, shots=[Shot(caption_index=i, image_prompt=P[p], motion=M[p]) for i, p in shots])


script = Script(
    title="There was no music. She couldn't stop dancing.",
    description="Strasbourg, July 1518: the true story of the dancing plague, and the strange thing that ended it.",
    tags=["history", "dancing plague", "1518", "strange history"],
    takeaway="What a whole town believes can take over people's bodies",
    mood="tense",
    lines=[
        line("There's no music. And she can't stop dancing.", ["There's no music.", "And she can't", "stop dancing."], (0, "hook"), (1, "face")),
        line("She drops. She sleeps. Then she gets up, and it starts again.",
             ["She drops.", "She sleeps.", "Then she gets up,", "and it starts again."], (0, "sleep"), (2, "feet")),
        line("This is Strasbourg, fifteen eighteen. And it's spreading.", ["Strasbourg, 1518.", "And it's spreading."], (0, "city")),
        line("The doctors say her blood is too hot. Their cure? Let them dance it out.",
             ["The doctors say", "her blood is too hot.", "Their cure?", "Let them dance it out."], (0, "doctor")),
        line("So the city hires a band. I'm serious.", ["So the city", "hires a band.", "I'm serious."], (0, "band")),
        line("Bad idea. Now it's as many as four hundred people.",
             ["Bad idea.", "Now it's as many as", "400 people."], (0, "crowd")),
        line("They're collapsing in the street. So the city bans music, and tries something stranger.",
             ["They're collapsing", "in the street.", "So the city bans music,", "and tries", "something stranger."], (0, "fall"), (3, "shrine")),
        line("They take the dancers to a shrine, and by some accounts, give them red shoes.",
             ["They take the dancers", "to a shrine,", "and by some accounts,", "give them red shoes."], (0, "shoes")),
        line("And slowly, it stops.", ["And slowly,", "it stops."], (0, "empty")),
        line("They believed a saint had cursed them to dance. One historian's answer? Belief that strong can run your body.",
             ["They believed a saint", "had cursed them to dance.", "One historian's answer?", "Belief that strong", "can run your body."],
             (0, "crowd"), (3, "face")),
        line("So listen to that street again.", ["So listen", "to that street again."], (0, "hook")),
    ])
