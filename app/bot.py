from __future__ import annotations

import logging
import os
import re
from urllib.parse import urlsplit

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from app.resolver import ResolveError, resolve_url

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
URL_RE = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)
MAX_URLS_PER_MESSAGE = 5


def extract_urls(text: str) -> list[str]:
    found = []
    for raw in URL_RE.findall(text or ""):
        candidate = raw.rstrip(".,!?;:)]}»")
        if candidate and candidate not in found:
            found.append(candidate)
    return found[:MAX_URLS_PER_MESSAGE]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Xin chào! Gửi một hoặc nhiều link HTTP(S), tôi sẽ kiểm tra chuỗi chuyển hướng "
        "và trả về địa chỉ đích nếu truy cập công khai được. "
        "Tôi không vượt CAPTCHA, đăng nhập, thanh toán hoặc cổng quảng cáo."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Cách dùng: gửi link http:// hoặc https://. "
        "Tối đa 5 link mỗi tin nhắn. Dùng /start để xem giới thiệu."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    urls = extract_urls(message.text or message.caption or "")
    if not urls:
        return
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    results = []
    for url in urls:
        try:
            final_url, status, hops = await resolve_url(url)
            results.append(
                f"🔗 Link: {url}\n✅ Đích: {final_url}\nHTTP: {status} | Redirect: {hops}"
            )
        except ResolveError as exc:
            results.append(f"🔗 Link: {url}\n⚠️ {exc}")
    await message.reply_text("\n\n".join(results), disable_web_page_preview=True)


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN environment variable.")
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, handle_message))
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
