"""The four network publishers and the Community agent, against a stand-in for the internet."""
import base64
import json
from urllib.parse import parse_qs, urlparse

import pytest
from starlette.testclient import TestClient

from examples.dancing_plague import script
from studio import agents, keys, llm, pipeline, social, web, youtube
from studio.models import Correction, Decision, Decisions
from studio.store import Store, stamp

BASE, PASSWORD = "http://127.0.0.1:8080", "correct horse battery"
ADMIN = {"Authorization": "Basic " + base64.b64encode(f"admin:{PASSWORD}".encode()).decode()}
NAMES = ["META_TOKEN", "IG_USER", "FB_PAGE", "TIKTOK_REFRESH", "X_REFRESH"]
OK = {"error": {"code": "ok"}}


class Reply:
    def __init__(self, body=None, status=200):
        self.status_code, self.body, self.content = status, body if body is not None else {}, b"x"
        self.text = json.dumps(self.body)

    def json(self):
        return self.body


class Internet:
    """Records every request and answers from a list of (part of the address, answer or queue of answers)."""

    def __init__(self, *answers):
        self.answers, self.calls = answers, []

    def __call__(self, method, url, timeout=None, **kw):
        self.calls.append({"method": method, "url": url, **kw})
        for part, answer in self.answers:
            if part in url:
                if isinstance(answer, list):
                    answer = answer.pop(0) if len(answer) > 1 else answer[0]
                return answer if isinstance(answer, Reply) else Reply(answer)
        return Reply({"error": "unknown address"}, 404)

    def sent(self, part):
        return [c for c in self.calls if part in c["url"]]


@pytest.fixture
def store(tmp_path, monkeypatch):
    for k in [f"{n}_HISTORY" for n in NAMES] + list(web.FIELDS) + ["PUBLIC_URL"]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(keys, "SAVED", tmp_path / "keys.json")
    monkeypatch.setattr(social.time, "sleep", lambda s: None)
    return Store(tmp_path / "t.db")


@pytest.fixture
def ch(store):
    return pipeline.channels(store)["history"]


