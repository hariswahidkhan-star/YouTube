# Studio

Runs five YouTube Shorts channels without daily work from you. Agents find a story, write it,
check it, make the video, upload it, read the results and adjust. An admin panel shows everything.

| Channel | Language | Subject |
|---|---|---|
| Strange But Documented | English | Strange true history |
| The Cold Archive | English | Old unsolved mysteries |
| Why Though Science | English | Everyday science |
| Career Blueprint | English | Study methods and certifications |
| One Last Secret | English | Fictional suspense stories |

## How one video is made

Researcher (two or more sources) → Writer → Policy → Fact check → Quality → Voice → Pictures →
Picture review → Clips → Music → Editor → Publisher. Weekly: Scout studies top Shorts in the niche
and Learner studies this channel's numbers; both feed the Writer.

A script gets three drafts. If it still fails, it is dropped and the next idea is used. Nobody is asked.
Every upload is marked as containing AI-generated content.

## Set up once

Needs Linux, Python 3.11+, ffmpeg, 16 GB RAM, 40 GB disk. A GPU is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # fill it in
python -m studio demo                # renders the sample, needs no keys
python -m studio auth history        # once per channel, on a computer with a browser
python -m studio panel               # http://127.0.0.1:8080, user: admin
python -m studio run                 # the studio itself; leave it running
```

For `auth`, create an OAuth client of type "Desktop app" in Google Cloud with the YouTube Data API v3
and the YouTube Analytics API enabled. Set the consent screen to "In production": in "Testing",
Google expires the sign-in after 7 days.

On a server, copy `deploy/*.service` to `/etc/systemd/system/`, adjust the paths, and run
`systemctl enable --now studio studio-panel`. The panel listens on the machine itself only;
put HTTPS in front (Caddy, for example) before opening it to the internet.

## What to edit

| File | Controls |
|---|---|
| `channels.yaml` | Channels, voices, look, videos per day |
| `providers.yaml` | Paid tools, their order, prices, monthly budget |
| `rules/*.md` | What the agents must follow: viral, human feel, policy |

Model names and prices in `providers.yaml` came from web searches in January 2027, not from a live
call. A wrong name is skipped and logged, so check the panel after adding a key.

Only ElevenLabs reports its remaining balance, so it warns early. Other tools are reported by email
the first time they refuse a job for lack of balance.

Tests: `python -m pytest -q`
