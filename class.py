import json
import os
from datetime import date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

# ----------------- НАСТРОЙКИ -----------------
BOT_TOKEN = "8467256142:AAHIEnEC8Xlzg4ppkZvVGs3HCG3Tb22QYsU"
ADMIN_ID = 6614163861
TEACHER_CHAT_ID = 791838924  # ID учителя
teachers_list = [TEACHER_CHAT_ID]
DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
ABSENCE_FILE = os.path.join(DATA_DIR, "absence.json")

os.makedirs(DATA_DIR, exist_ok=True)

# ----------------- СОСТОЯНИЯ -----------------
REG_PARENT_NAME, REG_CHILD_NAME = range(2)
ABSENCE_DATE, ABSENCE_REASON, ABSENCE_PHOTO = range(3)
REF_TYPE = range(1)

# ----------------- УТИЛИТЫ -----------------
def load_json(file):
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

users = load_json(USERS_FILE)
absences = load_json(ABSENCE_FILE)

# ----------------- РЕГИСТРАЦИЯ -----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    args = context.args

    if user_id in users:
        await show_menu(update, context)
        return ConversationHandler.END

    if not args or args[0] not in ("p", "t"):
        await update.message.reply_text("❌ Используйте реферальную ссылку для регистрации.")
        return ConversationHandler.END

    context.user_data["ref_type"] = args[0]
    await update.message.reply_text("Введите ваше имя и фамилию:")
    return REG_PARENT_NAME

async def reg_parent_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name.split()) < 2:
        await update.message.reply_text("❌ Введите имя и фамилию через пробел.")
        return REG_PARENT_NAME
    context.user_data["parent_name"] = name

    if context.user_data["ref_type"] == "p":
        await update.message.reply_text("Введите имя и фамилию ребёнка:")
        return REG_CHILD_NAME
    else:
        user_id = str(update.message.from_user.id)
        users[user_id] = {
            "parent_name": context.user_data["parent_name"],
            "child_name": None,
            "role": "teacher"
        }
        save_json(USERS_FILE, users)
        await update.message.reply_text("✅ Регистрация учителя завершена!")
        await show_menu(update, context)
        return ConversationHandler.END

async def reg_child_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    child_name = update.message.text.strip()
    if len(child_name.split()) < 2:
        await update.message.reply_text("❌ Введите имя и фамилию ребёнка через пробел.")
        return REG_CHILD_NAME

    user_id = str(update.message.from_user.id)
    users[user_id] = {
        "parent_name": context.user_data["parent_name"],
        "child_name": child_name,
        "role": "parent"
    }
    save_json(USERS_FILE, users)
    await update.message.reply_text("✅ Регистрация родителя завершена!")
    await show_menu(update, context)
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Отмена.")
    return ConversationHandler.END

reg_handler = ConversationHandler(
    entry_points=[CommandHandler("start", start)],
    states={
        REG_PARENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_parent_name)],
        REG_CHILD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_child_name)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

