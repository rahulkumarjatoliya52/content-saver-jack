import os


class ConfigError(ValueError):
    """Raised when required bot configuration is missing or invalid."""


def str_to_bool(value, default=False):
    """Parse common environment variable boolean strings safely."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in ("1", "true", "yes", "y", "on"):
        return True
    if normalized in ("0", "false", "no", "n", "off", ""):
        return False
    return default


def parse_int(name, default=0):
    """Parse an integer environment variable, falling back to default when unset/blank."""
    raw = os.environ.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return int(str(raw).strip())
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


# Login feature: True lets users log in via bot, False uses STRING_SESSION below.
LOGIN_SYSTEM = str_to_bool(os.environ.get("LOGIN_SYSTEM"), default=True)

if not LOGIN_SYSTEM:
    # Fill your Telegram account session string when LOGIN_SYSTEM is False.
    STRING_SESSION = os.environ.get("STRING_SESSION", "").strip() or None
else:
    STRING_SESSION = None

# Bot token from @BotFather
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

# Your API ID from my.telegram.org
API_ID = parse_int("API_ID", 0)

# Your API Hash from my.telegram.org
API_HASH = os.environ.get("API_HASH", "").strip()

# Your Owner / Admin ID for broadcast and admin commands
ADMINS = parse_int("ADMINS", 0)

# Channel ID in which the bot uploads downloaded content (leave blank to disable)
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()

# MongoDB Database URL (set in deploy server environment variables, never commit secrets)
DB_URI = os.environ.get("DB_URI", "").strip()
DB_NAME = os.environ.get("DB_NAME", "jackcontentsaver").strip() or "jackcontentsaver"

# Delay in seconds to avoid FloodWait, spamming, and account bans
WAITING_TIME = max(0, parse_int("WAITING_TIME", 10))

# Send error messages to your personal message when True
ERROR_MESSAGE = str_to_bool(os.environ.get("ERROR_MESSAGE"), default=True)

# Runtime and Render Free tuning
PORT = parse_int("PORT", 10000)
WORKERS = max(1, parse_int("WORKERS", 20))
SLEEP_THRESHOLD = max(1, parse_int("SLEEP_THRESHOLD", 15))
PLUGIN_ROOT = os.environ.get("PLUGIN_ROOT", "CodingLanguage").strip() or "CodingLanguage"

# Keep-alive settings for free web hosts (Render spins down after 15 min idle)
KEEPALIVE_ENABLED = str_to_bool(os.environ.get("KEEPALIVE_ENABLED"), default=True)
KEEPALIVE_URL = os.environ.get("KEEPALIVE_URL", "").strip()
PING_INTERVAL = max(60, parse_int("PING_INTERVAL", 600))
BOT_HEARTBEAT_FILE = os.environ.get("BOT_HEARTBEAT_FILE", "/tmp/bot_heartbeat").strip() or "/tmp/bot_heartbeat"


def validate_config():
    """Validate required settings before connecting to Telegram."""
    errors = []
    if API_ID <= 0:
        errors.append("API_ID must be set to a positive integer from my.telegram.org")
    if not API_HASH:
        errors.append("API_HASH must be set from my.telegram.org")
    if not BOT_TOKEN:
        errors.append("BOT_TOKEN must be set from @BotFather")
    if not LOGIN_SYSTEM and not STRING_SESSION:
        errors.append("STRING_SESSION must be set when LOGIN_SYSTEM is False")
    if errors:
        raise ConfigError("Invalid configuration:\n- " + "\n- ".join(errors))
