"""What the admin panel and the connector show and may change."""
import json
import os
import re

from . import alerts, social, storage, youtube
from .pipeline import EDITABLE, channels
from .providers import KEYS, TOPUP, Toolbox
from .selftest import roster


def overview(store, days=28):
    tools = Toolbox(store)
    chans = []
    for cid, c in channels(store).items():
        hist = store.all("select day,subs,views from channel_stats where channel=? order by day desc limit ?", cid, days + 1)[::-1]
        count = {r["status"]: r["n"] for r in store.all("select status,count(*) n from videos where channel=? group by status", cid)}
        ret = store.one("""select avg(s.retention) r from videos v join video_stats s on s.youtube_id=v.youtube_id where v.channel=?
                           and s.day=(select max(day) from video_stats where youtube_id=v.youtube_id)""", cid)["r"]
        chans.append({"id": cid, "name": c["name"], "niche": c["niche"], "language": c["language"], "connected": youtube.connected(cid),
                      **{k: c[k] for k in EDITABLE}, "history": hist, "counts": count, "retention": ret,
                      "views90": (hist[-1]["views"] - (store.one("select views from channel_stats where channel=? and day>=date('now','-90 day') order by day limit 1", cid) or hist[-1])["views"]) if hist else None,
                      "networks": {"youtube": youtube.connected(cid), **{p: social.connected(p, cid) for p in social.NAMES}},
                      "waiting": store.one("select count(*) n from videos where channel=? and status='ready' and approved=1", cid)["n"],
                      "lessons": store.get(f"lessons:{cid}", []), "playbook": store.get(f"playbook:{cid}", [])})
    state = {t["name"]: t for t in store.all("select * from tools")}
    listed = []
    for job in ("clips", "pictures", "voice", "music"):
        for t in tools.cfg[job]:
            s = state.get(t["name"], {})
            listed.append({"job": job, "name": t["name"], "cost": t.get("cost", 0), "why": tools.available(t), "free": t["via"] == "local",
                           "on": store.get(f"tool:{t['name']}", True), "detail": s.get("detail", ""), "balance": s.get("balance"),
                           "account_empty": state.get(t["via"], {}).get("state") == "empty" and store.paused(t["via"]),
                           "topup": TOPUP.get(t["via"]), "key": KEYS.get(t["via"])})
    return {
        "channels": chans, "tools": listed, "agents": roster(store), "ypp": YPP, "budget": tools.budget(), "spent": store.month_spend(), "paused": store.get("paused", False),
        "heartbeat": store.get("heartbeat"), "email": alerts.configured(), "r2": storage.connected(), "claude": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "spend": store.all("select provider,round(sum(usd),2) usd from spend where at>=date('now','start of month') group by provider order by usd desc"),
        "videos": store.all("""select v.id,v.channel,v.title,v.status,v.stage,v.reason,v.youtube_id,v.seconds,v.score,round(v.cost,2) cost,v.takeaway,
          v.created,v.published,v.approved,v.stored,(select group_concat(platform, ', ') from posts where video_id=v.id and status='posted') also_on,v.folder is not null and v.status in ('ready','published') as file,s.views,s.likes,s.comments,s.retention,s.subs from videos v
          left join video_stats s on s.youtube_id=v.youtube_id and s.day=(select max(day) from video_stats where youtube_id=v.youtube_id)
          order by v.id desc limit 200"""),
        "comments": store.all("select at,done,channel,platform,author,text,kind,action,reply from comments order by id desc limit 100"),
        "events": store.all("select at,channel,agent,level,message,video_id from events order by id desc limit 150"),
    }


YPP = {"subs": 1000, "views90": 20_000_000}    # ad revenue tier for new applicants from 1 February 2027, as reported in January 2027
PROFILE = ("name", "niche", "audience", "look", "search", "voice", "elevenlabs_voice")


def change(store, body, who="Panel"):
    """The only settings that can be changed from outside."""
    kind = body.get("kind")
    if kind == "channel" and body.get("id") in channels(store):
        new = {}
        for k, v in body["values"].items():
            if k in ("active", "crosspost", "replies"):
                new[k] = bool(v)
            elif k == "publish" and v in ("draft", "private", "public"):
                new[k] = v
            elif k == "shorts_per_day" and 1 <= int(v) <= 5:
                new[k] = int(v)
            elif k == "backlog" and 0 <= int(v) <= 60:
                new[k] = int(v)
            elif k == "voice" and not re.fullmatch(r"[ab][fm]_[a-z]+", str(v)):
                raise ValueError("voice must be an English Kokoro voice such as am_fenrir")
            elif k in PROFILE and isinstance(v, str) and len(v) <= 500:
                new[k] = v.strip()
            else:
                raise ValueError(f"cannot set {k} to {v}")
        store.set(f"channel:{body['id']}", {**store.get(f"channel:{body['id']}", {}), **new})
    elif kind == "tool" and any(body.get("name") == t["name"] for j in ("clips", "pictures", "voice", "music") for t in Toolbox(store).cfg[j]):
        store.set(f"tool:{body['name']}", bool(body["on"]))
        if body["on"]:
            store.run("update tools set paused_until='', state='unknown' where name=? or name in ('fal','replicate','acedata','elevenlabs')", body["name"])
    elif kind == "budget" and 0 <= float(body["value"]) <= 10000:
        store.set("monthly_budget_usd", float(body["value"]))
    elif kind == "paused":
        store.set("paused", bool(body["value"]))
    else:
        raise ValueError("unknown setting")
    store.log("system", who, f"changed {json.dumps({k: v for k, v in body.items()}, ensure_ascii=False)}")
