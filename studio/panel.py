"""Admin panel: a small password-protected web server over the studio database."""
import base64
import hmac
import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import alerts, youtube
from .pipeline import EDITABLE, channels
from .providers import KEYS, TOPUP, Toolbox

PAGE = Path(__file__).parent / "assets/panel.html"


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
        "channels": chans, "tools": listed, "budget": tools.budget(), "spent": store.month_spend(), "paused": store.get("paused", False),
        "heartbeat": store.get("heartbeat"), "email": alerts.configured(), "claude": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "spend": store.all("select provider,round(sum(usd),2) usd from spend where at>=date('now','start of month') group by provider order by usd desc"),
        "videos": store.all("""select v.id,v.channel,v.title,v.status,v.stage,v.reason,v.youtube_id,v.seconds,v.score,round(v.cost,2) cost,v.takeaway,
          v.created,v.published,v.folder is not null and v.status in ('ready','published') as file,s.views,s.likes,s.comments,s.retention,s.subs from videos v
          left join video_stats s on s.youtube_id=v.youtube_id and s.day=(select max(day) from video_stats where youtube_id=v.youtube_id)
          order by v.id desc limit 200"""),
        "events": store.all("select at,channel,agent,level,message,video_id from events order by id desc limit 150"),
    }


def change(store, body):
    """Only these settings can be changed from the browser."""
    kind = body.get("kind")
    if kind == "channel" and body.get("id") in channels(store):
        new = {}
        for k, v in body["values"].items():
            if k == "active":
                new[k] = bool(v)
            elif k == "publish" and v in ("draft", "private", "public"):
                new[k] = v
            elif k == "shorts_per_day" and 1 <= int(v) <= 5:
                new[k] = int(v)
            else:
                raise ValueError(f"cannot set {k}")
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
    store.log("system", "Panel", f"changed {json.dumps({k: v for k, v in body.items()}, ensure_ascii=False)}")


class Handler(BaseHTTPRequestHandler):
    store, password = None, ""

    def log_message(self, *a):
        pass

    def allowed(self):
        want = "Basic " + base64.b64encode(f"admin:{self.password}".encode()).decode()
        if hmac.compare_digest(self.headers.get("Authorization", "").encode(), want.encode()):
            return True
        self.reply(401, b"Login needed", "text/plain", {"WWW-Authenticate": 'Basic realm="Studio"'})

    def reply(self, code, body, kind="application/json", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Frame-Options": "DENY",
                     "X-Content-Type-Options": "nosniff", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def media(self, vid, name):
        row = self.store.one("select folder from videos where id=?", vid)
        f = Path(row["folder"]) / name if row and row["folder"] else None
        if not f or not f.exists():
            return self.reply(404, b"", "text/plain")
        size, kind = f.stat().st_size, mimetypes.guess_type(name)[0]
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        a, b = (int(m[1]), min(int(m[2] or size - 1), size - 1)) if m else (0, size - 1)
        if a > b:
            return self.reply(416, b"", "text/plain")
        with f.open("rb") as h:
            h.seek(a)
            self.reply(206 if m else 200, h.read(b - a + 1), kind,
                       {"Accept-Ranges": "bytes", **({"Content-Range": f"bytes {a}-{b}/{size}"} if m else {})})

    def do_GET(self):
        if not self.allowed():
            return
        u = urlparse(self.path)
        m = re.fullmatch(r"/media/(\d+)/(video\.mp4|cover\.jpg)", u.path)
        if u.path == "/":
            return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if u.path == "/font.ttf":
            return self.reply(200, (PAGE.parent / "Baloo2_800ExtraBold.ttf").read_bytes(), "font/ttf")
        if u.path == "/api/overview":
            return self.reply(200, overview(self.store, min(365, int(parse_qs(u.query).get("days", ["28"])[0]))))
        if m:
            return self.media(int(m[1]), m[2])
        self.reply(404, b"Not found", "text/plain")

    def do_POST(self):
        if not self.allowed():
            return
        # A custom header cannot be sent by another site's form, which blocks cross-site requests.
        if self.path != "/api/change" or self.headers.get("X-Studio") != "1":
            return self.reply(403, {"error": "refused"})
        try:
            change(self.store, json.loads(self.rfile.read(min(10000, int(self.headers["Content-Length"])))))
            self.reply(200, {"ok": True})
        except (ValueError, KeyError, TypeError) as e:
            self.reply(400, {"error": str(e)})


def serve(store):
    Handler.store, Handler.password = store, os.environ.get("PANEL_PASSWORD", "")
    if len(Handler.password) < 10:
        raise SystemExit("Set PANEL_PASSWORD (10 characters or more) in .env first.")
    host, port = os.environ.get("PANEL_HOST", "127.0.0.1"), int(os.environ.get("PANEL_PORT", 8080))
    print(f"Panel: http://{host}:{port}  user: admin")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
