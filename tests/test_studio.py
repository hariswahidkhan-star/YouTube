import json
import os
from types import SimpleNamespace as NS

import numpy as np
import pytest

from examples.dancing_plague import script
from studio import agents, alerts, motion, panel, pipeline, providers, render, storage, youtube
from studio.llm import LLM, AgentError
from studio.models import Idea, IdeaList, Review
from studio.store import Store

OK = Review(approved=True, score=90, problems=[])


@pytest.fixture
def store(tmp_path, monkeypatch):
    for k in list(providers.KEYS.values()) + list(storage.KEYS) + ["SMTP_HOST", "YT_CLIENT_ID"]:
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


def test_making_stops_when_backlog_is_full_or_money_is_spent(store, ch):
    s = pipeline.Studio(store, None, Brain())
    small = {**ch, "backlog": 2}
    for n in range(2):
        assert s.make_due(small)
        store.run("insert into videos(channel,status,approved,created) values('history','ready',1,'2026-12-01')")
    assert not s.make_due(small) and s.make_due({**ch, "backlog": 3})
    store.pay("Claude", 5, "history")
    assert not s.make_due({**ch, "backlog": 3})


def test_panel_rejects_unknown_settings(store):
    panel.change(store, {"kind": "channel", "id": "history", "values": {"publish": "draft"}})
    assert pipeline.channels(store)["history"]["publish"] == "draft"
    for bad in ({"kind": "channel", "id": "history", "values": {"language": "x"}}, {"kind": "env", "id": "x"}):
        with pytest.raises(ValueError):
            panel.change(store, bad)


def test_panel_overview_has_no_secrets(store, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "very-secret-value")
    assert "very-secret-value" not in json.dumps(panel.overview(store))


class FakeR2:
    def __init__(self):
        self.kept = {}

    def upload_file(self, path, bucket, key, ExtraArgs):
        self.kept[key] = open(path, "rb").read()

    def head_object(self, Bucket, Key):
        return {"ContentLength": len(self.kept[Key])}

    def download_file(self, bucket, key, path):
        open(path, "wb").write(self.kept[key])


def _ready(store, tmp_path, n, approved=1):
    f = tmp_path / f"v{n}"
    f.mkdir()
    (f / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
    (f / "video.mp4").write_bytes(b"film%d" % n)
    (f / "cover.jpg").write_bytes(b"c")
    return f, store.run("insert into videos(channel,title,text,status,approved,seconds,folder,created) values('history','t',?,'ready',?,36,?,'2026-12-01T00:00:00Z')",
                        f"story number {n} about something else entirely", approved, str(f))


def test_backlog_goes_to_r2_and_uploads_on_schedule(store, ch, monkeypatch, tmp_path):
    for k in storage.KEYS:
        monkeypatch.setenv(k, "x")
    r2, sent = FakeR2(), []
    monkeypatch.setattr(storage, "client", lambda: r2)
    unseen, _ = _ready(store, tmp_path, 0, approved=0)
    folder, vid = _ready(store, tmp_path, 1)
    _ready(store, tmp_path, 2)
    s = pipeline.Studio(store, None, Brain())
    s.back_up()
    assert len(r2.kept) == 9 and not store.all("select 1 from videos where stored=0")
    (folder / "video.mp4").unlink()          # as if the server had been replaced
    assert not s.publish_due(ch)             # YouTube is not connected
    monkeypatch.setattr(youtube, "connected", lambda c: True)
    monkeypatch.setattr(youtube, "upload", lambda c, p, b: sent.append(p.read_bytes()) or "abc")
    assert s.publish_due(ch) and [v["id"] for v in s.waiting("history")][0] == vid
    s.publish(ch, vid)
    assert sent == [b"film1"] and folder.exists() and unseen.exists()    # kept three days, for the other networks
    assert not s.publish_due(ch)             # one a day is done
    store.update(vid, published="2026-12-01T00:00:00Z")
    s.tidy()
    assert not folder.exists() and unseen.exists() and store.one("select folder from videos where id=?", vid)["folder"]


def test_r2_trouble_keeps_the_local_file(store, ch, monkeypatch, tmp_path):
    for k in storage.KEYS:
        monkeypatch.setenv(k, "x")
    r2 = FakeR2()
    r2.head_object = lambda Bucket, Key: {"ContentLength": 0}
    monkeypatch.setattr(storage, "client", lambda: r2)
    folder, vid = _ready(store, tmp_path, 1)
    pipeline.Studio(store, None, Brain()).back_up()
    assert (folder / "video.mp4").exists() and store.one("select stored s from videos")["s"] == 0


def test_shot_lengths_fit_the_motion_model():
    assert all(motion.frames_for(s) % 8 == 1 and motion.frames_for(s) >= min(s, 4.4) * 24 for s in (.9, 1.7, 2.9, 4.1, 9))


def test_motion_that_stops_early_keeps_finished_clips(store, tmp_path, monkeypatch):
    box = _tools(store, tmp_path, [{"name": "L", "via": "local"}])
    box.cfg["free_motion"] = True
    jobs = [{"out": str(tmp_path / f"{n}.mp4")} for n in range(2)]

    def crash(*a, **k):
        (tmp_path / "0.mp4").write_bytes(b"x")
        raise providers.subprocess.CalledProcessError(137, "motion")
    monkeypatch.setattr(providers.subprocess, "run", crash)
    assert box.moving(jobs, {"id": "history"}, tmp_path) == [jobs[0]["out"]]


def test_anything_not_in_english_is_sent_back():
    for field in ("title", "description"):
        assert any("English only" in p for p in agents.structure_problems(script.model_copy(update={field: "वो औरत नाचती रही"})))
        assert any("English only" in p for p in agents.structure_problems(script.model_copy(update={field: "وہ عورت ناچتی رہی"})))
    assert not agents.structure_problems(script.model_copy(update={"title": "Café déjà vu – “it’s” 400… people"}))


def test_every_channel_has_its_own_voice_look_and_caption_style(store):
    c = list(pipeline.channels(store).values())
    for field in ("voice", "look", "name", "niche"):
        assert len({x[field] for x in c}) == 5
    assert len({tuple(sorted(x["style"].items())) for x in c}) == 5 and all(set(x["style"]) == set(render.STYLE) for x in c)
