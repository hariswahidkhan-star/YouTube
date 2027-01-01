"""Runs the agents in order. A video that fails any check is dropped and the next idea is tried; nobody is asked."""
import json
import os
import re
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import agents, alerts, media, render, youtube
from .llm import LLM, AgentError
from .models import Script
from .store import now, stamp

EDITABLE = ("active", "publish", "shorts_per_day")


def channels(store, path="channels.yaml"):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {k: {**cfg["defaults"], **v, **store.get(f"channel:{k}", {}), "id": k} for k, v in cfg["channels"].items()}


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

    def approve_script(self, ch, idea, fmt, vid):
        """Writer against four reviewers; up to three drafts."""
        past, hints = self.store.past(ch["id"]), guidance(self.store, ch["id"])
        script, problems = None, []
        for draft in range(3):
            self.stage(ch, vid, "Writer", f"draft {draft + 1}: {idea.topic}")
            script = agents.writer(self.llm, ch, idea, hints, fmt, problems, script)
            problems = agents.structure_problems(script)
            reviews = [("Policy", lambda: agents.policy_checker(self.llm, ch, script, past)),
                       ("Fact check", lambda: agents.fact_checker(self.llm, ch, script)),
                       ("Quality", lambda: agents.script_critic(self.llm, ch, script))]
            for name, check in reviews if not problems else []:
                r = check()
                self.stage(ch, vid, name, "approved" if r.approved else "; ".join(r.problems))
                if not r.approved:
                    problems = r.problems or ["rejected without a reason"]
                    break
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
            film = render.Film(line, total, pics)
            if not review:
                break
            r = agents.video_critic(self.llm, ch, script, [film.still(k) for k in range(len(film.shots))])
            score = r.score
            self.stage(ch, vid, "Picture review", "approved" if r.approved else "; ".join(r.problems))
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
        bed, used = self.tools.music(script, ch, folder / "music.mp3")
        self.stage(ch, vid, "Music", used)
        media.soundtrack(line, total, script.mood, vid, folder / "sound.wav", render.load_audio(bed) if bed else None)
        self.stage(ch, vid, "Editor", f"rendering {total:.0f} seconds")
        film = render.Film(line, total, pics, clips)
        out = render.render(film, folder / "sound.wav", folder / "video.mp4")
        (folder / "cover.jpg").write_bytes(film.still(0))
        if review and clips:
            r = agents.video_critic(self.llm, ch, script, [film.still(k) for k in range(len(film.shots))])
            if not r.approved:
                self.stage(ch, vid, "Picture review", "moving shots rejected, using stills: " + "; ".join(r.problems))
                film = render.Film(line, total, pics)
                render.render(film, folder / "sound.wav", out)
        self.store.update(vid, seconds=total, **({"score": score} if score is not None else {}))
        return out

    def publish(self, ch, script, vid, path):
        if ch["publish"] == "draft" or not youtube.connected(ch["id"]):
            self.store.update(vid, status="ready", stage="Ready")
            why = "draft mode" if ch["publish"] == "draft" else "YouTube is not connected for this channel yet"
            self.store.log(ch["id"], "Publisher", f"video is ready but not uploaded: {why}", video_id=vid)
            return
        yid = youtube.upload(ch["id"], path, youtube.upload_body(script, ch))
        self.store.update(vid, status="published", stage="Published", youtube_id=yid, published=stamp())
        self.store.log(ch["id"], "Publisher", f"uploaded as {ch['publish']}", video_id=vid)

    def flush(self, ch):
        """Upload the oldest reviewed video that was finished before YouTube was connected."""
        if ch["publish"] == "draft" or not youtube.connected(ch["id"]):
            return False
        v = self.store.one("select id,folder from videos where channel=? and status='ready' and score is not null order by id limit 1", ch["id"])
        if not v:
            return False
        folder = Path(v["folder"])
        self.publish(ch, Script.model_validate_json((folder / "script.json").read_text(encoding="utf-8")), v["id"], folder / "video.mp4")
        return True

    def from_script(self, ch, script, job=None):
        """A script written in the chat. Claude looks at the frames there and then publishes, so no API key is needed."""
        vid = self.store.run("insert into videos(channel,title,topic,format,mood,takeaway,text,status,created) values(?,?,?,'chat',?,?,?,'working',?)",
                             ch["id"], script.title, script.title, script.mood, script.takeaway, agents.script_text(script), stamp())
        if job:
            self.store.run("update jobs set video_id=? where id=?", vid, job)
        try:
            self.produce(ch, script, vid, review=False)
            self.store.update(vid, status="ready", stage="Waiting for a look")
            self.store.log(ch["id"], "Studio", "ready for review in the chat", video_id=vid)
        except Exception as e:
            self.store.update(vid, status="failed", reason=str(e)[:500])
            raise
        return vid

    def jobs(self):
        """Work requested through the connector, oldest first."""
        while j := self.store.one("select * from jobs where status='waiting' order by id limit 1"):
            self.store.run("update jobs set status='working' where id=?", j["id"])
            ch, args = channels(self.store)[j["channel"]], json.loads(j["args"])
            try:
                if j["kind"] == "script":
                    vid, note = self.from_script(ch, Script.model_validate(args["script"]), j["id"]), "ready for review"
                elif j["kind"] == "auto":
                    vid = self.make(ch)
                    note = "made" if vid else "no idea passed the checks"
                else:
                    vid, v = args["video_id"], self.store.one("select * from videos where id=?", args["video_id"])
                    if v["status"] != "ready":
                        raise ValueError(f"video is {v['status']}, not ready")
                    folder = Path(v["folder"])
                    self.publish({**ch, "publish": args["visibility"]}, Script.model_validate_json(
                        (folder / "script.json").read_text(encoding="utf-8")), vid, folder / "video.mp4")
                    note = self.store.one("select status from videos where id=?", vid)["status"]
                self.store.run("update jobs set status='done',result=?,video_id=? where id=?", note, vid, j["id"])
            except Exception as e:
                self.store.run("update jobs set status='failed',result=? where id=?", str(e)[:500], j["id"])
                self.store.log(ch["id"], "Studio", f"request {j['id']} failed: {e}", "error")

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
                path = self.produce(ch, script, vid)
                self.publish(ch, script, vid, path)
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
            youtube.collect(cid, self.store)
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

    def due(self, ch):
        today = now().strftime("%Y-%m-%d")
        rows = self.store.all("select status,coalesce(published,created) created from videos where channel=? and coalesce(published,created)>=? order by id", ch["id"], today)
        done = sum(r["status"] in ("ready", "published") for r in rows)
        if not ch["active"] or done >= ch["shorts_per_day"] or len(rows) >= ch["shorts_per_day"] + 3:
            return False
        if self.store.today_ai(ch["id"]) >= ch["daily_ai_budget_usd"]:
            return False
        last = self.store.one("select max(coalesce(published,created)) created from videos where channel=? and status in ('ready','published')", ch["id"])
        gap = timedelta(hours=18 / ch["shorts_per_day"])
        return not last["created"] or now() - datetime.strptime(last["created"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) >= gap

    def once(self, pick=None):
        """One pass over the channels. Trouble on one channel never stops the others."""
        import anthropic
        self.tools.check_balances()
        for cid, ch in channels(self.store).items():
            if self.store.get("paused", False) or (pick and cid != pick):
                continue
            try:
                self.study(ch)
                if pick or self.due(ch):
                    self.flush(ch) or (self.can_write and self.make(ch))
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
        last = 0.0
        while True:
            self.store.set("heartbeat", stamp())
            self.jobs()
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
