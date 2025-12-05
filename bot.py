from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram import Update
from config import TOKEN, ADMIN_IDS
from keyboards import main_menu, game_keyboard
from comments import add_comment, add_rating
from payments import check_payment, list_payment_methods
import json, os

DB_FILE = "storage.json"

# ---------------- DATABASE ----------------
def load_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w") as f:
            json.dump([], f)
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ---------------- START ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🎮 مرحبًا بك في GameStoreX!", reply_markup=main_menu())

# ---------------- ADD GAME ----------------
async def add_game_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["add"] = {}
    context.user_data["step"] = "name"
    await update.message.reply_text("📝 اكتب اسم اللعبة:")

async def add_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step")
    data = context.user_data.get("add")
    user_id = update.message.from_user.id

    if step == "name":
        data["name"] = update.message.text
        context.user_data["step"] = "desc"
        return await update.message.reply_text("✏️ اكتب وصف اللعبة:")
    elif step == "desc":
        data["desc"] = update.message.text
        context.user_data["step"] = "category"
        return await update.message.reply_text("🎯 اكتب نوع اللعبة:")
    elif step == "category":
        data["category"] = update.message.text
        context.user_data["step"] = "platform"
        return await update.message.reply_text("💻 اكتب المنصة (Android / PC / Web):")
    elif step == "platform":
        data["platform"] = update.message.text
        context.user_data["step"] = "images"
        return await update.message.reply_text("📸 ابعت 1–5 صور للعبة (أو اكتب لا يوجد):")
    elif step == "images":
        if "images" not in data: data["images"] = []
        if update.message.photo:
            data["images"].append(update.message.photo[-1].file_id)
            if len(data["images"]) >= 5:
                context.user_data["step"] = "video"
                return await update.message.reply_text("🎬 ابعت رابط فيديو أو اكتب لا يوجد:")
            return await update.message.reply_text("✔️ صورة تم حفظها، ابعت صورة أخرى أو اكتب 'لا يوجد':")
        else:
            context.user_data["step"] = "video"
            return await update.message.reply_text("🎬 ابعت رابط فيديو أو اكتب لا يوجد:")
    elif step == "video":
        data["video"] = update.message.text if update.message.text.lower() != "لا يوجد" else None
        context.user_data["step"] = "link"
        return await update.message.reply_text("🔗 ابعت رابط إضافي إذا موجود أو اكتب لا يوجد:")
    elif step == "link":
        data["link"] = update.message.text if update.message.text.lower() != "لا يوجد" else None
        context.user_data["step"] = "price"
        return await update.message.reply_text("💰 اكتب سعر اللعبة بالدولار أو اكتب 0 للعبة مجانية:")
    elif step == "price":
        try:
            price = float(update.message.text)
            data["price"] = price
            context.user_data["step"] = "file"
            return await update.message.reply_text("📂 ابعت ملف اللعبة (APK, ZIP, EXE) أو اكتب لا يوجد:")
        except:
            return await update.message.reply_text("❌ اكتب السعر برقم صحيح، اكتب 0 إذا كانت اللعبة مجانية.")
    elif step == "file":
        if update.message.document:
            data["file_id"] = update.message.document.file_id
        else:
            data["file_id"] = None
        data["owner"] = user_id
        data["downloads"] = 0
        data["ratings"] = []
        data["comments"] = []
        db = load_db()
        db.append(data)
        save_db(db)
        context.user_data.clear()
        await update.message.reply_text("✅ تم نشر اللعبة بنجاح!", reply_markup=main_menu())

# ---------------- SHOW GAME ----------------
async def show_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    if not db:
        return await update.message.reply_text("❌ لا يوجد ألعاب حتى الآن!")
    context.user_data["current_idx"] = 0
    await send_game(update, context)

async def send_game(update, context):
    db = load_db()
    idx = context.user_data.get("current_idx",0)
    game = db[idx]
    caption = f"🎮 الاسم: {game['name']}\n🎯 النوع: {game.get('category','غير محدد')}\n💻 المنصة: {game.get('platform','غير محدد')}\n⭐ التقييم: {sum(game['ratings'])/len(game['ratings']) if game['ratings'] else 0:.1f}\n💰 السعر: {'مجاني' if game.get('price',0)==0 else str(game.get('price'))+'$'}\n📥 التحميلات: {game.get('downloads',0)}"
    comments_text = "\n".join(game.get("comments",[])) if game.get("comments") else "لا يوجد تعليقات"
    caption += f"\n💬 التعليقات:\n{comments_text}"
    await update.message.reply_text(caption, reply_markup=game_keyboard(update.message.from_user.id, idx, len(db), game["owner"], game))

# ---------------- HANDLE TEXT ----------------
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.message.from_user.id
    db = load_db()
    current_idx = context.user_data.get("current_idx", 0)
    game = db[current_idx] if db else None

    if context.user_data.get("step"):
        return await add_flow(update, context)

    if text == "🎮 عرض الألعاب":
        return await show_game(update, context)
    if text == "➕ نشر لعبة":
        return await add_game_start(update, context)

    if text == "⬅️ السابق" and current_idx>0:
        context.user_data["current_idx"] -=1
        return await send_game(update, context)
    if text == "➡️ التالي" and current_idx<len(db)-1:
        context.user_data["current_idx"] +=1
        return await send_game(update, context)

    if text == "⭐ تقييم" and game:
        context.user_data["rate_idx"] = current_idx
        return await update.message.reply_text("⭐ اكتب تقييمك من 1 إلى 5:")
    if "rate_idx" in context.user_data:
        idx = context.user_data.pop("rate_idx")
        try:
            rating = int(text)
            if 1 <= rating <=5:
                add_rating(idx, rating)
                return await update.message.reply_text("✅ تم حفظ تقييمك!")
            return await update.message.reply_text("❌ اكتب رقم من 1 إلى 5 فقط.")
        except:
            return await update.message.reply_text("❌ اكتب رقم من 1 إلى 5 فقط.")

    if text == "💬 تعليق" and game:
        context.user_data["comment_idx"] = current_idx
        return await update.message.reply_text("💬 اكتب تعليقك:")
    if "comment_idx" in context.user_data:
        idx = context.user_data.pop("comment_idx")
        add_comment(idx, text)
        return await update.message.reply_text("✅ تم حفظ تعليقك!")

    await update.message.reply_text("اختر من القائمة:", reply_markup=main_menu())

# ---------------- RUN ----------------
def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO | filters.Document.ALL, handle_text))
    app.run_polling()

if __name__ == "__main__":
    main()