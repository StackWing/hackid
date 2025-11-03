""" 
Safe Telegram helper bot (no face recognition, no doxxing automation).
Features: add/search/get/list/export/delete/update/myid/verify/blastverify
"""

import os
import shlex
import sqlite3
import csv
import time
import logging
from typing import Optional
from collections import defaultdict
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

# --- Setup ---
load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN')
ADMIN_IDS = set()
try:
    ADMIN_IDS = set(int(x) for x in os.environ.get('ADMIN_IDS','').split(',') if x.strip())
except Exception:
    ADMIN_IDS = set()
DB_PATH = os.environ.get('DB_PATH', 'sherlock_records.db')
BLAST_RATE_LIMIT_PER_MIN = int(os.environ.get('BLAST_RATE_LIMIT_PER_MIN', '30'))
BLAST_DRY_RUN = os.environ.get('BLAST_DRY_RUN', 'true').lower() in ('1','true','yes')

# In-memory rate-limiter for blast (simple)
blast_timestamps = defaultdict(list)  # admin_id -> [timestamps]

# --- DB helpers ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            phones TEXT,
            emails TEXT,
            car_plate TEXT,
            vin TEXT,
            socials TEXT,
            notes TEXT
        )
    ''')
    conn.commit()
    conn.close()

def add_record(name=None, phones=None, emails=None, car_plate=None, vin=None, socials=None, notes=None):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''INSERT INTO records (name, phones, emails, car_plate, vin, socials, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
                (name, phones, emails, car_plate, vin, socials, notes))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def search_records(term):
    term_wild = f"%{term}%"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''SELECT id, name, phones, emails, car_plate, vin, socials, notes
                   FROM records
                   WHERE name LIKE ? OR phones LIKE ? OR emails LIKE ? OR car_plate LIKE ? OR vin LIKE ? OR socials LIKE ? OR notes LIKE ?
                   ORDER BY id DESC
                ''', (term_wild,)*7)
    rows = cur.fetchall()
    conn.close()
    return rows

def get_record(rid):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('SELECT id, name, phones, emails, car_plate, vin, socials, notes FROM records WHERE id = ?', (rid,))
    row = cur.fetchone()
    conn.close()
    return row

def list_records(limit=20):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('SELECT id, name, phones FROM records ORDER BY id DESC LIMIT ?', (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows

def delete_record(rid):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('DELETE FROM records WHERE id = ?', (rid,))
    conn.commit()
    changes = cur.rowcount
    conn.close()
    return changes > 0

def update_record(rid, **fields):
    if not fields:
        return False
    keys = []
    vals = []
    for k,v in fields.items():
        keys.append(f"{k} = ?")
        vals.append(v)
    vals.append(rid)
    q = f"UPDATE records SET {', '.join(keys)} WHERE id = ?"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(q, vals)
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok

def export_csv(path='sherlock_export.csv'):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('SELECT id, name, phones, emails, car_plate, vin, socials, notes FROM records')
    rows = cur.fetchall()
    conn.close()
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['id','name','phones','emails','car_plate','vin','socials','notes'])
        w.writerows(rows)
    return path

# --- Utils ---
def parse_kv_args(text):
    try:
        parts = shlex.split(text)
    except Exception:
        parts = text.split()
    data = {}
    for p in parts:
        if '=' in p:
            k, v = p.split('=', 1)
            data[k.lower()] = v
    return data

def is_admin(user_id: Optional[int]) -> bool:
    return (user_id is not None) and (user_id in ADMIN_IDS)

# --- Bot handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "Բարեւ! Ես կարող եմ օգնել պահպանել և փնտրել տրամադրած բաց աղբյուրի տվյալներ.\n"
        "Խնդրում եմ մի սպասեք, չուղարկեք նկարներ նույնականացման համար.\n\n"
        "Հրամաններ:\n"
        "/add name=<name> phones=<comma separated> emails=<comma> car=<plate> vin=<vin> socials=<comma> notes=<text>\n"
        "/search <term> — որոնել\n"
        "/get <id> — վերցնել ռեկորդը\n"
        "/list — վերջին 20 ռեկորդները\n"
        "/export — արտահանել CSV\n"
        "/myid — ցույց տալ քո numeric id\n"
        "/verify <chat_id_or_username> \"Send verification request (admins only)\"\n"
        "/delete <id> — ջնջել ռեկորդը (admins only)\n"
        "/update <id> key=val ... — թարմացնել (admins only)\n"
    )
    await update.message.reply_text(msg)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