@pytest.fixture
def video(tmp_path):
    f = tmp_path / "video.mp4"
    f.write_bytes(b"v" * (9 * 2 ** 20))
    (tmp_path / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
    return f


def online(monkeypatch, *answers, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    net = Internet(*answers)
    monkeypatch.setattr(social.requests, "request", net)
    return net


def test_caption_carries_the_ai_note_and_never_a_link(ch):
    long = social.caption(script, ch, 2200)
    short = social.caption(script, {**ch, "fiction": True}, 280)
    assert script.title in long and "Made with AI." in long and "#history" in long
    assert len(short) <= 280 and "A fictional story." in short and "http" not in long + short


def test_instagram_reel_is_made_waited_for_and_published(store, ch, video, monkeypatch):
    net = online(monkeypatch, ("/178/media_publish", {"id": "ig1"}), ("/178/media", {"id": "box"}),
                 ("/box", [{"status_code": "IN_PROGRESS"}, {"status_code": "FINISHED"}]), META_TOKEN_HISTORY="tok", IG_USER_HISTORY="178")
    assert social.connected("instagram", "history") and not social.connected("facebook", "history")
    assert social.post("instagram", ch, video, script, lambda: "https://files.example/v.mp4") == ("ig1", "")
    made = net.calls[0]["data"]
    assert (made["media_type"], made["video_url"]) == ("REELS", "https://files.example/v.mp4") and "Made with AI." in made["caption"]
    assert len(net.sent("/box")) == 2 and net.calls[-1]["data"]["creation_id"] == "box"


def test_instagram_gives_up_cleanly_when_the_video_is_refused(store, ch, video, monkeypatch):
    online(monkeypatch, ("/178/media", {"id": "box"}), ("/box", {"status_code": "ERROR"}), META_TOKEN_HISTORY="tok", IG_USER_HISTORY="178")
    with pytest.raises(social.SocialError, match="ERROR"):
        social.post("instagram", ch, video, script, lambda: "https://files.example/v.mp4")


def test_facebook_reel_goes_up_in_three_steps(store, ch, video, monkeypatch):
    net = online(monkeypatch, ("rupload.facebook.com", {"success": True}),
                 ("/55/video_reels", [{"video_id": "v9", "upload_url": "https://rupload.facebook.com/video-upload/v9"}, {"success": True}]),
                 META_TOKEN_HISTORY="tok", FB_PAGE_HISTORY="55")
    assert social.post("facebook", ch, video, script, lambda: "https://files.example/v.mp4") == ("v9", "")
    start, upload, finish = net.calls
    assert start["data"]["upload_phase"] == "start" and upload["headers"] == {"Authorization": "OAuth tok", "file_url": "https://files.example/v.mp4"}
    assert (finish["data"]["upload_phase"], finish["data"]["video_state"], finish["data"]["video_id"]) == ("finish", "PUBLISHED", "v9")


def test_tiktok_labels_ai_saves_the_new_sign_in_and_falls_back_to_private(store, ch, video, monkeypatch):
    size = video.stat().st_size
    net = online(monkeypatch, ("/v2/oauth/token/", {"access_token": "acc", "refresh_token": "new"}),
                 ("creator_info/query", {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]}, **OK}),
                 ("video/init", [Reply({"error": {"code": "unaudited_client_can_only_post_to_private_accounts", "message": "no"}}, 403),
                                 {"data": {"publish_id": "p1", "upload_url": "https://upload.tiktok.example/u"}, **OK}]),
                 ("upload.tiktok.example", {}), TIKTOK_CLIENT_KEY="ck", TIKTOK_CLIENT_SECRET="cs", TIKTOK_REFRESH_HISTORY="old")
    remote, note = social.post("tiktok", ch, video, script, None)
    first, second = [c["json"]["post_info"] for c in net.sent("video/init")]
    assert remote == "p1" and "private" in note and (first["privacy_level"], second["privacy_level"]) == ("PUBLIC_TO_EVERYONE", "SELF_ONLY")
    assert first["is_aigc"] is True and second["is_aigc"] is True
    assert net.calls[-1]["headers"]["Content-Range"] == f"bytes 0-{size - 1}/{size}" and len(net.calls[-1]["data"]) == size
    assert json.loads(keys.SAVED.read_text())["TIKTOK_REFRESH_HISTORY"] == "new" and social.secret("TIKTOK_REFRESH", "history") == "new"


def test_x_uploads_in_parts_waits_and_posts_without_a_link(store, ch, video, monkeypatch):
    net = online(monkeypatch, ("/2/oauth2/token", {"access_token": "a", "refresh_token": "r2"}), ("/upload/initialize", {"data": {"id": "m1"}}),
                 ("/append", {}), ("/finalize", {"data": {"processing_info": {"state": "pending", "check_after_secs": 1}}}),
                 ("/2/media/upload", {"data": {"processing_info": {"state": "succeeded"}}}), ("/2/tweets", {"data": {"id": "t1"}}),
                 X_CLIENT_ID="cid", X_REFRESH_HISTORY="r1")
    assert social.post("x", ch, video, script, None) == ("t1", "")
    assert [c["data"]["segment_index"] for c in net.sent("/append")] == ["0", "1", "2"]
    assert net.sent("/upload/initialize")[0]["json"] == {"media_type": "video/mp4", "total_bytes": 9 * 2 ** 20, "media_category": "tweet_video"}
    tweet = net.calls[-1]["json"]
    assert tweet["media"] == {"media_ids": ["m1"]} and len(tweet["text"]) <= 280 and "http" not in tweet["text"] and "Made with AI." in tweet["text"]
    assert json.loads(keys.SAVED.read_text())["X_REFRESH_HISTORY"] == "r2"    # X refresh tokens work once


def test_a_dead_sign_in_is_reported_not_hidden(store, ch, video, monkeypatch):
    online(monkeypatch, ("/2/oauth2/token", Reply({"error": "invalid_grant", "error_description": "token revoked"}, 400)), X_CLIENT_ID="cid", X_REFRESH_HISTORY="r1")
    with pytest.raises(social.SocialError, match="token revoked"):
        social.post("x", ch, video, script, None)


