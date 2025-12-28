# ===============================
# TELEGRAM BOT WITH SESSION LOGIN
# ===============================

import os, json, time, random, uuid, re, signal, subprocess, threading, asyncio
from typing import Dict, List
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters
)
from instagrapi import Client
from instagrapi.exceptions import LoginRequired
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
OWNER_TG_ID = int(os.getenv("OWNER_TG_ID"))

AUTHORIZED_FILE = "authorized_users.json"
USERS_DIR = "sessions"
os.makedirs(USERS_DIR, exist_ok=True)

# ---------------- GLOBALS ----------------
authorized_users = []
users_data: Dict[int, Dict] = {}

USERNAME, PASSWORD, SESSION_ID = range(3)

# ---------------- HELPERS ----------------
def load_authorized():
    global authorized_users
    if os.path.exists(AUTHORIZED_FILE):
        authorized_users = json.load(open(AUTHORIZED_FILE))
    if not any(u["id"] == OWNER_TG_ID for u in authorized_users):
        authorized_users.append({"id": OWNER_TG_ID, "username": "owner"})

def save_authorized():
    json.dump(authorized_users, open(AUTHORIZED_FILE, "w"))

def is_authorized(uid: int):
    return any(u["id"] == uid for u in authorized_users)

def save_user_data(uid: int, data: Dict):
    json.dump(data, open(f"user_{uid}.json", "w"))

def load_users():
    global users_data
    for f in os.listdir("."):
        if f.startswith("user_") and f.endswith(".json"):
            uid = int(f[5:-5])
            users_data[uid] = json.load(open(f))

# -------- SESSIONID HELPERS --------
def storage_state_from_sessionid(sessionid: str):
    return {
        "cookies": [{
            "name": "sessionid",
            "value": sessionid,
            "domain": ".instagram.com",
            "path": "/",
            "expires": int(time.time()) + 365*24*3600,
            "httpOnly": True,
            "secure": True,
            "sameSite": "Lax"
        }],
        "origins": [{"origin": "https://www.instagram.com", "localStorage": []}]
    }

def instagrapi_login_by_sessionid(sessionid: str):
    cl = Client()
    cl.login_by_sessionid(sessionid)
    return cl

# ---------------- COMMANDS ----------------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⚡ Spyther IG Bot Started\nUse /help")

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/login – Username + password\n"
        "/login_session – Login via sessionid 🆔\n"
        "/viewmyac – View accounts\n"
        "/setig <no>\n"
        "/attack – Start task\n"
        "/stop – Stop tasks"
    )

# -------- PASSWORD LOGIN --------
async def login_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id):
        return ConversationHandler.END
    await update.message.reply_text("Enter Instagram username:")
    return USERNAME

async def get_username(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["ig_username"] = update.message.text.strip()
    await update.message.reply_text("Enter password:")
    return PASSWORD

async def get_password(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    username = ctx.user_data["ig_username"]
    password = update.message.text.strip()

    cl = Client()
    cl.login(username, password)
    cl.dump_settings(f"{USERS_DIR}/{uid}_{username}_session.json")

    state = cl.get_settings()
    data = users_data.get(uid, {"accounts": [], "default": None})
    data["accounts"].append({
        "ig_username": username,
        "password": password,
        "storage_state": state
    })
    data["default"] = len(data["accounts"]) - 1
    users_data[uid] = data
    save_user_data(uid, data)

    await update.message.reply_text("✅ Login successful")
    return ConversationHandler.END

# -------- SESSIONID LOGIN --------
async def login_session_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id):
        return ConversationHandler.END
    await update.message.reply_text("Send Instagram sessionid 🆔:")
    return SESSION_ID

async def get_sessionid(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    sessionid = update.message.text.strip()

    try:
        cl = instagrapi_login_by_sessionid(sessionid)
        me = cl.account_info()
        username = me.username

        state = storage_state_from_sessionid(sessionid)
        state_file = f"{USERS_DIR}/{uid}_{username}_state.json"
        json.dump(state, open(state_file, "w"))

        data = users_data.get(uid, {"accounts": [], "default": None})
        data["accounts"].append({
            "ig_username": username,
            "password": None,
            "storage_state": state,
            "sessionid": sessionid
        })
        data["default"] = len(data["accounts"]) - 1
        users_data[uid] = data
        save_user_data(uid, data)

        await update.message.reply_text(f"✅ Logged in via sessionid\n👤 {username}")

    except Exception as e:
        await update.message.reply_text(f"❌ Invalid sessionid\n{e}")

    return ConversationHandler.END

# ---------------- MAIN ----------------
def main():
    load_authorized()
    load_users()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))

    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler("login", login_start)],
        states={
            USERNAME: [MessageHandler(filters.TEXT, get_username)],
            PASSWORD: [MessageHandler(filters.TEXT, get_password)],
        },
        fallbacks=[]
    ))

    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler("login_session", login_session_start)],
        states={
            SESSION_ID: [MessageHandler(filters.TEXT, get_sessionid)]
        },
        fallbacks=[]
    ))

    print("🚀 Bot running with session login enabled")
    app.run_polling()

if __name__ == "__main__":
    main()