"""One web address for the admin panel, the setup pages and the MCP connector."""
import base64
import html
import json
import os
import secrets
import threading
import traceback
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse

from . import panel, storage, youtube
from .connector import build
from .pipeline import channels
from .providers import KEYS
from .signin import Password, SignIn

ASSETS, SAVED = Path(__file__).parent / "assets", Path("data/keys.json")
FIELDS = {"ANTHROPIC_API_KEY": "Claude: writes and checks scripts on its own", "YT_CLIENT_ID": "Google OAuth client ID",
          "YT_CLIENT_SECRET": "Google OAuth client secret", "FAL_KEY": "fal.ai: Seedance, Kling, Wan, Veo",
          "REPLICATE_API_TOKEN": "Replicate: Kling, Veo, Hailuo, FLUX", "ACEDATA_API_TOKEN": "Ace Data Cloud: Hailuo, Suno",
          "ELEVENLABS_API_KEY": "ElevenLabs: voice", "R2_ACCOUNT_ID": "Cloudflare R2: account ID",
          "R2_ACCESS_KEY_ID": "Cloudflare R2: access key ID", "R2_SECRET_ACCESS_KEY": "Cloudflare R2: secret access key",
          "R2_BUCKET": "Cloudflare R2: bucket name", "SMTP_HOST": "Email server", "SMTP_USER": "Email user",
          "SMTP_PASSWORD": "Email app password", "ALERT_EMAIL": "Send alerts to"}
