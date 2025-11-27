import os
import time
import random
import json
from instagrapi import Client
from instagrapi.exceptions import TwoFactorRequired, ChallengeRequired, ClientError

# -------- CONFIG (ENV) --------
IG_USERNAME = os.environ.get("gc_cid")  # Fixed environment variable name
IG_PASSWORD = os.environ.get("GC_CID_BOT")  # Fixed environment variable name
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "_x____asif")  # admin username
BOT_NAME = os.environ.get("BOT_NAME", "GC CID")                # shown in replies

# -------- FILES --------
SETTINGS_FILE = "ig_settings.json"   # instagrapi session
DATA_FILE = "bot_data.json"          # persistent bot data (abuse words, strikes, muted, spam counts)

# -------- DEFAULT DATA (will be saved to DATA_FILE on first run) --------
DEFAULT_DATA = {
    "abuse_words": [
        "bara", "madarchod", "madharchod", "madarch0d",
        "bsdk", "b s d k",
        "randi", "r@ndi",
        "chusa da", "chusada",
        "mc", "bc",
        "tor ma ka chudi", "ma ka chudi", "chudi",
        "bhenchod", "behnchod", "bhen ch0d",
        "gud"
    ],
    "strikes": {},
    "spam_counts": {},
    "muted": [],
    "last_text": {}
}

# -------- UTIL: load/save bot data --------
def load_data():
    # On Render, files are ephemeral, so we always return default data
    return DEFAULT_DATA.copy()

def save_data(data):
    # On Render, files don't persist, so we just print
    print("Data would be saved (but Render doesn't persist files):", data)
    pass

data = load_data()

ABUSE_WORDS = data.get("abuse_words", DEFAULT_DATA["abuse_words"])
STRIKES = data.get("strikes", {})
SPAM_COUNT = data.get("spam_counts", {})
MUTED = set(data.get("muted", []))
LAST_TEXT = data.get("last_text", {})

# -------- SESSION SAVE/LOAD --------
def save_settings(client):
    # On Render, sessions can't be saved persistently
    print("Session would be saved (but Render doesn't persist files)")
    pass

def load_settings(client):
    # On Render, no saved sessions exist
    return False

# -------- SPAM CHECK (repeat detection) --------
def is_spam_repeat(username, text):
    last = LAST_TEXT.get(username)
    if not last:
        LAST_TEXT[username] = {"text": text, "count": 1}
        return False

    if text == last["text"]:
        last["count"] += 1
        LAST_TEXT[username] = last
        if last["count"] >= 3:
            last["count"] = 0
            LAST_TEXT[username] = last
            return True
    else:
        LAST_TEXT[username] = {"text": text, "count": 1}
    return False

# -------- HELP --------
HELP_TEXT = (
    f"{BOT_NAME} — Admin Commands:\n"
    "/reset @username  — Clear warnings for a user\n"
    "/status @username — Show user's abuse & spam strikes\n"
    "/mute @username   — Bot will ignore this user\n"
    "/unmute @username — Unmute user\n"
    "/abuse add <word> — Add a new abuse word\n"
    "/abuse list       — Show all abuse words\n"
    "/spam list        — Show spam counts summary\n"
    "/help             — Show this help\n"
)

# -------- START INSTAGRAM CLIENT --------
if not IG_USERNAME or not IG_PASSWORD:
    print("ERROR: Set IG_USERNAME and IG_PASSWORD environment variables.")
    raise SystemExit(1)

cl = Client()

# Simplified login for Render - no session loading/saving
try:
    cl.login(IG_USERNAME, IG_PASSWORD)
    print("Logged in successfully to Instagram")
except TwoFactorRequired:
    raise SystemExit("2FA required. Please disable 2FA or use app password.")
except ChallengeRequired:
    raise SystemExit("Challenge required. Please approve login on Instagram app.")
except ClientError as e:
    raise SystemExit(f"Login failed: {e}")

print(f"{BOT_NAME} started. Admin: @{ADMIN_USERNAME}")

last_message_id = None
error_count = 0

