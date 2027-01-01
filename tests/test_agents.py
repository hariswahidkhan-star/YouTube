"""One test per thinking agent, with a stand-in for Claude that records what each agent sent."""
from pathlib import Path

import numpy as np
import pytest

from examples.dancing_plague import script
from studio import agents, media, pipeline, render, selftest, youtube
from studio.providers import Toolbox
from studio.models import Idea, IdeaList, Lessons, Playbook, Review
from studio.store import Store, stamp

OK, NO = Review(approved=True, score=90, problems=[]), Review(approved=False, score=40, problems=["weak hook"])
SEEN = ["https://a.com/1", "https://b.org/2", "https://a.com/3"]


def idea(topic, urls, score=50):
    return Idea(topic=topic, angle="a", why_now="n", key_facts=["f"], source_urls=urls, viral_score=score)


class Claude:
    spent = 0.0

    def __init__(self, **answers):
        self.answers, self.asked, self.searched = answers, [], []

    def ask(self, system, prompt, schema, images=(), effort="medium", model=None):
        self.asked.append({"system": system, "prompt": prompt, "schema": schema, "images": list(images), "model": model})
        a = self.answers[schema.__name__]
        return a.pop(0) if isinstance(a, list) else a

    def research(self, system, prompt, searches=8):
        self.searched.append(prompt)
        return "notes from the web", SEEN


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


@pytest.fixture
def ch(store):
    return pipeline.channels(store)["history"]


def test_researcher_keeps_only_ideas_with_two_independent_sources(ch):
    llm = Claude(IdeaList=IdeaList(ideas=[idea("one site twice", [SEEN[0], SEEN[2]], 99), idea("invented link", [SEEN[0], "https://made.up/x"], 95),
                                          idea("weak but real", SEEN[:2], 60), idea("strong and real", SEEN[:2], 80)]))
    got = agents.researcher(llm, ch, [{"title": "Old video"}], "(none)")
    assert [i.topic for i in got] == ["strong and real", "weak but real"]
    assert "Old video" in llm.searched[0] and "notes from the web" in llm.asked[0]["prompt"]


def test_researcher_lets_fiction_through_without_sources(ch):
    llm = Claude(IdeaList=IdeaList(ideas=[idea("a made-up story", [])]))
    assert len(agents.researcher(llm, {**ch, "fiction": True}, [], "")) == 1


def test_writer_gets_all_rules_and_its_feedback(ch):
    llm = Claude(Script=script)
    agents.writer(llm, ch, idea("t", SEEN[:2]), "hooks with people work", "two theories", ["hook too long"], script)
    sent = llm.asked[0]
    assert all(agents.rules(r) in sent["system"] for r in ("viral", "human", "policy"))
    assert all(x in sent["prompt"] for x in ("hooks with people work", "two theories", "hook too long", script.title))


def test_fact_checker_searches_the_web_but_not_for_fiction(ch):
    llm = Claude(Review=NO)
    assert agents.fact_checker(llm, {**ch, "fiction": True}, script).approved and not llm.searched
    assert not agents.fact_checker(llm, ch, script).approved
    assert script.lines[0].say in llm.searched[0] and "notes from the web" in llm.asked[0]["prompt"]


def test_each_auditor_judges_by_its_own_rule_file_only(ch):
    llm = Claude(Review=OK)
    assert all(r.approved for r in agents.audit(llm, ch, script, []).values()) and len(llm.asked) == len(agents.AUDITORS) == 5
    for key, (name, _) in agents.AUDITORS.items():
        mine = [a["system"] for a in llm.asked if name in a["system"]]
        assert len(mine) == 1 and agents.rules(f"audit_{key}") in mine[0]
        assert not any(agents.rules(f"audit_{other}") in mine[0] for other in agents.AUDITORS if other != key)


def test_originality_auditor_stops_a_repeat_without_asking_claude(ch):
    llm = Claude(Review=OK)
    r = agents.auditor(llm, "originality", ch, script, [{"title": "Earlier", "text": agents.script_text(script)}])
    assert not r.approved and "Earlier" in r.problems[0] and not llm.asked
    assert agents.auditor(llm, "originality", ch, script, [{"title": "Other", "text": "glass is made from sand"}]).approved
    assert "glass is made from sand" in llm.asked[0]["prompt"]


def test_one_auditor_saying_no_sends_the_draft_back_and_every_verdict_is_kept(store, ch, monkeypatch):
    def board(llm, ch, script, past):
        return {k: (NO if k == "rights" else OK) for k in agents.AUDITORS}
    monkeypatch.setattr(agents, "audit", board)
    s = pipeline.Studio(store, None, Claude(Script=script, Review=OK))
    vid = store.run("insert into videos(channel,status,created) values('history','working',?)", stamp())
    got, why = s.approve_script(ch, idea("t", SEEN[:2]), "f", vid)
    kept = store.audits(vid)
    assert got is None and why == "Rights auditor: weak hook" and len(kept) == 15
    assert {a["auditor"] for a in kept if not a["approved"]} == {"Rights auditor"} and kept[-1]["draft"] == 3


