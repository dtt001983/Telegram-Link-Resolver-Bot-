from __future__ import annotations

import logging
import os
import re
import time
from collections import defaultdict, deque

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from app.detectors import classify_url
from app.resolver import ResolveError, resolve_url

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
URL_RE = re.compile(r"https?://[^\\s<>]+", re.IGNORECASE)
MAX_URLS_PER_MESSAGE = 5
RATE_LIMIT_COUNT = 8
RATE_LIMIT_WINDOW = 60
_user_requests: dict[int, deque[float]] = defaultdict(deque)


def extract_urls(text: str) -> list[str]:
    found = []
    for raw in URL_RE.findall(text or ""):
        candidate = raw.rstrip(".,!?;:)]}»")
        if candidate and candidate not in found:
            found.append(candidate)
    return found[:MAX_URLS_PER_MESSAGE]


def rate_limited(user_id: int) -> bool:
    now = time.monotonic()
    bucket = _user_requests[user_id]
    while bucket and now - bucket[0] > RATE_LIMIT_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_COUNT:
        return True
    bucket.append(now)
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Xin chào! Tôi là LinkNova. Gửi link HTTP(S), tôi sẽ kiểm tra chuỗi "
        "chuyển hướng công khai và trả về URL đích nếu truy cập được. "
        "Không hỗ trợ vượt CAPTCHA, đăng nhập, thanh toán hoặc cổng quảng cáo."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Cách dùng:\n"
        "• Gửi một hoặc nhiều link HTTP(S).\n"
        "• /resolve <link> để kiểm tra nhanh một link.\n"
        "• Tối đa 5 link mỗi tin nhắn; giới hạn 8 yêu cầu/phút/người.\n"
        "Bot chỉ theo redirect HTTP(S) công khai."
    )


async def resolve_one(url: str) -> str:
    service = classify_url(url)
    try:
        final_url, status, hops = await resolve_url(url)
        return (
            f"🔗 {url}\n"
            f"🏷 Nền tảng: {service}\n"
            f"✅ Đích: {final_url}\n"
            f"HTTP: {status} | Redirect: {hops}"
        )
    except ResolveError as exc:
        return f"🔗 {url}\n🏷 Nền tảng: {service}\n⚠️ {exc}"


async def resolve_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message.from_user:
        return
    if rate_limited(message.from_user.id):
        await message.reply_text("Bạn đang gửi quá nhanh. Vui lòng thử lại sau một phút.")
        return
    raw = " ".join(context.args or [])
    urls = extract_urls(raw)
    if not urls:
        await message.reply_text("Cú pháp: /resolve https://example.com/short-link")
        return
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    await message.reply_text(await resolve_one(urls[0]), disable_web_page_preview=True)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message or not message.from_user:
        return
    urls = extract_urls(message.text or message.caption or "")
    if not urls:
        return
    if rate_limited(message.from_user.id):
        await message.reply_text("Bạn đang gửi quá nhanh. Vui lòng thử lại sau một phút.")
        return
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    results = [await resolve_one(url) for url in urls]
    await message.reply_text("\n\n".join(results), disable_web_page_preview=True)


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN environment variable.")
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("resolve", resolve_command))
    application.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, handle_message))
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
