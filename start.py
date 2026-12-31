import logging
import signal
import subprocess
import sys
import time
from pathlib import Path

from config import BOT_HEARTBEAT_FILE, PORT

EX_CONFIG = 78
MIN_BACKOFF_SECONDS = 5
MAX_BACKOFF_SECONDS = 60
HEALTHY_UPTIME_SECONDS = 120
SHUTDOWN_TIMEOUT_SECONDS = 10

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("ContentSaver.Supervisor")


def _clear_heartbeat() -> None:
    try:
        Path(BOT_HEARTBEAT_FILE).unlink(missing_ok=True)
    except OSError:
        pass


def _spawn_web(port: int) -> subprocess.Popen:
    cmd = [
        sys.executable,
        "-m",
        "gunicorn",
        "app:app",
        "--bind",
        f"0.0.0.0:{port}",
        "--workers",
        "1",
        "--threads",
        "2",
        "--timeout",
        "120",
        "--access-logfile",
        "-",
        "--error-logfile",
        "-",
    ]
    logger.info("Starting health server on 0.0.0.0:%s", port)
    return subprocess.Popen(cmd)


def _spawn_bot() -> subprocess.Popen:
    cmd = [sys.executable, "-u", "bot.py"]
    logger.info("Starting Telegram bot process...")
    return subprocess.Popen(cmd)


def _terminate_process(proc: subprocess.Popen | None, name: str) -> None:
    if proc is None or proc.poll() is not None:
        return
    logger.info("Stopping %s (pid=%s)...", name, proc.pid)
    try:
        proc.terminate()
    except OSError:
        return
    try:
        proc.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        logger.warning("%s did not exit in %ss; killing.", name, SHUTDOWN_TIMEOUT_SECONDS)
        try:
            proc.kill()
            proc.wait(timeout=5)
        except OSError:
            pass


def main() -> int:
    port = PORT
    stop_requested = False

    def _handle_signal(signum, _frame):
        nonlocal stop_requested
        if not stop_requested:
            logger.info("Received signal %s; shutting down web and bot processes.", signum)
            stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    _clear_heartbeat()
    web_proc = _spawn_web(port)
    web_started_at = time.monotonic()
    bot_proc = _spawn_bot()
    bot_started_at = time.monotonic()
    bot_backoff = MIN_BACKOFF_SECONDS
    web_backoff = 3

    try:
        while not stop_requested:
            time.sleep(1)

            web_rc = web_proc.poll()
            if web_rc is not None and not stop_requested:
                web_uptime = time.monotonic() - web_started_at
                if web_uptime >= HEALTHY_UPTIME_SECONDS:
                    web_backoff = 3
                logger.warning(
                    "Health server exited with code %s after %.1fs; restarting in %ss.",
                    web_rc,
                    web_uptime,
                    web_backoff,
                )
                for _ in range(web_backoff):
                    if stop_requested:
                        break
                    time.sleep(1)
                if not stop_requested:
                    web_proc = _spawn_web(port)
                    web_started_at = time.monotonic()
                    web_backoff = min(30, web_backoff * 2)

            bot_rc = bot_proc.poll()
            if bot_rc is not None and not stop_requested:
                _clear_heartbeat()
                uptime = time.monotonic() - bot_started_at
                if bot_rc == EX_CONFIG:
                    logger.error(
                        "Bot exited with fatal configuration/auth error (code %s); stopping supervisor.",
                        EX_CONFIG,
                    )
                    return EX_CONFIG

                if uptime >= HEALTHY_UPTIME_SECONDS:
                    bot_backoff = MIN_BACKOFF_SECONDS
                else:
                    bot_backoff = min(MAX_BACKOFF_SECONDS, bot_backoff)

                logger.warning(
                    "Bot exited with code %s after %.1fs; restarting in %ss.",
                    bot_rc,
                    uptime,
                    bot_backoff,
                )
                for _ in range(bot_backoff):
                    if stop_requested:
                        break
                    time.sleep(1)
                if not stop_requested:
                    bot_proc = _spawn_bot()
                    bot_started_at = time.monotonic()
                    bot_backoff = min(MAX_BACKOFF_SECONDS, bot_backoff * 2)

        return 0
    finally:
        _terminate_process(bot_proc, "bot")
        _terminate_process(web_proc, "health server")
        _clear_heartbeat()


if __name__ == "__main__":
    sys.exit(main())
