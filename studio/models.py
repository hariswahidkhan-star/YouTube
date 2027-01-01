"""What the agents hand to each other."""
from typing import Literal
from pydantic import BaseModel, Field


class Idea(BaseModel):
    topic: str
    angle: str = Field(description="The one strange true fact the hook will state")
    why_now: str
    key_facts: list[str] = Field(description="Only facts supported by the research notes")
    source_urls: list[str]
    viral_score: int = Field(description="0-100, judged against the viral rules")


class IdeaList(BaseModel):
    ideas: list[Idea]


class Shot(BaseModel):
    caption_index: int = Field(description="Index of the caption in this line at which the shot starts; first shot is 0")
    image_prompt: str = Field(description="English. One clear subject, period-accurate, no text in the image")
    motion: str = Field("", description="What visibly moves in this shot and how the camera moves, one sentence")


class Line(BaseModel):
    say: str = Field(description="Spoken sentence in the channel language; write numbers as words")
    captions: list[str] = Field(description="The sentence split into 1-4 word chunks; digits allowed")
    shots: list[Shot]


class Script(BaseModel):
    title: str = Field(description="Under 70 characters, in the channel language")
    description: str
    tags: list[str]
    takeaway: str = Field(description="The one concrete thing the viewer learns; it must be spoken in the lines")
    mood: Literal["tense", "wonder", "upbeat", "calm"]
    lines: list[Line]


class Review(BaseModel):
    approved: bool
    score: int = Field(description="0-100")
    problems: list[str] = Field(description="Specific and fixable; empty when approved")


class Decision(BaseModel):
    comment_id: str = Field(description="The id given with the comment")
    kind: Literal["question", "praise", "correction", "criticism", "spam", "abuse", "other"]
    action: Literal["reply", "ignore", "hide", "flag"]
    reply: str = Field("", description="Only when action is reply: at most 250 characters, plain English, no links")


class Decisions(BaseModel):
    decisions: list[Decision]


class Correction(BaseModel):
    viewer_is_right: bool = Field(description="True only when independent sources show the video's statement is wrong")
    explanation: str = Field(description="One or two sentences on what the sources say")
    reply: str = Field("", description="Only when the viewer is right: a short thank-you that states the correct fact, at most 250 characters, no links")


class Lessons(BaseModel):
    lessons: list[str] = Field(description="At most 12 short rules, each citing the numbers behind it")


class Playbook(BaseModel):
    visual_rules: list[str] = Field(description="At most 8 rules about framing, colour, light, text and first frame")
    hook_patterns: list[str] = Field(description="At most 6 hook structures, described in general terms")
    avoid: list[str] = Field(description="Overused looks and topics a new channel should not repeat")
