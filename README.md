# Content Saver Bot (`CodingLanguage`)

Telegram bot deployed on **Render Free** with a supervised Flask/Gunicorn health server and Pyrofork bot runner.

## Project Structure

- `start.py` — process supervisor: runs Gunicorn (`0.0.0.0:$PORT`) and `bot.py` with backoff restarts and clean `SIGTERM`/`SIGINT` shutdown
- `bot.py` — Pyrofork bot entrypoint (loads plugins from `CodingLanguage/`, writes heartbeats, runs keep-alive pings, validates config, handles fatal auth errors cleanly)
- `app.py` — Flask health server serving `GET /` and `GET /health`
- `keepalive.py` — periodic self-ping to `<public-url>/health` so Render Free stays warm while awake
- `config.py` — environment variable parsing and startup validation
- `CodingLanguage/` — Pyrogram/Pyrofork plugin package (renamed from `TechVJ`) with starter `/start`, `/ping`, and `/status` handlers
- `Dockerfile`, `render.yaml`, `Procfile`, `run cmd.txt` — deployment files configured for Render

## Deploy on Render Free

1. Create a **Web Service** using **Docker** (or use `render.yaml`).
2. If using the Python runtime instead of Docker, set **Start Command** to:
   ```sh
   python3 -u start.py
   ```
3. Set **Health Check Path** to `/health`.
4. Add the required environment variables:
   - `API_ID` (from my.telegram.org)
   - `API_HASH` (from my.telegram.org)
   - `BOT_TOKEN` (from @BotFather)
   - `ADMINS` (your Telegram numeric user ID)
   - `DB_URI` (MongoDB URI, if your plugins use MongoDB)
   - `LOGIN_SYSTEM` (`True` or `False`; if `False`, also set `STRING_SESSION`)
   - Optional: `CHANNEL_ID`, `DB_NAME`, `WAITING_TIME`, `ERROR_MESSAGE`, `WORKERS` (default `20`), `SLEEP_THRESHOLD` (default `15`), `KEEPALIVE_ENABLED` (`True`), `KEEPALIVE_URL`, `PING_INTERVAL` (`600`)

## Keeping Render Free Awake 24/7

Render Free web services spin down after **15 minutes** without incoming HTTP traffic:
- `keepalive.py` automatically pings `$RENDER_EXTERNAL_URL/health` (or `$KEEPALIVE_URL/health`) every 10 minutes while running.
- Because a sleeping instance cannot ping itself awake after a crash or redeploy, also add a free external monitor (such as UptimeRobot or cron-job.org) hitting `https://<your-service>.onrender.com/health` every 5–10 minutes.
- Keep in mind Render's free tier includes **750 instance-hours/month** per workspace (one 24/7 service uses ~720–744 hours/month).

## Adding Your Full Bot Handlers

The original `TechVJ/` plugin files were not present in this repository, so `CodingLanguage/` currently includes starter `/start`, `/ping`, and `/status` commands. Copy your handler `.py` files into `CodingLanguage/`, replace any `TechVJ` imports with `CodingLanguage`, and replace `CodingLanguage/start.py` if your handlers define `/start`.