async def myid_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else None
    await update.message.reply_text(f'Your numeric id: {uid}')

async def add_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.partition(' ')[2].strip()
    if not raw:
        await update.message.reply_text('Օրինակ՝ /add name="Ալեքս" phones="79999688666" emails="a@example.com"')
        return
    data = parse_kv_args(raw)
    rid = add_record(
        name=data.get('name'),
        phones=data.get('phones'),
        emails=data.get('emails'),
        car_plate=data.get('car'),
        vin=data.get('vin'),
        socials=data.get('socials'),
        notes=data.get('notes')
    )
    await update.message.reply_text(f'Ռեկորդ ավելացվեց՝ id={rid}')

async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    term = update.message.text.partition(' ')[2].strip()
    if not term:
        await update.message.reply_text('Օրինակ՝ /search Москва կամ /search 79999688666')
        return
    rows = search_records(term)
    if not rows:
        await update.message.reply_text('Ոչինչ չի գտնվել')
        return
    lines = []
    for r in rows[:30]:
        rid, name, phones, emails, car_plate, vin, socials, notes = r
        snippet = f'id={rid} | {name or "-"} | {phones or "-"} | {emails or "-"} | {car_plate or "-"}'
        lines.append(snippet)
    await update.message.reply_text('\n'.join(lines))

async def get_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    arg = update.message.text.partition(' ')[2].strip()
    if not arg or not arg.isdigit():
        await update.message.reply_text('Օրինակ՝ /get 12')
        return
    rid = int(arg)
    r = get_record(rid)
    if not r:
        await update.message.reply_text('Պետք չի գտնել այնպիսի id')
        return
    idd, name, phones, emails, car_plate, vin, socials, notes = r
    text = (
        f'id: {idd}\nname: {name}\nphones: {phones}\nemails: {emails}\ncar: {car_plate}\nvin: {vin}\nsocials: {socials}\nnotes: {notes}'
    )
    await update.message.reply_text(text)

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = list_records()
    if not rows:
        await update.message.reply_text('Թափուր է')
        return
    lines = [f'id={r[0]} | {r[1] or "-"} | {r[2] or "-"}' for r in rows]
    await update.message.reply_text('\n'.join(lines))

async def export_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    path = export_csv()
    await update.message.reply_document(open(path, 'rb'))

async def delete_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else None
    if not is_admin(uid):
        await update.message.reply_text('Access denied — only admins can delete records.')
        return
    arg = update.message.text.partition(' ')[2].strip()
    if not arg or not arg.isdigit():
        await update.message.reply_text('Usage: /delete <id>')
        return
    rid = int(arg)
    ok = delete_record(rid)
    await update.message.reply_text('Deleted' if ok else 'Not found')

async def update_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else None
    if not is_admin(uid):
        await update.message.reply_text('Access denied — only admins can update records.')
        return
    raw = update.message.text.partition(' ')[2].strip()
    if not raw:
        await update.message.reply_text('Usage: /update <id> key=val ...')
        return
    parts = raw.split(' ',1)
    if not parts[0].isdigit():
        await update.message.reply_text('First argument must be numeric id')
        return
    rid = int(parts[0])
    kvs = parse_kv_args(parts[1] if len(parts)>1 else '')
    # map short keys to DB columns
    allowed = {'name','phones','emails','car','vin','socials','notes'}
    mapping = {'car':'car_plate'}
    fields = {}
    for k,v in kvs.items():
        key = mapping.get(k,k)
        if key in allowed or key in mapping.values():
            fields[key] = v
    if not fields:
        await update.message.reply_text('No valid fields to update')
        return
    ok = update_record(rid, **fields)
    await update.message.reply_text('Updated' if ok else 'Not found')