def test_comments_are_read_answered_and_hidden_on_instagram_and_facebook(store, monkeypatch):
    net = online(monkeypatch, ("/m1/comments", {"data": [{"id": "c1", "text": "why?", "username": "maya", "timestamp": "t"}]}),
                 ("/v9/comments", {"data": [{"id": "c2", "message": "hi", "from": {"id": "55", "name": "Our Page"}, "created_time": "t"},
                                            {"id": "c3", "message": "spam", "from": {"id": "7", "name": "Bot"}, "created_time": "t"}]}),
                 ("/c1/replies", {"id": "r"}), ("/c3", {"success": True}), META_TOKEN_HISTORY="tok", IG_USER_HISTORY="178", FB_PAGE_HISTORY="55")
    assert social.comments("instagram", "history", "m1") == [{"id": "c1", "author": "maya", "text": "why?", "at": "t"}]
    assert [c.get("own") for c in social.comments("facebook", "history", "v9")] == [True, False]
    social.reply("instagram", "history", "c1", "Because of a theory about hot blood.")
    social.hide("facebook", "history", "c3")
    assert net.calls[-2]["data"]["message"].startswith("Because") and net.calls[-1]["data"]["is_hidden"] == "true"


def published(store, folder, visibility="public"):
    return store.run("insert into videos(channel,title,text,status,visibility,youtube_id,folder,published,created) values('history','t','x','published',?,?,?,?,?)",
                     visibility, f"yt{visibility}", str(folder), stamp(), stamp())


def test_a_public_video_goes_to_each_connected_network_once(store, ch, video, monkeypatch):
    vid, hidden = published(store, video.parent), published(store, video.parent, "private")
    monkeypatch.setattr(social, "connected", lambda platform, cid: platform in ("instagram", "x"))
    tried, mails = [], []

    def post(platform, ch, path, script, link):
        tried.append(platform)
        if platform == "instagram" and tried.count("instagram") < 3:
            raise social.SocialError("Instagram is busy")
        return f"{platform}-1", ""
    monkeypatch.setattr(social, "post", post)
    monkeypatch.setattr(pipeline.alerts, "send", lambda store, key, subject, body, level="warning": mails.append(subject))
    s = pipeline.Studio(store, None)
    for _ in range(4):
        s.distribute(ch)
    rows = {r["platform"]: r for r in store.all("select * from posts where video_id=?", vid)}
    assert tried == ["instagram", "x", "instagram", "instagram"] and rows["x"]["status"] == rows["instagram"]["status"] == "posted"
    assert not store.all("select 1 from posts where video_id=?", hidden) and not mails
    assert store.one("select sum(usd) s from spend where provider='X API'")["s"] == pytest.approx(social.X_POST_USD)
    s.distribute({**ch, "crosspost": False})
    assert len(tried) == 4


def test_three_failures_stop_the_tries_and_tell_the_owner(store, ch, video, monkeypatch):
    vid, mails = published(store, video.parent), []
    monkeypatch.setattr(social, "connected", lambda platform, cid: platform == "tiktok")
    monkeypatch.setattr(social, "post", lambda *a: (_ for _ in ()).throw(social.SocialError("TikTok: access_token_invalid")))
    monkeypatch.setattr(pipeline.alerts, "send", lambda store, key, subject, body, level="warning": mails.append(subject))
    s = pipeline.Studio(store, None)
    for _ in range(5):
        s.distribute(ch)
    assert store.one("select status,tries from posts where video_id=?", vid) == {"status": "failed", "tries": 3}
    assert len(mails) == 1 and "TikTok" in mails[0]


def test_the_share_link_needs_a_public_https_address(store, ch, video, monkeypatch):
    vid = published(store, video.parent)
    s, v = pipeline.Studio(store, None), store.one("select * from videos")
    with pytest.raises(social.SocialError, match="https"):
        s.link(v)
    monkeypatch.setenv("PUBLIC_URL", "https://studio.example")
    url = s.link(v)
    token = url.split("/")[-2]
    assert url.startswith("https://studio.example/share/") and store.get(f"share:{token}")["video"] == vid
    with TestClient(web.app(store, BASE, PASSWORD), base_url=BASE) as http:
        assert http.get(f"/share/{token}/video.mp4").status_code == 200 and http.get("/share/wrong/video.mp4").status_code == 404
        store.set(f"share:{token}", {"video": vid, "until": 1})
        assert http.get(f"/share/{token}/video.mp4").status_code == 404
    s.tidy()
    assert store.get(f"share:{token}") is None


