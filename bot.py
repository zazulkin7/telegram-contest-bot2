import os
import sqlite3
import random
from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

API_TOKEN = "8764986839:AAF-PYjp507igbXU_IeJLwSBm2gNdtDzM4M"

if not API_TOKEN:
    raise ValueError("API_TOKEN не найден! Добавь его в переменные среды")

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

# ====== ВАЖНО: ЗАМЕНИ ЭТИ ДАННЫЕ ======
ADMIN_ID = 6048159060
CHANNEL_ID = -1003661627872
# ======================================

conn = sqlite3.connect("database.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    invite_link TEXT,
    invites INTEGER DEFAULT 0
)
""")
conn.commit()


def generate_captcha():
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    return a, b, a + b


@dp.message_handler(commands=["start"])
async def start(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username or f"id{user_id}"

    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    if cursor.fetchone():
        await message.answer("Ты уже зарегистрирован и получил ссылку.")
        return

    a, b, answer = generate_captcha()

    keyboard = InlineKeyboardMarkup()
    options = [answer, answer + random.randint(1, 3), answer + random.randint(4, 6)]
    random.shuffle(options)

    for option in options:
        keyboard.add(
            InlineKeyboardButton(
                str(option),
                callback_data=f"captcha_{option}_{answer}"
            )
        )

    await message.answer(
        f"Пройди капчу: сколько будет {a} + {b}?",
        reply_markup=keyboard
    )


@dp.callback_query_handler(lambda c: c.data.startswith("captcha_"))
async def process_captcha(callback_query: types.CallbackQuery):
    data = callback_query.data.split("_")
    chosen = int(data[1])
    correct = int(data[2])

    if chosen != correct:
        await callback_query.answer("❌ Неверно! Попробуй снова.", show_alert=True)
        return

    user = callback_query.from_user
    user_id = user.id
    username = user.username or f"id{user_id}"

    try:
        invite = await bot.create_chat_invite_link(chat_id=CHANNEL_ID)
    except Exception:
        await callback_query.message.answer(
            "Ошибка создания ссылки. Проверь права бота."
        )
        return

    cursor.execute(
        "INSERT INTO users (user_id, username, invite_link) VALUES (?, ?, ?)",
        (user_id, username, invite.invite_link)
    )
    conn.commit()

    await callback_query.message.edit_text(
        f"✅ Капча пройдена!\n\n"
        f"Твоя персональная ссылка:\n\n{invite.invite_link}"
    )


@dp.chat_member_handler()
async def track_invites(event: types.ChatMemberUpdated):
    if event.chat.id != CHANNEL_ID:
        return

    if event.new_chat_member.status == "member":
        if event.invite_link:
            cursor.execute(
                "SELECT user_id FROM users WHERE invite_link=?",
                (event.invite_link.invite_link,)
            )
            inviter = cursor.fetchone()

            if inviter:
                cursor.execute(
                    "UPDATE users SET invites = invites + 1 WHERE user_id=?",
                    (inviter[0],)
                )
                conn.commit()


@dp.message_handler(commands=["mystats"])
async def mystats(message: types.Message):
    user_id = message.from_user.id

    cursor.execute(
        "SELECT invites FROM users WHERE user_id=?",
        (user_id,)
    )
    result = cursor.fetchone()

    invites = result[0] if result else 0

    await message.answer(
        f"📊 Твоя статистика\n\n"
        f"👥 Приглашено: {invites}"
    )


@dp.message_handler(commands=["top"])
async def top(message: types.Message):
    cursor.execute(
        "SELECT username, invites FROM users ORDER BY invites DESC LIMIT 10"
    )
    top_users = cursor.fetchall()

    if not top_users:
        await message.answer("Пока нет участников.")
        return

    text = "🏆 ТОП 10:\n\n"

    for i, user in enumerate(top_users, start=1):
        text += f"{i}. @{user[0]} — {user[1]} приглашений\n"

    await message.answer(text)


@dp.message_handler(commands=["whoinvites"])
async def whoinvites(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    cursor.execute(
        "SELECT username, invites FROM users ORDER BY invites DESC"
    )
    users = cursor.fetchall()

    if not users:
        await message.answer("Нет данных.")
        return

    text = "📋 Полная статистика:\n\n"

    for user in users:
        text += f"@{user[0]} — {user[1]}\n"

    await message.answer(text)


if __name__ == "__main__":
    executor.start_polling(
        dp,
        skip_updates=True,
        allowed_updates=["message", "callback_query", "chat_member"]
    )