async def verify_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else None
    if not is_admin(uid):
        await update.message.reply_text('Access denied — only admins can run /verify.')
        return
    raw = update.message.text.partition(' ')[2].strip()
    if not raw:
        await update.message.reply_text('Usage: /verify <chat_id_or_username> "Optional message"')
        return
    try:
        parts = shlex.split(raw)
    except Exception:
        parts = raw.split()
    target = parts[0]
    msg = ' '.join(parts[1:]) if len(parts) > 1 else (
        'Здравствуйте! Пожалуйста, свяжитесь с нами для верификации. Ответьте на это сообщение или позвоните по номеру, указанному в профиле.'
    )
    try:
        chat_id = int(target) if target.isdigit() else target
        await context.bot.send_message(chat_id=chat_id, text=msg)
        await update.message.reply_text('Message sent (attempted).')
    except Exception as e:
        await update.message.reply_text(f'Failed to send message: {e}')

async def blastverify_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-only bulk verification sender with simple rate-limiting and dry-run.
    Usage: /blastverify id1,id2,id3 "Message text"  (or path to file in future)
    """
    uid = update.effective_user.id if update.effective_user else None
    if not is_admin(uid):
        await update.message.reply_text('Access denied — only admins can run /blastverify.')
        return
    raw = update.message.text.partition(' ')[2].strip()
    if not raw:
        await update.message.reply_text('Usage: /blastverify id1,id2,id3 "Message"')
        return
    try:
        parts = shlex.split(raw)
    except Exception:
        parts = raw.split()
    ids_part = parts[0]
    msg = ' '.join(parts[1:]) if len(parts)>1 else 'Пожалуйста, свяжитесь для верификации.'
    ids = [s.strip() for s in ids_part.split(',') if s.strip()]
    # rate limit check
    now = time.time()
    window = 60.0
    timestamps = blast_timestamps[uid]
    # remove old
    timestamps = [t for t in timestamps if now - t < window]
    blast_timestamps[uid] = timestamps
    if len(timestamps) + len(ids) > BLAST_RATE_LIMIT_PER_MIN:
        await update.message.reply_text(f'Rate limit exceeded: you can send {BLAST_RATE_LIMIT_PER_MIN - len(timestamps)} more messages this minute')
        return
    # dry-run
    if BLAST_DRY_RUN:
        await update.message.reply_text(f'DRY RUN: would send to {len(ids)} targets. To execute, set BLAST_DRY_RUN=false in env')
        return
    sent = 0
    errors = 0
    for t in ids:
        try:
            chat_id = int(t) if t.isdigit() else t
            await context.bot.send_message(chat_id=chat_id, text=msg)
            sent += 1
            blast_timestamps[uid].append(time.time())
        except Exception as e:
            errors += 1
            logger.warning('blast send failed to %s: %s', t, e)
    await update.message.reply_text(f'Sent: {sent}, errors: {errors}')

async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Խնդրում եմ օգտագործեք /help կամ /start')

# --- Run ---
if __name__ == '__main__':
    init_db()
    if not TELEGRAM_TOKEN:
        logger.error('TELEGRAM_TOKEN not set. Exiting.')
        raise SystemExit(1)
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help_cmd))
    app.add_handler(CommandHandler('myid', myid_cmd))
    app.add_handler(CommandHandler('add', add_cmd))
    app.add_handler(CommandHandler('search', search_cmd))
    app.add_handler(CommandHandler('get', get_cmd))
    app.add_handler(CommandHandler('list', list_cmd))
    app.add_handler(CommandHandler('export', export_cmd))
    app.add_handler(CommandHandler('delete', delete_cmd))
    app.add_handler(CommandHandler('update', update_cmd))
    app.add_handler(CommandHandler('verify', verify_cmd))
    app.add_handler(CommandHandler('blastverify', blastverify_cmd))
    app.add_handler(CommandHandler(None, unknown))

    logger.info('Bot started...')
    app.run_polling()
