import re
import asyncio
import time
import os
import json
import requests
from telethon import TelegramClient, events, Button
from telethon.tl.functions.channels import JoinChannelRequest

# =========================
# CONFIG
# =========================
api_id = 39443656
api_hash = "0dab80c06b0381b68e6ffcb1d285f144"
bot_token = "7991193196:AAEhi2EUF1KUp5mgEb_iMnw9e120P5k9288"
OWNER_CHAT_ID = 8330706077
CHAT_NOTIF_ID = -1003323765079

SOURCE_FILE = "sources.json"
TARGET_FILE = "targets.json"

COOLDOWN = 0.5  # jeda 0.5 detik per chat

client = TelegramClient("otp_session", api_id, api_hash)

last_msg = 0
last_read = {}

# =========================
# JSON LOAD / SAVE
# =========================
def load_json(file):
    if not os.path.exists(file):
        return []
    with open(file, "r") as f:
        return json.load(f)

def save_json(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=4)

# =========================
# BOT SEND MESSAGE
# =========================
def bot_send(chat_id, text, keyboard=None):
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if keyboard:
        payload["reply_markup"] = json.dumps(keyboard)
    requests.post(url, data=payload)

# =========================
# PARSER KOMBINASI (FORMAT LAMA + FORMAT BARU)
# =========================

def parse_message(text):

    # ========================
    # FORMAT BARU (TAMBAHAN FULL MESSAGE)
    # ========================
    p_full = r"""
        📞\s*Number\s*:\s*([0-9*•⁕]+)\s*
        🌍\s*Country\s*:\s*(.+?)\s*
        🔑\s*Your\s*Main\s*OTP\s*:\s*([0-9]{3}[- ]?[0-9]{3})\s*
        🍏\s*Service\s*:\s*(.+?)\s*
        📬\s*Full\s*Message\s*:\s*\n(.+)
    """

    m = re.search(p_full, text, re.VERBOSE | re.DOTALL)
    if m:
        number = m.group(1).strip()
        country = m.group(2).strip()
        otp = m.group(3).strip()
        service = m.group(4).strip()
        full_msg = m.group(5).strip()

        return (
            f"<pre>{country} {service} {number}</pre>\n"
            f"<b>🗝️ OTP:</b> <code>{otp}</code>\n\n"
            f"<b>📬 FULL MESSAGE:</b>\n<pre>{full_msg}</pre>\n\n"
            f"<b><i>🚀 Activity Bot Successful</i></b>"
        )

    # ========================
    # FORMAT KOMBINASI LAMA + BARU SEBELUMNYA
    # ========================

    patterns = [
        r"""
            🔑\s*Your\s*OTP\s*:\s*([0-9]{3}[- ]?[0-9]{3})\s*
            .*?
            ⚙️\s*Service\s*:\s*(.+?)\s*\n
            🌐\s*Country\s*:\s*(.+?)\s*\n
            ☎️\s*Number\s*:\s*([0-9⁕*]+)
        """,
        r"""
            📄\s*Reference\s*Code\s*:\s*([0-9]{3}[- ]?[0-9]{3})\s*
            .*?
            ⚙️\s*Service\s*:\s*(.+?)\s*\n
            🌐\s*Country\s*:\s*(.+?)\s*\n
            ☎️\s*Number\s*:\s*([0-9⁕*]+)
        """
    ]

    for p in patterns:
        m = re.search(p, text, re.VERBOSE | re.DOTALL)
        if m:
            otp, service, country, number = [m.group(i).strip() for i in range(1, 5)]
            return (
                f"<pre>{country} {service} {number}</pre>\n"
                f"<b>🗝️ OTP:</b> <code>{otp}</code>\n\n"
                f"<b><i>🚀 Activity Bot Successful</i></b>"
            )

    # ========================
    # FORMAT LAMA
    # ========================
    number = service = country = otp = None

    # Number support + dan mask
    m_number = re.search(r"(Number|☎️ Number|📞 Number)\s*[:：]\s*([\+0-9*•⁕]+)", text, re.IGNORECASE)
    if m_number:
        number = m_number.group(2).strip()

    # Service
    m_service = re.search(r"(Service|🛠 Service|⚙️ Service|🍏 Service)\s*[:：]\s*([A-Za-z0-9 ._\-]+)", text, re.IGNORECASE)
    if m_service:
        service = m_service.group(2).strip()

    # Country
    m_country = re.search(r"(Country|🌍 Country|🌎 Country)\s*[:：]\s*(.+?)(?=\n|$)", text, re.IGNORECASE)
    if m_country:
        country = m_country.group(2).strip()

    # OTP
    m_otp1 = re.search(r"(OTP Code|OTP|🔢 OTP|Your Main OTP)\s*[:：]\s*([0-9]{3,6}(?:[- ]?[0-9]{3,6})?)", text, re.IGNORECASE)
    m_otp2 = re.search(r"Your OTP\s*[:：]\s*([0-9]{3}[- ]?[0-9]{3})", text, re.IGNORECASE)
    m_otp3 = re.search(r"code[^0-9]*([0-9]{3}[- ]?[0-9]{3})", text, re.IGNORECASE)

    if m_otp1:
        otp = m_otp1.group(2)
    elif m_otp2:
        otp = m_otp2.group(1)
    elif m_otp3:
        otp = m_otp3.group(1)

    # Return — country opsional
    if number and service and otp:
        country = country or "Unknown"
        return (
            f"<pre>{country} {service} {number}</pre>\n"
            f"<b>🗝️ CODE:</b> <code>{otp}</code>\n\n"
            f"<b><i>🚀 Activity Bot Successful</i></b>"
        )

    return None
