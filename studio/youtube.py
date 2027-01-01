"""Upload, statistics and niche search through YouTube's official API."""
import os
import urllib.request
from datetime import timedelta

from .store import now, stamp

SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/yt-analytics.readonly"]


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
    note = {"hi": "इस वीडियो के दृश्य और आवाज़ AI से बनाए गए हैं।", "en": "Visuals and voice in this video were made with AI."}[ch["language"]]
    if ch.get("fiction"):
        note = {"hi": "यह एक काल्पनिक कहानी है। ", "en": "This is a fictional story. "}[ch["language"]] + note
    clean = lambda t: t.replace("<", "").replace(">", "")
    return {
        "snippet": {"title": clean(script.title)[:100], "description": clean(f"{script.description}\n\n{note}")[:4900],
                    "tags": [t[:30] for t in script.tags[:12]], "categoryId": "24" if ch.get("fiction") else "27",
                    "defaultLanguage": ch["language"], "defaultAudioLanguage": ch["language"]},
        "status": {"privacyStatus": ch["publish"], "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }


def upload(cid, path, body):
    from googleapiclient.http import MediaFileUpload
    req = service(cid).videos().insert(part="snippet,status", body=body,
                                       media_body=MediaFileUpload(str(path), mimetype="video/mp4", resumable=True))
    done = None
    while done is None:
        _, done = req.next_chunk(num_retries=5)
    return done["id"]


def collect(cid, store):
    """Save today's numbers for the channel and each of its videos."""
    yt, day = service(cid), now().strftime("%Y-%m-%d")
    c = yt.channels().list(part="statistics", mine=True).execute()["items"][0]["statistics"]
    store.run("insert or replace into channel_stats values(?,?,?,?,?)", cid, day, int(c.get("subscriberCount", 0)),
              int(c["viewCount"]), int(c["videoCount"]))
    ids = [r["youtube_id"] for r in store.all(
        "select youtube_id from videos where channel=? and youtube_id is not null order by id desc limit 200", cid)]
    extra = {}
    if ids:
        rows = service(cid, "youtubeAnalytics", "v2").reports().query(
            ids="channel==MINE", startDate=(now() - timedelta(days=365)).strftime("%Y-%m-%d"), endDate=day, dimensions="video",
            metrics="views,averageViewPercentage,estimatedMinutesWatched,subscribersGained", sort="-views", maxResults=200).execute()
        extra = {r[0]: r[2:] for r in rows.get("rows", [])}
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="statistics", id=",".join(ids[i:i + 50])).execute()["items"]:
            s, e = v["statistics"], extra.get(v["id"], [None, None, None])
            store.run("insert or replace into video_stats values(?,?,?,?,?,?,?,?)", v["id"], day, int(s.get("viewCount", 0)),
                      int(s.get("likeCount", 0)), int(s.get("commentCount", 0)), *e)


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


def authorise(cid):
    """Run once per channel on a computer with a browser. Google requires the owner to do this step."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    conf = {"installed": {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                          "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token"}}
    c = InstalledAppFlow.from_client_config(conf, SCOPES).run_local_server(port=0, access_type="offline", prompt="consent")
    print(f"Add this line to .env:\n{token_name(cid)}={c.refresh_token}")
