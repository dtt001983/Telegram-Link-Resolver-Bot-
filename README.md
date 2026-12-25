# LinkNova — Telegram Link Resolver Bot

A Telegram bot that resolves ordinary HTTP(S) redirects and reports the final destination URL. It does not defeat CAPTCHA, login, payment, JavaScript challenges, or ad-gate access controls.

## Features
- Resolve multiple URLs in one message.
- Follow a bounded chain of HTTP redirects.
- Reject non-HTTP(S), credentials, unusual ports, localhost and private/reserved IP destinations.
- Request timeouts and redirect limits.
- Telegram token is read only from the `TELEGRAM_BOT_TOKEN` environment variable.

## Run locally
1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Set `TELEGRAM_BOT_TOKEN` in your environment. Never commit the token.
3. Install dependencies: `pip install -r requirements.txt`
4. Run: `python -m app.bot`

## Environment
- `TELEGRAM_BOT_TOKEN` (required)
- `MAX_REDIRECTS` (optional, default 8)
- `REQUEST_TIMEOUT` (optional, default 12 seconds)

## Safety
This project only follows publicly accessible HTTP redirects. It does not automate ad clicks or bypass access controls. Network egress restrictions are still recommended when deploying any URL-fetching service.
