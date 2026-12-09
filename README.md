# SportCity Auto-Booking Bot

Monitors the SportCity group lesson schedule for open spots and sends Telegram notifications with one-tap booking.

## How it works

1. **Scrapes** the schedule page using a headless browser (Playwright) every 5 minutes
2. **Detects** newly available spots by comparing against previous state
3. **Notifies** you via Telegram with an inline "Book now?" button
4. **Books** the lesson when you tap the button (Phase 2 — not yet implemented)

## Setup

### 1. Create a Telegram bot

1. Message [@BotFather](https://t.me/BotFather) on Telegram
2. Send `/newbot` and follow the prompts
3. Copy the bot token

### 2. Get your Chat ID

1. Message [@userinfobot](https://t.me/userinfobot) on Telegram
2. Copy your numeric chat ID

### 3. Configure

```bash
cp .env.example .env
# Edit .env with your bot token and chat ID
```

### 4. Run

**With Docker (recommended):**

```bash
docker compose up -d
```

**Without Docker** (Python 3.11+):

```bash
python -m venv .venv
source .venv/bin/activate
pip install .
playwright install chromium
sportcity-bot
```

The bot reads `.env` from the **current working directory** and also writes
`watchlist.json` and `seen_lessons.json` there, so run it from the repo root
(or wherever you keep your `.env`).

**Debug a single scrape (no Telegram messages are sent):**

```bash
python -m sportcity_bot.debug_scrape            # uses SPORTCITY_SCHEDULE_URL default
python -m sportcity_bot.debug_scrape <URL>      # or a specific club schedule page
```

This hits the real schedule page, prints the parsed lessons, and saves
screenshots and the raw extraction JSON to `$TMPDIR/sportcity_debug/`. It still
needs `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` set (any placeholder works)
because the settings object requires them.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The test suite is fully offline: scraping and Telegram are replaced with fakes,
parsers run against saved fixtures in `tests/fixtures/`, outbound sockets are
blocked, and dummy credentials are injected in `tests/conftest.py`. You don't
need a `.env` file or Playwright browsers to run it.

A ready-made GitHub Actions workflow that runs the same `pytest` command on
Python 3.11–3.13 lives in `ci/tests.yml`. To enable it, move it into place:
`git mv ci/tests.yml .github/workflows/tests.yml` (pushing workflow files needs
a token with the `workflow` scope).

## Configuration

| Variable | Description | Default |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather | (required) |
| `TELEGRAM_CHAT_ID` | Your Telegram chat ID | (required) |
| `SPORTCITY_SCHEDULE_URL` | Schedule page URL | Leidsche Rijn Sportpark |
| `POLL_INTERVAL_SECONDS` | Check interval in seconds | 300 |
| `WEEKS_AHEAD` | Extra weeks to scrape beyond the current one | 3 |
| `SPORTCITY_EMAIL` | SportCity login email (enables the authenticated schedule API) | |
| `SPORTCITY_PASSWORD` | SportCity login password | |

Which lessons to watch is no longer an env var: pick them in Telegram (see
below). The choice is stored in `watchlist.json`.

## Bot commands

- `/start` or `/help` (or any text message) — Open the button menu
  (*Add lessons*, *Settings*, *Status*)
- `/watch <name>` — Watch lessons whose name contains `<name>` (case-insensitive)
- `/unwatch <name>` — Stop watching `<name>`

## Phase 2 roadmap

- [ ] Reverse-engineer SportCity/Virtuagym booking API flow
- [ ] Implement authenticated session management
- [ ] Wire "Book now?" button to actual booking
- [ ] Add confirmation message after successful booking
