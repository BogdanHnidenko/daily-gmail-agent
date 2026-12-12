#!/usr/bin/env python3
"""
Надсилає щоденний дайджест пошти в Telegram через Bot API.

Агент Claude Code генерує звіт у вигляді 4 секцій (HTML), зберігає їх у JSON-файл
і запускає цей скрипт. Токен і chat_id беруться лише зі змінних оточення.

Використання:
    python3 send_telegram.py report.json            # надіслати
    python3 send_telegram.py report.json --dry-run  # лише показати, що буде надіслано

Формат report.json: {"sections": ["<b>🚨 ...</b>...", "<b>💼 ...</b>...", ...]}
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# Максимальна довжина одного повідомлення (ліміт Telegram — 4096, беремо із запасом)
MAX_LEN = 3900
# Пауза перед повторною спробою після помилки мережі чи API, секунди
RETRY_DELAY = 10


def split_message(text: str, limit: int = MAX_LEN) -> list[str]:
    """Ділить довгу секцію на частини по межах пунктів (порожніх рядків), щоб не різати HTML-теги."""
    if len(text) <= limit:
        return [text]
    # Блоки звіту розділені порожнім рядком — це межі окремих листів
    blocks = text.split("\n\n")
    chunks: list[str] = []
    current = ""
    for block in blocks:
        candidate = f"{current}\n\n{block}" if current else block
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            # Окремий блок довший за ліміт — ріжемо жорстко як крайній випадок
            while len(block) > limit:
                chunks.append(block[:limit])
                block = block[limit:]
            current = block
    if current:
        chunks.append(current)
    return chunks


def strip_html(text: str) -> str:
    """Прибирає HTML-теги для запасного надсилання без parse_mode; посилання показує текстом."""
    # <a href="URL">Текст</a> → Текст (URL)
    text = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"\2 (\1)", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def send(token: str, chat_id: str, text: str, html: bool = True) -> dict:
    """Один виклик sendMessage. Повертає JSON-відповідь Telegram."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}
    if html:
        payload["parse_mode"] = "HTML"
    data = urllib.parse.urlencode(payload).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as err:
        # Telegram повертає опис помилки в тілі відповіді — читаємо його
        return json.loads(err.read() or b"{}") | {"ok": False, "http_status": err.code}


def send_with_fallback(token: str, chat_id: str, text: str) -> bool:
    """Надсилає повідомлення: HTML → без HTML при помилці розмітки → одна повторна спроба."""
    result = send(token, chat_id, text)
    if result.get("ok"):
        return True
    # Помилка розмітки: те саме повідомлення простим текстом
    if "can't parse entities" in str(result.get("description", "")):
        return bool(send(token, chat_id, strip_html(text), html=False).get("ok"))
    # Інші помилки: одна повторна спроба
    time.sleep(RETRY_DELAY)
    return bool(send(token, chat_id, text).get("ok"))


def main() -> int:
    """Точка входу: читає звіт, ділить секції на повідомлення й надсилає їх по черзі."""
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--dry-run" in sys.argv
    if not args:
        print(__doc__)
        return 2

    with open(args[0], encoding="utf-8") as f:
        # Секції звіту в порядку: 🚨 → 💼 → 💳 → 📌
        sections: list[str] = json.load(f)["sections"]

    # Кожна секція — окреме повідомлення (або кілька, якщо вона задовга)
    messages = [chunk for section in sections for chunk in split_message(section)]

    if dry_run:
        for i, msg in enumerate(messages, 1):
            print(f"--- message {i}/{len(messages)} ({len(msg)} chars) ---\n{msg}\n")
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not set", file=sys.stderr)
        return 1

    for i, msg in enumerate(messages, 1):
        if not send_with_fallback(token, chat_id, msg):
            # Токен у повідомлення про помилку ніколи не потрапляє
            print(f"Failed to send message {i}/{len(messages)}", file=sys.stderr)
            return 1
    print(f"Sent {len(messages)} messages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
