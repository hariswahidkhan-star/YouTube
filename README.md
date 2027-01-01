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
