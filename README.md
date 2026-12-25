# LinkNova — Telegram Link Resolver Bot

Telegram bot for resolving ordinary HTTP(S) redirects and reporting final destination URLs.

## Features
- No LinkNova-imposed usage quota or fixed URL-count cap per message.
- Handles multiple URLs and splits long result messages to respect Telegram's message-size limit.
- Follows a bounded chain of HTTP redirects, HTML meta refreshes, and explicit static JavaScript location redirects.
- Detects redirect loops and validates every discovered destination.
- Caps HTML inspection size and bounds concurrent network work without adding a usage quota.
- Recognizes Link4M, Srnky, ShrinkMe (including shrinkme.click), Tech8s, Cuttty, Clksz, Linkvertise, ouo.io, Bitly and TinyURL. Recognition is informational; it does not guarantee that an interstitial page can be bypassed.
- Supports `/resolve <url>`, `/start`, and `/help`.
- Rejects non-HTTP(S), URL credentials, unusual ports, localhost and private/reserved IP destinations.
- Token is loaded from `TELEGRAM_BOT_TOKEN`.

## Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="your-token"
python -m app.bot
```

## Environment
- `TELEGRAM_BOT_TOKEN` — required.
- `MAX_REDIRECTS` — optional, default 8.
- `REQUEST_TIMEOUT` — optional, default 12 seconds.
- `RESOLVE_CONCURRENCY` — optional, default 5 simultaneous resolutions; this is concurrency control, not a usage quota.
- `MAX_HTML_BYTES` — optional, default 2097152 bytes inspected for client-side redirects.

## Limitations
This bot follows publicly accessible HTTP redirects. It does not defeat CAPTCHA, login, payment, JavaScript challenges, timers, or advertising/access gates. Some providers require browser-side JavaScript, cookies, a user session, or a manual interaction; those links may return an intermediate page instead of the final destination. Telegram and hosting providers may still impose their own platform limits.
