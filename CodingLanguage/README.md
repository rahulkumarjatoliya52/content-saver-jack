# CodingLanguage Plugins

This folder replaces the missing `TechVJ/` plugin root referenced by `bot.py`.

Pyrofork automatically loads every `.py` module in this folder (except files starting with `_`).

Starter handlers included in `start.py`:
- `/start` — confirms the bot is online
- `/ping` — checks bot latency
- `/status` — displays uptime and plugin package status

## Adding your existing content-saver handlers

1. Copy your handler `.py` files into `CodingLanguage/`.
2. Replace any imports like `from TechVJ...` or `import TechVJ...` with `CodingLanguage`.
3. Replace `start.py` if your handler files already define `/start`.