# ----------------- МЕНЮ -----------------
async def show_menu(update, context):
    if update.message:
        user_id = str(update.message.from_user.id)
    elif update.callback_query:
        user_id = str(update.callback_query.from_user.id)
    else:
        return

    if user_id not in users:
        if update.message:
            await update.message.reply_text("❌ Вы не зарегистрированы!")
        elif update.callback_query:
            await update.callback_query.message.reply_text("❌ Вы не зарегистрированы!")
        return

    role = users[user_id]["role"]

    if role == "parent":
        keyboard = [
            [InlineKeyboardButton("✅ Отметить отсутствие", callback_data="absent_mark")],
            [InlineKeyboardButton("📅 Текущие отсутствующие", callback_data="show_absent")]
        ]
    else:
        keyboard = [
            [InlineKeyboardButton("🔗 Создать реферальную ссылку", callback_data="referral")],
            [InlineKeyboardButton("📅 Текущие отсутствующие", callback_data="show_absent")]
        ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_text("Выберите действие:", reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.reply_text("Выберите действие:", reply_markup=reply_markup)

# ----------------- CALLBACK MENU -----------------
async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "absent_mark":
        await absence(query, context)
    elif data == "show_absent":
        await show_absent(query, context)
    elif data == "referral":
        await referral(query, context)

# ----------------- РЕФЕРАЛЬНАЯ ССЫЛКА -----------------
async def referral(update_obj, context: ContextTypes.DEFAULT_TYPE):
    user_id = update_obj.from_user.id
    if user_id != ADMIN_ID and user_id not in teachers_list:
        await update_obj.answer("❌ Только админ или учителя могут создавать ссылки.")
        return ConversationHandler.END
    await update_obj.message.reply_text("Для кого создаём аккаунт? Введите 'p' для родителя или 't' для учителя:")
    return REF_TYPE

async def create_referral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = update.message.text.lower()
    if choice not in ("p", "t"):
        await update.message.reply_text("❌ Введите только 'p' или 't'.")
        return REF_TYPE
    bot_username = (await context.bot.get_me()).username
    link = f"https://t.me/{bot_username}?start={choice}"
    await update.message.reply_text(f"✅ Ссылка для регистрации: {link}")
    return ConversationHandler.END

referral_handler = ConversationHandler(
    entry_points=[CommandHandler("referral", referral)],
    states={
        REF_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, create_referral)]
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

# ----------------- ОТСУТСТВИЕ -----------------
async def absence(update_obj, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update_obj.from_user.id)
    if user_id not in users or users[user_id]["role"] != "parent":
        await update_obj.answer("❌ Только зарегистрированные родители могут отмечать отсутствие.")
        return ConversationHandler.END
    await update_obj.message.reply_text("Введите дату отсутствия (ДД.ММ.ГГГГ):")
    return ABSENCE_DATE

async def absence_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["absence_date"] = update.message.text.strip()
    await update.message.reply_text("Введите причину отсутствия (например, 'заявление'):")
    return ABSENCE_REASON

async def absence_reason(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["absence_reason"] = update.message.text.strip()
    await update.message.reply_text("Отправьте фото заявления:")
    return ABSENCE_PHOTO

async def absence_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    if not update.message.photo:
        await update.message.reply_text("❌ Пожалуйста, отправьте фото.")
        return ABSENCE_PHOTO

    photo_file = await update.message.photo[-1].get_file()
    file_path = os.path.join(DATA_DIR, f"{user_id}_{date.today()}.jpg")
    await photo_file.download_to_drive(file_path)

    today = date.today().isoformat()
    absences.setdefault(today, {})
    absences[today][user_id] = {
        "child_name": users[user_id]["child_name"],
        "reason": context.user_data["absence_reason"],
        "photo": file_path
    }
    save_json(ABSENCE_FILE, absences)

    caption = f"📄 Заявление: {users[user_id]['child_name']}"
    try:
        await context.bot.send_photo(chat_id=TEACHER_CHAT_ID, photo=open(file_path, "rb"), caption=caption)
    except Exception:
        await update.message.reply_text(
            "⚠️ Не удалось отправить заявление учителю. Учитель ещё не начал диалог с ботом."
        )

    await update.message.reply_text("✅ Заявление отправлено!")
    await show_menu(update, context)
    return ConversationHandler.END

# ----------------- ПОКАЗ ОТСУТСТВУЮЩИХ -----------------
async def show_absent(update_obj, context: ContextTypes.DEFAULT_TYPE):
    today = date.today().isoformat()
    table = "📅 Отсутствующие сегодня:\n\nИмя ребёнка | Присутствие\n"
    for uid, info in users.items():
        if info["role"] != "parent":
            continue
        symbol = "❌" if today in absences and uid in absences[today] else "✅"
        table += f"{info['child_name']} | {symbol}\n"
    try:
        await context.bot.send_message(chat_id=TEACHER_CHAT_ID, text=table)
    except Exception:
        print("⚠️ Не удалось отправить таблицу учителю. Учитель ещё не начал диалог с ботом.")

# ----------------- ОСНОВНОЙ -----------------
app = ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(reg_handler)
app.add_handler(referral_handler)
app.add_handler(CallbackQueryHandler(menu_callback))
app.add_handler(ConversationHandler(
    entry_points=[CommandHandler("absent", absence)],
    states={
        ABSENCE_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, absence_date)],
        ABSENCE_REASON: [MessageHandler(filters.TEXT & ~filters.COMMAND, absence_reason)],
        ABSENCE_PHOTO: [MessageHandler(filters.PHOTO, absence_photo)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
))

app.run_polling()