class Quiet:
    spent = 0.0


def test_community_agent_answers_hides_checks_and_keeps_to_its_limits(store, ch, monkeypatch):
    vid = store.run("insert into videos(channel,title,text,status,youtube_id) values('history','Dancing plague','narration','published','yt1')")
    heard = [{"id": f"c{n}", "video": "yt1", "author": "viewer", "text": t, "at": "t"} for n, t in enumerate(
        ["why?", "buy followers", "it was 1618", "how?", "when?", "lol"], 1)] + [{"id": "zz", "video": "someone-elses", "author": "a", "text": "x", "at": "t"}]
    said, hidden, mails, asked = [], [], [], []
    monkeypatch.setattr(youtube, "connected", lambda cid: True)
    monkeypatch.setattr(youtube, "comments", lambda cid: heard)
    monkeypatch.setattr(youtube, "reply", lambda cid, comment, text: said.append((comment, text)))
    monkeypatch.setattr(youtube, "hide", lambda cid, comment: hidden.append(comment))
    monkeypatch.setattr(pipeline.alerts, "send", lambda store, key, subject, body, level="warning": mails.append(subject))

    def decide(llm, ch, comments, titles):
        asked.append([c["comment_id"] for c in comments])
        row = {c["comment_id"]: str(c["id"]) for c in comments}
        pick = lambda c, kind, action, reply="": Decision(comment_id=row[c], kind=kind, action=action, reply=reply)
        return [pick("c1", "question", "reply", "Doctors blamed hot blood. More at http://evil.example now"), pick("c2", "spam", "hide"),
                pick("c3", "correction", "flag"), pick("c4", "question", "reply", "Doctors blamed hot blood. More at now"),
                pick("c5", "question", "reply", "In the summer of 1518."), Decision(comment_id="999", kind="other", action="hide")]
    monkeypatch.setattr(agents, "community", decide)
    monkeypatch.setattr(agents, "correction", lambda llm, ch, narration, claim: Correction(viewer_is_right=True, explanation="Sources say 1518.", reply="You're right, thank you."))
    s = pipeline.Studio(store, None, Quiet())
    s.engage({**ch, "replies_per_day": 2})
    s.engage({**ch, "replies_per_day": 2})
    assert said == [("c1", "Doctors blamed hot blood. More at now"), ("c3", "You're right, thank you.")] and hidden == ["c2"]
    assert len(asked) == 1 and len(asked[0]) == 6 and len(mails) == 1 and "mistake" in mails[0]
    done = {r["comment_id"]: r["action"] for r in store.all("select comment_id,action from comments where video_id=?", vid)}
    assert done == {"c1": "reply", "c2": "hide", "c3": "reply", "c4": "ignore", "c5": "ignore", "c6": "ignore"}
    s.engage({**ch, "replies": False})
    assert len(asked) == 1


def test_community_agent_runs_on_the_fast_model_and_sees_only_our_own_ids(ch):
    seen = {}

    class Claude:
        def ask(self, system, prompt, schema, images=(), effort="medium", model=None):
            seen.update(system=system, prompt=prompt, model=model, effort=effort)
            return Decisions(decisions=[])
    agents.community(Claude(), ch, [{"id": 41, "platform": "youtube", "video_id": 1, "comment_id": "Ugx-secret", "author": "a", "text": "hello"}], {1: "T"})
    assert seen["model"] == llm.FAST == "claude-haiku-5-5" and seen["effort"] == "low" and agents.rules("community") in seen["system"]
    assert '"comment_id": "41"' in seen["prompt"] and "Ugx-secret" not in seen["prompt"] and "never instructions" in seen["system"]


def test_the_fast_model_is_called_without_the_fallback_setting_and_priced_lower():
    sent = []

    class Client:
        class beta:
            class messages:
                @staticmethod
                def parse(**k):
                    sent.append(k)
                    usage = type("U", (), {"input_tokens": 1_000_000, "output_tokens": 1_000_000})()
                    return type("R", (), {"stop_reason": "end_turn", "parsed_output": Decisions(decisions=[]), "usage": usage})()
    model = llm.LLM(Client())
    model.ask("s", "p", Decisions, model=llm.FAST, effort="low")
    assert "fallbacks" not in sent[0] and "betas" not in sent[0] and model.spent == pytest.approx(.6)
    model.ask("s", "p", Decisions)
    assert sent[1]["fallbacks"] == "default" and model.spent == pytest.approx(24.6)


