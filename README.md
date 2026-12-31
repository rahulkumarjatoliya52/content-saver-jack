<div align="center">

# Content Saver Bot

**A supervised Telegram bot runtime engineered for reliable hosting on Render Free.**

Combines a Pyrofork MTProto bot runner, a Gunicorn/Flask health server, atomic heartbeat monitoring, backoff auto-restarts, and built-in keep-alive pings in a single Docker container.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![Pyrofork](https://img.shields.io/badge/Pyrofork-2.3.69-26A5E4?style=flat-square&logo=telegram&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-python%3A3.12--slim-2496ED?style=flat-square&logo=docker&logoColor=white)
![Render](https://img.shields.io/badge/Deploy-Render%20Free-46E3B7?style=flat-square&logo=render&logoColor=black)

</div>

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Bot Commands](#bot-commands)
- [HTTP Endpoints](#http-endpoints)
- [Environment Variables](#environment-variables)
- [Local Development](#local-development)
- [Deploy on Render Free](#deploy-on-render-free)
- [Keeping Render Free Awake](#keeping-render-free-awake)
- [Adding Content-Saver Plugins](#adding-content-saver-plugins)
- [Troubleshooting & Exit Codes](#troubleshooting--exit-codes)
- [Security Notes](#security-notes)

---

## Overview

Running a Telegram polling bot on free-tier web platforms typically fails because of idle spin-downs, wrong bind ports, SQLite session locks across redeploys, memory limits, or unsupervised background processes.

This repository packages a clean, production-oriented runtime for **Render Free** (512 MB RAM, ephemeral filesystem, `$PORT=10000`) with starter commands inside the [`plugins/`](plugins/) package so you can deploy immediately and drop in your full content-saver handler modules whenever ready.

---

## Key Features

- **Process Supervision ([`start.py`](start.py))**: Manages both Gunicorn (`0.0.0.0:$PORT`) and `bot.py` under one entrypoint with exponential backoff restarts (`5s → 60s` for the bot, `3s → 30s` for the web server; resets after `120s` of healthy uptime).
- **Clean Shutdowns**: Forwards `SIGTERM` and `SIGINT` gracefully—stops the Telegram bot first (up to `10s` timeout) to prevent duplicate-session conflicts during rolling deploys, then shuts down Gunicorn.
- **Fail-Fast Config & Auth Handling**: Validates required environment variables before connecting and exits with code `78` (`EX_CONFIG`) on invalid credentials or revoked sessions so the supervisor never retry-loops into Telegram FloodWaits.
- **In-Memory Sessions**: Runs both the bot client and optional `JackbotUser` session client with `in_memory=True`—no `.session` SQLite files left on ephemeral disks, avoiding `database is locked` errors.
- **Heartbeat & Health Monitoring ([`app.py`](app.py))**: `bot.py` writes an atomic heartbeat timestamp every `30s`; `GET /health` (and `HEAD /health`) reports bot liveness (`bot_alive: true` when updated within the last `90s`).
- **Built-In Keep-Alive ([`keepalive.py`](keepalive.py))**: Zero-dependency background ping to `<public-url>/health` every `10 minutes` (configurable) to prevent Render Free's 15-minute idle spin-down while awake.
- **Safe Env Parsing ([`config.py`](config.py))**: Properly parses boolean strings (`True`/`False`/`1`/`0`/`yes`/`no`/`on`/`off`) and blank integer values with explicit `ConfigError` messages.
- **Prebuilt Crypto Wheel**: Uses `TgCrypto-pyrofork` so Docker builds on `python:3.12-slim` without needing `gcc` or build headers.
- **Resource-Tuned Defaults**: Caps Pyrogram `workers` at `20` (instead of `150`) and runs Gunicorn with `1` worker and `2` threads to fit comfortably within 512 MB RAM.

---

## Architecture

```mermaid
flowchart TD
    EXT["Render Proxy / External Uptime Monitor"] -->|HTTP GET or HEAD| GUNI
    SUP["start.py (Process Supervisor)"] -->|manages & restarts| GUNI["Gunicorn + Flask (app.py) on 0.0.0.0:PORT"]
    SUP -->|manages & backoff restarts| BOT["bot.py (Pyrofork Bot Client)"]
    BOT -->|loads handlers| PLG["plugins/ Package"]
    BOT -->|MTProto connection| TG["Telegram API"]
    BOT -.->|optional session_string| USER["JackbotUser Client"]
    BOT -->|writes every 30s| HB["/tmp/bot_heartbeat"]
    GUNI -->|reads freshness <= 90s| HB
    BOT -->|runs task| KA["keepalive.py (every PING_INTERVAL s)"]
    KA -->|GET /health| EXT
```

---

## Project Structure

```text
content-saver-jack/
├── plugins/                 # Pyrofork/Pyrogram plugin package (loaded via PLUGIN_ROOT)
│   ├── __init__.py
│   ├── start.py             # Starter /start, /ping, and /status handlers
│   └── README.md            # Guide for adding or migrating handler modules
├── start.py                 # Process supervisor (Gunicorn + bot.py + signal forwarding)
├── bot.py                   # Pyrofork entrypoint, lifecycle, heartbeat, and error codes
├── app.py                   # Flask server exposing GET / and GET /health
├── keepalive.py             # Zero-dependency periodic self-ping helper
├── config.py                # Safe environment parsing and startup validation
├── requirements.txt         # Runtime dependencies (Pyrofork, TgCrypto-pyrofork, Motor, Flask, Gunicorn)
├── Dockerfile               # python:3.12-slim image running start.py
├── render.yaml              # Render Blueprint configuration (Free Docker Web Service)
├── Procfile                 # Process declarations for PaaS platforms (web & worker)
├── run cmd.txt              # Reference start command (python3 -u start.py)
├── .dockerignore            # Keeps build context minimal and excludes secrets/sessions
├── .gitignore               # Ignores caches, .env files, and *.session artifacts
└── README.md
```

---

## Bot Commands

The included starter module ([`plugins/start.py`](plugins/start.py)) registers these commands out of the box:

| Command | Description |
| :--- | :--- |
| `/start` | Confirms the bot is online, shows the active plugin folder, uptime, and available commands. |
| `/ping` | Measures round-trip reply/edit latency in milliseconds. |
| `/status` | Reports bot running state, plugin package name, worker count, and uptime. |

---

## HTTP Endpoints

Both endpoints accept `GET` and `HEAD` requests (compatible with Render health checks and UptimeRobot) and always return HTTP `200` once Gunicorn is serving so brief bot reconnects do not trigger unnecessary container restarts.

| Method & Path | Purpose |
| :--- | :--- |
| `GET /` | Service info response. |
| `GET /health` | Liveness and bot heartbeat check (recommended Render Health Check Path). |

**Example `GET /` response:**

```json
{
  "status": "ok",
  "service": "Content Saver Bot",
  "plugin_package": "plugins"
}
```

**Example `GET /health` response:**

```json
{
  "status": "ok",
  "uptime_seconds": 3600,
  "bot_alive": true,
  "bot_heartbeat_age_seconds": 12
}
```

> `bot_alive` is `true` only when `BOT_HEARTBEAT_FILE` exists and was updated within the last `90` seconds.

---

## Environment Variables

Configure these in your Render dashboard (or local shell). Values are validated at startup by [`config.py`](config.py).

| Variable | Required | Default | Description |
| :--- | :---: | :---: | :--- |
| `API_ID` | **Yes** | `0` | Positive integer API ID from [my.telegram.org](https://my.telegram.org). |
| `API_HASH` | **Yes** | `""` | API hash string from [my.telegram.org](https://my.telegram.org). |
| `BOT_TOKEN` | **Yes** | `""` | Bot token from [@BotFather](https://t.me/BotFather). |
| `LOGIN_SYSTEM` | No | `True` | `True` lets users log in via the bot; `False` enables the shared `JackbotUser` session client. |
| `STRING_SESSION` | Conditional | `None` | **Required when `LOGIN_SYSTEM=False`.** Pyrogram session string for `JackbotUser`. |
| `ADMINS` | No | `0` | Numeric Telegram owner/admin ID (for broadcast/admin plugins; logs a warning if `0`). |
| `CHANNEL_ID` | No | `""` | Upload target channel ID for content-saver plugins (blank disables). |
| `DB_URI` | No | `""` | MongoDB connection URI for database-backed plugins (logs a warning if unset). |
| `DB_NAME` | No | `jackcontentsaver` | MongoDB database name. |
| `WAITING_TIME` | No | `10` | Delay in seconds between actions (helps avoid FloodWaits and bans; clamped `>= 0`). |
| `ERROR_MESSAGE` | No | `True` | Forward error notifications to the owner when supported by your plugins. |
| `PORT` | No | `10000` | Port Gunicorn binds on `0.0.0.0`. Automatically injected by Render. |
| `WORKERS` | No | `20` | Pyrofork handler worker task count (minimum `1`; kept modest for 512 MB RAM). |
| `SLEEP_THRESHOLD` | No | `15` | Seconds of Telegram `FloodWait` Pyrofork sleeps automatically before raising (minimum `1`). |
| `PLUGIN_ROOT` | No | `plugins` | Python package directory scanned by Pyrofork for handlers. |
| `KEEPALIVE_ENABLED` | No | `True` | Set to `False` on paid/always-on hosts to disable periodic self-pings. |
| `KEEPALIVE_URL` | No | `""` | Manual public base URL for keep-alive pings (auto-falls back to platform vars such as `RENDER_EXTERNAL_URL`). |
| `PING_INTERVAL` | No | `600` | Seconds between keep-alive `GET /health` requests (minimum `60`). |
| `BOT_HEARTBEAT_FILE` | No | `/tmp/bot_heartbeat` | Shared file path where `bot.py` writes its heartbeat timestamp for `app.py`. |

> **Auto-detected URL variables** (used when `KEEPALIVE_URL` is unset): `RENDER_EXTERNAL_URL`, `KOYEB_PUBLIC_DOMAIN`, `RAILWAY_PUBLIC_DOMAIN`, `FLY_APP_NAME`, and `HEROKU_APP_NAME`.

> **Boolean parsing:** `1`, `true`, `yes`, `y`, `on` evaluate to `True`; `0`, `false`, `no`, `n`, `off`, or empty string evaluate to `False` (case-insensitive).

---

## Local Development

### Option 1: Python Virtual Environment

Requires Python **3.10+** (Docker uses **3.12**).

```bash
git clone https://github.com/rahulkumarjatoliya52/content-saver-jack.git
cd content-saver-jack

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export API_ID=123456
export API_HASH=your_api_hash
export BOT_TOKEN=your_bot_token
export ADMINS=123456789
export LOGIN_SYSTEM=True

# Run both health server and bot (same as production)
python3 -u start.py
```

To run only the bot without the Flask/Gunicorn health server:

```bash
python3 -u bot.py
```

### Option 2: Docker

```bash
docker build -t content-saver-bot .
docker run --rm -p 10000:10000 \
  -e API_ID=123456 \
  -e API_HASH=your_api_hash \
  -e BOT_TOKEN=your_bot_token \
  -e ADMINS=123456789 \
  -e LOGIN_SYSTEM=True \
  content-saver-bot
```

Verify the health endpoint locally:

```bash
curl http://127.0.0.1:10000/health
```

---

## Deploy on Render Free

### Option A: Render Blueprint (`render.yaml`) — Recommended

1. In Render, click **New → Blueprint** and connect this repository.
2. Render reads [`render.yaml`](render.yaml) and provisions a **Free Docker Web Service** with `healthCheckPath: /health`.
3. Fill in the prompted environment variables (`API_ID`, `API_HASH`, `BOT_TOKEN`, `ADMINS`, and optionally `DB_URI`, `CHANNEL_ID`, `STRING_SESSION`, `KEEPALIVE_URL`).
4. Deploy and check the service logs for:
   - `Starting health server on 0.0.0.0:10000`
   - `Bot Started (@your_bot_username) | plugin_root=plugins | workers=20 | login_system=True`

### Option B: Manual Web Service (Docker or Python)

1. In Render, click **New → Web Service** and select this repository.
2. Choose **Docker** (uses [`Dockerfile`](Dockerfile) automatically), or **Python 3** with:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python3 -u start.py`
3. Set **Plan** to **Free** and **Health Check Path** to `/health`.
4. Add the environment variables listed in [Environment Variables](#environment-variables).

### Other Platforms (`Procfile`)

For platforms that use [`Procfile`](Procfile):

- `web: python3 -u start.py` — runs the supervised web health server + bot.
- `worker: python3 -u bot.py` — runs the bot standalone (for paid worker dynos/services).

---

## Keeping Render Free Awake

Render Free web services automatically spin down after **15 minutes** without inbound HTTP traffic (Telegram MTProto connections do not count as HTTP traffic):

1. **Built-in self-ping**: [`keepalive.py`](keepalive.py) sends `GET $RENDER_EXTERNAL_URL/health` every `600s` (10 minutes) starting `30s` after boot, keeping an active instance warm.
2. **External monitor (recommended safety net)**: A sleeping container cannot ping itself awake after a crash or redeploy. Point a free monitor such as [UptimeRobot](https://uptimerobot.com/) or [cron-job.org](https://cron-job.org/) at `https://<your-service>.onrender.com/health` every **5–10 minutes** (`GET` or `HEAD`).
3. **Monthly quota awareness**: Render Free provides **750 instance-hours/month** per workspace. One service running 24/7 uses ~720–744 hours/month, so running a second always-awake free web service in the same workspace will exhaust the quota.

---

## Adding Content-Saver Plugins

> **Note:** The original `TechVJ/` plugin files were not present in this repository, so [`plugins/`](plugins/) ships with starter `/start`, `/ping`, and `/status` handlers to verify deployment.

To add your full bot handlers:

1. Copy your handler `.py` files into [`plugins/`](plugins/). Pyrofork automatically loads every `.py` file in `PLUGIN_ROOT` whose name does not start with `_`.
2. Update any legacy imports inside those files from `TechVJ` to `plugins`:
   ```python
   # Before
   from TechVJ.utils import helper

   # After
   from plugins.utils import helper
   ```
3. Replace [`plugins/start.py`](plugins/start.py) if your handler files already define a `/start`, `/ping`, or `/status` command (to avoid duplicate handlers).
4. Add any extra Python packages required by your handlers (e.g. `aiohttp`, `requests`, `Pillow`) to [`requirements.txt`](requirements.txt). (`TgCrypto-pyrofork` is already included.)
5. If your plugins need the shared user client when `LOGIN_SYSTEM=False`, import it from `bot.py`:
   ```python
   from bot import JackbotUser
   ```

---

## Troubleshooting & Exit Codes

### Process Exit Codes

| Exit Code | Meaning | Supervisor Behavior |
| :---: | :--- | :--- |
| `0` | Clean shutdown (`SIGTERM` / `SIGINT`). | Stops both processes cleanly. |
| `1` | Unexpected crash or Telegram `FloodWait` (after sleeping `value + 5s`). | Restarts `bot.py` with exponential backoff (`5s → 60s`). |
| `78` (`EX_CONFIG`) | Missing/invalid env vars, missing `PLUGIN_ROOT` directory, or fatal Telegram auth error (`ApiIdInvalid`, `AccessTokenInvalid`, `AccessTokenExpired`, `AuthKeyUnregistered`, `AuthKeyDuplicated`, `SessionRevoked`, `UserDeactivated`, `UserDeactivatedBan`). | Stops supervisor immediately so you see the exact error in logs instead of looping. |

### Common Issues

- **Service sleeps after ~15 minutes**: Confirm `RENDER_EXTERNAL_URL` or `KEEPALIVE_URL` is set and logs show `Keep-alive self-ping active`, and add an external monitor hitting `/health` every 5–10 minutes.
- **`/health` returns `"bot_alive": false`**: Check Render logs for startup errors or exit code `78` (usually missing/wrong `API_ID`, `API_HASH`, `BOT_TOKEN`, or `STRING_SESSION`).
- **`AuthKeyDuplicated` error**: Two instances are using the same `STRING_SESSION` at once. Ensure only one deployment runs that session string.
- **Out-of-memory kills (OOM) during heavy media jobs**: Lower `WORKERS` (e.g., `WORKERS=5` or `10`) to stay within Render Free's 512 MB limit.
- **Config error when `LOGIN_SYSTEM=False`**: Set a valid `STRING_SESSION` or switch `LOGIN_SYSTEM=True`.

---

## Security Notes

- Never commit `.env` files, `BOT_TOKEN`, `API_HASH`, `DB_URI`, or `STRING_SESSION` to Git. Set all secrets only in your hosting provider's environment variables.
- [`.gitignore`](.gitignore) and [`.dockerignore`](.dockerignore) exclude `.env*` and `*.session*` files by default.
- Rotate `BOT_TOKEN` (via `@BotFather`) or `STRING_SESSION` immediately if they are ever exposed in logs or commits.
