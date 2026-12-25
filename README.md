# LinkNova — Telegram Link Resolver Bot

Telegram bot for resolving ordinary HTTP(S) redirects and reporting final destination URLs.

## Features
- No LinkNova-imposed usage quota or fixed URL-count cap per message.
- Handles multiple URLs and splits long result messages to respect Telegram's message-size limit.
- Follows a bounded chain of HTTP redirects.
- Recognizes common short-link providers, including Link4M, Linkvertise, ouo.io, ShrinkMe, Bitly and TinyURL (classification only; resolution uses standard HTTP redirects).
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

## Limitations
This bot does not defeat CAPTCHA, login, payment, JavaScript challenges, or advertising/access gates. A service name being recognized does not mean its interstitial page can be bypassed. It only follows publicly accessible HTTP redirects. Telegram and hosting providers may still impose their own platform limits.
