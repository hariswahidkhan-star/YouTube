"""Runs the agents in order. A video that fails any check is dropped and the next idea is tried; nobody is asked."""
import json
import os
import re
import secrets
import shutil
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import agents, alerts, media, motion, render, social, storage, youtube
from .llm import LLM, AgentError
from .models import Review, Script
from .store import now, stamp

EDITABLE = ("active", "publish", "shorts_per_day", "backlog", "crosspost", "replies")
ATTEMPTS = 6    # most videos started per channel in a day, so a run of failures cannot burn money


def channels(store, path="channels.yaml"):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {k: {**cfg["defaults"], **v, **store.get(f"channel:{k}", {}), "id": k} for k, v in cfg["channels"].items()}


def tidy_reply(text):
    """No links and no walls of text, whatever the model wrote."""
    return re.sub(r"\s+", " ", re.sub(r"(https?://|www\.)\S+", "", text or "")).strip()[:300]


def guidance(store, cid):
    return "\n".join(store.get(f"lessons:{cid}", []) + store.get(f"playbook:{cid}", [])) or "(none yet)"


class Studio:
    def __init__(self, store, tools, llm=None):
        self.store, self.tools, self._llm = store, tools, llm

    @property
    def llm(self):
        self._llm = self._llm or LLM()
        return self._llm

    @property
    def can_write(self):
        """Without an API key the studio still uploads, collects numbers and renders scripts sent from the chat."""
        return bool(self._llm or os.environ.get("ANTHROPIC_API_KEY"))

    def _bill(self, cid, vid=None):
        spent, self.llm.spent = self.llm.spent, 0.0
        if spent:
            self.store.pay("Claude", spent, cid)
            if vid:
                self.store.run("update videos set cost=cost+? where id=?", spent, vid)

    def stage(self, ch, vid, name, message):
        self.store.update(vid, stage=name)
        self.store.log(ch["id"], name, message, video_id=vid)

    def verdict(self, ch, vid, draft, name, r):
        self.store.audit(vid, draft, name, r)
        self.stage(ch, vid, name, "approved" if r.approved else "; ".join(r.problems))
        return [] if r.approved else [f"{name}: {p}" for p in r.problems or ["rejected without a reason"]]

    def board(self, ch, script, vid, draft, past):
        """Five policy auditors read the draft side by side. Returns every problem any of them found."""
        return [p for key, r in agents.audit(self.llm, ch, script, past).items() for p in self.verdict(ch, vid, draft, agents.AUDITORS[key][0], r)]

    def approve_script(self, ch, idea, fmt, vid):
        """The Writer against the structure check, the audit board, the Fact checker and the Quality critic; up to three drafts."""
        past, hints = self.store.past(ch["id"]), guidance(self.store, ch["id"])
        script, problems = None, []
        for draft in range(1, 4):
            self.stage(ch, vid, "Writer", f"draft {draft}: {idea.topic}")
            script = agents.writer(self.llm, ch, idea, hints, fmt, problems, script)
            problems = agents.structure_problems(script) or self.board(ch, script, vid, draft, past)
            for name, check in (("Fact checker", agents.fact_checker), ("Quality critic", agents.script_critic)):
                if not problems:
                    r = check(self.llm, ch, script)
                    problems = self.verdict(ch, vid, draft, name, r)
            if not problems:
                return script, r.score
        return None, "; ".join(problems)

    def produce(self, ch, script, vid, review=True):
        """Voice, pictures, clips, music, edit. The finished frames are reviewed before anything is uploaded."""
        folder = Path("runs") / f"{vid:05d}-{ch['id']}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
        self.store.update(vid, folder=str(folder))
        audio, used = self.tools.voice([l.say for l in script.lines], ch)
        self.stage(ch, vid, "Voice", f"recorded with {used}")
        line, total = render.build_timeline(script, audio)
        prompts = list(dict.fromkeys(p for l in line for _, p in l["shots"]))
        pics = {}
        for n, p in enumerate(prompts):
            pics[p], used = self.tools.picture(p, ch, folder / "pictures")
            self.stage(ch, vid, "Pictures", f"{n + 1} of {len(prompts)} with {used}")
        score = None
        for attempt in range(1, 4):
            film = render.Film(line, total, pics, style=ch.get('style'))
            if not review:
                break
            r = agents.video_critic(self.llm, ch, script, [film.still(k) for k in range(len(film.shots))])
            score = r.score
            self.verdict(ch, vid, attempt, "Picture reviewer", r)
            if r.approved:
                break
            if attempt == 3:
                raise AgentError("pictures rejected three times: " + "; ".join(r.problems))
            bad = {int(n) for p in r.problems for n in re.findall(r"frame (\d+):", p, re.I)}
            order = [p for l in line for _, p in l["shots"]]
            for p in {order[k] for k in bad if k < len(order)}:
                pics[p], _ = self.tools.picture(p, ch, folder / "pictures", attempt)
        clips = {}
        for k in range(min(self.tools.cfg["clips_per_video"], len(film.shots))):
            got, used = self.tools.clip(pics[line_prompt(line, k)], line_prompt(line, k), ch, folder / f"clip{k}.mp4")
            if got:
                clips[k] = got
                self.stage(ch, vid, "Clips", f"shot {k + 1} moving, with {used}")
        moves = {s.image_prompt: s.motion for l in script.lines for s in l.shots}
        jobs, shared = [], {}
        for k in range(len(film.shots)):
            if k not in clips:
                shared.setdefault(line_prompt(line, k), []).append(k)
        for n, (p, ks) in enumerate(shared.items()):    # a picture used twice needs only one clip, as long as its longest shot
            seconds = max(film.ends[k] - film.shots[k][0] for k in ks)
            jobs.append({"image": str(pics[p]), "prompt": f"{p}. {moves.get(p, '')}", "frames": motion.frames_for(seconds),
                         "out": str(folder / f"free{n}.mp4")})
        if jobs:
            self.stage(ch, vid, "Clips", f"making {len(jobs)} moving shots for free; this is the slow step")
        done = set(self.tools.moving(jobs, ch, folder))
        for j, ks in zip(jobs, shared.values()):
            if j["out"] in done:
                clips.update({k: j["out"] for k in ks})
        bed, used = self.tools.music(script, ch, folder / "music.mp3")
        self.stage(ch, vid, "Music", used)
        media.soundtrack(line, total, script.mood, vid, folder / "sound.wav", render.load_audio(bed) if bed else None)
        self.stage(ch, vid, "Editor", f"rendering {total:.0f} seconds")
        film = render.Film(line, total, pics, clips, ch.get('style'))
        out = render.render(film, folder / "sound.wav", folder / "video.mp4")
        (folder / "cover.jpg").write_bytes(film.still(0))
        if review and clips:
            r = agents.video_critic(self.llm, ch, script, [film.still(k) for k in range(len(film.shots))])
            if not r.approved:
                self.stage(ch, vid, "Picture review", "moving shots rejected, using stills: " + "; ".join(r.problems))
                film = render.Film(line, total, pics, style=ch.get('style'))
                render.render(film, folder / "sound.wav", out)
        self.store.update(vid, seconds=total, **({"score": score} if score is not None else {}))
        return out

    def keep(self, ch, vid, approved):
        """A finished video joins the backlog and gets a copy in R2 when that is connected."""
        self.store.update(vid, status="ready", stage="In the backlog" if approved else "Waiting for a look", approved=int(approved))
        self.store.log(ch["id"], "Backlog", "added" if approved else "ready for review in the chat", video_id=vid)
        self.back_up()

    def back_up(self):
        """Copy whatever is not in R2 yet. A failure is logged and tried again on the next pass."""
        if not storage.connected():
            return
        for v in self.store.all("select id,channel,folder from videos where stored=0 and status in ('ready','published') and folder is not null"):
            try:
                storage.save(v["folder"])
                self.store.update(v["id"], stored=1)
                self.store.log(v["channel"], "Storage", "saved to R2", video_id=v["id"])
            except Exception as e:
                self.store.log(v["channel"], "Storage", f"R2 copy failed, will retry: {e}", "warning", v["id"])
                alerts.send(self.store, "r2", "Videos cannot be saved to R2", f"They are still safe on the server.\n\n{e}")
                return

    def release_problems(self, ch, v, script, body):
        """The last gate before anything goes out. It uses no model, so it cannot be argued with."""
        out, text = agents.structure_problems(script), body["snippet"]["description"]
        if body["status"].get("containsSyntheticMedia") is not True or "made with AI" not in text:
            out.append("the AI label or the AI note in the description is missing")
        if body["status"].get("selfDeclaredMadeForKids") is not False:
            out.append("the audience setting is not 'not made for kids'")
        if ch.get("fiction") and "fictional story" not in text:
            out.append("a fiction video must say it is fiction")
        if not v["approved"]:
            out.append("nobody has approved this video")
        if not 10 <= (v["seconds"] or 0) <= 60:    # over a minute, one music claim blocks a Short everywhere
            out.append(f"its length of {v['seconds'] or 0:.0f} seconds is outside 10 to 60")
        last = {a["auditor"]: a for a in self.store.audits(v["id"]) if a["auditor"] != "Release auditor"}
        out += [f"the {name} did not approve it" for name, a in last.items() if not a["approved"]]
        sent = self.store.all("select title,text from videos where channel=? and status='published' and id!=?", ch["id"], v["id"])
        dup = agents.repeat_of(v["text"] or agents.script_text(script), sent)
        if dup:
            out.append(f"it repeats the published video '{dup}'")
        return out

    def publish(self, ch, vid):
        """Upload one finished video to YouTube, fetching it from R2 if this server no longer has it. Returns whether it went out."""
        v = self.store.one("select * from videos where id=?", vid)
        folder = Path(v["folder"])
        if v["stored"]:
            storage.fetch(folder)
        script = Script.model_validate_json((folder / "script.json").read_text(encoding="utf-8"))
        body = youtube.upload_body(script, ch)
        problems = self.release_problems(ch, v, script, body)
        self.store.audit(vid, 0, "Release auditor", Review(approved=not problems, score=0 if problems else 100, problems=problems))
        if problems:
            self.store.update(vid, status="rejected", reason="Release auditor: " + "; ".join(problems))
            self.store.log(ch["id"], "Release auditor", "held back: " + "; ".join(problems), "warning", vid)
            return False
        yid = youtube.upload(ch["id"], folder / "video.mp4", body)
        self.store.update(vid, status="published", stage="Published", youtube_id=yid, published=stamp(), visibility=ch["publish"])
        self.store.log(ch["id"], "Publisher", f"uploaded as {ch['publish']}", video_id=vid)
        return True

    def link(self, v):
        """A public address Instagram and Facebook can fetch the file from, good for an hour."""
        if v["stored"]:
            return storage.link(v["folder"], "video.mp4")
        base = os.environ.get("PUBLIC_URL", "")
        if not base.startswith("https://"):
            raise social.SocialError("Instagram and Facebook fetch the video by link, which needs R2 or a public https address for the studio")
        token = secrets.token_urlsafe(24)
        self.store.set(f"share:{token}", {"video": v["id"], "until": time.time() + 3600})
        return f"{base.rstrip('/')}/share/{token}/video.mp4"

    def distribute(self, ch):
        """Whatever went public on YouTube goes to every other connected network, once each."""
        if not ch.get("crosspost"):
            return
        recent = self.store.all("select * from videos where channel=? and status='published' and visibility='public' and published>=? "
                                "and folder is not null order by id", ch["id"], stamp(now() - timedelta(days=3)))
        for v in recent:
            for platform, name in social.NAMES.items():
                was = self.store.one("select status,tries from posts where video_id=? and platform=?", v["id"], platform) or {"status": "", "tries": 0}
                if not social.connected(platform, ch["id"]) or was["status"] == "posted" or was["tries"] >= 3:
                    continue
                folder = Path(v["folder"])
                try:
                    if v["stored"]:
                        storage.fetch(folder)
                    script = Script.model_validate_json((folder / "script.json").read_text(encoding="utf-8"))
                    remote, note = social.post(platform, ch, folder / "video.mp4", script, lambda: self.link(v))
                except Exception as e:    # trouble on one network never stops the others
                    tries = was["tries"] + 1
                    self.store.posted(v["id"], platform, "failed", None, str(e)[:300], tries)
                    self.store.log(ch["id"], f"{name} publisher", f"could not post, try {tries} of 3: {e}", "warning", v["id"])
                    if tries == 3:
                        alerts.send(self.store, f"post:{platform}:{ch['id']}", f"{ch['name']}: posting to {name} keeps failing",
                                    f"Last error: {e}\n\nYouTube is not affected. Check the {name} connection on the keys page.")
                    continue
                self.store.posted(v["id"], platform, "posted", remote, note.strip())
                self.store.log(ch["id"], f"{name} publisher", "posted" + note, video_id=v["id"])
                if platform == "x":
                    self.store.pay("X API", social.X_POST_USD, ch["id"])

    def hear(self, ch):
        """Collect new comments from every network that lets us read them."""
        cid = ch["id"]
        ours = {v["youtube_id"]: v["id"] for v in self.store.all("select id,youtube_id from videos where channel=? and youtube_id is not null", cid)}
        if youtube.connected(cid):
            for c in youtube.comments(cid):
                if c["video"] in ours:
                    self.store.heard(cid, "youtube", ours[c["video"]], c)
        for platform in ("instagram", "facebook"):
            if social.connected(platform, cid):
                for p in self.store.all("select p.video_id,p.remote_id from posts p join videos v on v.id=p.video_id where v.channel=? "
                                        "and p.platform=? and p.status='posted' order by p.id desc limit 5", cid, platform):
                    for c in social.comments(platform, cid, p["remote_id"]):
                        if not c.get("own"):
                            self.store.heard(cid, platform, p["video_id"], c)

    def check_claim(self, ch, c):
        """A viewer says the video is wrong. Look it up; if they are right, thank them and tell the owner."""
        v = self.store.one("select title,text from videos where id=?", c["video_id"])
        got = agents.correction(self.llm, ch, v["text"] or "", c["text"])
        if not got.viewer_is_right:
            self.store.log(ch["id"], "Community agent", f"checked a viewer's correction on '{v['title']}'; the video stands: {got.explanation}",
                           video_id=c["video_id"])
            return "ignore", ""
        self.store.log(ch["id"], "Community agent", f"a viewer found a mistake in '{v['title']}': {got.explanation}", "warning", c["video_id"])
        alerts.send(self.store, f"correction:{c['id']}", f"{ch['name']}: a viewer found a mistake in a video",
                    f"Video: {v['title']}\nThe viewer wrote: {c['text'][:500]}\nWhat the sources say: {got.explanation}\n\n"
                    "The agent has thanked the viewer. Decide in YouTube Studio whether to correct or remove the video.")
        return "reply", tidy_reply(got.reply) or "You're right, thank you for the correction."

    def engage(self, ch):
        """Read new comments, answer the ones worth answering, hide spam and have claimed mistakes checked."""
        cid = ch["id"]
        if not ch.get("replies") or not ch["active"] or not self.can_write:
            return
        try:
            self.hear(ch)
        except Exception as e:
            self.store.log(cid, "Community agent", f"could not read comments: {e}", "warning")
        waiting = self.store.all("select * from comments where channel=? and action is null order by id limit 25", cid)
        if not waiting:
            return
        titles = {v["id"]: v["title"] for v in self.store.all("select id,title from videos where channel=?", cid)}
        today = now().strftime("%Y-%m-%d")
        used = self.store.one("select count(*) n from comments where channel=? and action='reply' and done>=?", cid, today)["n"]
        checked = self.store.one("select count(*) n from comments where channel=? and kind='correction' and done>=?", cid, today)["n"]
        said = {x["reply"] for x in self.store.all("select reply from comments where channel=? and action='reply' order by id desc limit 200", cid)}
        left = {str(c["id"]): c for c in waiting}
        for d in agents.community(self.llm, ch, waiting, titles):
            c = left.pop(d.comment_id, None)
            if not c:
                continue    # it may act only on the comments it was shown, once each
            action, text = d.action, tidy_reply(d.reply)
            try:
                if action == "flag":
                    action, text = self.check_claim(ch, c) if d.kind == "correction" and checked < 3 else ("ignore", "")
                    checked += 1
                if action == "reply" and (not text or used >= ch["replies_per_day"] or text in said):
                    action, text = "ignore", ""
                if action == "reply":
                    youtube.reply(cid, c["comment_id"], text) if c["platform"] == "youtube" else social.reply(c["platform"], cid, c["comment_id"], text)
                    used, _ = used + 1, said.add(text)
                elif action == "hide":
                    youtube.hide(cid, c["comment_id"]) if c["platform"] == "youtube" else social.hide(c["platform"], cid, c["comment_id"])
            except Exception as e:
                self.store.log(cid, "Community agent", f"could not {action} on {c['platform']}: {e}", "warning", c["video_id"])
                action = "error"
            self.store.run("update comments set kind=?,action=?,reply=?,done=? where id=?", d.kind, action, text if action == "reply" else "", stamp(), c["id"])
        for c in left.values():    # the agent said nothing about these; they are not asked about twice
            self.store.run("update comments set kind='other',action='ignore',reply='',done=? where id=?", stamp(), c["id"])
        self._bill(cid)

    def community(self):
        """One round of reading and answering on every channel."""
        for cid, ch in channels(self.store).items():
            if not self.store.get("paused", False):
                try:
                    self.engage(ch)
                except Exception as e:
                    self.store.log(cid, "Community agent", str(e), "error")

    def waiting(self, cid):
        return self.store.all("select id from videos where channel=? and status='ready' and approved=1 order by id", cid)

    def publish_due(self, ch):
        """Evenly spaced uploads, never more than the channel's daily number."""
        if not ch["active"] or ch["publish"] == "draft" or not youtube.connected(ch["id"]):
            return False
        sent = self.store.all("select published from videos where channel=? and published is not null order by published desc limit 10", ch["id"])
        if sum(r["published"][:10] == now().strftime("%Y-%m-%d") for r in sent) >= ch["shorts_per_day"]:
            return False
        gap = timedelta(hours=18 / ch["shorts_per_day"])
        return not sent or now() - datetime.strptime(sent[0]["published"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) >= gap

    def make_due(self, ch):
        """Keep making until the backlog is full."""
        started = self.store.one("select count(*) n from videos where channel=? and created>=?", ch["id"], now().strftime("%Y-%m-%d"))["n"]
        return bool(ch["active"] and self.can_write and len(self.waiting(ch["id"])) < ch["backlog"] and started < ATTEMPTS
                    and self.store.today_ai(ch["id"]) < ch["daily_ai_budget_usd"])

    def watchdog(self, ch, youtube_id, what, serious):
        """If YouTube removes, rejects or hides a video, the channel stops itself and the owner is told."""
        v = self.store.one("select id,title from videos where youtube_id=?", youtube_id)
        if not serious:
            if not self.store.get(f"flag:{youtube_id}"):
                self.store.set(f"flag:{youtube_id}", what)
                alerts.send(self.store, f"flag:{youtube_id}", f"{ch['name']}: {what}", f"Video: {v['title']}\n\nThe channel keeps running. "
                            "Look at the video in YouTube Studio to see why.")
            return
        self.store.update(v["id"], status="removed", reason=what)
        self.store.set(f"channel:{ch['id']}", {**self.store.get(f"channel:{ch['id']}", {}), "active": False})
        self.store.log(ch["id"], "Watchdog", f"channel paused: {what}", "error", v["id"])
        alerts.send(self.store, f"removed:{youtube_id}", f"{ch['name']} has paused itself: YouTube acted on a video",
                    f"Video: {v['title']}\nWhat happened: {what}\n\nThe channel makes and uploads nothing until you switch it on again "
                    "in the panel. Check YouTube Studio and your email from YouTube for a strike or a policy notice first.")

    def report(self):
        """One email a week with every channel's numbers."""
        week = now().strftime("%G-%V")
        if self.store.get("reported") == week or not alerts.configured():
            return
        lines, since = [], stamp(now() - timedelta(days=7))
        for cid, ch in channels(self.store).items():
            h = self.store.all("select subs,views from channel_stats where channel=? order by day desc limit 8", cid)
            sent = self.store.one("select count(*) n from videos where channel=? and published>=?", cid, since)["n"]
            numbers = (f"{h[0]['subs']:,} subscribers ({h[0]['subs'] - h[-1]['subs']:+,}), {h[0]['views']:,} views ({h[0]['views'] - h[-1]['views']:+,})"
                       if h else "not connected to YouTube yet")
            lines.append(f"{ch['name']}: {numbers}; {sent} uploaded this week, {len(self.waiting(cid))} waiting" + ("" if ch["active"] else "; PAUSED"))
        dropped = self.store.one("select count(*) n from videos where status in ('rejected','failed','removed') and created>=?", since)["n"]
        alerts.send(self.store, f"report:{week}", "Weekly report", "\n".join(lines) + f"\n\nDropped by the checks or failed this week: {dropped}"
                    f"\nPaid tools this month: ${self.store.month_spend():.2f} of ${self.tools.budget():.0f}", "info")
        self.store.set("reported", week)

    def tidy(self):
        """Free disk space: leftovers of dropped videos after a week, uploaded ones after a month."""
        for v in self.store.all("select id,folder,status,coalesce(published,created) at from videos where folder is not null and stored=0 "
                                "and status in ('rejected','failed','published')"):
            if v["at"] < stamp(now() - timedelta(days=30 if v["status"] == "published" else 7)):
                shutil.rmtree(v["folder"], ignore_errors=True)
                self.store.update(v["id"], folder=None)
        for v in self.store.all("select folder from videos where stored=1 and status='published' and published<? and folder is not null",
                                stamp(now() - timedelta(days=3))):
            shutil.rmtree(v["folder"], ignore_errors=True)    # every network has it by now, and R2 keeps the checked copy
        self.store.run("delete from settings where key like 'share:%' and json_extract(value,'$.until')<?", time.time())
        free = shutil.disk_usage(".").free / 1e9
        if free < 10:
            alerts.send(self.store, "disk", "The server is running out of disk space",
                        f"{free:.0f} GB are left. Connect Cloudflare R2 on the keys page, or give the server a bigger disk.")

    def waiting(self, cid):
        return self.store.all("select id from videos where channel=? and status='ready' and approved=1 order by id", cid)

    def publish_due(self, ch):
        """Evenly spaced uploads, never more than the channel's daily number."""
        if not ch["active"] or ch["publish"] == "draft" or not youtube.connected(ch["id"]):
            return False
        sent = self.store.all("select published from videos where channel=? and status='published' order by published desc limit 10", ch["id"])
        if sum(r["published"][:10] == now().strftime("%Y-%m-%d") for r in sent) >= ch["shorts_per_day"]:
            return False
        gap = timedelta(hours=18 / ch["shorts_per_day"])
        return not sent or now() - datetime.strptime(sent[0]["published"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) >= gap

    def make_due(self, ch):
        """Keep making until the backlog is full."""
        started = self.store.one("select count(*) n from videos where channel=? and created>=?", ch["id"], now().strftime("%Y-%m-%d"))["n"]
        return bool(ch["active"] and self.can_write and len(self.waiting(ch["id"])) < ch["backlog"] and started < ATTEMPTS
                    and self.store.today_ai(ch["id"]) < ch["daily_ai_budget_usd"])

    def from_script(self, ch, script, job=None):
        """A script written in the chat. Claude looks at the frames there and then publishes, so no API key is needed."""
        vid = self.store.run("insert into videos(channel,title,topic,format,mood,takeaway,text,status,created) values(?,?,?,'chat',?,?,?,'working',?)",
                             ch["id"], script.title, script.title, script.mood, script.takeaway, agents.script_text(script), stamp())
        if job:
            self.store.run("update jobs set video_id=? where id=?", vid, job)
        if self.can_write:    # with a key on the server, chat scripts face the same auditors
            problems = self.board(ch, script, vid, 1, self.store.past(ch["id"]))
            self._bill(ch["id"], vid)
            if problems:
                self.store.update(vid, status="rejected", reason="; ".join(problems)[:500])
                raise AgentError("sent back by the auditors: " + "; ".join(problems))
        try:
            self.produce(ch, script, vid, review=False)
            self.keep(ch, vid, approved=False)
        except Exception as e:
            self.store.update(vid, status="failed", reason=str(e)[:500])
            raise
        return vid

    def jobs(self):
        """Work requested through the connector, oldest first."""
        while j := self.store.one("select * from jobs where status='waiting' order by id limit 1"):
            self.store.run("update jobs set status='working' where id=?", j["id"])
            ch, args = channels(self.store).get(j["channel"]), json.loads(j["args"])
            try:
                if j["kind"] == "selftest":
                    from . import selftest
                    got, vid = [r["status"] for r in selftest.run(self.store, args.get("only"))], None
                    note = ", ".join(f"{got.count(s)} {s}" for s in ("passed", "failed", "skipped"))
                elif j["kind"] == "script":
                    vid, note = self.from_script(ch, Script.model_validate(args["script"]), j["id"]), "ready for review"
                elif j["kind"] == "auto":
                    vid = self.make(ch)
                    note = "made" if vid else "no idea passed the checks"
                else:
                    vid, v = args["video_id"], self.store.one("select * from videos where id=?", args["video_id"])
                    if v["status"] != "ready":
                        raise ValueError(f"video is {v['status']}, not ready")
                    note = "published" if self.publish({**ch, "publish": args["visibility"]}, vid) else "held back by the Release auditor"
                self.store.run("update jobs set status='done',result=?,video_id=? where id=?", note, vid, j["id"])
            except Exception as e:
                self.store.run("update jobs set status='failed',result=? where id=?", str(e)[:500], j["id"])
                self.store.log(j["channel"], "Studio", f"request {j['id']} failed: {e}", "error")

    def make(self, ch):
        """One finished video, or None."""
        cid = ch["id"]
        past = self.store.past(cid)
        fmt = agents.pick_format(ch, past)
        self.store.log(cid, "Researcher", "looking for stories")
        try:
            ideas = agents.researcher(self.llm, ch, past, guidance(self.store, cid))
        finally:
            self._bill(cid)
        self.store.log(cid, "Researcher", f"{len(ideas)} verified ideas")
        for idea in ideas[:3]:
            vid = self.store.run("insert into videos(channel,title,topic,format,status,created) values(?,?,?,?,'working',?)",
                                 cid, idea.topic, idea.topic, fmt, stamp())
            try:
                script, note = self.approve_script(ch, idea, fmt, vid)
                if script is None:
                    self.store.update(vid, status="rejected", reason=note)
                    continue
                self.store.update(vid, title=script.title, mood=script.mood, takeaway=script.takeaway,
                                  text=agents.script_text(script), score=note)
                self.produce(ch, script, vid)
                self.keep(ch, vid, approved=True)
                return vid
            except AgentError as e:
                self.store.update(vid, status="rejected", reason=str(e))
                self.store.log(cid, "Studio", f"dropped: {e}", "warning", vid)
            except Exception as e:
                self.store.update(vid, status="failed", reason=str(e)[:500])
                raise
            finally:
                self._bill(cid, vid)
        return None

    def study(self, ch):
        """Daily numbers; weekly lessons and niche playbook."""
        cid = ch["id"]
        if not youtube.connected(cid):
            return
        today = now().strftime("%Y-%m-%d")
        if self.store.get(f"stats:{cid}") != today:
            for trouble in youtube.collect(cid, self.store):
                self.watchdog(ch, *trouble)
            self.store.set(f"stats:{cid}", today)
            self.store.log(cid, "Analytics", "numbers updated")
        week = now().strftime("%G-%V")
        if self.store.get(f"studied:{cid}") == week or not self.can_write:
            return
        hits, thumbs = youtube.top_shorts(ch)
        if hits:
            p = agents.scout(self.llm, ch, hits, thumbs)
            self.store.set(f"playbook:{cid}", p.visual_rules + p.hook_patterns + [f"Avoid: {a}" for a in p.avoid])
            self.store.log(cid, "Scout", f"studied {len(hits)} top Shorts in the niche")
        rows = results(self.store, cid)
        if len(rows) >= 5:
            got = agents.learner(self.llm, ch, rows, "\n".join(self.store.get(f"lessons:{cid}", [])))
            self.store.set(f"lessons:{cid}", got.lessons[:12])
            self.store.log(cid, "Learner", f"{len(got.lessons)} lessons saved")
        self.store.set(f"studied:{cid}", week)
        self._bill(cid)

    def once(self, pick=None):
        """One pass over the channels. Trouble on one channel never stops the others."""
        import anthropic
        self.tools.check_balances()
        self.back_up()
        self.tidy()
        self.report()
        for cid, ch in channels(self.store).items():
            if self.store.get("paused", False) or (pick and cid != pick):
                continue
            try:
                self.study(ch)
                if self.publish_due(ch) and (ready := self.waiting(cid)):
                    self.publish(ch, ready[0]["id"])
                self.distribute(ch)
                if pick or self.make_due(ch):
                    self.make(ch)
                self.store.set(f"fails:{cid}", 0)
            except Exception as e:
                text = str(e)
                self.store.log(cid, "Studio", text, "error")
                traceback.print_exc()
                if isinstance(e, anthropic.APIStatusError) and "credit balance" in text.lower():
                    alerts.send(self.store, "empty:claude", "Claude balance has run out",
                                "No scripts can be written until it is topped up, so all channels are waiting.\n\n"
                                "Top up: https://platform.claude.com/settings/billing")
                    return
                fails = self.store.get(f"fails:{cid}", 0) + 1
                self.store.set(f"fails:{cid}", fails)
                if fails == 3:
                    alerts.send(self.store, f"stuck:{cid}", f"{ch['name']} has failed three times in a row", f"Last error:\n{text}")

    def forever(self, minutes=20):
        self.store.run("update videos set status='failed', reason='the studio restarted' where status='working'")
        self.store.run("update jobs set status='waiting' where status='working'")
        last = talked = 0.0
        while True:
            self.store.set("heartbeat", stamp())
            self.jobs()
            if time.time() - talked > 15 * 60:    # comments are read and answered more often than videos are made
                talked = time.time()
                self.community()
            if time.time() - last > minutes * 60:
                last = time.time()
                self.once()
            time.sleep(5)


def line_prompt(line, k):
    return [p for l in line for _, p in l["shots"]][k]


def results(store, cid):
    return store.all("""select v.title,v.topic,v.format,v.mood,v.seconds,v.text,v.published,s.views,s.likes,s.comments,
      s.retention,s.subs from videos v join video_stats s on s.youtube_id=v.youtube_id
      where v.channel=? and s.day=(select max(day) from video_stats where youtube_id=v.youtube_id) order by v.id desc limit 60""", cid)
