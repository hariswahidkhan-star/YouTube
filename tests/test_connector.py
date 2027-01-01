import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np
import pytest
from starlette.testclient import TestClient

from examples.dancing_plague import script
from studio import keys, pipeline, web, youtube
from studio.store import Store

BASE, PASSWORD = "http://127.0.0.1:8080", "correct horse battery"
ADMIN = {"Authorization": "Basic " + base64.b64encode(f"admin:{PASSWORD}".encode()).decode()}


@pytest.fixture
def store(tmp_path, monkeypatch):
    for k in list(web.FIELDS) + [youtube.token_name("history")]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(keys, "SAVED", tmp_path / "keys.json")
    return Store(tmp_path / "t.db")


@pytest.fixture
def http(store):
    with TestClient(web.app(store, BASE, PASSWORD), base_url=BASE, follow_redirects=False) as c:
        yield c


def register(http, uri="https://claude.ai/api/mcp/auth_callback"):
    return http.post("/register", json={"redirect_uris": [uri], "token_endpoint_auth_method": "none",
                                        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]})


def connect(http):
    cid, verifier = register(http).json()["client_id"], "v" * 50
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    uri = "https://claude.ai/api/mcp/auth_callback"
    r = http.get("/authorize", params={"client_id": cid, "redirect_uri": uri, "response_type": "code", "code_challenge": challenge,
                                       "code_challenge_method": "S256", "state": "s", "scope": "studio"})
    page = r.headers["location"]
    assert "claude.ai" in http.get(page).text
    assert http.post(page, data={"password": "wrong"}).status_code == 403
    back = parse_qs(urlparse(http.post(page, data={"password": PASSWORD}).headers["location"]).query)
    t = http.post("/token", data={"grant_type": "authorization_code", "code": back["code"][0], "client_id": cid,
                                  "redirect_uri": uri, "code_verifier": verifier}).json()
    return cid, t


@pytest.fixture
def call(http):
    token = connect(http)[1]["access_token"]

    def go(tool, /, **args):
        r = http.post("/mcp", headers={"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"},
                      json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}})
        r = r.json()["result"]
        if not r.get("isError") and r["content"][0]["type"] == "text":
            r["data"] = json.loads(r["content"][0]["text"]) if len(r["content"]) == 1 else None
        return r
    return go


def test_nothing_is_open_without_signing_in(http):
    assert http.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    for path in ("/", "/keys", "/api/overview", "/media/1/video.mp4", "/youtube/history"):
        assert http.get(path).status_code == 401
    assert http.get("/", headers=ADMIN).status_code == 200


def test_only_claude_may_register(http):
    assert register(http, "https://evil.example/cb").status_code == 400


def test_refresh_replaces_the_token(http):
    cid, t = connect(http)
    ask = {"grant_type": "refresh_token", "refresh_token": t["refresh_token"], "client_id": cid}
    assert http.post("/token", data=ask).json()["access_token"] != t["access_token"]
    assert http.post("/token", data=ask).status_code == 400


def test_five_wrong_passwords_lock_the_door(http):
    bad = {"Authorization": "Basic " + base64.b64encode(b"admin:nope").decode()}
    for _ in range(5):
        http.get("/", headers=bad)
    assert http.get("/", headers=ADMIN).status_code == 401


def test_panel_change_needs_same_site(http, store):
    body = {"kind": "paused", "value": True}
    assert http.post("/api/change", headers=ADMIN, json=body).status_code == 403
    assert http.post("/api/change", headers={**ADMIN, "X-Studio": "1", "Origin": "https://evil.example"}, json=body).status_code == 403
    assert http.post("/api/change", headers={**ADMIN, "X-Studio": "1"}, json=body).status_code == 200 and store.get("paused")


def test_keys_are_saved_but_never_shown(http, store, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "")
    assert http.post("/keys", headers=ADMIN, data={"FAL_KEY": "super-secret-1"}).status_code == 200
    assert json.loads(keys.SAVED.read_text()) == {"FAL_KEY": "super-secret-1"} and keys.SAVED.stat().st_mode & 0o77 == 0
    assert "super-secret-1" not in http.get("/keys", headers=ADMIN).text + http.get("/api/overview", headers=ADMIN).text


def test_script_from_chat_to_upload(call, store, tmp_path, monkeypatch):
    brief = call("writing_brief", channel_id="history")
    assert "viral" in brief["content"][0]["text"]
    sent = call("create_video", channel_id="history", script=script.model_dump())["data"]
    assert sent["accepted"]
    s = pipeline.Studio(store, None)

    def produce(ch, sc, vid, review):
        (tmp_path / "script.json").write_text(sc.model_dump_json())
        w = cv2.VideoWriter(str(tmp_path / "video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10, (108, 192))
        for k in range(20):
            w.write(np.full((192, 108, 3), k * 10, np.uint8))
        w.release()
        store.update(vid, folder=str(tmp_path), seconds=36)
    monkeypatch.setattr(s, "produce", produce)
    s.jobs()
    done = call("request_status", request_id=sent["request_id"])["data"]
    assert done["status"] == "done" and done["video"]["status"] == "ready"
    vid = done["video_id"]
    assert call("video_frames", video_id=vid)["content"][0]["type"] == "image"
    assert store.one("select approved a from videos")["a"] == 0
    call("approve_video", video_id=vid)
    assert call("studio_overview")["data"]["channels"][0]["waiting"] == 1
    assert call("publish_video", video_id=vid, visibility="private")["isError"]     # YouTube not connected
    monkeypatch.setattr(youtube, "connected", lambda c: True)
    seen = {}
    monkeypatch.setattr(youtube, "upload", lambda c, p, body: seen.update(body) or "yt1")
    call("publish_video", video_id=vid, visibility="private")
    s.jobs()
    assert seen["status"]["privacyStatus"] == "private" and store.one("select status from videos")["status"] == "published"
    again = call("create_video", channel_id="history", script=script.model_dump())["data"]
    assert not again["accepted"] and "similar" in again["fix"][0]


def test_settings_through_the_connector(call, store):
    call("change_channel", channel_id="history", shorts_per_day=2, name="New Name")
    ch = pipeline.channels(store)["history"]
    assert ch["shorts_per_day"] == 2 and ch["name"] == "New Name"
    assert call("change_channel", channel_id="history", shorts_per_day=99)["isError"]
    call("change_tools", monthly_budget_usd=20)
    assert store.get("monthly_budget_usd") == 20
    for t in ("studio_overview", "activity", "list_videos", "setup_links"):
        assert not call(t).get("isError")
    assert not call("channel_report", channel_id="history").get("isError")
