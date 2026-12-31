import time

from pyrogram import Client, filters
from pyrogram.types import Message

from config import PLUGIN_ROOT, WORKERS

STARTED_AT = time.monotonic()


def _format_uptime(seconds: float) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


@Client.on_message(filters.command("start"))
async def start_handler(client: Client, message: Message):
    await message.reply_text(
        "**Bot is online!**\n\n"
        f"Plugin folder: `{PLUGIN_ROOT}`\n"
        f"Uptime: `{_format_uptime(time.monotonic() - STARTED_AT)}`\n\n"
        "Available commands:\n"
        "• `/ping` — check response latency\n"
        "• `/status` — check bot health and uptime\n\n"
        "_Add your content-saver handler modules inside the "
        f"`{PLUGIN_ROOT}/` folder to enable full bot features._"
    )


@Client.on_message(filters.command("ping"))
async def ping_handler(client: Client, message: Message):
    t0 = time.perf_counter()
    reply = await message.reply_text("Checking latency...")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    await reply.edit_text(f"Pong! `{elapsed_ms:.1f} ms`")


@Client.on_message(filters.command("status"))
async def status_handler(client: Client, message: Message):
    await message.reply_text(
        "**Bot Status:** Running\n"
        f"**Plugin Package:** `{PLUGIN_ROOT}`\n"
        f"**Workers:** `{WORKERS}`\n"
        f"**Uptime:** `{_format_uptime(time.monotonic() - STARTED_AT)}`"
    )
