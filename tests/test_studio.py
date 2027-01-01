import json
import os
from types import SimpleNamespace as NS

import numpy as np
import pytest

from examples.dancing_plague import script
from studio import agents, alerts, panel, pipeline, providers, render, youtube
from studio.llm import LLM, AgentError
from studio.models import Idea, IdeaList, Review
from studio.store import Store

OK = Review(approved=True, score=90, problems=[])


@pytest.fixture
def store(tmp_path, monkeypatch):
    for k in list(providers.KEYS.values()) + ["SMTP_HOST", "YT_CLIENT_ID"]:
        monkeypatch.delenv(k, raising=False)
    return Store(tmp_path / "t.db")


@pytest.fixture
def ch(store):
    return pipeline.channels(store)["history"]


def test_five_channels_each_with_formats(store):
    c = pipeline.channels(store)
    assert len(c) == 5 and all(len(x["formats"]) == 3 and x["active"] and x["publish"] == "public" for x in c.values())


def test_sample_script_passes_structure():
    assert agents.structure_problems(script) == []


def test_structure_catches_bad_shots():
    bad = script.model_copy(deep=True)
    bad.lines[0].shots[0].caption_index = 9
    assert any("shot positions" in p for p in agents.structure_problems(bad))


def test_repeat_is_caught_even_with_swapped_nouns():
    a = "a woman began to dance in the street and she could not stop for many days until the whole town joined in"
    assert agents.repeat_of(a.replace("woman", "man").replace("town", "city"), [{"title": "Old", "text": a}]) == "Old"
    assert agents.repeat_of("glass is made from sand heated until it melts", [{"title": "Old", "text": a}]) is None


def test_formats_rotate(ch):
    seen = []
    for _ in range(6):
        seen.append({"format": agents.pick_format(ch, seen)})
    f = [s["format"] for s in seen]
    assert len(set(f[:3])) == 3 and f[:3] == f[3:]


def test_timeline_is_ordered_and_complete():
    line, total = render.build_timeline(script, [np.zeros(24000)] * len(script.lines))
    starts = [s for l in line for s, _ in l["shots"]]
    assert starts == sorted(starts) and line[-1]["captions"][-1][1] < total


def _tools(store, tmp_path, tools):
    f = tmp_path / "p.yaml"
    f.write_text(json.dumps({"monthly_budget_usd": 1, "clips_per_video": 1, "pause_hours": 6, "clips": tools}))
    return providers.Toolbox(store, f)


def test_empty_balance_moves_on_and_mails_once(store, tmp_path, monkeypatch):
    for k in ("FAL_KEY", "REPLICATE_API_TOKEN"):
        monkeypatch.setenv(k, "x")
    for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "ALERT_EMAIL"):
        monkeypatch.setenv(k, "a@example.com")
    mails = []

    class Smtp:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def starttls(self): pass
        def login(self, *a): pass
        def send_message(self, m): mails.append(m["Subject"])
    monkeypatch.setattr(alerts.smtplib, "SMTP", Smtp)
    box = _tools(store, tmp_path, [{"name": "A", "via": "fal", "cost": .1}, {"name": "A2", "via": "fal", "cost": .1},
                                   {"name": "B", "via": "replicate", "cost": .1}, {"name": "L", "via": "local"}])
    tried = []

    def paid(t):
        tried.append(t["name"])
        if t["via"] == "fal":
            raise providers.OutOfBalance("no credit")
        return "clip"
    assert box.use("clips", "history", paid, lambda: None) == ("clip", "B")
    assert box.use("clips", "history", paid, lambda: None) == ("clip", "B")
    assert tried == ["A", "B", "B"] and len(mails) == 1 and "balance" in mails[0]


def test_budget_cap_falls_back_to_free(store, tmp_path, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "x")
    box = _tools(store, tmp_path, [{"name": "A", "via": "fal", "cost": .6}, {"name": "L", "via": "local"}])
    assert [box.use("clips", "h", lambda t: 1, lambda: 0)[1] for _ in range(3)] == ["A", "L", "L"]


def test_finds_media_link_anywhere():
    assert providers.find_url({"data": [{"x": 1, "video_url": "https://a.b/c.mp4?z=1"}]}, "mp4") == "https://a.b/c.mp4?z=1"


def test_upload_always_discloses_ai(ch):
    b = youtube.upload_body(script, ch)
    assert b["status"] == {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}


def test_llm_stops_on_refusal_and_counts_cost():
    use = NS(input_tokens=1_000_000, output_tokens=100_000)
    client = NS(beta=NS(messages=NS(parse=lambda **k: NS(stop_reason="refusal", parsed_output=None, usage=use))))
    llm = LLM(client)
    with pytest.raises(AgentError):
        llm.ask("s", "p", Review)
    assert llm.spent == pytest.approx(6.0)


def _idea(n):
    return Idea(topic=f"idea {n}", angle="a", why_now="n", key_facts=["f"], source_urls=["https://a.com", "https://b.com"], viral_score=80 - n)


class Brain:
    """Stands in for Claude: the first idea fails its fact check, the second passes."""
    spent = 0.01

    def research(self, *a, **k):
        return "notes", ["https://a.com", "https://b.com"]

    def ask(self, system, prompt, schema, **k):
        if schema is IdeaList:
            return IdeaList(ideas=[_idea(0), _idea(1)])
        if schema is Review:
            if "fact-check notes" in system and self.topic == "idea 0":
                return Review(approved=False, score=10, problems=["wrong date"])
            return OK
        self.topic = "idea 0" if '"idea 0"' in prompt else "idea 1"
        return script


def test_failed_idea_is_dropped_and_next_is_made_without_asking(store, ch, monkeypatch):
    s = pipeline.Studio(store, None, Brain())
    monkeypatch.setattr(s, "produce", lambda *a: "video.mp4")
    assert s.make(ch)
    assert [v["status"] for v in store.all("select status from videos order by id")] == ["rejected", "ready"]


def test_daily_limits(store, ch):
    s = pipeline.Studio(store, None, Brain())
    assert s.due(ch)
    store.pay("Claude", 5, "history")
    assert not s.due(ch)


def test_panel_rejects_unknown_settings(store):
    panel.change(store, {"kind": "channel", "id": "history", "values": {"publish": "draft"}})
    assert pipeline.channels(store)["history"]["publish"] == "draft"
    for bad in ({"kind": "channel", "id": "history", "values": {"language": "x"}}, {"kind": "env", "id": "x"}):
        with pytest.raises(ValueError):
            panel.change(store, bad)


def test_panel_overview_has_no_secrets(store, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "very-secret-value")
    assert "very-secret-value" not in json.dumps(panel.overview(store))


def test_waiting_video_uploads_once_connected(store, ch, monkeypatch, tmp_path):
    (tmp_path / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
    add = "insert into videos(channel,title,status,score,folder,created) values('history','t','ready',?,?,'2026-12-01T00:00:00Z')"
    store.run(add, None, str(tmp_path))   # never reviewed, so it must stay put
    store.run(add, 90, str(tmp_path))
    s = pipeline.Studio(store, None, Brain())
    assert s.due(ch) and not s.flush(ch)
    monkeypatch.setattr(youtube, "connected", lambda c: True)
    monkeypatch.setattr(youtube, "upload", lambda *a: "abc")
    assert s.flush(ch) and not s.flush(ch) and not s.due(ch)
    assert [v["status"] for v in store.all("select status from videos order by id")] == ["ready", "published"]
