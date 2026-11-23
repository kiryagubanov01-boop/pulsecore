import random
import string
import telebot
from telebot import types

BOT_TOKEN = "ВСТАВЬ_СЮДА_ТОКЕН_БОТА"
ADMIN_ID = 123456789
PAYMENT_LINK = "https://yoomoney.ru"

bot = telebot.TeleBot(BOT_TOKEN)

def generate_pro_key() -> str:
    part1 = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    part2 = str(sum(ord(c) for c in part1) * 7)
    return f"PULSE-{part1}-{part2}"

@bot.message_handler(commands=["start"])
def send_welcome(message):
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn_buy = types.InlineKeyboardButton("💳 Купить PRO-ключ — 390 ₽", callback_data="buy_pro")
    btn_free = types.InlineKeyboardButton("📥 Скачать бесплатную версию", callback_data="get_free")
    markup.add(btn_buy, btn_free)

    text = (
        "⚡ <b>PulseCore Booster</b> — утилита для ускорения ПК и порядка в файлах.

"
        "<b>Что дает PRO-версия навсегда:</b>
"
        "🔥 Игровой турбо-режим (выгрузка фоновых пожирателей RAM в 1 клик)
"
        "📁 Умная автосортировка папки «Загрузки»
"
        "♾ Пожизненная лицензия на Windows, macOS и Linux"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: True)
def handle_query(call):
    if call.data == "get_free":
        bot.send_message(
            call.message.chat.id,
            "📦 Ссылки на скачивание PulseCore Free:
"
            "• Windows (.exe): [вставь ссылку на файл]
"
            "• macOS (.app): [вставь ссылку на файл]
"
            "• Linux: [вставь ссылку на файл]"
        )

    elif call.data == "buy_pro":
        markup = types.InlineKeyboardMarkup(row_width=1)
        btn_pay = types.InlineKeyboardButton("🔗 Перейти к оплате (390 ₽)", url=PAYMENT_LINK)
        btn_paid = types.InlineKeyboardButton("✅ Я оплатил", callback_data="check_payment")
        markup.add(btn_pay, btn_paid)

        bot.send_message(
            call.message.chat.id,
            "1️⃣ Нажмите кнопку ниже и оплатите <b>390 ₽</b>.
"
            "2️⃣ В комментарии к переводу укажите ваш ник: <code>@" + str(call.from_user.username) + "</code>
"
            "3️⃣ После перевода нажмите <b>«Я оплатил»</b>.",
            parse_mode="HTML",
            reply_markup=markup
        )

    elif call.data == "check_payment":
        admin_markup = types.InlineKeyboardMarkup()
        btn_approve = types.InlineKeyboardButton(
            f"Выдать ключ пользователю {call.from_user.id}",
            callback_data=f"approve_{call.from_user.id}"
        )
        admin_markup.add(btn_approve)

        bot.send_message(
            ADMIN_ID,
            f"💰 Запрос на выдачу PRO-ключа!
От: @{call.from_user.username} (ID: {call.from_user.id})",
            reply_markup=admin_markup
        )
        bot.send_message(
            call.message.chat.id,
            "⏳ Заявка отправлена! Проверка перевода занимает 1–2 минуты, ключ придет прямо сюда."
        )

    elif call.data.startswith("approve_"):
        user_id = int(call.data.split("_"))
        new_key = generate_pro_key()
        bot.send_message(
            user_id,
            f"🎉 <b>Оплата подтверждена!</b>

"
            f"Ваш пожизненный PRO-ключ:
<code>{new_key}</code>

"
            f"Скопируйте его, нажмите на любую PRO-кнопку в программе и вставьте ключ.",
            parse_mode="HTML"
        )
        bot.edit_message_text(
            f"✅ Ключ <code>{new_key}</code> успешно отправлен пользователю {user_id}.",
            ADMIN_ID,
            call.message.message_id,
            parse_mode="HTML"
        )

if __name__ == "__main__":
    print("Бот продаж запущен...")
    bot.infinity_polling()
