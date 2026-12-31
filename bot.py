import asyncio
import logging
import os
import signal
import sys
import time
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import (
    AccessTokenExpired,
    AccessTokenInvalid,
    ApiIdInvalid,
    AuthKeyDuplicated,
    AuthKeyUnregistered,
    FloodWait,
    SessionRevoked,
    UserDeactivated,
    UserDeactivatedBan,
)

from config import (
    ADMINS,
    API_HASH,
    API_ID,
    BOT_HEARTBEAT_FILE,
    BOT_TOKEN,
    ConfigError,
    DB_URI,
    LOGIN_SYSTEM,
    PLUGIN_ROOT,
    SLEEP_THRESHOLD,
    STRING_SESSION,
    WORKERS,
    validate_config,
)
from keepalive import self_ping_loop

EX_CONFIG = 78
HEARTBEAT_INTERVAL = 30

FATAL_TELEGRAM_ERRORS = (
    AccessTokenExpired,
    AccessTokenInvalid,
    ApiIdInvalid,
    AuthKeyDuplicated,
    AuthKeyUnregistered,
    SessionRevoked,
    UserDeactivated,
    UserDeactivatedBan,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("ContentSaver.Bot")

# Exported for plugins that do `from bot import JackbotUser`.
if STRING_SESSION and not LOGIN_SYSTEM:
    JackbotUser = Client(
        "Jackbot",
        api_id=API_ID,
        api_hash=API_HASH,
        session_string=STRING_SESSION,
        in_memory=True,
        sleep_threshold=SLEEP_THRESHOLD,
    )
else:
    JackbotUser = None


def _write_heartbeat() -> None:
    try:
        target = Path(BOT_HEARTBEAT_FILE)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(f"{time.time():.3f}", encoding="utf-8")
        os.replace(tmp, target)
    except OSError as exc:
        logger.debug("Could not write heartbeat file %s: %s", BOT_HEARTBEAT_FILE, exc)


def _remove_heartbeat() -> None:
    try:
        Path(BOT_HEARTBEAT_FILE).unlink(missing_ok=True)
    except OSError:
        pass


async def _heartbeat_loop(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        _write_heartbeat()
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=HEARTBEAT_INTERVAL)
            return
        except asyncio.TimeoutError:
            continue


class Bot(Client):
    def __init__(self):
        super().__init__(
            "jackbot_login",
            api_id=API_ID,
            api_hash=API_HASH,
            bot_token=BOT_TOKEN,
            plugins=dict(root=PLUGIN_ROOT),
            workers=WORKERS,
            sleep_threshold=SLEEP_THRESHOLD,
            in_memory=True,
        )
        self._user_started = False

    async def start(self):
        if JackbotUser is not None and not self._user_started:
            logger.info("Starting JackbotUser session client...")
            await JackbotUser.start()
            self._user_started = True
        await super().start()
        me = await self.get_me()
        logger.info(
            "Bot Started (@%s) | plugin_root=%s | workers=%s | login_system=%s",
            me.username,
            PLUGIN_ROOT,
            WORKERS,
            LOGIN_SYSTEM,
        )

    async def stop(self, *args):
        try:
            await super().stop()
        except Exception as exc:
            logger.warning("Error while stopping bot client: %s", exc)
        if JackbotUser is not None and self._user_started:
            try:
                await JackbotUser.stop()
            except Exception as exc:
                logger.warning("Error while stopping JackbotUser client: %s", exc)
            finally:
                self._user_started = False
        logger.info("Bot Stopped Bye")


async def run_bot() -> int:
    try:
        validate_config()
    except ConfigError as exc:
        logger.error("%s", exc)
        return EX_CONFIG

    if ADMINS == 0:
        logger.warning("ADMINS is not set (0); admin-only commands may be disabled.")
    if not DB_URI:
        logger.warning("DB_URI is not set; database-backed plugins will need it.")

    plugin_dir = Path(PLUGIN_ROOT)
    if not plugin_dir.is_dir():
        logger.error("Plugin directory %r does not exist.", PLUGIN_ROOT)
        return EX_CONFIG

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _request_stop(sig_name: str):
        logger.info("Received %s, shutting down cleanly...", sig_name)
        stop_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, _request_stop, sig.name)
        except NotImplementedError:
            pass

    bot = Bot()
    started = False
    background_tasks = []

    try:
        await bot.start()
        started = True
        _write_heartbeat()
        background_tasks = [
            asyncio.create_task(_heartbeat_loop(stop_event), name="heartbeat"),
            asyncio.create_task(self_ping_loop(stop_event), name="keepalive"),
        ]
        await stop_event.wait()
        return 0
    except FloodWait as exc:
        wait_for = int(getattr(exc, "value", 30)) + 5
        logger.warning("Telegram FloodWait encountered; sleeping %ss before exiting for restart.", wait_for)
        await asyncio.sleep(wait_for)
        return 1
    except FATAL_TELEGRAM_ERRORS as exc:
        logger.error("Fatal Telegram authentication/session error: %s: %s", type(exc).__name__, exc)
        return EX_CONFIG
    except Exception:
        logger.exception("Bot crashed with an unexpected error.")
        return 1
    finally:
        stop_event.set()
        for task in background_tasks:
            task.cancel()
        if background_tasks:
            await asyncio.gather(*background_tasks, return_exceptions=True)
        _remove_heartbeat()
        if started or bot._user_started:
            await bot.stop()


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(run_bot())
    except KeyboardInterrupt:
        exit_code = 0
    sys.exit(exit_code)
