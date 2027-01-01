"""The sample Short: a hand-written script, so no API key is needed to render it."""
from studio.models import Line, Script, Shot

HOOK = ("wide shot of a lone peasant woman spinning in a muddy medieval street, her brown skirt and white shawl flaring out, head thrown "
        "back, villagers pressed against the timber-framed houses watching in fear, overcast light")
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
    "silence": "close-up of an old wooden lute lying flat on its side on wet cobblestones, an empty medieval square behind it, dusk",
    "empty": "empty medieval street at dawn, fog, a pair of abandoned shoes on the cobblestones",
}

M = {
    "hook": "She spins and dances wildly, arms swinging, her skirt and shawl swirling, while the villagers shrink back.",
    "face": "She breathes heavily, her eyes darting, her head swaying from side to side as she keeps moving.",
    "city": "Slow aerial flight over the rooftops; smoke rises from chimneys and clouds drift.",
    "feet": "The skirt hem swirls and the feet step fast over the cobblestones; dust rises.",
    "crowd": "The crowd sways and jumps with arms in the air; dust rises.",
    "doctor": "He looks down at the book, slowly turns a page and raises his eyes; candle flames flicker.",
    "band": "He strums the lute while walking forward; the people behind him clap and dance.",
    "fall": "He breathes heavily, wipes his face, and his head drops.",
    "empty": "Fog drifts across the empty street; slow push in.",
    "silence": "Rain begins to fall on the lute and the stones; slow push in.",
    "sleep": "She slowly opens her eyes and her fingers begin to twitch.",
    "shoes": "Candle light flickers across the red leather; slow push in.",
    "shrine": "The ox carts roll slowly up the misty road toward the chapel.",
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
        line("There's no music. And she can't stop dancing.", ["There's no music.", "And she can't", "stop dancing."], (0, "hook")),
        line("She drops. She rests. Then she gets up, and it starts again.",
             ["She drops.", "She rests.", "Then she gets up,", "and it starts again."], (0, "sleep"), (2, "face")),
        line("This is Strasbourg, fifteen eighteen. And it's spreading.", ["Strasbourg, 1518.", "And it's spreading."], (0, "city")),
        line("The doctors say her blood is too hot. Their cure? Let them dance it out.",
             ["The doctors say", "her blood", "is too hot.", "Their cure?", "Let them", "dance it out."], (0, "doctor"), (3, "feet")),
        line("So the city hires a band. I'm serious.", ["So the city", "hires a band.", "I'm serious."], (0, "band")),
        line("Bad idea. Now it's as many as four hundred people.", ["Bad idea.", "Now it's", "as many as", "400 people."], (0, "crowd")),
        line("They're collapsing in the street. So the city bans music, and tries something stranger.",
             ["They're collapsing", "in the street.", "So the city", "bans music,", "and tries", "something stranger."], (0, "fall"), (2, "silence")),
        line("They cart the dancers to a shrine. By some accounts, they get red shoes.",
             ["They cart the dancers", "to a shrine.", "By some accounts,", "they get red shoes."], (0, "shrine"), (2, "shoes")),
        line("And slowly, it stops.", ["And slowly,", "it stops."], (0, "empty")),
        line("They believed a saint had cursed them to dance. One historian's answer? Belief that strong can run your body.",
             ["They believed a saint", "had cursed them", "to dance.", "One historian's answer?", "Belief that strong", "can run your body."],
             (0, "crowd"), (3, "face")),
        line("So listen again. Do you hear any music?", ["So listen again.", "Do you hear", "any music?"], (0, "hook")),
    ])
