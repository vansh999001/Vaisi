import sqlite3, qrcode, random, os
from io import BytesIO
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, CallbackQueryHandler
)

# ========== CONFIG ==========
BOT_TOKEN = os.getenv("8633869477:AAG1DlYc06wUBaRnUr8ryhSwNtLxwnbsmys")   # 🔐 secure
OWNER_ID = 8651588471
SUPPORT1 = "@sexyyboyhere"
SUPPORT2 = "@TITANXSELLER"

# ========== DATABASE ==========
conn = sqlite3.connect('/data/escrow.db', check_same_thread=False)

conn.execute('''CREATE TABLE IF NOT EXISTS users (
id INTEGER PRIMARY KEY, user TEXT, name TEXT, upi TEXT)''')

conn.execute('''CREATE TABLE IF NOT EXISTS deals (
did TEXT PRIMARY KEY, seller_user TEXT, seller_id INTEGER, seller_name TEXT,
buyer_id INTEGER, buyer_name TEXT, buyer_user TEXT,
amt REAL, fee REAL, total REAL, product TEXT,
admin_id INTEGER, admin_name TEXT, admin_upi TEXT, status TEXT)''')

conn.execute('''CREATE TABLE IF NOT EXISTS admins (
aid INTEGER PRIMARY KEY, upi TEXT, name TEXT)''')

conn.execute('''CREATE TABLE IF NOT EXISTS release_req (
did TEXT PRIMARY KEY, upi TEXT, amt REAL)''')

conn.commit()

# ========== FUNCTIONS ==========
def save_user(uid, user, name):
    conn.execute('INSERT OR IGNORE INTO users VALUES (?,?,?,NULL)', (uid, user, name))
    conn.commit()

def set_upi(uid, upi):
    conn.execute('UPDATE users SET upi=? WHERE id=?', (upi, uid))
    conn.commit()

def get_upi(uid):
    r = conn.execute('SELECT upi FROM users WHERE id=?', (uid,)).fetchone()
    return r[0] if r else None

def calc_fee(amt):
    if amt <= 400: return 10
    elif amt <= 2000: return round(amt * 0.03)
    elif amt <= 5000: return round(amt * 0.035)
    else: return round(amt * 0.03)

def get_admin():
    a = conn.execute('SELECT aid, upi, name FROM admins ORDER BY RANDOM() LIMIT 1').fetchone()
    if not a:
        conn.execute('INSERT INTO admins VALUES (?,?,?)', (OWNER_ID, "owner@upi", "Owner"))
        conn.commit()
        return (OWNER_ID, "owner@upi", "Owner")
    return a

def make_qr(upi, name, amt):
    qr = qrcode.make(f"upi://pay?pa={upi}&pn={name}&am={amt}&cu=INR")
    bio = BytesIO()
    qr.save(bio, 'PNG')
    bio.seek(0)
    return bio

# ========== BOT ==========
app = Application.builder().token(BOT_TOKEN).build()

# ========== COMMANDS ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    save_user(u.id, u.username, u.first_name)

    await update.message.reply_text(
f"""🔥 TITAN X ESCROW BOT

Welcome {u.first_name}

📌 COMMANDS:
/setupi UPI
/deal @seller amount product
/claim ID
/paid
/confirm
/mydeals
/status ID

📞 {SUPPORT1} | {SUPPORT2}"""
    )

# ---------- DEAL ----------
async def deal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 3:
        return await update.message.reply_text("/deal @user amount product")

    seller = context.args[0].replace('@','')
    amt = float(context.args[1])
    product = " ".join(context.args[2:])

    fee = calc_fee(amt)
    total = amt + fee
    admin = get_admin()

    did = f"D{int(datetime.now().timestamp())}{random.randint(10,99)}"

    conn.execute('INSERT INTO deals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (did, seller, None, None,
         update.effective_user.id, update.effective_user.first_name, update.effective_user.username,
         amt, fee, total, product,
         admin[0], admin[2], admin[1], 'pending'))
    conn.commit()

    await update.message.reply_text(f"✅ DEAL ID: {did}\nTotal: ₹{total}")

# ---------- CLAIM ----------
async def claim(update: Update, context: ContextTypes.DEFAULT_TYPE):
    did = context.args[0]
    d = conn.execute('SELECT * FROM deals WHERE did=?',(did,)).fetchone()

    if not d:
        return await update.message.reply_text("Invalid ID")

    if d[1] != (update.effective_user.username or "").lower():
        return await update.message.reply_text("Not your deal")

    context.user_data['deal'] = did
    await update.message.reply_text("Use /accept or /reject")

# ---------- ACCEPT ----------
async def accept(update: Update, context: ContextTypes.DEFAULT_TYPE):
    did = context.user_data.get('deal')
    if not did:
        return await update.message.reply_text("Use /claim first")

    conn.execute('UPDATE deals SET seller_id=?, seller_name=?, status=? WHERE did=?',
        (update.effective_user.id, update.effective_user.first_name, 'pay_pending', did))
    conn.commit()

    d = conn.execute('SELECT * FROM deals WHERE did=?',(did,)).fetchone()
    qr = make_qr(d[13], d[12], d[9])

    await update.message.bot.send_photo(d[4], qr,
        caption=f"💰 PAY ₹{d[9]}\nUPI: {d[13]}\nAfter pay: /paid")

    await update.message.reply_text("Accepted ✅")

# ---------- PAID ----------
async def paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['wait'] = True
    await update.message.reply_text("Send screenshot")

# ---------- PHOTO ----------
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('wait'):
        return

    await update.message.reply_text("Screenshot received ✅")
    context.user_data['wait'] = False

# ---------- MY DEALS ----------
async def mydeals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    d = conn.execute('SELECT did,product,amt,status FROM deals WHERE buyer_id=? OR seller_id=?',
                     (uid, uid)).fetchall()

    msg = "YOUR DEALS:\n"
    for i in d:
        msg += f"{i[0]} | ₹{i[2]} | {i[3]}\n"

    await update.message.reply_text(msg)

# ---------- STATUS ----------
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = conn.execute('SELECT did,product,amt,status FROM deals WHERE did=?',
                     (context.args[0],)).fetchone()

    await update.message.reply_text(f"{d}")

# ========== HANDLERS ==========
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("deal", deal))
app.add_handler(CommandHandler("claim", claim))
app.add_handler(CommandHandler("accept", accept))
app.add_handler(CommandHandler("paid", paid))
app.add_handler(CommandHandler("mydeals", mydeals))
app.add_handler(CommandHandler("status", status))
app.add_handler(MessageHandler(filters.PHOTO, photo_handler))

print("BOT RUNNING...")
app.run_polling()