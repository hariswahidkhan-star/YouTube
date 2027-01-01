"""One SQLite file holds everything the panel shows."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
create table if not exists videos(id integer primary key, channel text, title text, topic text, format text, mood text,
  takeaway text, text text, status text, stage text, reason text, youtube_id text, folder text, seconds real,
  score int, cost real default 0, created text, published text, approved int default 0, stored int default 0);
create table if not exists events(id integer primary key, at text, channel text, video_id int, agent text, level text, message text);
create table if not exists video_stats(youtube_id text, day text, views int, likes int, comments int, retention real,
  minutes real, subs int, primary key(youtube_id, day));
create table if not exists channel_stats(channel text, day text, subs int, views int, videos int, primary key(channel, day));
create table if not exists settings(key text primary key, value text);
create table if not exists spend(id integer primary key, at text, provider text, usd real, channel text);
create table if not exists tools(name text primary key, state text, detail text, paused_until text, balance text, checked text);
create table if not exists audits(id integer primary key, video_id int, at text, draft int, auditor text, approved int, score int, problems text);
create table if not exists posts(id integer primary key, video_id int, platform text, remote_id text, status text, note text,
  tries int default 0, at text, unique(video_id, platform));
create table if not exists comments(id integer primary key, channel text, platform text, video_id int, comment_id text, author text,
  text text, at text, kind text, action text, reply text, done text, unique(platform, comment_id));
create table if not exists jobs(id integer primary key, kind text, channel text, args text, status text default 'waiting',
  result text, video_id int, created text);
"""


def now():
    return datetime.now(timezone.utc)


def stamp(d=None):
    return (d or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, path="data/studio.db"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        with self.db() as d:
            d.executescript("pragma journal_mode=wal;" + SCHEMA)
            for column in ("approved int default 0", "stored int default 0", "visibility text"):   # databases made by older versions
                try:
                    d.execute(f"alter table videos add column {column}")
                except sqlite3.OperationalError:
                    pass

    @contextmanager
    def db(self):
        d = sqlite3.connect(self.path, timeout=30)
        d.row_factory = sqlite3.Row
        try:
            with d:
                yield d
        finally:
            d.close()

    def all(self, q, *a):
        with self.db() as d:
            return [dict(r) for r in d.execute(q, a)]

    def one(self, q, *a):
        return (self.all(q, *a) or [None])[0]

    def run(self, q, *a):
        with self.db() as d:
            return d.execute(q, a).lastrowid

    def log(self, channel, agent, message, level="info", video_id=None):
        print(f"[{channel}] {agent}: {message}", flush=True)
        self.run("insert into events(at,channel,video_id,agent,level,message) values(?,?,?,?,?,?)",
                 stamp(), channel, video_id, agent, level, str(message)[:2000])

    def update(self, vid, **f):
        self.run(f"update videos set {','.join(k + '=?' for k in f)} where id=?", *f.values(), vid)

    def get(self, key, default=None):
        r = self.one("select value from settings where key=?", key)
        return json.loads(r["value"]) if r else default

    def set(self, key, value):
        self.run("insert into settings values(?,?) on conflict(key) do update set value=excluded.value", key, json.dumps(value, ensure_ascii=False))

    def past(self, channel):
        return self.all("select title,text,format from videos where channel=? and status in ('ready','published') order by id", channel)

    def month_spend(self):
        return self.one("select coalesce(sum(usd),0) s from spend where provider!='Claude' and at>=?", now().strftime("%Y-%m-01"))["s"]

    def today_ai(self, channel):
        return self.one("select coalesce(sum(usd),0) s from spend where provider='Claude' and channel=? and at>=?", channel, now().strftime("%Y-%m-%d"))["s"]

    def pay(self, provider, usd, channel):
        self.run("insert into spend(at,provider,usd,channel) values(?,?,?,?)", stamp(), provider, usd, channel)

    def audit(self, video_id, draft, auditor, review):
        """Every verdict is kept, so there is a record of why each video was allowed out."""
        self.run("insert into audits(video_id,at,draft,auditor,approved,score,problems) values(?,?,?,?,?,?,?)", video_id, stamp(), draft, auditor,
                 int(review.approved), review.score, json.dumps(review.problems, ensure_ascii=False))

    def audits(self, video_id):
        return [{**r, "problems": json.loads(r["problems"])} for r in
                self.all("select at,draft,auditor,approved,score,problems from audits where video_id=? order by id", video_id)]

    def posted(self, video_id, platform, status, remote_id, note, tries=0):
        self.run("insert into posts(video_id,platform,remote_id,status,note,tries,at) values(?,?,?,?,?,?,?) on conflict(video_id,platform) do update "
                 "set remote_id=excluded.remote_id,status=excluded.status,note=excluded.note,tries=excluded.tries,at=excluded.at",
                 video_id, platform, remote_id, status, note, tries, stamp())

    def heard(self, channel, platform, video_id, c):
        """Remember a comment. Returns False when it was already known."""
        with self.db() as d:
            return d.execute("insert or ignore into comments(channel,platform,video_id,comment_id,author,text,at) values(?,?,?,?,?,?,?)",
                             (channel, platform, video_id, c["id"], c.get("author", "")[:80], c.get("text", "")[:2000], c.get("at", ""))).rowcount == 1

    def queue(self, kind, channel, **args):
        return self.run("insert into jobs(kind,channel,args,created) values(?,?,?,?)", kind, channel, json.dumps(args, ensure_ascii=False), stamp())

    # tools
    def tool(self, name, state, detail="", hours=0, balance=None):
        until = stamp(now() + timedelta(hours=hours)) if hours else ""
        self.run("insert into tools values(?,?,?,?,?,?) on conflict(name) do update set state=excluded.state, detail=excluded.detail,"
                 "paused_until=excluded.paused_until, balance=coalesce(excluded.balance,balance), checked=excluded.checked",
                 name, state, detail[:300], until, balance, stamp())

    def paused(self, name):
        r = self.one("select paused_until p from tools where name=?", name)
        return bool(r and r["p"] and r["p"] > stamp())
