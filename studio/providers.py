"""Chooses a tool for each job and moves to the next one when a tool has no key, no balance or an error."""
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from . import alerts, media

KEYS = {"fal": "FAL_KEY", "replicate": "REPLICATE_API_TOKEN", "acedata": "ACEDATA_API_TOKEN", "elevenlabs": "ELEVENLABS_API_KEY"}
TOPUP = {"fal": "https://fal.ai/dashboard/billing", "replicate": "https://replicate.com/account/billing",
         "acedata": "https://platform.acedata.cloud", "elevenlabs": "https://elevenlabs.io/app/subscription"}
EMPTY = re.compile(r"balance|insufficient|credit|quota_exceeded|used_up|billing|payment", re.I)


class ToolError(RuntimeError):
    empty = False


class OutOfBalance(ToolError):
    empty = True


def http(url, body=None, headers=None, raw=False, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json", "User-Agent": "studio/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:400]
        kind = OutOfBalance if e.code == 402 or (e.code in (400, 401, 403, 429) and EMPTY.search(text)) else ToolError
        raise kind(f"HTTP {e.code}: {text}") from None
    except OSError as e:
        raise ToolError(f"network: {e}") from None
    return b if raw else json.loads(b)


def _data_url(image):
    """Small JPEG, because Replicate refuses inline files over 256 KB."""
    im = Image.open(image).convert("RGB").resize((720, 1260))
    for q in (88, 75, 60, 45):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=q)
        if b.tell() < 180_000:
            break
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def find_url(obj, kinds):
    """First media link anywhere in a reply; each service nests it differently."""
    if isinstance(obj, str):
        return obj if obj.startswith("https://") and re.search(rf"\.({kinds})(\?|$)", obj) else None
    for v in (obj.values() if isinstance(obj, dict) else obj if isinstance(obj, list) else []):
        u = find_url(v, kinds)
        if u:
            return u


def call(tool, inputs, kinds):
    via, key = tool["via"], os.environ[KEYS[tool["via"]]]
    if via == "replicate":
        h = {"Authorization": f"Bearer {key}"}
        job = http(f"https://api.replicate.com/v1/models/{tool['model']}/predictions", {"input": inputs}, h)
        for _ in range(180):
            if job["status"] in ("succeeded", "failed", "canceled"):
                break
            time.sleep(4)
            job = http(job["urls"]["get"], headers=h)
        if job["status"] != "succeeded":
            raise ToolError(f"{job['status']}: {job.get('error')}")
        reply = job["output"]
    elif via == "fal":
        h = {"Authorization": f"Key {key}"}
        job = http(f"https://queue.fal.run/{tool['model']}", inputs, h)
        for _ in range(180):
            if http(job["status_url"], headers=h)["status"] == "COMPLETED":
                break
            time.sleep(4)
        else:
            raise ToolError("timed out")
        reply = http(job["response_url"], headers=h)
    else:
        reply = http(f"https://api.acedata.cloud{tool['path']}", {**inputs, "action": "generate", "model": tool["model"]},
                     {"Authorization": f"Bearer {key}"}, timeout=900)
    url = find_url(reply, kinds)
    if not url:
        raise ToolError(f"no file in the reply: {json.dumps(reply)[:200]}")
    return http(url, raw=True)