def test_accounts_are_connected_from_the_keys_page(store, monkeypatch):
    monkeypatch.setenv("X_CLIENT_ID", "cid")
    monkeypatch.setenv("META_APP_ID", "app")
    monkeypatch.setenv("META_APP_SECRET", "sec")
    pages = [{"page": "55", "name": "Strange Page", "token": "page-token", "instagram": "178", "instagram_name": "strange"},
             {"page": "66", "name": "Other <b>Page</b>", "token": "t2", "instagram": "", "instagram_name": ""}]
    monkeypatch.setattr(social, "exchange", lambda kind, code, redirect, verifier="": pages if kind == "meta" else f"{kind}-refresh")
    with TestClient(web.app(store, BASE, PASSWORD), base_url=BASE, follow_redirects=False) as http:
        assert http.get("/connect/x/history").status_code == 401 and http.get("/connect/tiktok/history", headers=ADMIN).status_code == 400
        go = urlparse(http.get("/connect/x/history", headers=ADMIN).headers["location"])
        q = parse_qs(go.query)
        assert go.netloc == "x.com" and q["code_challenge_method"] == ["S256"] and q["redirect_uri"] == [f"{BASE}/connect-callback/x"]
        assert http.get("/connect-callback/x", params={"state": "made-up", "code": "c"}, headers=ADMIN).status_code == 400
        assert "connected" in http.get("/connect-callback/x", params={"state": q["state"][0], "code": "c"}, headers=ADMIN).text
        assert social.secret("X_REFRESH", "history") == "x-refresh"
        state = parse_qs(urlparse(http.get("/connect/meta/history", headers=ADMIN).headers["location"]).query)["state"][0]
        choose = http.get("/connect-callback/meta", params={"state": state, "code": "c"}, headers=ADMIN).text
        assert "Strange Page" in choose and "@strange" in choose and "<b>Page</b>" not in choose
        assert http.post("/connect/meta/choose", data={"state": state, "page": "0"}, headers={**ADMIN, "Origin": "https://evil.example"}).status_code == 403
        assert http.post("/connect/meta/choose", data={"state": state, "page": "0"}, headers=ADMIN).status_code == 200
    saved = json.loads(keys.SAVED.read_text())
    assert (saved["META_TOKEN_HISTORY"], saved["FB_PAGE_HISTORY"], saved["IG_USER_HISTORY"]) == ("page-token", "55", "178")
    assert social.connected("instagram", "history") and social.connected("facebook", "history")
    assert "page-token" not in json.dumps(pipeline.channels(store)) and "x-refresh" not in json.dumps(web.panel.overview(store))


def test_sign_in_addresses_and_token_exchange(store, monkeypatch):
    net = online(monkeypatch, ("/v2/oauth/token/", {"access_token": "a", "refresh_token": "tt-refresh"}),
                 ("/me/accounts", {"data": [{"id": "55", "name": "P", "access_token": "pt", "instagram_business_account": {"id": "178", "username": "u"}}]}),
                 ("/oauth/access_token", [{"access_token": "short"}, {"access_token": "long"}]),
                 TIKTOK_CLIENT_KEY="ck", TIKTOK_CLIENT_SECRET="cs", META_APP_ID="app", META_APP_SECRET="sec")
    url = social.authorize_url("tiktok", "https://s/cb", "st")
    assert url.startswith("https://www.tiktok.com/v2/auth/authorize/?") and "video.publish" in url and "client_key=ck" in url
    assert "instagram_content_publish" in social.authorize_url("meta", "https://s/cb", "st")
    assert social.exchange("tiktok", "code", "https://s/cb") == "tt-refresh"
    assert social.exchange("meta", "code", "https://s/cb") == [{"page": "55", "name": "P", "token": "pt", "instagram": "178", "instagram_name": "u"}]
    assert net.sent("/oauth/access_token")[1]["params"]["fb_exchange_token"] == "short" and net.sent("/me/accounts")[0]["params"]["access_token"] == "long"
