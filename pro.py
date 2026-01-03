import os
import time
import csv
import asyncio
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardRemove
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

# ================== SOZLAMALAR ==================
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or "8582312470:AAEEPE97gx98hNArQnpJa_8Y50VvcnheMkQ"
ADMIN_ID = 185791049
RESULTS_FILE = "results.csv"
ADMIN_PASSWORD = "1234"  # Admin panel paroli

# ================== HOLATLAR ==================
NAME, CLASS, SUBJECT, QUARTER, QUESTION = range(5)

# ================== SINFLAR ==================
a_classes = ["5a1","5a2","6a1","6a2","7a1","7a2","8a1","8a2","9a1","9a2","10a1","10a2","11a1","11a2"]
t_classes = ["7t","8t","9t","10t","11t"]

# ================== FANLAR ==================
a_subjects = ["Matematika","Ingliz tili","Fizika","Informatika"]
t_subjects = ["Biologiya","Kimyo","Ingliz tili"]

quarters = ["1","2","3","4"]

# ================== TEST SAVOLLARI (JSON) ==================
test_questions = {
    "7a1": {
        "Matematika": {
            "1": [
                {"q": "7 × 8 = ?", "o": ["54","56","58","60"], "a": 1},
                {"q": "49 ÷ 7 = ?", "o": ["5","6","7","8"], "a": 2}
            ]
        }
    },
    "7t": {
        "Biologiya": {
            "1": [
                {"q": "Hujayra markazi nima?", "o": ["Yadro","Mitoxondriya","Ribosoma","Vakuola"], "a": 0}
            ]
        }
    }
}

# ================== START ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Salom!\n\nIsm va familiyangizni kiriting:")
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text
    keyboard = [[InlineKeyboardButton(c, callback_data=f"class_{c}")] for c in a_classes + t_classes]
    await update.message.reply_text("Sinfingizni tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))
    return CLASS

async def class_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    cls = q.data.split("_")[1]
    context.user_data["class"] = cls
    subjects = a_subjects if cls in a_classes else t_subjects
    keyboard = [[InlineKeyboardButton(s, callback_data=f"sub_{s}")] for s in subjects]
    await q.edit_message_text("Fan tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SUBJECT

async def subject_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["subject"] = q.data.split("_")[1]
    keyboard = [[InlineKeyboardButton(qt, callback_data=f"q_{qt}")] for qt in quarters]
    await q.edit_message_text("Chorakni tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))
    return QUARTER

async def quarter_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["quarter"] = q.data.split("_")[1]
    key = f"{q.from_user.id}_{context.user_data['class']}_{context.user_data['subject']}_{context.user_data['quarter']}"
    if context.bot_data.get(key):
        await q.edit_message_text("❌ Siz bu testni allaqachon ishlagansiz!")
        return ConversationHandler.END
    context.bot_data[key] = True
    context.user_data["score"] = 0
    context.user_data["index"] = 0
    context.user_data["start"] = time.time()
    return await ask_question(q, context)

async def ask_question(q, context):
    cls, sub, qt = context.user_data["class"], context.user_data["subject"], context.user_data["quarter"]
    questions = test_questions.get(cls, {}).get(sub, {}).get(qt, [])
    i = context.user_data["index"]
    if i >= len(questions):
        return await finish(q, context)
    item = questions[i]
    buttons = [[InlineKeyboardButton(opt, callback_data=f"a_{n}")] for n, opt in enumerate(item["o"])]
    await q.edit_message_text(f"🧠 {item['q']}", reply_markup=InlineKeyboardMarkup(buttons))
    return QUESTION

async def answer_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    cls, sub, qt = context.user_data["class"], context.user_data["subject"], context.user_data["quarter"]
    questions = test_questions[cls][sub][qt]
    idx = context.user_data["index"]
    if int(q.data.split("_")[1]) == questions[idx]["a"]:
        context.user_data["score"] += 1
    context.user_data["index"] += 1
    return await ask_question(q, context)

async def finish(q, context):
    elapsed = int(time.time() - context.user_data["start"])
    score = context.user_data["score"]
    cls, sub, qt = context.user_data["class"], context.user_data["subject"], context.user_data["quarter"]
    total = len(test_questions.get(cls, {}).get(sub, {}).get(qt, []))
    percent = round(score / total * 100, 1) if total else 0
    text = (
        "✅ TEST TUGADI\n\n"
        f"👤 Ism: {context.user_data['name']}\n"
        f"🏫 Sinf: {cls}\n"
        f"📚 Fan: {sub}\n"
        f"📆 Chorak: {qt}\n\n"
        f"🎯 Ball: {score}/{total}\n"
        f"📊 Foiz: {percent}%\n"
        f"⏱ Vaqt: {elapsed//60} min {elapsed%60} sec"
    )
    await q.edit_message_text(text)
    with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([context.user_data["name"], cls, sub, qt, score, total, percent, elapsed])
    await context.bot.send_message(chat_id=ADMIN_ID, text=text)
    return ConversationHandler.END

# ================== ADMIN PANEL ==================
async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Siz admin emassiz!")
        return ConversationHandler.END
    await update.message.reply_text("🔑 Admin parolini kiriting:")
    return "PASSWORD"

async def admin_password_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == ADMIN_PASSWORD:
        kb = [
            [InlineKeyboardButton("📥 CSV", callback_data="admin_csv")],
            [InlineKeyboardButton("♻️ Reset", callback_data="admin_reset")]
        ]
        await update.message.reply_text("👑 ADMIN PANEL", reply_markup=InlineKeyboardMarkup(kb))
        return ConversationHandler.END
    else:
        await update.message.reply_text("❌ Noto‘g‘ri parol!")
        return ConversationHandler.END

async def admin_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "admin_csv":
        await q.message.reply_document(open(RESULTS_FILE, "rb"))
    if q.data == "admin_reset":
        open(RESULTS_FILE, "w").close()
        await q.edit_message_text("♻️ Natijalar tozalandi")

# ================== MAIN ==================
def main():
    app = ApplicationBuilder().token(TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            CLASS: [CallbackQueryHandler(class_cb, pattern="^class_")],
            SUBJECT: [CallbackQueryHandler(subject_cb, pattern="^sub_")],
            QUARTER: [CallbackQueryHandler(quarter_cb, pattern="^q_")],
            QUESTION: [CallbackQueryHandler(answer_cb, pattern="^a_")]
        },
        fallbacks=[]
    )

    admin_conv = ConversationHandler(
        entry_points=[CommandHandler("admin", admin_start)],
        states={
            "PASSWORD": [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_password_cb)]
        },
        fallbacks=[]
    )

    app.add_handler(conv)
    app.add_handler(admin_conv)
    app.add_handler(CallbackQueryHandler(admin_cb, pattern="^admin_"))

    print("✅ Bot ishga tushdi")
    app.run_polling()

if __name__ == "__main__":
    main()