def test_release_auditor_is_the_last_gate(store, ch, monkeypatch, tmp_path):
    (tmp_path / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
    add = "insert into videos(channel,title,text,status,approved,seconds,folder,created) values('history',?,?,'ready',1,?,?,?)"
    clean = store.run(add, "a", "about glass", 36, str(tmp_path), stamp())
    long = store.run(add, "b", "about sand", 95, str(tmp_path), stamp())
    doubted = store.run(add, "c", "about salt", 36, str(tmp_path), stamp())
    store.audit(doubted, 1, "Picture reviewer", NO)
    sent = []
    monkeypatch.setattr(youtube, "upload", lambda cid, path, body: sent.append(body) or "yt")
    s = pipeline.Studio(store, None)
    assert [s.publish(ch, v) for v in (clean, long, doubted)] == [True, False, False] and len(sent) == 1
    status = {r["id"]: r for r in store.all("select id,status,reason,visibility from videos")}
    assert status[clean]["status"] == "published" and status[clean]["visibility"] == "public"
    assert "60" in status[long]["reason"] and "Picture reviewer" in status[doubted]["reason"]
    assert [a["approved"] for v in (clean, long) for a in store.audits(v) if a["auditor"] == "Release auditor"] == [1, 0]


def test_watchdog_pauses_the_channel_when_youtube_acts(store, ch):
    vid = store.run("insert into videos(channel,title,status,youtube_id,created) values('history','t','published','abc',?)", stamp())
    s = pipeline.Studio(store, None)
    s.watchdog(ch, "abc", "YouTube put an age restriction on it", False)
    assert pipeline.channels(store)["history"]["active"] and store.one("select status from videos")["status"] == "published"
    s.watchdog(ch, "abc", "it is no longer on YouTube", True)
    assert not pipeline.channels(store)["history"]["active"] and store.one("select status,reason from videos")["status"] == "removed"
    assert not s.make_due(pipeline.channels(store)["history"]) and not s.publish_due(pipeline.channels(store)["history"])
    assert sum(e["level"] == "warning" and "paused itself" in e["message"] for e in store.all("select * from events")) == 1


class YouTube:
    """Just enough of Google's client to answer collect()."""

    def __init__(self, videos):
        self.items, self.kind = videos, None

    def channels(self):
        self.kind = "channel"
        return self

    def videos(self):
        self.kind = "videos"
        return self

    def reports(self):
        self.kind = "report"
        return self

    list = query = lambda self, **k: self

    def execute(self):
        return {"channel": {"items": [{"statistics": {"subscriberCount": "5", "viewCount": "900", "videoCount": "3"}}]},
                "videos": {"items": self.items}, "report": {"rows": [["ok", 10, 55.0, 2.0, 1]]}}[self.kind]


def test_collect_notices_what_youtube_did_to_each_video(store, monkeypatch):
    for yid in ("ok", "gone", "hidden", "refused", "adult"):
        store.run("insert into videos(channel,status,youtube_id,visibility) values('history','published',?,'public')", yid)
    item = lambda i, status, rating=None: {"id": i, "statistics": {"viewCount": "7"}, "status": status,
                                            "contentDetails": {"contentRating": {"ytRating": rating} if rating else {}}}
    fine = {"uploadStatus": "processed", "privacyStatus": "public"}
    monkeypatch.setattr(youtube, "service", lambda cid, *a: YouTube([
        item("ok", fine), item("hidden", {**fine, "privacyStatus": "private"}), item("adult", fine, "ytAgeRestricted"),
        item("refused", {"uploadStatus": "rejected", "rejectionReason": "inappropriate", "privacyStatus": "public"})]))
    got = {i: (what, serious) for i, what, serious in youtube.collect("history", store)}
    assert set(got) == {"gone", "hidden", "refused", "adult"} and [got[i][1] for i in ("gone", "hidden", "refused", "adult")] == [True, True, True, False]
    assert "inappropriate" in got["refused"][0] and store.one("select views,retention from video_stats where youtube_id='ok'") == {"views": 7, "retention": 55.0}


def test_weekly_report_goes_out_once_with_every_channel(store, monkeypatch):
    sent = []
    monkeypatch.setattr(pipeline.alerts, "configured", lambda: True)
    monkeypatch.setattr(pipeline.alerts, "send", lambda store, key, subject, body, level="warning": sent.append(body))
    store.run("insert into channel_stats values('history','2026-12-25',100,5000,3)")
    store.run("insert into channel_stats values('history','2027-01-01',130,9000,4)")
    s = pipeline.Studio(store, Toolbox(store))
    s.report()
    s.report()
    assert len(sent) == 1 and "130 subscribers (+30), 9,000 views (+4,000)" in sent[0] and sent[0].count("\n") >= 6


def test_quality_critic_judges_by_the_viral_and_human_rules(ch):
    llm = Claude(Review=NO)
    assert not agents.script_critic(llm, ch, script).approved
    assert agents.rules("viral") in llm.asked[0]["system"] and agents.rules("human") in llm.asked[0]["system"]


def test_picture_reviewer_and_scout_are_shown_the_pictures(ch):
    llm = Claude(Review=OK, Playbook=Playbook(visual_rules=["v"], hook_patterns=["h"], avoid=[]))
    agents.video_critic(llm, ch, script, [b"one", b"two"])
    agents.scout(llm, ch, [{"title": "t", "views": 1}], [b"thumb"])
    assert llm.asked[0]["images"] == [b"one", b"two"] and "frame N:" in llm.asked[0]["system"] and llm.asked[1]["images"] == [b"thumb"]


def test_learner_is_given_the_numbers_and_old_lessons(ch):
    llm = Claude(Lessons=Lessons(lessons=["short hooks hold better"]))
    assert agents.learner(llm, ch, [{"title": "A", "views": 123456}], "old lesson").lessons
    assert "123456" in llm.asked[0]["prompt"] and "old lesson" in llm.asked[0]["prompt"]


def test_three_failed_drafts_drop_the_idea(store, ch):
    llm = Claude(Script=script, Review=NO)
    s = pipeline.Studio(store, None, llm)
    vid = store.run("insert into videos(channel,status,created) values('history','working',?)", stamp())
    got, why = s.approve_script(ch, idea("t", SEEN[:2]), "f", vid)
    assert got is None and "weak hook" in why and sum(a["schema"].__name__ == "Script" for a in llm.asked) == 3


class Tools:
    cfg = {"clips_per_video": 0}

    def __init__(self):
        self.remade = []

    def voice(self, lines, ch):
        return [np.zeros(24000)] * len(lines), "fake"

    def picture(self, prompt, ch, folder, attempt=0):
        if attempt:
            self.remade.append(prompt)
        return Path(f"{attempt}.png"), "fake"

    def moving(self, jobs, ch, folder):
        return []

    def music(self, script, ch, out):
        return None, "fake"


class Film:
    def __init__(self, timeline, total, pictures, clips=None, style=None):
        self.shots = [(s, p) for l in timeline for s, p in l["shots"]]
        self.ends, self.total = [s[0] for s in self.shots[1:]] + [total], total

    def still(self, k):
        return b"jpg"


def test_only_the_rejected_picture_is_made_again(store, ch, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(render, "Film", Film)
    monkeypatch.setattr(render, "render", lambda film, sound, out: Path(out).write_bytes(b"v") and out)
    monkeypatch.setattr(media, "soundtrack", lambda *a, **k: None)
    llm = Claude(Review=[Review(approved=False, score=50, problems=["frame 1: six fingers on the left hand"]), OK])
    tools, vid = Tools(), store.run("insert into videos(channel,status,created) values('history','working',?)", stamp())
    pipeline.Studio(store, tools, llm).produce(ch, script, vid)
    assert tools.remade == [[s.image_prompt for l in script.lines for s in l.shots][1]]
    assert store.one("select score from videos")["score"] == 90 and (tmp_path / "runs").exists()


def test_old_leftovers_are_cleared_but_the_backlog_is_kept(store, tmp_path):
    for n, (status, date) in enumerate([("rejected", "2020-01-01T00:00:00Z"), ("ready", "2020-01-01T00:00:00Z"), ("rejected", stamp())]):
        (tmp_path / str(n)).mkdir()
        store.run("insert into videos(channel,status,folder,created) values('history',?,?,?)", status, str(tmp_path / str(n)), date)
    pipeline.Studio(store, None).tidy()
    assert [(tmp_path / str(n)).exists() for n in range(3)] == [False, True, True]
    assert store.one("select folder from videos where id=1")["folder"] is None


def test_self_test_covers_all_30_agents_and_records_each_result(store, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "channels", lambda s, path=None: {"history": {"id": "history"}})
    monkeypatch.setattr(selftest, "channels", pipeline.channels)
    monkeypatch.setattr(selftest, "Toolbox", lambda s: None)

    def broken(b):
        raise RuntimeError("no sound")

    def needs_key(b):
        raise selftest.Skip("needs a key")
    monkeypatch.setattr(selftest, "CHECKS", {**{k: lambda b: "fine" for k in selftest.ORDER}, "voice": broken, "writer": needs_key})
    got = {r["id"]: r for r in selftest.run(store)}
    assert len(selftest.ROSTER) == len(got) == 30 and sum(r[2] == "thinking" for r in selftest.ROSTER) == 13
    assert (got["voice"]["status"], got["voice"]["detail"], got["writer"]["status"], got["editor"]["status"]) == ("failed", "no sound", "skipped", "passed")
    monkeypatch.setitem(selftest.CHECKS, "voice", lambda b: "fixed")
    selftest.run(store, ["voice"])
    shown = {a["id"]: a["status"] for a in selftest.roster(store)}
    assert shown["voice"] == "passed" and shown["writer"] == "skipped" and len(shown) == 30
    with pytest.raises(ValueError):
        selftest.run(store, ["nobody"])
