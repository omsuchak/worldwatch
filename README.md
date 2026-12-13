# 🌍 Worldwatch — AI that watches the world

Worldwatch checks public webcams around the world every few minutes and uses AI to spot **interesting,
non-identifying moments**: a fox at a den, a bird at a feeder, a train passing a station, fog rolling over
a mountain or a spectacular sunset. Each moment becomes a small **event card** in a live feed that you can
search by type and location and explore on a world map.

**It runs 100% free.** All detection runs locally on your CPU, the default webcams need no API key,
and API keys are optional add-ons (see [Adding API keys](#adding-api-keys-optional)).

```
 public webcams ──► watcher (Python) ──► SQLite + thumbnails ──► API (FastAPI) ──► web app (Next.js)
   YouTube live      change filter                                 /api/events       live feed
   foto-webcam.eu    YOLO + CLIP                                   /api/facets       filters + search
   NPS / USGS        sunset + weather checks                       /api/cams         world map
   Windy (key)       privacy blur
```

## Privacy

Worldwatch is built for wildlife, weather and nature, **not** for watching people.

- People and vehicles are detected and **blurred** in every stored thumbnail, and they are never the subject of an event.
- Frames where people fill a large part of the view are dropped entirely.
- Only official, intentionally public cameras are used: no unsecured-camera directories. Windy cams are limited to scenic categories (no traffic, city or square cams).
- No video is stored, only event cards and a small, blurred thumbnail. Every card links back to the original camera.
- There is no face recognition, licence plate reading, crime detection or tracking, and none should be added.

## What it detects

| Type | How |
| --- | --- |
| 🐦 Birds / 🦊 Wildlife | YOLOv8 finds animals; CLIP names the species from the crop (cardinal, bald eagle, red fox, gray wolf, elephant…). Underwater cams use CLIP on the whole frame (manatee, shark, sea turtle…). |
| 🚆 Trains | YOLOv8 `train` class on railway cams. |
| 🌅 Sky | Sun elevation (computed from the camera's coordinates) near the horizon **and** a vividly glowing sky → sunrise / sunset / "spectacular sunset". CLIP also flags rainbows and auroras. |
| 🌦️ Weather | CLIP classifies the scene (clear, cloudy, fog, snow, rain, storm); a change that holds for two checks becomes an event ("fog rolled in"). |
| 🌋 Nature | Lava glow on volcano cams. |

An event fires when something **appears** (it wasn't in the previous frame), with per-camera cooldowns so the
feed stays interesting instead of repeating "eagle still in nest" every 5 minutes.

## Quick start

Requirements: Python 3.10+, Node.js 18+, about 2 GB of disk for the PyTorch CPU wheels and models.

```bash
git clone https://github.com/omsuchak/worldwatch.git
cd worldwatch

# 1. Watcher + API
python3 -m venv watcher/.venv
watcher/.venv/bin/pip install -r watcher/requirements.txt

# 2. Web app
(cd web && npm install)

# 3. Run both (watcher/API on :8000, web app on :3000)
./scripts/dev.sh
```

Open http://localhost:3000. The first check runs immediately, so the first cards appear within about a
minute (models download automatically on first run: YOLOv8s is about 22 MB and CLIP ViT-B/32 about 600 MB).

Running the pieces separately:

```bash
cd watcher
.venv/bin/python -m worldwatch serve            # API + watcher on :8000
.venv/bin/python -m worldwatch serve --no-watch # API only
.venv/bin/python -m worldwatch watch --once     # one check of every camera, then exit
.venv/bin/python -m worldwatch cams             # list configured cameras

cd web && npm run dev                           # web app on :3000 (proxies /api to :8000)
```

If the API runs somewhere else, start the web app with `WW_API_URL=http://host:8000 npm run dev`.

## Adding API keys (optional)

Worldwatch reads keys from a `.env` file in the repo root. **Never commit this file** (it is already in `.gitignore`).

1. Copy the template:

   ```bash
   cp .env.example .env
   ```

2. Get the key(s) you want and paste them into `.env`:

   | Key | What it adds | Where to get it (free) |
   | --- | --- | --- |
   | `WINDY_API_KEY` | Extra scenic webcams worldwide from the Windy Webcams API (beaches, mountains, lakes, forests) | https://api.windy.com/keys → create a key for **Webcams API** (free tier) |
   | `GEMINI_API_KEY` | Natural-language captions written by Gemini instead of templates | https://aistudio.google.com/apikey |

   Your `.env` should look like this:

   ```bash
   WINDY_API_KEY=your-windy-key-here
   GEMINI_API_KEY=your-gemini-key-here
   ```

3. Restart the watcher (`./scripts/dev.sh` or `python -m worldwatch serve`). On startup you should see
   `Windy: discovered N webcams` in the log, and `python -m worldwatch cams` will list the extra `windy-…` cameras.

Tuning (also in `.env`):

| Variable | Default | Meaning |
| --- | --- | --- |
| `WINDY_CATEGORIES` | `beach,mountain,lake,forest,coast` | Windy categories to include |
| `WINDY_COUNTRIES` | (all) | Comma-separated ISO country codes, e.g. `NO,IS,NZ` |
| `WINDY_LIMIT` | `25` | How many Windy webcams to watch (max 50 per request) |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model used for captions |
| `WW_INTERVAL` | `300` | Seconds between checks of every camera |
| `WW_YOLO_MODEL` | `yolov8s.pt` | `yolov8n.pt` is faster, `yolov8m.pt` is more accurate |

Notes on the free tiers:
- Windy's free tier only returns low-resolution preview images, and their URLs expire after 10 minutes. Worldwatch refreshes them before every check.
- Gemini's free tier is rate-limited, and Google may use free-tier data to improve its products. Only blurred frames are sent. If a call fails, Worldwatch falls back to template captions.
- Keys can also be set as normal environment variables (e.g. in your hosting provider). Real environment variables take priority over `.env`.

## Adding cameras

Cameras live in [`watcher/cams.json`](watcher/cams.json). Three keyless source types are supported:

```jsonc
// A YouTube live stream: uses the stream's live thumbnail, which YouTube refreshes every few minutes
{"id": "my-feeder", "name": "My Feeder", "source": "youtube", "video_id": "VIDEO_ID",
 "kind": "feeder", "place": "Town, Region", "country": "GB", "lat": 51.5, "lon": -0.12},

// Any public JPEG snapshot URL (national parks, observatories, volcano cams…)
{"id": "my-cam", "name": "My Cam", "source": "jpeg", "url": "https://example.org/cam.jpg",
 "link": "https://example.org/cam-page", "kind": "mountain", "place": "…", "country": "US", "lat": 0, "lon": 0},

// A foto-webcam.eu camera (id from https://www.foto-webcam.eu)
{"id": "zugspitze", "name": "Zugspitze Summit", "source": "fotowebcam", "cam": "zugspitze",
 "kind": "mountain", "place": "Zugspitze, Bavaria", "country": "DE", "lat": 47.42, "lon": 10.98}
```

`kind` adjusts detection and captions: `feeder`, `nest`, `den`, `forest`, `waterhole`, `underwater`, `river`,
`railway`, `mountain`, `beach`, `lake` or `volcano`. Sunsets, weather changes and rainbows are only reported for
scenic kinds (`mountain`, `beach`, `lake`, `river`, `volcano`, `railway`).

YouTube live streams sometimes restart with a new video ID. If a camera stays offline, update its `video_id`.
Please pick cameras that point at nature, not at people, and respect each camera's terms of use.

## API

| Endpoint | Description |
| --- | --- |
| `GET /api/events` | Event cards, newest first. Filters: `type` (comma-separated), `q` (text search), `country`, `cam`, `after_id` (for live polling), `before_id` (pagination), `limit` |
| `GET /api/facets` | Counts by type and country |
| `GET /api/cams` | Cameras with online status, current weather and sun elevation |
| `GET /api/stream` | Server-sent events: each new card as it happens |
| `GET /thumbs/{file}` | Blurred event thumbnails |

## Hosting for free

### Hugging Face Spaces (recommended)

The [`Dockerfile`](Dockerfile) builds one container that runs the watcher, the API and the web app on port 7860.
Hugging Face's free CPU Spaces (2 vCPU, 16 GB RAM) run it with a public URL.

1. Create a free account at https://huggingface.co/join.
2. Create a token with **Write** access at https://huggingface.co/settings/tokens.
3. Deploy:

   ```bash
   pip install huggingface_hub
   HF_TOKEN=hf_your_token python scripts/deploy_hf_space.py your-username/worldwatch
   ```

   Any `WINDY_API_KEY` or `GEMINI_API_KEY` set in your shell is saved as a Space **secret**, never in the files.
   You can also add keys later in the Space's **Settings → Variables and secrets**.
4. The Space builds in about 5–10 minutes. Then open `https://huggingface.co/spaces/your-username/worldwatch`.

Free Spaces sleep after 48 hours without visitors and wake up on the next visit. Their disk is not persistent,
so the event history starts fresh after a restart or sleep.

Test the same container locally with `docker build -t worldwatch . && docker run -p 7860:7860 worldwatch`.

### Other options

- **Your own computer:** `./scripts/dev.sh`. A laptop CPU easily handles about 50 cameras every 5 minutes (a full check of 35 cams takes about 15 s).
- **Always-on:** Oracle Cloud's "Always Free" ARM VM (4 cores, 24 GB RAM) runs the watcher and the web app comfortably.
  Run `python -m worldwatch serve --host 0.0.0.0`, then `npm run build && npm start` in `web/`.
- Detection needs PyTorch, so serverless free tiers (Vercel, Netlify) can host the web app but not the watcher.

## Project layout

```
watcher/
  cams.json            curated camera list
  worldwatch/
    sources.py         frame fetching (YouTube live thumbnails, JPEG, foto-webcam.eu)
    windy.py           optional Windy Webcams API source
    detect.py          YOLOv8 + CLIP detection
    scene.py           sun position, sky glow, frame change
    privacy.py         blurring people and vehicles
    engine.py          turns detections into events (appearance logic, cooldowns)
    captions.py        template captions, optional Gemini captions
    db.py / api.py     SQLite storage and FastAPI server
web/                   Next.js app: live feed, filters, search, Leaflet map
```

## Credits and licences

- Webcam imagery belongs to the camera operators (Cornell Lab, explore.org, Virtual Railfan, foto-webcam.eu, NPS, USGS and others). Worldwatch stores only small thumbnails and links back to every source.
- [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) (AGPL-3.0), [OpenCLIP](https://github.com/mlfoundations/open_clip), map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