assert set(KEYS.values()) <= set(FIELDS)
HEAD = {"Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}
STYLE = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Studio</title><style>
:root{color-scheme:light dark}body{font:16px/1.5 system-ui;max-width:520px;margin:8vh auto;padding:0 20px}label{display:block;margin:16px 0 4px}
input{width:100%;box-sizing:border-box;padding:11px;font:inherit;border:1px solid #8888;border-radius:8px}
button{margin-top:22px;padding:11px 20px;font:inherit;border:0;border-radius:8px;background:#257de0;color:#fff}small{opacity:.7}</style>"""


def load_keys():
    if SAVED.exists():
        for k, v in json.loads(SAVED.read_text()).items():
            os.environ.setdefault(k, v)


def save_keys(new):
    SAVED.parent.mkdir(exist_ok=True)
    old = json.loads(SAVED.read_text()) if SAVED.exists() else {}
    with open(os.open(SAVED, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({**old, **new}, f)
    os.environ.update(new)


def page(body, code=200):
    return HTMLResponse(STYLE + body, code, HEAD)


def app(store, base, password):
    lock, provider, google = Password(password), SignIn(store, base), {}
    mcp = build(store, base, provider)

    def route(path, methods=("GET",)):
        """A page behind the admin password. Changes must also come from this site."""
        def wrap(fn):
            async def inner(request):
                try:
                    user, given = base64.b64decode(request.headers.get("authorization", "")[6:]).decode().split(":", 1)
                except ValueError:
                    user, given = "", ""
                if user != "admin" or not lock.check(given):
                    return PlainTextResponse("Login needed", 401, {"WWW-Authenticate": 'Basic realm="Studio"', **HEAD})
                if request.method == "POST" and request.headers.get("origin", base) != base:
                    return JSONResponse({"error": "refused"}, 403)
                return await fn(request)
            mcp.custom_route(path, list(methods))(inner)
        return wrap

    @route("/")
    async def home(_):
        return FileResponse(ASSETS / "panel.html", headers=HEAD)

    @route("/font.ttf")
    async def font(_):
        return FileResponse(ASSETS / "Baloo2_800ExtraBold.ttf")

    @route("/api/overview")
    async def overview(r):
        days = r.query_params.get("days", "28")
        return JSONResponse(await run_in_threadpool(panel.overview, store, min(365, int(days)) if days.isdigit() else 28), headers=HEAD)

    @route("/api/change", ("POST",))
    async def change(r):
        # A custom header cannot be sent by another site's form, which blocks cross-site requests.
        if r.headers.get("x-studio") != "1":
            return JSONResponse({"error": "refused"}, 403)
        try:
            panel.change(store, await r.json())
            return JSONResponse({"ok": True})
        except (ValueError, KeyError, TypeError) as e:
            return JSONResponse({"error": str(e)}, 400)

    @route("/media/{vid:int}/{name}")
    async def media(r):
        name, row = r.path_params["name"], store.one("select folder,stored from videos where id=?", r.path_params["vid"])
        f = Path(row["folder"]) / name if row and row["folder"] and name in ("video.mp4", "cover.jpg") else None
        if f and not f.exists() and row["stored"]:
            return RedirectResponse(storage.link(row["folder"], name), 302, HEAD)
        return FileResponse(f, headers=HEAD) if f and f.exists() else PlainTextResponse("Not found", 404)

    @route("/api/video/{vid:int}")
    async def checks(r):
        return JSONResponse({"checks": store.audits(r.path_params["vid"])}, headers=HEAD)

    @route("/keys", ("GET", "POST"))
    async def keys(r):
        note = ""
        if r.method == "POST":
            form = await r.form()
            new = {k: str(form[k]).strip() for k in FIELDS if str(form.get(k, "")).strip()}
            save_keys(new)
            store.log("system", "Panel", f"saved keys: {', '.join(new) or 'none'}")
            note = f"<p>Saved {len(new)}.</p>"
        rows = "".join(f'<label for="{k}">{t} <small>{"(saved)" if os.environ.get(k) else ""}</small></label>'
                       f'<input id="{k}" name="{k}" type="password" autocomplete="off">' for k, t in FIELDS.items())
        links = "".join(f'<li><a href="/youtube/{c}">{html.escape(v["name"])}</a> {"(connected)" if youtube.connected(c) else ""}</li>'
                        for c, v in channels(store).items())
        return page(f"<h1>Keys</h1>{note}<p>Leave a field empty to keep what is saved.</p><form method=post>{rows}<button>Save</button></form>"
                    f"<h2>Connect YouTube</h2><ul>{links}</ul><p><small>In Google Cloud, use a Web application client with this redirect address: "
                    f"{html.escape(base)}/youtube-callback</small></p>")

    @route("/youtube/{cid}")
    async def connect(r):
        cid = r.path_params["cid"]
        if cid not in channels(store) or not (os.environ.get("YT_CLIENT_ID") and os.environ.get("YT_CLIENT_SECRET")):
            return page("<h1>Not ready</h1><p>Save the Google client ID and secret on the <a href='/keys'>keys page</a> first.</p>", 400)
        flow = youtube.sign_in(f"{base}/youtube-callback")
        url, state = flow.authorization_url(access_type="offline", prompt="consent", state=secrets.token_urlsafe(24))
        google[state] = (cid, flow)
        return RedirectResponse(url, 302)

    @route("/youtube-callback")
    async def callback(r):
        cid, flow = google.pop(r.query_params.get("state", ""), (None, None))
        if not flow or "code" not in r.query_params:
            return page("<h1>Not connected</h1><p>The sign-in was cancelled or is too old. Start again.</p>", 400)
        await run_in_threadpool(lambda: flow.fetch_token(code=r.query_params["code"]))
        save_keys({youtube.token_name(cid): flow.credentials.refresh_token})
        store.log(cid, "Panel", "YouTube connected")
        return page(f"<h1>{html.escape(channels(store)[cid]['name'])} is connected</h1><p><a href='/keys'>Connect the next one</a></p>")

    @mcp.custom_route("/signin", ["GET", "POST"])
    async def signin(r):
        key, wrong = r.query_params.get("request", ""), ""
        if key not in provider.waiting:
            return page("<h1>This request has expired</h1><p>Start again from Claude.</p>", 400)
        if r.method == "POST":
            if lock.check(str((await r.form()).get("password", ""))):
                to = provider.approve(key)
                return RedirectResponse(to, 302, HEAD) if to else page("<h1>This request has expired</h1>", 400)
            wrong = "<p>Wrong password, or too many tries. Wait a minute and try again.</p>"
        where = html.escape(urlparse(str(provider.waiting[key][1].redirect_uri)).hostname)
        return page(f"<h1>Connect to Studio</h1><p>{where} will be able to make and publish videos on your channels and change settings.</p>{wrong}"
                    "<form method=post><label for=p>Panel password</label><input id=p name=password type=password autofocus><button>Allow</button></form>",
                    403 if wrong else 200)

    host = urlparse(base).netloc
    return mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=TransportSecuritySettings(
        allowed_hosts=[host, "127.0.0.1:*", "localhost:*"], allowed_origins=[base, "https://claude.ai", "https://claude.com"]))


def serve(store, studio):
    password, port = os.environ.get("PANEL_PASSWORD", ""), int(os.environ.get("PORT", 8080))
    base = os.environ.get("PUBLIC_URL", f"http://127.0.0.1:{port}").rstrip("/")
    if len(password) < 12:
        raise SystemExit("Set PANEL_PASSWORD (12 characters or more) first.")

    def work():
        while True:
            try:
                studio.forever()
            except Exception:
                traceback.print_exc()
                threading.Event().wait(60)
    threading.Thread(target=work, daemon=True).start()
    print(f"Panel: {base}  user: admin\nConnector address for Claude: {base}/mcp", flush=True)
    uvicorn.run(app(store, base, password), host=os.environ.get("HOST", "127.0.0.1"), port=port, log_level="warning", proxy_headers=True)