# ------------- MAIN LOOP -------------
while True:
    try:
        threads = cl.direct_threads()
        for th in threads:
            if len(th.users) < 2:
                continue

            msg = th.messages[0]
            if msg.id == last_message_id:
                continue

            user_id = msg.user_id
            text = msg.text.lower() if msg.text else ""

            try:
                username = cl.user_info(user_id).username
            except Exception:
                username = f"user_{user_id}"

            print(f"@{username}: {text}")

            # ----- MUTED USERS -----
            if username in MUTED:
                last_message_id = msg.id
                continue

            # ----- ADMIN COMMANDS -----
            if username == ADMIN_USERNAME and text.startswith("/"):
                parts = text.split()
                cmd = parts[0].lower()

                # /reset @user
                if cmd == "/reset":
                    if len(parts) < 2:
                        cl.direct_send("❌ Usage: /reset @username", thread_id=th.id)
                    else:
                        target = parts[1].replace("@", "")
                        STRIKES[target] = 0
                        SPAM_COUNT[target] = 0
                        if target in MUTED:
                            MUTED.remove(target)
                        cl.direct_send(f"🔄 Reset complete for @{target}", thread_id=th.id)

                # /status @user
                elif cmd == "/status":
                    if len(parts) < 2:
                        cl.direct_send("❌ Usage: /status @username", thread_id=th.id)
                    else:
                        target = parts[1].replace("@", "")
                        abuse = STRIKES.get(target, 0)
                        spam = SPAM_COUNT.get(target, 0)
                        cl.direct_send(
                            f"📊 @{target}\nAbuse Strikes: {abuse}/3\nSpam Strikes: {spam}/3",
                            thread_id=th.id
                        )

                # /mute
                elif cmd == "/mute":
                    if len(parts) < 2:
                        cl.direct_send("❌ Usage: /mute @username", thread_id=th.id)
                    else:
                        user = parts[1].replace("@", "")
                        MUTED.add(user)
                        cl.direct_send(f"🔇 @{user} muted.", thread_id=th.id)

                # /unmute
                elif cmd == "/unmute":
                    if len(parts) < 2:
                        cl.direct_send("❌ Usage: /unmute @username", thread_id=th.id)
                    else:
                        user = parts[1].replace("@", "")
                        if user in MUTED:
                            MUTED.remove(user)
                            cl.direct_send(f"🔊 @{user} unmuted.", thread_id=th.id)
                        else:
                            cl.direct_send("User not muted.", thread_id=th.id)

                # /abuse add word
                elif cmd == "/abuse" and len(parts) >= 2:
                    sub = parts[1].lower()
                    if sub == "add":
                        if len(parts) < 3:
                            cl.direct_send("❌ Usage: /abuse add <word>", thread_id=th.id)
                        else:
                            new_word = " ".join(parts[2:])
                            ABUSE_WORDS.append(new_word)
                            cl.direct_send(f"Added: {new_word}", thread_id=th.id)

                    elif sub == "list":
                        cl.direct_send(", ".join(ABUSE_WORDS), thread_id=th.id)

                # /spam list
                elif cmd == "/spam" and len(parts) >= 2 and parts[1].lower() == "list":
                    if not SPAM_COUNT:
                        cl.direct_send("No spam records.", thread_id=th.id)
                    else:
                        msg_list = "\n".join([f"@{u}: {c}" for u, c in SPAM_COUNT.items()])
                        cl.direct_send(msg_list, thread_id=th.id)

                # /help
                elif cmd == "/help":
                    cl.direct_send(HELP_TEXT, thread_id=th.id)

                last_message_id = msg.id
                continue

            # ----- WELCOME MESSAGE -----
            time.sleep(random.randint(3, 5))
            welcome_msg = (
                "Welcome Back ❤️\n"
                "Sala Gf Offline Gala Gc Ta Asta Mon Jai ?\n"
                "Bokachoda Gf Er Gulam\n"
                f"Made By - @_x____asif\n— {BOT_NAME}"
            )
            try:
                cl.direct_send(welcome_msg, thread_id=th.id)
            except Exception as e:
                print("Welcome send failed:", e)

            # ----- ABUSE CHECK -----
            if any(bad in text for bad in ABUSE_WORDS):
                STRIKES[username] = STRIKES.get(username, 0) + 1
                count = STRIKES[username]
                cl.direct_send(
                    f"⚠️ Abuse Warning @{username}\nStrike: {count}/3",
                    thread_id=th.id
                )

            # ----- SPAM CHECK -----
            if is_spam_repeat(username, text):
                SPAM_COUNT[username] = SPAM_COUNT.get(username, 0) + 1
                sc = SPAM_COUNT[username]
                cl.direct_send(
                    f"⚠️ SPAM WARNING @{username}\nStrike: {sc}/3",
                    thread_id=th.id
                )

            last_message_id = msg.id

        time.sleep(2)
        error_count = 0  # Reset error count on successful iteration

    except Exception as e:
        print("ERROR:", e)
        error_count += 1
        
        # If too many errors, try to re-login
        if error_count > 5:
            print("Too many errors, attempting to re-login...")
            try:
                cl = Client()
                cl.login(IG_USERNAME, IG_PASSWORD)
                print("Re-login successful")
                error_count = 0
            except Exception as login_error:
                print("Re-login failed:", login_error)
        
        time.sleep(30)  # Wait longer on errors
