from __future__ import annotations

import asyncio
import logging
import os
import re
from urllib.parse import urlsplit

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
RESOLVE_CONCURRENCY = max(1, int(os.getenv("RESOLVE_CONCURRENCY", "5")))
RESOLVE_SEMAPHORE = asyncio.Semaphore(RESOLVE_CONCURRENCY)
URL_RE = re.compile(r"https?://(?:(?!https?://)[^\\s<>])+", re.IGNORECASE)


def extract_urls(text: str) -> list[str]:
    found = []
    for raw in URL_RE.findall(text or ""):
        candidate = raw.rstrip(".,!?;:)]}»")
        if candidate and candidate not in found:
            found.append(candidate)
    return found


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Xin chào! Tôi là LinkNova. Gửi link HTTP(S), tôi sẽ kiểm tra chuỗi "
        "chuyển hướng công khai và trả về URL đích nếu truy cập được. "
        "Không hỗ trợ vượt CAPTCHA, đăng nhập, thanh toán hoặc cổng quảng cáo."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Cách dùng:\\n"
        "• Gửi một hoặc nhiều link HTTP(S), không giới hạn số link trong tin nhắn.\\n"
        "• /resolve <link> để kiểm tra nhanh một link.\\n"
        "• Không áp dụng giới hạn lượt sử dụng do LinkNova đặt ra.\\n"
        "Bot theo redirect HTTP(S) và một số chuyển hướng HTML tĩnh; trang cần chạy JavaScript/timer hoặc thao tác người dùng có thể chưa giải được."
    )


async def resolve_one(url: str) -> str:
    service = classify_url(url)
    try:
        async with RESOLVE_SEMAPHORE:
            final_url, status, hops = await resolve_url(url)
        original_host = (urlsplit(url).hostname or "").lower().rstrip(".")
        final_host = (urlsplit(final_url).hostname or "").lower().rstrip(".")
        if service not in {"Không xác định", "Link rút gọn / URL thông thường"} and hops == 0 and original_host == final_host:
            return (
                f"🔗 {url}\\n"
                f"🏷 Nền tảng: {service}\\n"
                "⚠️ Chưa giải được: máy chủ trả trang trung gian HTTP 200, không có redirect công khai. "
                "Trang này có thể cần JavaScript, bộ đếm thời gian hoặc thao tác trên trình duyệt.\\n"
                f"HTTP: {status} | Redirect: {hops}"
            )
        return (
            f"🔗 {url}\\n"
            f"🏷 Nền tảng: {service}\\n"
            f"✅ Đích: {final_url}\\n"
            f"HTTP: {status} | Redirect: {hops}"
        )
    except ResolveError as exc:
        return f"🔗 {url}\\n🏷 Nền tảng: {service}\\n⚠️ {exc}"


async def send_results(update: Update, results: list[str]) -> None:
    message = update.effective_message
    current = ""
    for result in results:
        block = result + "\\n\\n"
        if len(current) + len(block) > 3900 and current:
            await message.reply_text(current.rstrip(), disable_web_page_preview=True)
            current = ""
        current += block
    if current:
        await message.reply_text(current.rstrip(), disable_web_page_preview=True)


async def resolve_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    raw = " ".join(context.args or [])
    urls = extract_urls(raw)
    if not urls:
        await update.effective_message.reply_text(
            "Cú pháp: /resolve https://example.com/short-link"
        )
        return
    await context.bot.send_chat_action(
        chat_id=update.effective_message.chat_id, action=ChatAction.TYPING
    )
    results = await asyncio.gather(*(resolve_one(url) for url in urls))
    await send_results(update, results)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    urls = extract_urls(message.text or message.caption or "")
    if not urls:
        return
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    results = await asyncio.gather(*(resolve_one(url) for url in urls))
    await send_results(update, results)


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
