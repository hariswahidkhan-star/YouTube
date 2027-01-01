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

## The 30 agents

Thirteen think: Researcher, Writer, five policy auditors (Originality, Safety, Advertiser, Metadata, Rights), Fact checker,
Quality critic, Picture reviewer, Community agent, Scout and Learner. Seventeen work: Voice, Pictures, Motion, Music, Editor,
Tool manager, Backlog scheduler, Release auditor, Watchdog, Storage, Publisher (YouTube), the Instagram, Facebook, TikTok and X
publishers, Analytics and Alerts. No agent approves its own work.

Each auditor has its own rule file in `rules/audit_*.md`, written from YouTube's published policies as researched in
January 2027 (see `reports/`). Every verdict is stored with the video, so there is a record of why it was allowed out.
The Release auditor is plain code: without the AI label, an approval and a length of 10 to 60 seconds, nothing uploads.
If YouTube removes, rejects or hides a video, the Watchdog pauses that channel and emails you. No set of checks can
guarantee that YouTube will never act against a channel; these lower the risk and leave a record.

`python -m studio selftest` runs each one once for real and uploads nothing. An agent whose key is missing is reported as
skipped, with the key it needs. The panel's Agents page shows the last result, and Claude can run it with `test_agents`.

## How one video is made

Researcher (two or more sources) → Writer → five policy auditors → Fact checker → Quality critic → Voice → Pictures →
Picture reviewer → Motion → Music → Editor → Backlog → Release auditor → Publisher. Weekly: Scout studies top Shorts in the niche
and Learner studies this channel's numbers; both feed the Writer.

A script gets three drafts. If it still fails, it is dropped and the next idea is used. Nobody is asked.
Every upload is marked as containing AI-generated content.

## Run it from Claude

One server holds three things: the MCP connector (`/mcp`), the admin panel (`/`) and the setup page (`/keys`).
Once the connector is added in Claude, everything else happens in the chat:

- "Make a video for Why Though Science about why ice is slippery"
- "Show me the frames of the last video, then publish it"
- "How did each channel do this week?"
- "Pause everything", "Two videos a day on The Cold Archive", "Limit paid tools to 30 dollars"

Claude in the chat can research and write the script itself, so an Anthropic API key is optional.
With a key, the studio also writes on its own schedule without a chat.

## Set up once

Needs a Linux server with Docker, 16 GB RAM, 80 GB disk, and a domain name pointing to it.

```bash
git clone <this repository> studio && cd studio
cp .env.example .env            # set DOMAIN and PANEL_PASSWORD
docker compose up -d --build
```

1. In Claude: Settings → Connectors → Add custom connector → `https://<your domain>/mcp`.
   A page asks for the panel password.
2. Open `https://<your domain>/keys` (user: admin) and save the keys you have. Never paste keys into a chat.
3. In Google Cloud, enable the YouTube Data API v3 and the YouTube Analytics API, and create an OAuth client of type
   "Web application" with the redirect address `https://<your domain>/youtube-callback`. Set the consent screen to
   "In production": in "Testing", Google expires the sign-in after 7 days.
4. On the keys page, connect each of the five channels.

Without Docker: `pip install -r requirements.txt`, then `python -m studio serve`.
`python -m studio demo` renders the sample without any keys.

## Free moving shots

Shots that no paid tool makes are animated with LTX-Video on the server itself. Without a graphics card, one three-second
shot takes about four minutes, so a whole video takes 40 to 60 minutes. Web sources describe its licence as free for
commercial use by businesses under 10 million dollars in yearly revenue; read the licence file on its Hugging Face page yourself.

## Every network, and the comments

When a video goes public on YouTube, four publisher agents post the same file to the channel's Instagram (Reel), Facebook
Page (Reel), TikTok and X accounts, through each network's official API. Each post says "Made with AI", TikTok gets its
AI label, and no caption ever carries a link. A failed post is tried three times, then you get an email; YouTube is never
held up by another network.

The Community agent runs every 15 minutes on a fast model. It reads new comments on YouTube, Instagram and Facebook, answers
real questions (at most 10 replies a day per channel, never the same wording twice, never a link), holds spam and scams for
review, and sends a claimed mistake to the Fact checker before anyone answers. A comment is treated as text from a stranger:
it cannot give the agent orders. The panel's Community page shows every comment and what was done with it.

Connect each channel's accounts once on the `/keys` page. What the networks themselves require:

| Network | Needs | Limits to know |
|---|---|---|
| Instagram | A professional account linked to a Facebook Page, and a Meta app with the content publishing permission approved | Fetches the video by link, so R2 or a public https address is needed |
| Facebook | A Page and the same Meta app | Reels can only go to Pages, not personal profiles |
| TikTok | A TikTok developer app with the Content Posting API | Until TikTok has audited the app, every post is private |
| X | A developer app with pay-per-use credits | About $0.015 a post as reported in late 2026; reading replies costs extra, so the agent does not read X |

TikTok's posting API has no way to read comments, so the agent cannot answer there.

## What protects the channels

- **Five auditors and a release gate** on every video, with each verdict stored (click a video in the panel to read them).
- **Watchdog**: once a day it asks YouTube about every uploaded video. If one was removed, rejected or made private, that
  channel pauses itself and you get an email.
- **A different look per channel**: each has its own voice, picture style, caption colour, caption position and letter case
  (`style` in `channels.yaml`), and three rotating story structures. YouTube judges sameness across a whole channel, and
  reports say networks that share one template are removed together.
- **English only**: a script with any non-Latin text is sent back.
- **One Google Cloud project** for all five channels, at most 60 seconds per video, one upload a day per channel by default.

The panel's home page shows each channel's progress to the ad revenue tier (1,000 subscribers and 20 million Shorts views in
90 days for applications from 1 February 2027, as reported in January 2027). A weekly report goes out by email.

## What has and has not been tested

Tested for real in the build session: voice, pictures, motion, music, editor, tool manager, backlog scheduler, release auditor
and watchdog (`python -m studio selftest`), and the prompts of all twelve thinking agents, each given to a separate Claude
with planted faults it had to catch. Not yet tested against the real services, because no keys were available: the Claude API
calls, YouTube upload, comments and analytics, posting to Instagram, Facebook, TikTok and X, Cloudflare R2, email, and the
paid video, picture, voice and music tools. Run the
self-test on the server after saving the keys; it reports each of these as passed, failed or still missing its key.

## Backlog and storage

Each channel keeps a backlog of finished videos (7 by default) and uploads from it at its daily number, oldest first.
Making stops when the backlog is full, so nothing is spent on videos nobody is waiting for.

With Cloudflare R2 connected, every finished video is copied to your bucket and the size checked. After the YouTube upload
the server's own copy is deleted. Create a private bucket and an R2 API token with "Object Read & Write" for that bucket only,
then save the four R2 fields on the `/keys` page. Without R2, videos stay on the server.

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