# =========================
# EVENT HANDLER UTAMA
# =========================
@client.on(events.NewMessage)
async def handler(event):
    global last_msg, last_read
    sources = [int(x) for x in load_json(SOURCE_FILE)]
    targets = [int(x) for x in load_json(TARGET_FILE)]

    chat_id = event.chat_id
    if chat_id not in sources:
        return

    now = time.time()
    if chat_id in last_read and now - last_read[chat_id] < COOLDOWN:
        return
    last_read[chat_id] = now
    last_msg = now

    text = event.message.message
    print(f"📩 Otp Baru Terdeteksi Berhasil Mengirim Ke Grup")

    hasil = parse_message(text)
    if not hasil:
        print(f"⚠️ Parser gagal")
        return

    keyboard = {"inline_keyboard": [[{"text": "Number File 🚀", "url": "https://t.me/+24OPZCxdFZEzNDQ1"}]]}

    for target in targets:
        try:
            bot_send(target, hasil, keyboard)
        except Exception as e:
            print(f"❌ ERROR kirim ke {target}:\n{e}")      
# =========================
# ANTI STUCK
# =========================
async def anti_stuck():
    global last_msg
    while True:
        if last_msg == 0:
            print("⚠️ Belum Ada Otp Masuk.")
        else:
            diff = int(time.time() - last_msg)
            if diff > 30:
                print(f"⛔ Tidak Ada Otp Mohon Cek Panel Anda!")
        await asyncio.sleep(10)

# =========================
# /START MENAMPILKAN SEMUA FITUR
# =========================
@client.on(events.NewMessage(pattern=r"^/start$"))
async def start_cmd(event):
    if event.chat_id != OWNER_CHAT_ID:
        return

    text = (
        "🤖 <b>Hai Owner!</b>\n\n"
        "Berikut fitur bot yang tersedia:\n\n"
        "📌 <b>Manage Source Chat:</b>\n"
        "• /addsource <i>chat_id</i> — Tambah source baru\n"
        "• /delsource <i>chat_id</i> — Hapus source\n"
        "• /listsource — List semua source\n\n"
        "📌 <b>Manage Target Chat:</b>\n"
        "• /addtarget <i>chat_id</i> — Tambah target baru\n"
        "• /deltarget <i>chat_id</i> — Hapus target\n"
        "• /listtarget — List semua target\n\n"
        "📌 <b>Lainnya:</b>\n"
        "• Bot otomatis forward OTP dari source ke semua target\n"
        "• Anti-stuck notification tiap 30 detik tanpa pesan baru\n"
    )

    keyboard = {
        "inline_keyboard": [
            [{"text": "List Source", "callback_data": "listsource"}],
            [{"text": "Add Source", "callback_data": "addsource_prompt"}],
            [{"text": "Del Source", "callback_data": "delsource_prompt"}],
            [{"text": "List Target", "callback_data": "listtarget"}],
            [{"text": "Add Target", "callback_data": "addtarget_prompt"}],
            [{"text": "Del Target", "callback_data": "deltarget_prompt"}],
        ]
    }

    bot_send(event.chat_id, text, keyboard)

