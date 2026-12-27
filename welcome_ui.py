"""Premium Telegram-native welcome UI and lightweight sticker-pack catalogue."""
from __future__ import annotations

import html
import logging
import os
from welcome_config import WELCOME_DEVELOPER_URL, WELCOME_SUPPORT_URL, WELCOME_LIBRARY_URL
from datetime import datetime, timezone
from urllib.parse import quote

import aiosqlite
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

logger = logging.getLogger("gulabo.welcome")

# Public links/media are configuration, never embedded in handler code.
DEVELOPER_URL = WELCOME_DEVELOPER_URL
SUPPORT_URL = WELCOME_SUPPORT_URL
LIBRARY_URL = WELCOME_LIBRARY_URL


def welcome_message(first_name: str | None) -> str:
    name = html.escape((first_name or "").strip() or "Sticker Lover")
    return (
        f"👋 <b>WELCOME, {name.upper()}!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<blockquote>➕ Add this bot to your groups to collect new sticker packs.\n\n"
        "🤝 Share the packs you love and help our library grow.\n\n"
        "✨ Every pack you share helps others find new stickers.</blockquote>\n\n"
        "<i>ᴅɪꜱᴄᴏᴠᴇʀ · ᴄᴏʟʟᴇᴄᴛ · ꜱʜᴀʀᴇ</i>"
    )


def main_menu(bot_username: str, admin_access: bool = False, public_links: dict | None = None) -> InlineKeyboardMarkup:
    """Consistent, fully wired private-chat home menu."""
    links = public_links or {}
    rows = [
        [InlineKeyboardButton("➕ Add to your chat", url=f"https://t.me/{bot_username}?startgroup=true")],
        [InlineKeyboardButton("🌹 About me", callback_data="about_me"),
         InlineKeyboardButton("📖 Help & commands", callback_data="help")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="settings"),
         InlineKeyboardButton("💬 Support", callback_data="support")],
        [InlineKeyboardButton("📢 Updates", url=links["updates_url"]) if links.get("updates_url") else InlineKeyboardButton("📢 Updates", callback_data="updates"),
         InlineKeyboardButton("🗣 Discussion", url=links["discussion_url"]) if links.get("discussion_url") else InlineKeyboardButton("🗣 Discussion", callback_data="discussion")],
        [InlineKeyboardButton("✨ Bot Features", callback_data="ui:features"),
         InlineKeyboardButton("📚 Sticker Library", url=LIBRARY_URL) if LIBRARY_URL else InlineKeyboardButton("📚 Sticker Library", callback_data="ui:library")],
    ]
    if DEVELOPER_URL:
        rows.append([InlineKeyboardButton("👨‍💻 Developer", url=DEVELOPER_URL)])
    if admin_access:
        rows.append([InlineKeyboardButton("👑 Admin Panel", callback_data="owner:home")])
    return InlineKeyboardMarkup(rows)


def features_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎨 Sticker Pack Collection", callback_data="ui:collection")],
        [InlineKeyboardButton("👥 Group Sticker Collection", callback_data="ui:group_collection")],
        [InlineKeyboardButton("🔎 Search Sticker Packs", callback_data="ui:search")],
        [InlineKeyboardButton("🔥 Trending Stickers", callback_data="ui:trending"),
         InlineKeyboardButton("🆕 Recently Added Packs", callback_data="ui:recent")],
        [InlineKeyboardButton("📖 Help & Instructions", callback_data="ui:help")],
        [InlineKeyboardButton("🏠 Back to Home", callback_data="ui:home")],
    ])


