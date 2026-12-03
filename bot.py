#!/usr/bin/env python3
"""@NAI_AccessBot - issues 5-minute signed access codes for the FF bots.

Stateless by design: the code carries its own proof, so there is no database
and nothing to keep in sync.

    NAI-<tgid base36>-<expiry base36>-<sig8>
    sig = HMAC-SHA256(SECRET, "<tgid36>.<exp36>").hexdigest()[:8].upper()

fb/access.py verify_signed() checks exactly this offline, then welds the code
to the phone that typed it. TTL is 5 minutes, per the owner's rule.
"""
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN_6") or os.environ.get("BOT_TOKEN") or ""
SECRET = os.environ.get("NAI_SIGN_SECRET", "NAI-access-2026-q7Lm4xZ9pT2vRb6n").encode()
OWNER_ID = int(os.environ.get("NAI_OWNER_TG_ID", "8012564523"))
TTL_MIN = int(os.environ.get("NAI_CODE_TTL_MINUTES", "5"))
API = "https://api.telegram.org/bot" + TOKEN

HELP = (
    "🛠 <b>NAI ACCESS SYSTEM</b>\n"
    "━━━━━━━━━━━━━━━━━━\n\n"
    "🔑 /code — নতুন Access Code নাও\n"
    "📊 /status — কোডের মেয়াদ দেখো\n"
    "ℹ️ /help — এই মেসেজ\n\n"
    "⏳ প্রতিটি কোড <b>{ttl} মিনিট</b> সক্রিয় থাকে,\n"
    "📱 আর প্রথম যে ফোনে ব্যবহার হবে সেটাতেই লক হয়ে যায়।\n\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "💠 <b>Powered by NAI Access System</b>\n"
    "Developed by <b>Selim SB</b>"
)

FOOTER = (
    "━━━━━━━━━━━━━━━━━━\n\n"
    "💠 <b>Powered by NAI Access System</b>\n"
    "Developed by <b>Selim SB</b>"
)


def esc(t: str) -> str:
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def display_name(user: dict) -> str:
    """The requester's own Telegram name, wrapped in the house ornaments."""
    raw = (user.get("first_name") or "").strip()
    if not raw:
        raw = (user.get("username") or "Guest").strip()
    return f"𖣘 亗 <b>{esc(raw)}</b> 亗 𖣘"


def code_card(name: str, code: str, ttl_min: int) -> str:
    return (
        "✅ <b>ACCESS VERIFIED SUCCESSFULLY</b>\n\n"
        f"{name}\n\n"
        "🎉 অভিনন্দন! তোমার Access Code সফলভাবে জেনারেট হয়েছে।\n\n"
        "🔐 <b>YOUR ACCESS CODE</b>\n\n"
        f"<code>{code}</code>\n\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "📲 <b>HOW TO ACTIVATE</b>\n\n"
        "1. Termux ওপেন করো।\n"
        "2. যেখানে Access Code চাওয়া হচ্ছে, সেখানে কোডটি Paste করো।\n"
        "3. Activation সম্পন্ন হওয়া পর্যন্ত অপেক্ষা করো।\n\n"
        "⚠️ <b>IMPORTANT SECURITY NOTICE</b>\n\n"
        f"⏳ Validity: মাত্র <b>{ttl_min} মিনিট</b>।\n"
        "📱 Device Lock: প্রথম যে ফোনে কোডটি ব্যবহার করা হবে, সেটির সাথেই লক হয়ে যাবে।\n"
        "🌐 Network Security: অন্য ফোন বা অননুমোদিত নেটওয়ার্কে এই কোড কাজ করবে না।\n"
        "🔒 Security: তোমার Access Code অন্য কারো সাথে শেয়ার করো না।\n\n"
        + FOOTER
    )


def status_card(ttl_min: int) -> str:
    return (
        "📊 <b>ACCESS STATUS</b>\n\n"
        f"⏳ প্রতিটি কোড <b>{ttl_min} মিনিট</b> সক্রিয় থাকে।\n"
        "📱 কোডটি প্রথম যে ফোনে ব্যবহার হবে, সেটাতেই লক হয়ে যায়।\n\n"
        "নতুন কোড দরকার হলে /code পাঠাও।\n\n"
        + FOOTER
    )


def b36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    if n == 0:
        return "0"
    out = []
    while n:
        n, r = divmod(n, 36)
        out.append(digits[r])
    return "".join(reversed(out))


def make_code(tg_id: int, ttl_min: int = TTL_MIN) -> tuple[str, int]:
    tg36 = b36(tg_id)
    exp = int(time.time()) + ttl_min * 60
    exp36 = b36(exp)
    sig = hmac.new(SECRET, f"{tg36}.{exp36}".encode(), hashlib.sha256).hexdigest()[:8].upper()
    return f"NAI-{tg36}-{exp36}-{sig}", exp


def api(method: str, payload: dict | None = None, timeout: int = 30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{API}/{method}", data=data,
        headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"ok": False, "description": e.read().decode()[:200], "status": e.code}
    except Exception as e:
        return {"ok": False, "description": type(e).__name__}


def send(chat_id: int, text: str, extra: dict | None = None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if extra:
        payload.update(extra)
    r = api("sendMessage", payload)
    if not r.get("ok"):  # never lose a code to a formatting error
        payload.pop("parse_mode", None)
        payload["text"] = text.replace("<b>", "").replace("</b>", "").replace("<code>", "").replace("</code>", "")
        api("sendMessage", payload)


def handle(update: dict):
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return
    chat_id = msg["chat"]["id"]
    uid = msg.get("from", {}).get("id")
    text = (msg.get("text") or "").strip()
    cmd = text.split()[0].split("@")[0].lower() if text.startswith("/") else ""

    if cmd in ("/start", "/code"):
        code, exp = make_code(uid)
        left = max(0, exp - int(time.time()))
        who = display_name(msg.get("from", {}))
        send(chat_id, code_card(who, code, TTL_MIN))
        print(f"[code] tg={uid} exp_in={left}s", flush=True)
        return

    if cmd == "/status":
        send(chat_id, status_card(TTL_MIN))
        return

    if cmd in ("/help", ""):
        send(chat_id, HELP.format(ttl=TTL_MIN))
        return

    if cmd == "/admin":
        if uid != OWNER_ID:
            send(chat_id, "This command is for the owner only.")
            return
        send(chat_id, f"<b>Admin</b>\nTTL: {TTL_MIN} min\nBot: stateless (HMAC codes)\n"
                      f"Owner TG: <code>{OWNER_ID}</code>")
        return

    send(chat_id, "❓ অজানা কমান্ড। /help পাঠাও।")


def main():
    if not TOKEN:
        print("no token: set TELEGRAM_BOT_TOKEN_6", flush=True)
        return 2
    me = api("getMe")
    if not me.get("ok"):
        print("getMe failed:", me.get("description"), flush=True)
        return 1
    print(f"running as @{me['result'].get('username')}", flush=True)
    api("deleteWebhook", {"drop_pending_updates": False})
    offset = None
    idle = 0
    while True:
        r = api("getUpdates", {"timeout": 25, "offset": offset,
                               "allowed_updates": ["message"]}, timeout=40)
        if not r.get("ok"):
            idle += 1
            print("poll error:", r.get("description"), flush=True)
            time.sleep(min(30, 2 * idle))
            continue
        idle = 0
        for u in r.get("result", []):
            offset = u["update_id"] + 1
            try:
                handle(u)
            except Exception as e:
                print("handler error:", type(e).__name__, e, flush=True)


if __name__ == "__main__":
    sys.exit(main() or 0)
