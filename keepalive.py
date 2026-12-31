import asyncio
import logging
import os
import urllib.error
import urllib.request

from config import KEEPALIVE_ENABLED, KEEPALIVE_URL, PING_INTERVAL

logger = logging.getLogger("ContentSaver.KeepAlive")


def get_public_url() -> str:
    """Resolve the service's public URL for free-tier keep-alive pings."""
    url = KEEPALIVE_URL or os.environ.get("RENDER_EXTERNAL_URL", "").strip()
    if not url:
        for var, template in (
            ("KOYEB_PUBLIC_DOMAIN", "https://{}"),
            ("RAILWAY_PUBLIC_DOMAIN", "https://{}"),
            ("FLY_APP_NAME", "https://{}.fly.dev"),
            ("HEROKU_APP_NAME", "https://{}.herokuapp.com"),
        ):
            val = os.environ.get(var, "").strip()
            if val:
                url = template.format(val)
                break
    url = url.rstrip("/")
    if url and not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    return url


def _ping_once(target_url: str, timeout: int = 15) -> int:
    req = urllib.request.Request(
        target_url,
        headers={"User-Agent": "ContentSaverKeepAlive/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


async def self_ping_loop(stop_event: asyncio.Event) -> None:
    """Periodically ping /health so free web services like Render stay awake."""
    if not KEEPALIVE_ENABLED:
        logger.info("Keep-alive self-ping is disabled (KEEPALIVE_ENABLED=False).")
        return

    base_url = get_public_url()
    if not base_url:
        logger.warning(
            "No public URL found (RENDER_EXTERNAL_URL / KEEPALIVE_URL unset). "
            "On Render Free, set KEEPALIVE_URL or use an external monitor (e.g. UptimeRobot "
            "every 10 minutes) to prevent 15-minute idle spin-down."
        )
        return

    target = f"{base_url}/health"
    logger.info("Keep-alive self-ping active: every %ss -> %s", PING_INTERVAL, target)

    # Brief delay after startup so gunicorn is ready to serve /health.
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=30)
        return
    except asyncio.TimeoutError:
        pass

    while not stop_event.is_set():
        try:
            status = await asyncio.to_thread(_ping_once, target)
            logger.debug("Keep-alive ping %s -> HTTP %s", target, status)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            logger.warning("Keep-alive ping failed (%s): %s", target, exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=PING_INTERVAL)
            return
        except asyncio.TimeoutError:
            continue
