"""Upload, statistics and niche search through YouTube's official API."""
import os
import urllib.request
from datetime import timedelta

from .store import now, stamp

SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",    # force-ssl is for comments
          "https://www.googleapis.com/auth/yt-analytics.readonly"]


def token_name(cid):
    return f"YT_REFRESH_TOKEN_{cid.upper()}"


def connected(cid):
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", token_name(cid)))


def service(cid, name="youtube", version="v3"):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ[token_name(cid)], client_id=os.environ["YT_CLIENT_ID"],
                    client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    return build(name, version, credentials=c, cache_discovery=False, static_discovery=True)


def upload_body(script, ch):
    note = "Visuals and voice in this video were made with AI."
    if ch.get("fiction"):
        note = "This is a fictional story. " + note
    clean = lambda t: t.replace("<", "").replace(">", "")
    return {
        "snippet": {"title": clean(script.title)[:100], "description": clean(f"{script.description}\n\n{note}")[:4900],
                    "tags": [t[:30] for t in script.tags[:12]], "categoryId": "24" if ch.get("fiction") else "27",
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": ch["publish"], "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }


def upload(cid, path, body):
    from googleapiclient.http import MediaFileUpload
    req = service(cid).videos().insert(part="snippet,status", body=body,
                                       media_body=MediaFileUpload(str(path), mimetype="video/mp4", resumable=True))
    done = None
    while done is None:
        _, done = req.next_chunk(num_retries=5)
    yt, yid = service(cid), done["id"]
    got = yt.videos().list(part="status", id=yid).execute()["items"]
    if not got or got[0]["status"].get("containsSyntheticMedia") is not True:    # the AI label is reported not to stick on every upload
        yt.videos().update(part="status", body={"id": yid, "status": body["status"]}).execute()
    return yid


def collect(cid, store):
    """Save today's numbers for the channel and each video. Returns [(youtube id, what YouTube did, serious)]."""
    yt, day = service(cid), now().strftime("%Y-%m-%d")
    c = yt.channels().list(part="statistics", mine=True).execute()["items"][0]["statistics"]
    store.run("insert or replace into channel_stats values(?,?,?,?,?)", cid, day, int(c.get("subscriberCount", 0)),
              int(c["viewCount"]), int(c["videoCount"]))
    ours = {r["youtube_id"]: r["visibility"] for r in store.all(
        "select youtube_id,visibility from videos where channel=? and status='published' and youtube_id is not null order by id desc limit 200", cid)}
    ids, extra, seen, trouble = list(ours), {}, set(), []
    if ids:
        rows = service(cid, "youtubeAnalytics", "v2").reports().query(
            ids="channel==MINE", startDate=(now() - timedelta(days=365)).strftime("%Y-%m-%d"), endDate=day, dimensions="video",
            metrics="views,averageViewPercentage,estimatedMinutesWatched,subscribersGained", sort="-views", maxResults=200).execute()
        extra = {r[0]: r[2:] for r in rows.get("rows", [])}
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="statistics,status,contentDetails", id=",".join(ids[i:i + 50])).execute()["items"]:
            s, e, st = v["statistics"], extra.get(v["id"], [None, None, None]), v["status"]
            seen.add(v["id"])
            store.run("insert or replace into video_stats values(?,?,?,?,?,?,?,?)", v["id"], day, int(s.get("viewCount", 0)),
                      int(s.get("likeCount", 0)), int(s.get("commentCount", 0)), *e)
            if st.get("uploadStatus") in ("rejected", "failed", "deleted"):
                trouble.append((v["id"], f"YouTube marked it {st['uploadStatus']}: {st.get('rejectionReason') or st.get('failureReason') or 'no reason given'}", True))
            elif st.get("privacyStatus") == "private" and ours[v["id"]] == "public":
                trouble.append((v["id"], "it was uploaded as public and is now private", True))
            elif v.get("contentDetails", {}).get("contentRating", {}).get("ytRating") == "ytAgeRestricted":
                trouble.append((v["id"], "YouTube put an age restriction on it", False))
    return trouble + [(i, "it is no longer on YouTube", True) for i in ids if i not in seen]


def comments(cid):
    """The fifty newest comments on the channel's videos, without the channel's own."""
    yt = service(cid)
    me = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    rows = yt.commentThreads().list(part="snippet", allThreadsRelatedToChannelId=me, order="time", maxResults=50, textFormat="plainText").execute()
    out = []
    for r in rows.get("items", []):
        top = r["snippet"]["topLevelComment"]
        s = top["snippet"]
        if (s.get("authorChannelId") or {}).get("value") != me:
            out.append({"id": top["id"], "video": r["snippet"].get("videoId"), "author": s.get("authorDisplayName", ""),
                        "text": s.get("textOriginal") or s.get("textDisplay", ""), "at": s.get("publishedAt", "")})
    return out


def reply(cid, comment_id, text):
    service(cid).comments().insert(part="snippet", body={"snippet": {"parentId": comment_id, "textOriginal": text}}).execute()


def hide(cid, comment_id):
    """Held for review, not deleted, so the owner can bring it back."""
    service(cid).comments().setModerationStatus(id=comment_id, moderationStatus="heldForReview").execute()


def top_shorts(ch):
    """Most watched Shorts of the last 30 days for this niche, with their cover frames."""
    yt = service(ch["id"])
    found = yt.search().list(part="id", q=ch["search"], type="video", videoDuration="short", order="viewCount", maxResults=20,
                             relevanceLanguage=ch["language"], publishedAfter=stamp(now() - timedelta(days=30))).execute()["items"]
    if not found:
        return [], []
    items = yt.videos().list(part="snippet,statistics", id=",".join(f["id"]["videoId"] for f in found)).execute()["items"]
    hits, thumbs = [], []
    for v in items[:12]:
        t = v["snippet"]["thumbnails"]
        with urllib.request.urlopen((t.get("high") or t["default"])["url"], timeout=30) as r:
            thumbs.append(r.read())
        hits.append({"title": v["snippet"]["title"], "views": int(v["statistics"].get("viewCount", 0))})
    return hits, thumbs


def sign_in(redirect):
    """Google's sign-in flow for a channel owner; the callback lands on this server."""
    from google_auth_oauthlib.flow import Flow
    conf = {"web": {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token"}}
    return Flow.from_client_config(conf, SCOPES, redirect_uri=redirect)
