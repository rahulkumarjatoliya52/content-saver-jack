import time
from pathlib import Path

from flask import Flask, jsonify

from config import BOT_HEARTBEAT_FILE, PLUGIN_ROOT, PORT

app = Flask(__name__)
START_TIME = time.time()
HEARTBEAT_MAX_AGE_SECONDS = 90


def _read_heartbeat_status():
    path = Path(BOT_HEARTBEAT_FILE)
    if not path.is_file():
        return None, False
    try:
        last_ts = float(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None, False
    age = max(0, int(time.time() - last_ts))
    return age, age <= HEARTBEAT_MAX_AGE_SECONDS


@app.route("/")
def index():
    return jsonify(
        {
            "status": "ok",
            "service": "Content Saver Bot",
            "plugin_package": PLUGIN_ROOT,
        }
    )


@app.route("/health")
def health():
    heartbeat_age, bot_alive = _read_heartbeat_status()
    return jsonify(
        {
            "status": "ok",
            "uptime_seconds": int(time.time() - START_TIME),
            "bot_alive": bot_alive,
            "bot_heartbeat_age_seconds": heartbeat_age,
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