# =========================
# SOURCE / TARGET MANAGEMENT
# =========================
# ADD / DELETE / LIST SOURCE
@client.on(events.NewMessage(pattern=r"^/addsource (-?\d+)$"))
async def add_source_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    cid = int(event.pattern_match.group(1))
    sources = load_json(SOURCE_FILE)
    if cid in sources:
        return bot_send(OWNER_CHAT_ID, "⚠️ ID sudah ada.")
    sources.append(cid)
    save_json(SOURCE_FILE, sources)
    bot_send(OWNER_CHAT_ID, f"✅ Source ditambahkan: <code>{cid}</code>")

@client.on(events.NewMessage(pattern=r"^/delsource (-?\d+)$"))
async def del_source_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    cid = int(event.pattern_match.group(1))
    sources = load_json(SOURCE_FILE)
    if cid not in sources:
        return bot_send(OWNER_CHAT_ID, "⚠️ ID tidak ada.")
    sources.remove(cid)
    save_json(SOURCE_FILE, sources)
    bot_send(OWNER_CHAT_ID, f"🗑 Source dihapus: <code>{cid}</code>")

@client.on(events.NewMessage(pattern=r"^/listsource$"))
async def list_source_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    sources = load_json(SOURCE_FILE)
    if not sources:
        return bot_send(OWNER_CHAT_ID, "⚠️ Belum ada SOURCE chat tersimpan.")
    text = "📄 <b>DAFTAR SOURCE CHAT:</b>\n\n"
    for cid in sources:
        try:
            entity = await client.get_entity(cid)
            name = getattr(entity, "title", None) or getattr(entity, "username", None) or "(Tidak diketahui)"
        except:
            name = "(Tidak bisa diakses)"
        text += f"• <code>{cid}</code> — <b>{name}</b>\n"
    bot_send(OWNER_CHAT_ID, text)

# ADD / DELETE / LIST TARGET
@client.on(events.NewMessage(pattern=r"^/addtarget (-?\d+)$"))
async def add_target_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    cid = int(event.pattern_match.group(1))
    targets = load_json(TARGET_FILE)
    if cid in targets:
        return bot_send(OWNER_CHAT_ID, "⚠️ ID target sudah ada.")
    targets.append(cid)
    save_json(TARGET_FILE, targets)
    bot_send(OWNER_CHAT_ID, f"✅ Target ditambahkan: <code>{cid}</code>")

@client.on(events.NewMessage(pattern=r"^/deltarget (-?\d+)$"))
async def del_target_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    cid = int(event.pattern_match.group(1))
    targets = load_json(TARGET_FILE)
    if cid not in targets:
        return bot_send(OWNER_CHAT_ID, "⚠️ ID target tidak ada.")
    targets.remove(cid)
    save_json(TARGET_FILE, targets)
    bot_send(OWNER_CHAT_ID, f"🗑 Target dihapus: <code>{cid}</code>")

@client.on(events.NewMessage(pattern=r"^/listtarget$"))
async def list_target_cmd(event):
    if event.chat_id != OWNER_CHAT_ID: return
    targets = load_json(TARGET_FILE)
    if not targets:
        return bot_send(OWNER_CHAT_ID, "⚠️ Belum ada TARGET chat tersimpan.")
    text = "📄 <b>DAFTAR TARGET CHAT:</b>\n\n"
    for cid in targets:
        try:
            entity = await client.get_entity(cid)
            name = getattr(entity, "title", None) or getattr(entity, "username", None) or "(Tidak diketahui)"
        except:
            name = "(Tidak bisa diakses)"
        text += f"• <code>{cid}</code> — <b>{name}</b>\n"
    bot_send(OWNER_CHAT_ID, text)

# =========================
# MAIN
# =========================
async def main():
    await client.start()
    sources = load_json(SOURCE_FILE)

    # JOIN semua grup sumber
    for cid in sources:
        try:
            await client(JoinChannelRequest(cid))
        except:
            pass

    me = await client.get_me()
    bot_send(CHAT_NOTIF_ID, f"🤖 Bot aktif.")

    await asyncio.gather(anti_stuck(), client.run_until_disconnected())

asyncio.run(main())