async def _ensure_schema(db):
    await db.execute("""
        CREATE TABLE IF NOT EXISTS sticker_pack_catalog (
            set_name TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            added_by INTEGER,
            source_chat_id INTEGER,
            use_count INTEGER NOT NULL DEFAULT 1,
            added_at TEXT NOT NULL DEFAULT (datetime('now')),
            last_used_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await db.execute("CREATE INDEX IF NOT EXISTS idx_sticker_catalog_usage ON sticker_pack_catalog(use_count DESC)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_sticker_catalog_recent ON sticker_pack_catalog(added_at DESC)")


async def track_sticker(db_path: str, message) -> None:
    sticker = getattr(message, "sticker", None)
    set_name = getattr(sticker, "set_name", None) if sticker else None
    if not set_name:
        return
    title = set_name.replace("_", " ").strip() or set_name
    async with aiosqlite.connect(db_path) as db:
        await _ensure_schema(db)
        await db.execute("""
            INSERT INTO sticker_pack_catalog(set_name,title,added_by,source_chat_id)
            VALUES(?,?,?,?)
            ON CONFLICT(set_name) DO UPDATE SET
              use_count=sticker_pack_catalog.use_count+1,
              last_used_at=datetime('now')
        """, (set_name, title, getattr(getattr(message, "from_user", None), "id", None),
              getattr(getattr(message, "chat", None), "id", None)))
        await db.commit()


async def _pack_rows(db_path: str, order: str, user_id: int | None = None, limit: int = 10):
    allowed = {"popular": "use_count DESC, last_used_at DESC",
               "recent": "added_at DESC, last_used_at DESC"}
    order_sql = allowed.get(order, allowed["popular"])
    async with aiosqlite.connect(db_path) as db:
        await _ensure_schema(db)
        if user_id is None:
            cur = await db.execute(
                f"SELECT set_name,title,use_count,added_at FROM sticker_pack_catalog ORDER BY {order_sql} LIMIT ?",
                (limit,))
        else:
            cur = await db.execute(
                f"SELECT set_name,title,use_count,added_at FROM sticker_pack_catalog WHERE added_by=? ORDER BY {order_sql} LIMIT ?",
                (user_id, limit))
        return await cur.fetchall()


def _pack_text(rows, heading: str, empty: str) -> str:
    if not rows:
        return f"📚 <b>{heading}</b>\n\n{empty}\n\nSend stickers in a group or private chat and their public pack will be indexed automatically."
    lines = []
    for index, (set_name, title, count, added_at) in enumerate(rows, 1):
        safe_title = html.escape(title or set_name)
        link = f"https://t.me/addstickers/{quote(set_name)}"
        lines.append(f"{index}. <a href=\"{link}\">{safe_title}</a> · {count} shares")
    return f"📚 <b>{heading}</b>\n\n" + "\n".join(lines)


async def _show_packs(app, cq, db_path: str, mode: str):
    if mode == "collection":
        rows = await _pack_rows(db_path, "popular")
        heading, empty = "Sticker Pack Collection", "The shared sticker library is waiting for its first pack."
    elif mode == "group_collection":
        rows = await _pack_rows(db_path, "popular", cq.from_user.id if cq.from_user else None)
        heading, empty = "Your Group Contributions", "No sticker packs from your account have been indexed yet."
    elif mode == "trending":
        rows = await _pack_rows(db_path, "popular")
        heading, empty = "Trending Sticker Packs", "No trending packs yet."
    else:
        rows = await _pack_rows(db_path, "recent")
        heading, empty = "Recently Added Packs", "No packs have been indexed yet."
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔎 Search Packs", callback_data="ui:search")],
        [InlineKeyboardButton("⬅️ Bot Features", callback_data="ui:features")],
        [InlineKeyboardButton("🏠 Home", callback_data="ui:home")],
    ])
    await app.edit_message_text(cq.message.chat.id, cq.message.id,
        _pack_text(rows, heading, empty), reply_markup=markup,
        disable_web_page_preview=True, parse_mode="html")


async def back_to_home(app, cq: CallbackQuery, bot_username: str, is_admin: bool = False, public_links: dict | None = None):
    await app.edit_message_text(cq.message.chat.id, cq.message.id,
        welcome_message(cq.from_user.first_name if cq.from_user else None),
        reply_markup=main_menu(bot_username, is_admin, public_links), parse_mode="html")


async def button_callback(app, cq: CallbackQuery, db_path: str, bot_username: str, is_admin: bool = False, public_links: dict | None = None) -> bool:
    data = cq.data or ""
    if not data.startswith("ui:"):
        return False
    try:
        action = data.split(":", 1)[1]
        await cq.answer()
        if action == "home":
            await back_to_home(app, cq, bot_username, is_admin, public_links)
        elif action == "features":
            await app.edit_message_text(cq.message.chat.id, cq.message.id,
                "✨ <b>BOT FEATURES</b>\n\nExplore sticker packs collected from messages shared with Gulabo.",
                reply_markup=features_menu(), parse_mode="html")
        elif action in {"collection", "group_collection", "trending", "recent"}:
            await _show_packs(app, cq, db_path, action)
        elif action == "search":
            await app.edit_message_text(cq.message.chat.id, cq.message.id,
                "🔎 <b>SEARCH STICKER PACKS</b>\n\nSend <code>/stickersearch keyword</code> in this chat.\nExample: <code>/stickersearch anime</code>",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Bot Features", callback_data="ui:features")]]),
                parse_mode="html")
        elif action == "help":
            await app.edit_message_text(cq.message.chat.id, cq.message.id,
                "📖 <b>HOW THE STICKER LIBRARY WORKS</b>\n\n"
                "• Share a sticker from a public sticker pack in a group or private chat with Gulabo.\n"
                "• Gulabo indexes the pack name and counts shares.\n"
                "• Open Collection, Trending or Recently Added to browse links.\n"
                "• Use <code>/stickersearch keyword</code> to search indexed pack names.\n\n"
                "Only sticker-pack metadata is indexed; sticker images and private message text are not copied into this catalogue.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Bot Features", callback_data="ui:features")]]),
                parse_mode="html")
        elif action == "developer":
            target = DEVELOPER_URL or (f"tg://user?id={os.getenv('OWNER_ID','').strip()}" if os.getenv("OWNER_ID","").strip().isdigit() else "")
            text = "👨‍💻 <b>Developer</b>\n\nOpen the developer contact below." if target else "👨‍💻 <b>Developer</b>\n\nDeveloper contact has not been configured yet."
            buttons = [[InlineKeyboardButton("Open Developer", url=target)]] if target else []
            buttons.append([InlineKeyboardButton("🏠 Home", callback_data="ui:home")])
            await app.edit_message_text(cq.message.chat.id, cq.message.id, text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="html")
        elif action == "support":
            target = SUPPORT_URL
            text = "💬 <b>Support Channel</b>\n\nUse the link below to open the support channel." if target else "💬 <b>Support</b>\n\nSupport channel has not been configured yet. Use /help for bot instructions."
            buttons = [[InlineKeyboardButton("Open Support", url=target)]] if target else []
            buttons.append([InlineKeyboardButton("🏠 Home", callback_data="ui:home")])
            await app.edit_message_text(cq.message.chat.id, cq.message.id, text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="html")
        elif action == "library":
            if LIBRARY_URL:
                await app.edit_message_text(cq.message.chat.id, cq.message.id,
                    "📚 <b>Sticker Library</b>\n\nOpen the library below.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Open Library", url=LIBRARY_URL)],
                        [InlineKeyboardButton("✨ Bot Features", callback_data="ui:features")]]), parse_mode="html")
            else:
                await _show_packs(app, cq, db_path, "collection")
        else:
            await app.edit_message_text(cq.message.chat.id, cq.message.id,
                "That menu option is no longer available. Please return to Home.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Home", callback_data="ui:home")]]))
        return True
    except Exception:
        logger.exception("Welcome UI callback failed: %s", data)
        try:
            await cq.answer("Could not open that menu. Please try again.", show_alert=True)
        except Exception:
            pass
        return True


async def search_packs(db_path: str, query: str):
    term = f"%{query.strip()}%"
    async with aiosqlite.connect(db_path) as db:
        await _ensure_schema(db)
        cur = await db.execute(
            "SELECT set_name,title,use_count FROM sticker_pack_catalog WHERE title LIKE ? OR set_name LIKE ? ORDER BY use_count DESC LIMIT 10",
            (term, term))
        return await cur.fetchall()