class Toolbox:
    def __init__(self, store, config="providers.yaml"):
        self.store, self.cfg = store, yaml.safe_load(Path(config).read_text(encoding="utf-8"))

    def budget(self):
        return float(self.store.get("monthly_budget_usd", self.cfg["monthly_budget_usd"]))

    def available(self, tool):
        if tool["via"] == "local":
            return None
        if not os.environ.get(KEYS[tool["via"]]):
            return "no key"
        if not self.store.get(f"tool:{tool['name']}", True):
            return "switched off"
        if self.store.paused(tool["name"]) or self.store.paused(tool["via"]):
            return "paused"
        if self.store.month_spend() + tool.get("cost", 0) > self.budget():
            alerts.send(self.store, "budget", "Monthly media budget is used up",
                        f"The ${self.budget():.0f} monthly budget for paid tools is used. Videos continue with the free tools. "
                        "Raise the budget in the panel under Tools if you want more paid clips.")
            return "budget used"

    def use(self, job, channel, paid, local):
        """Try each tool in order. `paid(tool)` and `local()` do the work; returns (result, tool name)."""
        for tool in self.cfg[job]:
            if tool["via"] == "local":
                return local(), tool["name"]
            if self.available(tool):
                continue
            try:
                out = paid(tool)
            except (ToolError, KeyError, ValueError, OSError) as e:
                empty = getattr(e, "empty", False)
                self.store.tool(tool["name"], "empty" if empty else "error", str(e), self.cfg["pause_hours"])
                if empty:   # the balance belongs to the account, so rest every model on it
                    self.store.tool(tool["via"], "empty", str(e), self.cfg["pause_hours"])
                    alerts.send(self.store, f"empty:{tool['via']}", f"{tool['via']} balance has run out",
                                f"{tool['name']} refused a job because the balance is empty.\n\nTop up: {TOPUP[tool['via']]}\n\n"
                                "Videos continue with the next tool in the list. Nothing else is needed from you.")
                else:
                    self.store.log(channel, "Toolbox", f"{tool['name']} failed, trying the next tool: {e}", "warning")
                continue
            self.store.pay(tool["name"], tool.get("cost", 0), channel)
            self.store.tool(tool["name"], "working")
            return out, tool["name"]
        raise ToolError(f"no tool left for {job}")

    def check_balances(self):
        """ElevenLabs reports what is left, so warn before it runs out. The others only tell us when empty."""
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            return
        try:
            s = http("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key})
        except ToolError as e:
            return self.store.tool("ElevenLabs", "error", str(e))
        left, limit = s["character_limit"] - s["character_count"], s["character_limit"]
        self.store.tool("ElevenLabs", "low" if left < .2 * limit else "working", balance=f"{left:,} of {limit:,} characters")
        if left < .2 * limit:
            alerts.send(self.store, "low:elevenlabs", "ElevenLabs is running low",
                        f"{left:,} of {limit:,} characters are left.\n\nTop up: {TOPUP['elevenlabs']}")

    # ---- the four jobs ----
    def voice(self, lines, ch):
        """One voice for the whole video, never a mix."""
        def paid(tool):
            if not ch.get("elevenlabs_voice"):
                raise ToolError("no ElevenLabs voice chosen for this channel")
            out = []
            for t in lines:
                raw = http(f"https://api.elevenlabs.io/v1/text-to-speech/{ch['elevenlabs_voice']}?output_format=pcm_24000",
                           {"text": t, "model_id": "eleven_multilingual_v2"},
                           {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}, raw=True)
                out.append(media._trim(np.frombuffer(raw, "<i2").astype(np.float32) / 32768))
            return out
        local = lambda: [media.speak(t, ch) for t in lines]
        if not ch.get("elevenlabs_voice"):
            return local(), "Kokoro"
        return self.use("voice", ch["id"], paid, local)

    def picture(self, prompt, ch, folder, attempt=0):
        def paid(tool):
            out = Path(folder) / f"{hashlib.sha256(f'{prompt}|{attempt}'.encode()).hexdigest()[:12]}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(call(tool, {"prompt": f"{prompt}, {ch['look']}", "aspect_ratio": "9:16", "output_format": "png"}, "png|jpe?g|webp"))
            return out
        return self.use("pictures", ch["id"], paid, lambda: media.picture(prompt, ch["look"], folder, attempt))

    def clip(self, image, prompt, ch, out):
        """A moving shot, or None when only the free option is left and the still is animated instead."""
        def paid(tool):
            inputs = {"prompt": f"{prompt}. Natural human movement, handheld camera, realistic physics"}
            if tool["via"] == "acedata":
                pass   # accepts links only, not files, so it works from the description
            else:
                inputs[tool["image_field"]] = _data_url(image)
            Path(out).write_bytes(call(tool, inputs, "mp4|webm|mov"))
            return out
        return self.use("clips", ch["id"], paid, lambda: None)

    def moving(self, jobs, ch, folder):
        """Free motion for the shots no paid tool made. Returns the files that were finished; the rest stay animated stills."""
        if not jobs or not self.cfg.get("free_motion"):
            return []
        media._sdxl.cache_clear()    # the picture and video models do not fit in 16 GB together
        plan = Path(folder) / "motion.json"
        plan.write_text(json.dumps(jobs))
        try:
            subprocess.run([sys.executable, "-m", "studio.motion", str(plan)], check=True, timeout=3 * 3600)
        except (subprocess.SubprocessError, OSError) as e:
            self.store.log(ch["id"], "Toolbox", f"free motion stopped early, using stills for the rest: {e}", "warning")
        return [j["out"] for j in jobs if Path(j["out"]).exists()]

    def music(self, script, ch, out):
        def paid(tool):
            Path(out).write_bytes(call(tool, {"custom": True, "instrumental": True, "title": "bed",
                                              "style": f"{script.mood} cinematic underscore, acoustic instruments, no vocals"}, "mp3|wav|m4a"))
            return out
        return self.use("music", ch["id"], paid, lambda: None)
