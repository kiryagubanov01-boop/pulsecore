from __future__ import annotations

import html
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import telebot
from telebot import types

from licensing import issue_key

PRICE = "390 ₽"
PENDING_TTL = 900


@dataclass(frozen=True)
class Config:
    token: str
    admin_ids: frozenset[int]
    payment_link: str
    download_url: str
    store_path: Path

    @classmethod
    def from_env(cls) -> "Config":
        token = os.getenv("PULSECORE_BOT_TOKEN", "").strip()
        admins = {
            int(value.strip())
            for value in os.getenv("PULSECORE_ADMIN_IDS", "").split(",")
            if value.strip().isdigit()
        }
        return cls(
            token=token,
            admin_ids=frozenset(admins),
            payment_link=os.getenv("PULSECORE_PAYMENT_LINK", "").strip(),
            download_url=os.getenv("PULSECORE_DOWNLOAD_URL", "").strip(),
            store_path=Path(
                os.getenv("PULSECORE_KEYS_FILE", Path(__file__).with_name("issued_keys.json"))
            ).expanduser(),
        )


class KeyStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def _read(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def add(self, key: str, user_id: int, username: str) -> None:
        with self.lock:
            records = self._read()
            records.append(
                {
                    "key": key,
                    "user_id": user_id,
                    "username": username,
                    "issued_at": int(time.time()),
                }
            )
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    def keys_for(self, user_id: int) -> list[str]:
        with self.lock:
            return [record["key"] for record in self._read() if record.get("user_id") == user_id]


class SalesBot:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.bot = telebot.TeleBot(config.token)
        self.store = KeyStore(config.store_path)
        self.pending: dict[str, tuple[int, float]] = {}
        self.last_request: dict[int, float] = {}
        self.lock = threading.Lock()
        self.register_handlers()

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.config.admin_ids

    def throttled(self, user_id: int) -> bool:
        now = time.time()
        with self.lock:
            last = self.last_request.get(user_id, 0.0)
            if now - last < 3:
                return True
            self.last_request[user_id] = now
            return False

    def register_handlers(self) -> None:
        @self.bot.message_handler(commands=["start", "help"])
        def welcome(message) -> None:
            if self.throttled(message.chat.id):
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(
                types.InlineKeyboardButton(f"Купить PRO-ключ - {PRICE}", callback_data="buy_pro"),
                types.InlineKeyboardButton("Скачать Free", callback_data="get_free"),
            )
            text = (
                "<b>PulseCore</b> - утилита для очистки и ускорения ПК.\n\n"
                "Free: мониторинг и безопасная очистка кэшей.\n"
                "PRO: игровой режим, сортировка загрузок и бессрочная лицензия.\n\n"
                "Выберите действие:"
            )
            self.bot.send_message(
                message.chat.id, text, parse_mode="HTML", reply_markup=markup
            )

        @self.bot.message_handler(commands=["mykey"])
        def my_key(message) -> None:
            keys = self.store.keys_for(message.chat.id)
            if keys:
                text = "Ваши ключи:\n" + "\n".join(f"<code>{html.escape(key)}</code>" for key in keys[-5:])
            else:
                text = "Для вашего аккаунта ключи не найдены."
            self.bot.send_message(message.chat.id, text, parse_mode="HTML")

        @self.bot.callback_query_handler(func=lambda call: True)
        def callback(call) -> None:
            self.bot.answer_callback_query(call.id)
            if self.throttled(call.from_user.id):
                return
            try:
                self.handle_callback(call)
            except Exception as error:
                self.notify_admins(f"Ошибка бота: {type(error).__name__}: {error}")

    def handle_callback(self, call) -> None:
        data = call.data or ""
        if data == "get_free":
            link = self.config.download_url or "Ссылка на скачивание ещё не настроена"
            self.bot.send_message(call.message.chat.id, f"Скачать PulseCore Free:\n{link}")
            return
        if data == "buy_pro":
            if not self.config.payment_link:
                self.bot.send_message(
                    call.message.chat.id, "Оплата временно недоступна: ссылка не настроена."
                )
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(
                types.InlineKeyboardButton(f"Оплатить {PRICE}", url=self.config.payment_link),
                types.InlineKeyboardButton("Я оплатил", callback_data="check_payment"),
            )
            username = html.escape(call.from_user.username or "-")
            text = (
                f"1. Переведите {PRICE} по ссылке ниже.\n"
                f"2. В комментарии укажите: @{username}\n"
                "3. Нажмите «Я оплатил» после перевода."
            )
            self.bot.send_message(
                call.message.chat.id, text, reply_markup=markup
            )
            return
        if data == "check_payment":
            nonce = secrets.token_hex(4)
            with self.lock:
                self.pending[nonce] = (call.from_user.id, time.time())
            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton(
                    f"Выдать ключ: {call.from_user.id}",
                    callback_data=f"approve:{nonce}:{call.from_user.id}",
                )
            )
            username = html.escape(call.from_user.username or "без ника")
            self.notify_admins(
                f"Заявка на PRO от @{username} (ID {call.from_user.id}). "
                f"Проверьте перевод и нажмите кнопку.",
                reply_markup=markup,
            )
            self.bot.send_message(
                call.message.chat.id,
                "Заявка отправлена. Обычно ключ приходит в течение нескольких минут.",
            )
            return
        if data.startswith("approve:"):
            self.approve(call, data)

    def approve(self, call, data: str) -> None:
        if not self.is_admin(call.from_user.id):
            self.bot.send_message(call.from_user.id, "Недостаточно прав для выдачи ключа")
            return
        parts = data.split(":")
        if len(parts) != 3 or not parts[1]:
            return
        nonce = parts[1]
        with self.lock:
            request = self.pending.pop(nonce, None)
        if request is None or time.time() - request[1] > PENDING_TTL:
            self.bot.edit_message_text("Заявка устарела", call.message.chat.id, call.message.message_id)
            return
        user_id = request[0]
        key = issue_key("pro")
        self.store.add(key, user_id, call.from_user.username or "")
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("Скачать PulseCore", callback_data="get_free")
        )
        self.bot.send_message(
            user_id,
            f"Оплата подтверждена. Ваш бессрочный PRO-ключ:\n<code>{html.escape(key)}</code>\n\n"
            "Введите его в разделе «Лицензия» приложения PulseCore.",
            parse_mode="HTML",
            reply_markup=markup,
        )
        self.bot.edit_message_text(
            f"Ключ отправлен пользователю {user_id}",
            call.message.chat.id,
            call.message.message_id,
        )

    def notify_admins(self, text: str, reply_markup=None) -> None:
        for admin_id in self.config.admin_ids:
            try:
                self.bot.send_message(admin_id, text, reply_markup=reply_markup)
            except telebot.apihelper.ApiException:
                continue


def main() -> None:
    config = Config.from_env()
    if not config.token:
        raise SystemExit("Set PULSECORE_BOT_TOKEN environment variable before starting the bot")
    if not config.admin_ids:
        raise SystemExit("Set PULSECORE_ADMIN_IDS with at least one Telegram user ID")
    sales_bot = SalesBot(config)
    print("PulseCore sales bot started")
    sales_bot.bot.infinity_polling(timeout=20, long_polling_timeout=10)


if __name__ == "__main__":
    main()
