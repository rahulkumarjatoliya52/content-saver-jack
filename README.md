<div align="center">

# Content Saver Bot

**A Telegram bot built with Pyrofork and Flask, configured for reliable deployment on Render Free.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![Pyrofork](https://img.shields.io/badge/Pyrofork-2.3.69-26A5E4?style=flat-square&logo=telegram&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-python%3A3.12--slim-2496ED?style=flat-square&logo=docker&logoColor=white)
![Render](https://img.shields.io/badge/Deploy-Render%20Free-46E3B7?style=flat-square&logo=render&logoColor=black)

</div>

---

## What This Bot Does

- Runs a Telegram bot using **Pyrofork** (`bot.py`) alongside a lightweight **Flask/Gunicorn** web server (`app.py`) on `0.0.0.0:$PORT` for platform health checks.
- Includes a process supervisor (`start.py`) that restarts the bot or web server automatically if either crashes.
- Uses **in-memory sessions** and built-in **keep-alive pings** (`keepalive.py`) so it runs reliably on free-tier hosting.
- Loads handler modules automatically from the [`plugins/`](plugins/) folder. Starter commands included:

| Command | Description |
| :--- | :--- |
| `/start` | Confirms the bot is online and shows uptime. |
| `/ping` | Checks bot response latency. |
| `/status` | Shows bot status, plugin folder, workers, and uptime. |

> **Adding your content-saver handlers:** Copy your handler `.py` files into [`plugins/`](plugins/) (updating any old `TechVJ` imports to `plugins`, and replacing [`plugins/start.py`](plugins/start.py) if your handlers define `/start`).

---

## How to Deploy

### Environment Variables

| Variable | Required | Default | Description |
| :--- | :---: | :---: | :--- |
| `API_ID` | Yes | — | API ID from [my.telegram.org](https://my.telegram.org) |
| `API_HASH` | Yes | — | API Hash from [my.telegram.org](https://my.telegram.org) |
| `BOT_TOKEN` | Yes | — | Bot token from [@BotFather](https://t.me/BotFather) |
| `LOGIN_SYSTEM` | No | `True` | `True` for per-user login; `False` to use `STRING_SESSION` |
| `STRING_SESSION` | If `LOGIN_SYSTEM=False` | — | Pyrogram session string for the user client |
| `ADMINS` | No | `0` | Owner/Admin numeric Telegram user ID |
| `CHANNEL_ID` | No | `""` | Upload channel ID (optional) |
| `DB_URI` | No | `""` | MongoDB URI (if used by your plugins) |
| `DB_NAME` | No | `jackcontentsaver` | MongoDB database name |
| `WAITING_TIME` | No | `10` | Delay in seconds between actions |
| `ERROR_MESSAGE` | No | `True` | Send error messages to the owner |
| `KEEPALIVE_URL` | No | Auto | Public app URL for self-ping (Render sets `RENDER_EXTERNAL_URL` automatically) |

### Deploy on Render Free

**Option 1 — Blueprint (`render.yaml`)**
1. In Render, click **New → Blueprint** and connect this repository.
2. Render automatically configures a **Free Docker Web Service** using [`render.yaml`](render.yaml) with health check path `/health`.
3. Enter your environment variables and click **Deploy**.

**Option 2 — Manual Web Service**
1. In Render, click **New → Web Service** and select this repository.
2. Choose **Docker**, or **Python 3** with:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python3 -u start.py`
3. Select **Free** plan, set **Health Check Path** to `/health`, add the environment variables above, and deploy.

**Keep It Awake (24/7):**
- `keepalive.py` pings `/health` every 10 minutes automatically while running.
- Also add a free external monitor (e.g. [UptimeRobot](https://uptimerobot.com/) or [cron-job.org](https://cron-job.org/)) hitting `https://<your-service>.onrender.com/health` every 5–10 minutes so it wakes after a redeploy or crash.

### Run Locally

```bash
git clone https://github.com/rahulkumarjatoliya52/content-saver-jack.git
cd content-saver-jack
pip install -r requirements.txt

export API_ID=123456
export API_HASH=your_api_hash
export BOT_TOKEN=your_bot_token

python3 -u start.py
```

Or with Docker:

```bash
docker build -t content-saver-bot .
docker run --rm -p 10000:10000 \
  -e API_ID=123456 \
  -e API_HASH=your_api_hash \
  -e BOT_TOKEN=your_bot_token \
  content-saver-bot
```
