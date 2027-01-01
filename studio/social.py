"""Puts each finished video on Instagram, Facebook, TikTok and X through their official APIs, and reads and answers
comments where the API allows it. Every channel has its own account on each network."""
import base64
import hashlib
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse

import requests

from . import keys

NAMES = {"instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "x": "X"}
TALKS = ("youtube", "instagram", "facebook")    # TikTok's posting API has no comments; on X every read costs money
GRAPH, TIKTOK, X = "https://graph.facebook.com", "https://open.tiktokapis.com", "https://api.x.com"
NEEDS = {"instagram": ("META_TOKEN", "IG_USER"), "facebook": ("META_TOKEN", "FB_PAGE"), "tiktok": ("TIKTOK_REFRESH",), "x": ("X_REFRESH",)}
APP = {"instagram": (), "facebook": (), "tiktok": ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"), "x": ("X_CLIENT_ID",)}
SCOPES = {"meta": "pages_show_list,pages_read_engagement,pages_manage_posts,pages_manage_engagement,pages_read_user_content,"
                  "instagram_basic,instagram_content_publish,instagram_manage_comments,business_management",
          "tiktok": "user.info.basic,video.publish", "x": "tweet.read tweet.write users.read media.write offline.access"}
X_POST_USD = .015    # pay-per-use price of one post without a link, as reported in late 2026


class SocialError(RuntimeError):
    pass


def secret(name, cid):
    return os.environ.get(f"{name}_{cid.upper()}", "")


def connected(platform, cid):
    return all(secret(n, cid) for n in NEEDS[platform]) and all(os.environ.get(k) for k in APP[platform])


def call(method, url, ok=(200, 201), timeout=120, **kw):
    try:
        r = requests.request(method, url, timeout=timeout, **kw)
    except requests.RequestException as e:
        raise SocialError(f"network: {type(e).__name__}") from None    # the message could hold a token
    if r.status_code not in ok:
        raise SocialError(f"{urlparse(url).netloc} answered {r.status_code}: {r.text[:300]}")
    try:
        return r.json() if r.content else {}
    except ValueError:
        return {}


def caption(script, ch, limit):
    """The same words as on YouTube, cut to what the network allows. Never a link: X charges thirteen times more for one."""
    tags = " ".join("#" + re.sub(r"[^A-Za-z0-9]", "", t) for t in script.tags[:3] if re.sub(r"[^A-Za-z0-9]", "", t))
    note = "Made with AI." + (" A fictional story." if ch.get("fiction") else "")
    full = f"{script.title}\n\n{script.description}\n\n{note} {tags}".strip()
    return full if len(full) <= limit else f"{script.title[:limit - len(note) - 2]}\n{note}"


# ---------- posting ----------
def instagram(cid, video, script, ch, link):
    user, token = secret("IG_USER", cid), secret("META_TOKEN", cid)
    box = call("POST", f"{GRAPH}/{user}/media", data={"media_type": "REELS", "video_url": link(), "caption": caption(script, ch, 2200),
                                                       "share_to_feed": "true", "access_token": token})["id"]
    for _ in range(60):
        state = call("GET", f"{GRAPH}/{box}", params={"fields": "status_code", "access_token": token}).get("status_code")
        if state == "FINISHED":
            return call("POST", f"{GRAPH}/{user}/media_publish", data={"creation_id": box, "access_token": token})["id"], ""
        if state in ("ERROR", "EXPIRED"):
            raise SocialError(f"Instagram could not process the video ({state})")
        time.sleep(5)
    raise SocialError("Instagram was still processing the video after five minutes")


def facebook(cid, video, script, ch, link):
    page, token = secret("FB_PAGE", cid), secret("META_TOKEN", cid)
    start = call("POST", f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": token})
    call("POST", start["upload_url"], headers={"Authorization": f"OAuth {token}", "file_url": link()}, timeout=600)
    call("POST", f"{GRAPH}/{page}/video_reels", data={"upload_phase": "finish", "video_id": start["video_id"], "video_state": "PUBLISHED",
                                                       "description": caption(script, ch, 2200), "access_token": token})
    return start["video_id"], ""


def tiktok_call(path, token, body=None):
    got = call("POST", f"{TIKTOK}{path}", ok=(200, 400, 401, 403), json=body or {},
               headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
    code = got.get("error", {}).get("code", "ok")
    if code != "ok":
        raise SocialError(f"TikTok: {code}: {got['error'].get('message', '')}")
    return got.get("data", {})


def tiktok_token(cid):
    got = call("POST", f"{TIKTOK}/v2/oauth/token/", ok=(200, 400, 401), data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": secret("TIKTOK_REFRESH", cid)})
    if "access_token" not in got:
        raise SocialError(f"TikTok refused the saved sign-in: {got.get('error_description') or got.get('error') or 'no reason given'}")
    if got.get("refresh_token"):    # each renewal can hand back a new one, and the old one then stops working
        keys.save({f"TIKTOK_REFRESH_{cid.upper()}": got["refresh_token"]})
    return got["access_token"]


def tiktok(cid, video, script, ch, link):
    token, size = tiktok_token(cid), Path(video).stat().st_size
    if size > 64 * 2 ** 20:
        raise SocialError("the video is over 64 MB, too large for a one-part upload")
    allowed = tiktok_call("/v2/post/publish/creator_info/query/", token).get("privacy_level_options", [])
    post = {"title": caption(script, ch, 2200), "disable_duet": False, "disable_comment": False, "disable_stitch": False, "is_aigc": True}
    source, note = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}, ""
    try:
        if "PUBLIC_TO_EVERYONE" not in allowed:
            raise SocialError("unaudited_client: this account does not offer public posts to the app")
        start = tiktok_call("/v2/post/publish/video/init/", token, {"post_info": {**post, "privacy_level": "PUBLIC_TO_EVERYONE"}, "source_info": source})
    except SocialError as e:
        if "unaudited_client" not in str(e):
            raise
        start = tiktok_call("/v2/post/publish/video/init/", token, {"post_info": {**post, "privacy_level": "SELF_ONLY"}, "source_info": source})
        note = " as private: TikTok has not audited the app yet, so only you can see it"
    call("PUT", start["upload_url"], ok=(200, 201, 206), timeout=600, data=Path(video).read_bytes(),
         headers={"Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    return start["publish_id"], note


def x_token(cid):
    basic = (os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]) if os.environ.get("X_CLIENT_SECRET") else None
    got = call("POST", f"{X}/2/oauth2/token", ok=(200, 400, 401), auth=basic, data={
        "grant_type": "refresh_token", "refresh_token": secret("X_REFRESH", cid), "client_id": os.environ["X_CLIENT_ID"]})
    if "access_token" not in got:
        raise SocialError(f"X refused the saved sign-in: {got.get('error_description') or got.get('error') or 'no reason given'}")
    if got.get("refresh_token"):    # X refresh tokens work once
        keys.save({f"X_REFRESH_{cid.upper()}": got["refresh_token"]})
    return got["access_token"]


def x(cid, video, script, ch, link):
    head, data, part = {"Authorization": f"Bearer {x_token(cid)}"}, Path(video).read_bytes(), 4 * 2 ** 20
    media = call("POST", f"{X}/2/media/upload/initialize", headers=head,
                 json={"media_type": "video/mp4", "total_bytes": len(data), "media_category": "tweet_video"})["data"]["id"]
    for n, at in enumerate(range(0, len(data), part)):
        call("POST", f"{X}/2/media/upload/{media}/append", ok=(200, 201, 204), headers=head, timeout=600, data={"segment_index": str(n)},
             files={"media": ("video.mp4", data[at:at + part], "video/mp4")})
    info = call("POST", f"{X}/2/media/upload/{media}/finalize", headers=head).get("data", {}).get("processing_info")
    for _ in range(60):
        if not info or info.get("state") == "succeeded":
            break
        if info.get("state") == "failed":
            raise SocialError(f"X could not process the video: {info.get('error', {}).get('message', 'no reason given')}")
        time.sleep(min(info.get("check_after_secs", 5), 30))
        info = call("GET", f"{X}/2/media/upload", headers=head, params={"media_id": media, "command": "STATUS"}).get("data", {}).get("processing_info")
    else:
        raise SocialError("X was still processing the video after several minutes")
    text = caption(script, ch, 280)
    return call("POST", f"{X}/2/tweets", headers=head, json={"text": text, "media": {"media_ids": [media]}})["data"]["id"], ""


POSTERS = {"instagram": instagram, "facebook": facebook, "tiktok": tiktok, "x": x}


def post(platform, ch, video, script, link):
    """Returns (the network's id for the post, a note for the log). `link` gives a public address of the file when called."""
    return POSTERS[platform](ch["id"], video, script, ch, link)


def whoami(platform, cid):
    """A harmless read that proves the saved sign-in still works."""
    token = secret("META_TOKEN", cid)
    if platform == "instagram":
        return call("GET", f"{GRAPH}/{secret('IG_USER', cid)}", params={"fields": "username", "access_token": token})["username"]
    if platform == "facebook":
        return call("GET", f"{GRAPH}/{secret('FB_PAGE', cid)}", params={"fields": "name", "access_token": token})["name"]
    if platform == "tiktok":
        return tiktok_call("/v2/post/publish/creator_info/query/", tiktok_token(cid)).get("creator_nickname", "connected")
    return call("GET", f"{X}/2/users/me", headers={"Authorization": f"Bearer {x_token(cid)}"})["data"]["username"]


# ---------- comments ----------
def comments(platform, cid, remote_id):
    token = secret("META_TOKEN", cid)
    if platform == "instagram":
        rows = call("GET", f"{GRAPH}/{remote_id}/comments", params={"fields": "id,text,username,timestamp", "access_token": token}).get("data", [])
        return [{"id": r["id"], "author": r.get("username", ""), "text": r.get("text", ""), "at": r.get("timestamp", "")} for r in rows]
    rows = call("GET", f"{GRAPH}/{remote_id}/comments", params={"fields": "id,message,from,created_time", "access_token": token}).get("data", [])
    return [{"id": r["id"], "author": (r.get("from") or {}).get("name", ""), "text": r.get("message", ""), "at": r.get("created_time", ""),
             "own": (r.get("from") or {}).get("id") == secret("FB_PAGE", cid)} for r in rows]


def reply(platform, cid, comment_id, text):
    edge = "replies" if platform == "instagram" else "comments"
    call("POST", f"{GRAPH}/{comment_id}/{edge}", data={"message": text, "access_token": secret("META_TOKEN", cid)})


def hide(platform, cid, comment_id):
    call("POST", f"{GRAPH}/{comment_id}", data={"hide" if platform == "instagram" else "is_hidden": "true", "access_token": secret("META_TOKEN", cid)})


# ---------- connecting an account, once ----------
def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def authorize_url(kind, redirect, state, verifier=""):
    if kind == "meta":
        return "https://www.facebook.com/dialog/oauth?" + urlencode({"client_id": os.environ["META_APP_ID"], "redirect_uri": redirect, "state": state,
                                                                      "response_type": "code", "scope": SCOPES["meta"]})
    if kind == "tiktok":
        return "https://www.tiktok.com/v2/auth/authorize/?" + urlencode({"client_key": os.environ["TIKTOK_CLIENT_KEY"], "redirect_uri": redirect,
                                                                         "state": state, "response_type": "code", "scope": SCOPES["tiktok"]})
    return "https://x.com/i/oauth2/authorize?" + urlencode({"client_id": os.environ["X_CLIENT_ID"], "redirect_uri": redirect, "state": state,
                                                            "response_type": "code", "scope": SCOPES["x"], "code_challenge": challenge(verifier),
                                                            "code_challenge_method": "S256"})


def exchange(kind, code, redirect, verifier=""):
    """Turn the code from the sign-in page into what is saved. For Meta: the Pages the person manages, each with its own token."""
    if kind == "meta":
        app = {"client_id": os.environ["META_APP_ID"], "client_secret": os.environ["META_APP_SECRET"]}
        short = call("GET", f"{GRAPH}/oauth/access_token", params={**app, "redirect_uri": redirect, "code": code})["access_token"]
        long = call("GET", f"{GRAPH}/oauth/access_token", params={**app, "grant_type": "fb_exchange_token", "fb_exchange_token": short})["access_token"]
        pages = call("GET", f"{GRAPH}/me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}",
                                                           "access_token": long, "limit": 100}).get("data", [])
        return [{"page": p["id"], "name": p.get("name", ""), "token": p["access_token"], "instagram": (p.get("instagram_business_account") or {}).get("id", ""),
                 "instagram_name": (p.get("instagram_business_account") or {}).get("username", "")} for p in pages]
    if kind == "tiktok":
        got = call("POST", f"{TIKTOK}/v2/oauth/token/", ok=(200, 400, 401), data={
            "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"], "code": code,
            "grant_type": "authorization_code", "redirect_uri": redirect})
    else:
        basic = (os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]) if os.environ.get("X_CLIENT_SECRET") else None
        got = call("POST", f"{X}/2/oauth2/token", ok=(200, 400, 401), auth=basic, data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "code_verifier": verifier, "client_id": os.environ["X_CLIENT_ID"]})
    if not got.get("refresh_token"):
        raise SocialError(f"the sign-in was not completed: {got.get('error_description') or got.get('error') or 'no refresh token came back'}")
    return got["refresh_token"]
