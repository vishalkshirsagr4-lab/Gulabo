"""Additive Gulabo community controls. Loaded by gulabo.py; all changes are SQLite migrations."""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import aiosqlite
from pyrogram import enums, filters
from pyrogram.types import ChatPermissions, ChatPrivileges, InlineKeyboardButton, InlineKeyboardMarkup

EXT_COMMANDS = [
    "settings", "panel", "tban", "dban", "tmute", "dmute", "warnlimit", "warnaction",
    "warnhistory", "warns", "dwarn", "addblacklist", "rmblacklist", "unblacklist",
    "blocklist", "blacklistaction", "note", "get", "notes", "clear", "removeallfilters",
    "approve", "unapprove", "approved", "report", "reports", "reportdone",
    "admins", "adminlist", "promote", "demote", "exportsettings", "importsettings",
    "rules", "setrules", "dlrules", "setslowmode", "id", "info", "pin", "unpin",
    "disable", "enable", "disabled", "logcategories", "logcategory", "setlog",
]


def register_handlers(app, g):
    """Register extension handlers using the base module's shared client and helpers."""
    async def admin_only(msg):
        allowed = bool(msg.from_user and g["is_owner"](msg.from_user.id))
        if msg.from_user and not allowed:
            allowed = await g["is_admin"](msg.chat.id, msg.from_user.id)
        if not allowed:
            await msg.reply("This control is available to group administrators or the configured bot owner.")
            return False
        return True

    async def extension_db():
        return aiosqlite.connect(g["DB_PATH"])

    async def audit(chat_id, category, text):
        try:
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                async with db.execute(
                    "SELECT enabled FROM group_log_settings WHERE chat_id=? AND category=?",
                    (chat_id, category),
                ) as cur:
                    row = await cur.fetchone()
                async with db.execute("SELECT audit_log_chat_id FROM groups WHERE chat_id=?", (chat_id,)) as cur:
                    dest = await cur.fetchone()
            if row and row[0] and dest and dest[0]:
                await app.send_message(dest[0], f"🧾 **{category.title()}**\n{text}")
        except Exception as exc:
            print(f"Audit log delivery failed for {chat_id}/{category}: {exc}")

    async def is_approved(chat_id, user_id):
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            async with db.execute(
                "SELECT 1 FROM group_approvals WHERE chat_id=? AND user_id=?", (chat_id, user_id)
            ) as cur:
                return await cur.fetchone() is not None

    async def disabled_command(msg):
        text = msg.text or msg.caption or ""
        match = re.match(r"^\s*/([A-Za-z0-9_]+)(?:@[A-Za-z0-9_]+)?", text)
        if not match or not msg.from_user or msg.from_user.is_bot:
            return False
        command = match.group(1).casefold()
        if command in {"enable", "disable", "disabled", "panel", "settings", "help", "start"}:
            return False
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            async with db.execute(
                "SELECT 1 FROM group_disabled_commands WHERE chat_id=? AND command=?",
                (msg.chat.id, command),
            ) as cur:
                is_disabled = await cur.fetchone() is not None
        if is_disabled and not await g["is_admin"](msg.chat.id, msg.from_user.id):
            try:
                await msg.delete()
            except Exception:
                pass
            await msg.reply(f"The /{command} command is disabled in this group.")
            return True
        return False

    # Expose narrow helper hooks to the base security pipeline.
    g["is_group_approved"] = is_approved
    g["is_group_command_disabled"] = disabled_command
    g["audit_group_event"] = audit

    async def init_extra_db(db_path):
        async with aiosqlite.connect(db_path) as db:
            cols = {r[1] for r in await (await db.execute("PRAGMA table_info(groups)")).fetchall()}
            additions = {
                "warning_limit": "INTEGER DEFAULT 3",
                "warning_action": "TEXT DEFAULT 'ban'",
                "joinhider_enabled": "INTEGER DEFAULT 0",
                "blocklist_action": "TEXT DEFAULT 'delete'",
                "audit_log_chat_id": "INTEGER",
            }
            for name, definition in additions.items():
                if name not in cols:
                    await db.execute(f"ALTER TABLE groups ADD COLUMN {name} {definition}")
            await db.executescript("""
                CREATE TABLE IF NOT EXISTS group_warning_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
                    actor_id INTEGER NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'manual', created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_warning_events_chat_user ON group_warning_events(chat_id,user_id,id);
                CREATE TABLE IF NOT EXISTS group_blocklist (
                    chat_id INTEGER NOT NULL, phrase TEXT NOT NULL COLLATE NOCASE,
                    added_by INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY(chat_id,phrase)
                );
                CREATE TABLE IF NOT EXISTS group_notes (
                    chat_id INTEGER NOT NULL, name TEXT NOT NULL COLLATE NOCASE,
                    body TEXT NOT NULL DEFAULT '', media_type TEXT, file_id TEXT,
                    saved_by INTEGER NOT NULL, updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY(chat_id,name)
                );
                CREATE TABLE IF NOT EXISTS group_approvals (
                    chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, approved_by INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY(chat_id,user_id)
                );
                CREATE TABLE IF NOT EXISTS group_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
                    reporter_id INTEGER NOT NULL, target_user_id INTEGER, message_id INTEGER,
                    details TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')), resolved_by INTEGER
                );
                CREATE INDEX IF NOT EXISTS idx_group_reports_open ON group_reports(chat_id,status,id);
                CREATE TABLE IF NOT EXISTS group_disabled_commands (
                    chat_id INTEGER NOT NULL, command TEXT NOT NULL,
                    set_by INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY(chat_id,command)
                );
                CREATE TABLE IF NOT EXISTS group_log_settings (
                    chat_id INTEGER NOT NULL, category TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(chat_id,category)
                );
            """)
            await db.commit()

    g["init_extra_db"] = init_extra_db

    async def targets(msg, need_duration=False):
        args = list(msg.command[1:])
        if msg.reply_to_message and msg.reply_to_message.from_user:
            target = msg.reply_to_message.from_user.id
        elif args and (args[0].isdigit() or args[0].startswith("@")):
            target = await g["moderation_target_id"](msg)
            if not target:
                return None, None, ""
            args.pop(0)
        else:
            return None, None, ""
        duration = None
        if args and re.fullmatch(r"\d+[smhd]", args[0].casefold()):
            try:
                duration = g["parse_duration"](args.pop(0))
            except ValueError:
                return target, None, ""
        elif need_duration:
            return target, None, " ".join(args)
        return target, duration, " ".join(args).strip()

    async def target_is_protected(msg, user_id):
        if user_id == msg.from_user.id:
            await msg.reply("You cannot apply this action to yourself.")
            return True
        if user_id == g["BOT_USER_ID"]:
            await msg.reply("I cannot apply this action to myself.")
            return True
        if await g["is_admin"](msg.chat.id, user_id):
            await msg.reply("This action cannot target a group administrator or owner.")
            return True
        return False

    async def action_error(msg, exc):
        await g["moderation_failure"](msg, exc)

    @app.on_message(filters.command("tban") & filters.group, group=2)
    async def cmd_tban(_, msg):
        if not await admin_only(msg):
            return
        user_id, seconds, reason = await targets(msg, need_duration=True)
        if not user_id or not seconds:
            return await msg.reply("Usage: reply with `/tban 2h [reason]`, use `/tban @username 2h [reason]`, or use `/tban <user_id> 2h [reason]` (1m–30d).")
        if await target_is_protected(msg, user_id):
            return
        try:
            until = datetime.fromtimestamp(time.time() + seconds, timezone.utc)
            await g["restrict_group_member"](msg.chat.id, user_id, until_date=until)
            await msg.reply(f"⏳ Member `{user_id}` is temporarily restricted from posting for {seconds // 60} minutes." + (f"\nReason: {reason}" if reason else ""))
            await audit(msg.chat.id, "moderation", f"Temporary posting restriction: `{user_id}`; by `{msg.from_user.id}`; reason: {reason or 'not provided'}")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("dban") & filters.group, group=2)
    async def cmd_dban(_, msg):
        if not await admin_only(msg):
            return
        user_id, _, reason = await targets(msg)
        if not user_id:
            return await msg.reply("Reply to a user's message with `/dban [reason]`, use `/dban @username [reason]`, or use `/dban <user_id> [reason]`.")
        if await target_is_protected(msg, user_id):
            return
        if msg.reply_to_message:
            try:
                await app.delete_messages(msg.chat.id, [msg.reply_to_message.id], revoke=True)
            except Exception as exc:
                return await action_error(msg, exc)
        try:
            await g["restrict_group_member"](msg.chat.id, user_id)
            detail = "Replied message deleted; " if msg.reply_to_message else ""
            await msg.reply(f"🚫 {detail}member `{user_id}` is restricted from sending messages." + (f"\nReason: {reason}" if reason else ""))
            await audit(msg.chat.id, "moderation", f"Delete-and-restrict: `{user_id}`; by `{msg.from_user.id}`; reason: {reason or 'not provided'}")
        except Exception as exc:
            await action_error(msg, exc)

    async def timed_mute(msg, command):
        if not await admin_only(msg):
            return
        user_id, seconds, reason = await targets(msg, need_duration=True)
        if not user_id or not seconds:
            return await msg.reply(f"Usage: reply with `/{command} 30m [reason]`, use `/{command} @username 30m [reason]`, or use `/{command} <user_id> 30m [reason]` (1m–30d).")
        if await target_is_protected(msg, user_id):
            return
        if command == "dmute" and msg.reply_to_message:
            try:
                await app.delete_messages(msg.chat.id, [msg.reply_to_message.id], revoke=True)
            except Exception as exc:
                return await action_error(msg, exc)
        try:
            until = int(time.time()) + seconds
            await app.restrict_chat_member(
                msg.chat.id, user_id,
                ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                                can_send_other_messages=False, can_add_web_page_previews=False),
                until_date=until,
            )
            await msg.reply(f"🔇 User `{user_id}` muted for {seconds // 60} minutes." + (" Replied message removed." if command == "dmute" and msg.reply_to_message else "") + (f"\nReason: {reason}" if reason else ""))
            await audit(msg.chat.id, "moderation", f"Timed mute: `{user_id}`; by `{msg.from_user.id}`; reason: {reason or 'not provided'}")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("tmute") & filters.group, group=2)
    async def cmd_tmute(_, msg):
        await timed_mute(msg, "tmute")

    @app.on_message(filters.command("dmute") & filters.group, group=2)
    async def cmd_dmute(_, msg):
        await timed_mute(msg, "dmute")

    @app.on_message(filters.command("warnlimit") & filters.group, group=2)
    async def cmd_warnlimit(_, msg):
        if not await admin_only(msg):
            return
        try:
            limit = int(msg.command[1])
            if not 1 <= limit <= 20:
                raise ValueError
        except (IndexError, ValueError):
            settings = await g["group_settings"](msg.chat.id)
            return await msg.reply(f"Current warning threshold: {settings['warning_limit']}. Use `/warnlimit 1-20`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET warning_limit=? WHERE chat_id=?", (limit, msg.chat.id))
            await db.commit()
        await msg.reply(f"✅ Automatic warning threshold set to **{limit}**.")
        await audit(msg.chat.id, "settings", f"Warning threshold changed to {limit} by `{msg.from_user.id}`")

    @app.on_message(filters.command("warnaction") & filters.group, group=2)
    async def cmd_warnaction(_, msg):
        if not await admin_only(msg):
            return
        action = msg.command[1].casefold() if len(msg.command) > 1 else ""
        if action not in {"ban", "kick", "mute", "none"}:
            settings = await g["group_settings"](msg.chat.id)
            return await msg.reply(f"Current action: `{settings['warning_action']}`. Use `/warnaction ban|kick|mute|none`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET warning_action=? WHERE chat_id=?", (action, msg.chat.id))
            await db.commit()
        await msg.reply(f"✅ Automatic warning action set to **{action.upper()}**.")
        await audit(msg.chat.id, "settings", f"Warning action changed to {action} by `{msg.from_user.id}`")

    @app.on_message(filters.command("warnhistory") & filters.group, group=2)
    async def cmd_warnhistory(_, msg):
        if not await admin_only(msg):
            return
        target_id = await g["moderation_target_id"](msg)
        if not target_id:
            return await msg.reply("Reply to a member, use `/warnhistory @username`, or use `/warnhistory <user_id>`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            async with db.execute(
                "SELECT actor_id,reason,source,created_at FROM group_warning_events WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 20",
                (msg.chat.id, target_id),
            ) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await msg.reply(f"No warning history is recorded for `{target_id}` in this group.")
        lines = [f"• `{dt}` — by `{actor}` ({source}): {reason or 'No reason'}" for actor, reason, source, dt in rows]
        await msg.reply(f"📜 **Warning history for `{target_id}`**\n\n" + "\n".join(lines))

    @app.on_message(filters.command("dwarn") & filters.group, group=2)
    async def cmd_dwarn(_, msg):
        if not await admin_only(msg):
            return
        target_id = await g["moderation_target_id"](msg)
        if not target_id:
            return await msg.reply("Reply to a member, use `/dwarn @username`, or use `/dwarn <user_id>` to remove their latest warning.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            async with db.execute("SELECT id FROM group_warning_events WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 1", (msg.chat.id, target_id)) as cur:
                row = await cur.fetchone()
            if not row:
                return await msg.reply("There is no warning-history entry to remove.")
            await db.execute("DELETE FROM group_warning_events WHERE id=?", (row[0],))
            await db.execute("UPDATE group_user_warnings SET warnings=MAX(0,warnings-1),updated_at=datetime('now') WHERE chat_id=? AND user_id=?", (msg.chat.id, target_id))
            await db.commit()
        await msg.reply(f"✅ Removed the latest warning for `{target_id}`.")

    @app.on_message(filters.command("warns") & filters.group, group=2)
    async def cmd_warns(_, msg):
        if not await admin_only(msg):
            return
        target_id = await g["moderation_target_id"](msg)
        if not target_id:
            return await msg.reply("Reply to a member, use `/warns @username`, or use `/warns <user_id>`.")
        count = await g["get_group_warning_count"](msg.chat.id, target_id)
        settings = await g["group_settings"](msg.chat.id)
        await msg.reply(f"Member `{target_id}` has **{count}/{settings['warning_limit']}** active warnings.")

    @app.on_message(filters.command(["addblacklist", "rmblacklist", "unblacklist", "blocklist"]) & filters.group, group=2)
    async def cmd_blocklist(_, msg):
        if not await admin_only(msg):
            return
        command = msg.command[0].casefold()
        phrase = " ".join(msg.command[1:]).strip().casefold()
        if command == "blocklist" and (not phrase or phrase == "list"):
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                rows = await (await db.execute("SELECT phrase FROM group_blocklist WHERE chat_id=? ORDER BY phrase LIMIT 100", (msg.chat.id,))).fetchall()
            body = "\n".join(f"• {g['html'].escape(row[0])}" for row in rows) if rows else "No blocked phrases are configured."
            return await msg.reply("🚫 **Group blocklist**\n\n" + body + "\n\nUse `/addblacklist <phrase>` and `/rmblacklist <phrase>`.")
        if not phrase:
            return await msg.reply(f"Usage: `/{command} <phrase>`")
        if len(phrase) > 100:
            return await msg.reply("A blocked phrase can be at most 100 characters.")
        if command == "addblacklist":
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                await db.execute("INSERT OR IGNORE INTO group_blocklist(chat_id,phrase,added_by) VALUES (?,?,?)", (msg.chat.id, phrase, msg.from_user.id))
                await db.commit()
            await msg.reply(f"✅ Added `{g['html'].escape(phrase)}` to this group's blocklist.")
        else:
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                cur = await db.execute("DELETE FROM group_blocklist WHERE chat_id=? AND phrase=?", (msg.chat.id, phrase))
                await db.commit()
            await msg.reply(f"✅ Removed `{g['html'].escape(phrase)}` if it existed.")

    @app.on_message(filters.command("blacklistaction") & filters.group, group=2)
    async def cmd_block_action(_, msg):
        if not await admin_only(msg):
            return
        choice = msg.command[1].casefold() if len(msg.command) > 1 else ""
        if choice not in {"delete", "warn", "mute", "kick", "ban"}:
            settings = await g["group_settings"](msg.chat.id)
            return await msg.reply(f"Current blocklist action: `{settings['blocklist_action']}`. Use `/blacklistaction delete|warn|mute|kick|ban`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET blocklist_action=? WHERE chat_id=?", (choice, msg.chat.id))
            await db.commit()
        await msg.reply(f"✅ Blocklist action set to **{choice.upper()}**.")

    async def enforce_blocklist(msg):
        if not msg.from_user or msg.from_user.is_bot or await g["is_admin"](msg.chat.id, msg.from_user.id) or await is_approved(msg.chat.id, msg.from_user.id):
            return False
        text = msg.text or msg.caption or ""
        if not text:
            return False
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            rows = await (await db.execute("SELECT phrase FROM group_blocklist WHERE chat_id=?", (msg.chat.id,))).fetchall()
            settings = await g["group_settings"](msg.chat.id)
        match = next((phrase for (phrase,) in rows if phrase.casefold() in text.casefold()), None)
        if not match:
            return False
        try:
            await msg.delete()
        except Exception:
            pass
        action = settings["blocklist_action"] or "delete"
        try:
            if action == "warn":
                count, banned, _ = await g["apply_warning"](msg.chat.id, msg.from_user.id, actor_id=0, reason=f"Blocklisted phrase: {match}", source="blocklist")
                await msg.reply(f"⚠️ Blocklist warning {count}/{settings['warning_limit']} issued.")
            elif action in {"kick", "ban"}:
                if action == "kick":
                    await app.ban_chat_member(msg.chat.id, msg.from_user.id)
                    await app.unban_chat_member(msg.chat.id, msg.from_user.id)
                    await msg.reply(f"👢 Member `{msg.from_user.id}` was removed (blocklist match).")
                else:
                    await g["restrict_group_member"](msg.chat.id, msg.from_user.id)
                    await msg.reply(f"🚫 Member `{msg.from_user.id}` was restricted from posting (blocklist match).")
            elif action == "mute":
                await app.restrict_chat_member(msg.chat.id, msg.from_user.id, ChatPermissions(can_send_messages=False), until_date=int(time.time()) + 1800)
                await msg.reply("🔇 Member muted for 30 minutes (blocklist match).")
        except Exception as exc:
            await action_error(msg, exc)
        await audit(msg.chat.id, "moderation", f"Blocklist action `{action}` for `{msg.from_user.id}`")
        return True

    g["enforce_group_blocklist"] = enforce_blocklist

    def extract_media(message):
        kinds = ["photo", "video", "animation", "audio", "voice", "video_note", "sticker", "document"]
        for kind in kinds:
            item = getattr(message, kind, None)
            if item:
                return kind, item.file_id
        return None, None

    @app.on_message(filters.command("note") & filters.group, group=2)
    async def cmd_note(_, msg):
        if not await admin_only(msg):
            return
        if len(msg.command) < 2:
            return await msg.reply("Use `/note <name> <text>` or reply to text/media with `/note <name>`.")
        name = msg.command[1].casefold()
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", name):
            return await msg.reply("Note names use 1–32 letters, numbers, `_` or `-`.")
        body = " ".join(msg.command[2:]).strip()
        media_type, file_id = (None, None)
        if msg.reply_to_message:
            media_type, file_id = extract_media(msg.reply_to_message)
            if not body:
                body = msg.reply_to_message.text or msg.reply_to_message.caption or ""
        if not body and not file_id:
            return await msg.reply("Provide note text or reply to a text/media message.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute(
                "INSERT INTO group_notes(chat_id,name,body,media_type,file_id,saved_by,updated_at) VALUES (?,?,?,?,?,?,datetime('now')) ON CONFLICT(chat_id,name) DO UPDATE SET body=excluded.body,media_type=excluded.media_type,file_id=excluded.file_id,saved_by=excluded.saved_by,updated_at=datetime('now')",
                (msg.chat.id, name, body, media_type, file_id, msg.from_user.id),
            )
            await db.commit()
        await msg.reply(f"✅ Saved note `{name}`" + (f" with {media_type} media." if file_id else "."))

    @app.on_message(filters.command("get") & filters.group, group=2)
    async def cmd_get_note(_, msg):
        if len(msg.command) < 2:
            return await msg.reply("Use `/get <note_name>`.")
        name = msg.command[1].casefold()
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            row = await (await db.execute("SELECT body,media_type,file_id FROM group_notes WHERE chat_id=? AND name=?", (msg.chat.id, name))).fetchone()
        if not row:
            return await msg.reply("I couldn't find that note. Use `/notes` to browse saved notes.")
        body, media_type, file_id = row
        try:
            if file_id:
                await app.send_cached_media(msg.chat.id, file_id, caption=(body[:1024] if body and media_type not in {"sticker", "video_note"} else ""), parse_mode=enums.ParseMode.DISABLED)
            elif body:
                await msg.reply(body, parse_mode=enums.ParseMode.DISABLED)
        except Exception as exc:
            await msg.reply(f"Note is saved, but Telegram could not resend its media: {exc}")

    @app.on_message(filters.command("notes") & filters.group, group=2)
    async def cmd_notes(_, msg):
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            rows = await (await db.execute("SELECT name,media_type FROM group_notes WHERE chat_id=? ORDER BY name LIMIT 100", (msg.chat.id,))).fetchall()
        await msg.reply("🗂 **Saved notes**\n\n" + ("\n".join(f"• `{name}` — {kind or 'text'} · retrieve with `/get {name}`" for name, kind in rows) if rows else "No notes saved. Admins can use `/note`."))

    @app.on_message(filters.command("clear") & filters.group, group=2)
    async def cmd_clear_note(_, msg):
        if not await admin_only(msg):
            return
        if len(msg.command) < 2:
            return await msg.reply("Use `/clear <note_name>`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            cur = await db.execute("DELETE FROM group_notes WHERE chat_id=? AND name=?", (msg.chat.id, msg.command[1].casefold()))
            await db.commit()
        await msg.reply("✅ Note removed." if cur.rowcount else "No note with that name was found.")

    @app.on_message(filters.command("removeallfilters") & filters.group, group=2)
    async def cmd_removeallfilters(_, msg):
        if not await admin_only(msg):
            return
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            cur = await db.execute("DELETE FROM group_filters WHERE chat_id=?", (msg.chat.id,))
            await db.commit()
        await msg.reply(f"✅ Removed {cur.rowcount} saved filter(s) from this group.")

    @app.on_message(filters.command(["approve", "unapprove", "approved"]) & filters.group, group=2)
    async def cmd_approval(_, msg):
        if not await admin_only(msg):
            return
        command = msg.command[0].casefold()
        if command == "approved":
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                rows = await (await db.execute("SELECT user_id,created_at FROM group_approvals WHERE chat_id=? ORDER BY created_at DESC LIMIT 100", (msg.chat.id,))).fetchall()
            body = "\n".join(f"• `{uid}` — {when}" for uid, when in rows) if rows else "No approved members."
            return await msg.reply("✅ **Approved members**\n\n" + body)
        target = await g["moderation_target_id"](msg)
        if not target:
            return await msg.reply(f"Reply to a user, use `/{command} @username`, or use `/{command} <user_id>`. This allowlist exempts members from flood and content locks; it does not bypass abuse moderation.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            if command == "approve":
                await db.execute("INSERT OR REPLACE INTO group_approvals(chat_id,user_id,approved_by) VALUES (?,?,?)", (msg.chat.id, target, msg.from_user.id))
            else:
                await db.execute("DELETE FROM group_approvals WHERE chat_id=? AND user_id=?", (msg.chat.id, target))
            await db.commit()
        await msg.reply(f"✅ Member `{target}` {'approved' if command == 'approve' else 'removed from the approval list'}.")

    async def submit_group_report(msg, details=""):
        if not msg.from_user:
            return
        details = (details or "").strip()[:500] or "Admin attention requested."
        reported_message = msg.reply_to_message
        target = reported_message.from_user.id if reported_message and reported_message.from_user else None
        message_id = reported_message.id if reported_message else msg.id
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            cur = await db.execute("INSERT INTO group_reports(chat_id,reporter_id,target_user_id,message_id,details) VALUES (?,?,?,?,?)", (msg.chat.id, msg.from_user.id, target, message_id, details))
            await db.commit()
        report_id = cur.lastrowid
        await msg.reply(f"✅ Your report #{report_id} has been sent to the group administrators.")
        admin_mentions = []
        try:
            async for item in app.get_chat_members(msg.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
                user = item.user
                if user and not getattr(user, "is_bot", False):
                    name = g["html"].escape(getattr(user, "first_name", None) or "Administrator")
                    admin_mentions.append(f'<a href="tg://user?id={int(user.id)}">{name}</a>')
                    if len(admin_mentions) >= 20:
                        break
        except Exception as exc:
            print(f"Could not enumerate group administrators for report #{report_id}: {exc}")
        reporter_name = g["html"].escape(msg.from_user.first_name or "Member")
        reporter_link = f'<a href="tg://user?id={int(msg.from_user.id)}">{reporter_name}</a>'
        target_text = f"<code>{target}</code>" if target else "Not identified"
        admins_text = ", ".join(admin_mentions) if admin_mentions else "Group administrators"
        alert = (
            f"🚩 <b>New report #{report_id}</b>\n"
            f"Reporter: {reporter_link}\n"
            f"Target: {target_text}\n"
            f"Reason: {g['html'].escape(details)}\n"
            f"Admins: {admins_text}\n\n"
            "Review open reports with <code>/reports</code>."
        )
        try:
            await app.send_message(msg.chat.id, alert, parse_mode=enums.ParseMode.HTML, reply_to_message_id=message_id)
        except Exception as exc:
            print(f"Group report alert delivery failed for #{report_id}: {exc}")
        await audit(msg.chat.id, "reports", f"Report #{report_id} filed by `{msg.from_user.id}` for message `{message_id}`")

    g["submit_group_report"] = submit_group_report

    @app.on_message(filters.command("report") & filters.group, group=2)
    async def cmd_report(_, msg):
        if not msg.from_user:
            return
        details = " ".join(msg.command[1:]).strip()[:500]
        if not msg.reply_to_message and not details:
            return await msg.reply("Use `/report <reason>`, or reply to a message with `/report [reason]`.")
        await submit_group_report(msg, details=details)

    @app.on_message(filters.command("reports") & filters.group, group=2)
    async def cmd_reports(_, msg):
        if not await admin_only(msg):
            return
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            rows = await (await db.execute("SELECT id,reporter_id,target_user_id,message_id,details,created_at FROM group_reports WHERE chat_id=? AND status='open' ORDER BY id DESC LIMIT 20", (msg.chat.id,))).fetchall()
        if not rows:
            return await msg.reply("✅ There are no open reports in this group.")
        body = "\n".join(f"• **#{rid}** — reporter `{reporter}`, target `{target or 'unknown'}`, msg `{mid}`; {details or 'No reason'} ({when})" for rid,reporter,target,mid,details,when in rows)
        await msg.reply("🚩 **Open reports**\n\n" + body + "\n\nResolve with `/reportdone <id>`.")

    @app.on_message(filters.command("reportdone") & filters.group, group=2)
    async def cmd_reportdone(_, msg):
        if not await admin_only(msg):
            return
        try:
            report_id = int(msg.command[1])
        except (IndexError, ValueError):
            return await msg.reply("Use `/reportdone <report_id>`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            cur = await db.execute("UPDATE group_reports SET status='resolved',resolved_by=? WHERE id=? AND chat_id=? AND status='open'", (msg.from_user.id, report_id, msg.chat.id))
            await db.commit()
        await msg.reply("✅ Report closed." if cur.rowcount else "That open report was not found in this group.")

    @app.on_message(filters.command(["adminlist", "admins"]) & filters.group, group=2)
    async def cmd_adminlist(_, msg):
        try:
            members = []
            async for item in app.get_chat_members(msg.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
                if item.user:
                    members.append(f"• {g['mention'](item.user)} — {item.status.name.lower()}")
            await msg.reply("👮 **Group administrators**\n\n" + ("\n".join(members) if members else "No administrators found."))
        except Exception as exc:
            await action_error(msg, exc)

    def command_payload(msg, command):
        text = msg.text or msg.caption or ""
        return re.sub(rf"^\s*/{re.escape(command)}(?:@[A-Za-z0-9_]+)?(?:\s+|$)", "", text, count=1).strip()

    @app.on_message(filters.command("rules") & filters.group, group=2)
    async def cmd_rules(_, msg):
        settings = await g["group_settings"](msg.chat.id)
        rules = (settings["rules_text"] or "").strip()
        if not rules:
            return await msg.reply("No group rules have been posted yet. An administrator can add them with /setrules.")
        await msg.reply(f"Rules for {msg.chat.title or 'this group'}\n\n{rules}", parse_mode=enums.ParseMode.DISABLED)

    @app.on_message(filters.command("setrules") & filters.group, group=2)
    async def cmd_setrules(_, msg):
        if not await admin_only(msg):
            return
        rules = command_payload(msg, "setrules")
        if not rules:
            return await msg.reply("Add the rules after the command. Example: /setrules Be respectful; no spam.")
        if len(rules) > 3500:
            return await msg.reply("Rules are limited to 3,500 characters.")
        await g["group_settings"](msg.chat.id)
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET rules_text=? WHERE chat_id=?", (rules, msg.chat.id))
            await db.commit()
        await msg.reply("Group rules saved. Members can read them with /rules.")

    @app.on_message(filters.command("dlrules") & filters.group, group=2)
    async def cmd_dlrules(_, msg):
        if not await admin_only(msg):
            return
        await g["group_settings"](msg.chat.id)
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            cur = await db.execute("UPDATE groups SET rules_text='' WHERE chat_id=?", (msg.chat.id,))
            await db.commit()
        await msg.reply("Group rules cleared." if cur.rowcount else "There were no saved group rules.")

    @app.on_message(filters.command("setslowmode") & filters.group, group=2)
    async def cmd_setslowmode(_, msg):
        if not await admin_only(msg):
            return
        value = msg.command[1].casefold() if len(msg.command) > 1 else ""
        if value in {"off", "0"}:
            seconds = 0
        else:
            try:
                seconds = int(value)
                if not 1 <= seconds <= 300:
                    raise ValueError
            except ValueError:
                return await msg.reply("Use /setslowmode <1–300 seconds> or /setslowmode off. Example: /setslowmode 10")
        await g["group_settings"](msg.chat.id)
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET slowmode_seconds=? WHERE chat_id=?", (seconds, msg.chat.id))
            await db.commit()
        await msg.reply("Slow mode is off." if not seconds else f"Slow mode set to {seconds} seconds per member.")

    async def resolve_member(msg):
        if msg.reply_to_message and msg.reply_to_message.from_user:
            user_id = msg.reply_to_message.from_user.id
        elif len(msg.command) > 1:
            user_id = await g["moderation_target_id"](msg)
        else:
            return msg.from_user, None
        if not user_id:
            return None, None
        member = await app.get_chat_member(msg.chat.id, user_id)
        return member.user, member

    @app.on_message(filters.command("id") & filters.group, group=2)
    async def cmd_id(_, msg):
        try:
            user, _member = await resolve_member(msg)
            if not user:
                return await msg.reply("I couldn't find that group member. Reply to a user or use /id @username.")
            username = f"@{user.username}" if user.username else "not set"
            await msg.reply(f"User ID: {user.id}\nUsername: {username}\nGroup ID: {msg.chat.id}")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("info") & filters.group, group=2)
    async def cmd_info(_, msg):
        try:
            if msg.reply_to_message or len(msg.command) > 1:
                user, member = await resolve_member(msg)
                if not user:
                    return await msg.reply("I couldn't find that group member. Reply to a user or use /info @username.")
                name = " ".join(x for x in (user.first_name, user.last_name) if x)
                username = f"@{user.username}" if user.username else "not set"
                status = getattr(getattr(member, "status", None), "name", "member").replace("_", " ").title()
                return await msg.reply(f"Member information\nName: {name or 'Unknown'}\nUsername: {username}\nUser ID: {user.id}\nStatus: {status}")
            chat = await app.get_chat(msg.chat.id)
            try:
                count = await app.get_chat_members_count(msg.chat.id)
            except Exception:
                count = getattr(chat, "members_count", None)
            group_type = getattr(getattr(chat, "type", None), "name", "group").replace("_", " ").title()
            lines = [f"Group: {chat.title or 'Untitled group'}", f"Group ID: {chat.id}", f"Type: {group_type}"]
            if count is not None:
                lines.append(f"Members: {count}")
            await msg.reply("Group information\n" + "\n".join(lines))
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("pin") & filters.group, group=2)
    async def cmd_pin(_, msg):
        if not await admin_only(msg):
            return
        if not msg.reply_to_message:
            return await msg.reply("Reply to the message you want to pin, then send /pin.")
        try:
            await app.pin_chat_message(msg.chat.id, msg.reply_to_message.id, disable_notification=True)
            await msg.reply("Message pinned.")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("unpin") & filters.group, group=2)
    async def cmd_unpin(_, msg):
        if not await admin_only(msg):
            return
        try:
            target = msg.reply_to_message.id if msg.reply_to_message else None
            await app.unpin_chat_message(msg.chat.id, message_id=target)
            await msg.reply("Pinned message removed." if target else "Latest pinned message removed.")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("promote") & filters.group, group=2)
    async def cmd_promote(_, msg):
        if not await admin_only(msg):
            return
        target = await g["moderation_target_id"](msg)
        if not target:
            return await msg.reply("Reply to a member, use `/promote @username`, or use `/promote <user_id>`.")
        if target == msg.from_user.id or target == g["BOT_USER_ID"]:
            return await msg.reply("Choose another member; I can't promote yourself or the bot.")
        try:
            privileges = ChatPrivileges(
                can_manage_chat=True, can_delete_messages=True, can_manage_video_chats=False,
                can_restrict_members=True, can_promote_members=False, can_change_info=False,
                can_post_messages=False, can_edit_messages=False, can_invite_users=True,
                can_pin_messages=True, is_anonymous=False,
            )
            await app.promote_chat_member(msg.chat.id, target, privileges=privileges)
            await msg.reply(f"✅ Member `{target}` promoted with moderation, invite, and pin permissions.")
            await audit(msg.chat.id, "moderation", f"Promoted `{target}` by `{msg.from_user.id}`")
        except Exception as exc:
            await action_error(msg, exc)

    @app.on_message(filters.command("demote") & filters.group, group=2)
    async def cmd_demote(_, msg):
        if not await admin_only(msg):
            return
        target = await g["moderation_target_id"](msg)
        if not target:
            return await msg.reply("Reply to an administrator, use `/demote @username`, or use `/demote <user_id>`.")
        if target == msg.from_user.id or target == g["BOT_USER_ID"]:
            return await msg.reply("Choose another administrator; I can't demote yourself or the bot.")
        try:
            privileges = ChatPrivileges(
                can_manage_chat=False, can_delete_messages=False, can_manage_video_chats=False,
                can_restrict_members=False, can_promote_members=False, can_change_info=False,
                can_post_messages=False, can_edit_messages=False, can_invite_users=False,
                can_pin_messages=False, is_anonymous=False,
            )
            await app.promote_chat_member(msg.chat.id, target, privileges=privileges)
            await msg.reply(f"✅ Administrator `{target}` demoted.")
            await audit(msg.chat.id, "moderation", f"Demoted `{target}` by `{msg.from_user.id}`")
        except Exception as exc:
            await action_error(msg, exc)

    SETTINGS_FIELDS = {
        "welcome_enabled", "welcome_text", "goodbye_enabled", "goodbye_text", "abuse_action", "abuse_enabled",
        "group_ai_enabled", "group_ai_chance", "games_enabled", "number_game_enabled", "number_game_interval_minutes",
        "word_game_enabled", "flood_enabled", "flood_limit", "flood_window_seconds", "flood_action",
        "warning_limit", "warning_action", "blocklist_action", "rules_text", "slowmode_seconds",
    }

    @app.on_message(filters.command("exportsettings") & filters.group, group=2)
    async def cmd_export_settings(_, msg):
        if not await admin_only(msg):
            return
        settings = await g["group_settings"](msg.chat.id)
        payload = {key: settings[key] for key in SETTINGS_FIELDS}
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            locks = await (await db.execute("SELECT lock_type FROM group_message_locks WHERE chat_id=?", (msg.chat.id,))).fetchall()
            words = await (await db.execute("SELECT word FROM group_abuse_words WHERE chat_id=?", (msg.chat.id,))).fetchall()
            filters_rows = await (await db.execute("SELECT keyword,response FROM group_filters WHERE chat_id=?", (msg.chat.id,))).fetchall()
            blocked = await (await db.execute("SELECT phrase FROM group_blocklist WHERE chat_id=?", (msg.chat.id,))).fetchall()
        data = {"format": "gulabo-group-settings", "version": 1, "settings": payload,
                "locks": [r[0] for r in locks], "abuse_words": [r[0] for r in words],
                "filters": [{"keyword":r[0],"response":r[1]} for r in filters_rows],
                "blocklist": [r[0] for r in blocked]}
        file = BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        file.name = f"gulabo-settings-{msg.chat.id}.json"
        await app.send_document(msg.chat.id, file, caption="Group settings export. Keep this file private; it contains moderation phrases and filter replies.", reply_to_message_id=msg.id)

    async def import_settings_document(msg):
        if not msg.document or not (msg.document.file_name or "").lower().endswith(".json"):
            return False
        if not msg.from_user or not await g["is_admin"](msg.chat.id, msg.from_user.id):
            return await msg.reply("Only group administrators can import settings.")
        if (msg.caption or "").strip().casefold().split()[0:1] != ["/importsettings"]:
            return False
        if msg.document.file_size and msg.document.file_size > 1024 * 1024:
            return await msg.reply("Settings JSON must be 1 MB or smaller.")
        path = await msg.download()
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if data.get("format") != "gulabo-group-settings" or data.get("version") != 1:
                raise ValueError("Unsupported file format or version.")
            settings = data.get("settings")
            if not isinstance(settings, dict) or not set(settings).issubset(SETTINGS_FIELDS):
                raise ValueError("Unexpected settings keys.")
            locks, words, filters_data, blocklist = [data.get(k, []) for k in ("locks", "abuse_words", "filters", "blocklist")]
            if not all(isinstance(x, list) for x in (locks, words, filters_data, blocklist)):
                raise ValueError("List fields have invalid formats.")
            if len(words) > 5000 or len(filters_data) > 1000 or len(blocklist) > 5000 or len(locks) > 30:
                raise ValueError("The export exceeds allowed item limits.")
            valid_locks = g["LOCK_TYPES"]
            if any(not isinstance(x,str) or x not in valid_locks for x in locks):
                raise ValueError("The file contains an invalid lock type.")
            if any(not isinstance(x,str) or not x or len(x)>100 for x in words+blocklist):
                raise ValueError("Word and blocklist entries must be 1–100 characters.")
            if any(not isinstance(x,dict) or not isinstance(x.get("keyword"),str) or not isinstance(x.get("response"),str) or len(x["keyword"])>100 or len(x["response"])>4000 for x in filters_data):
                raise ValueError("A filter entry is malformed or too long.")
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                await db.execute("BEGIN IMMEDIATE")
                await db.execute("INSERT OR IGNORE INTO groups(chat_id) VALUES (?)", (msg.chat.id,))
                for key,value in settings.items():
                    if key in {"welcome_enabled","goodbye_enabled","abuse_enabled","group_ai_enabled","games_enabled","number_game_enabled","word_game_enabled","flood_enabled"}:
                        if value not in (0,1,False,True): raise ValueError(f"Invalid boolean for {key}")
                    if key in {"warning_limit"} and (not isinstance(value,int) or not 1<=value<=20): raise ValueError("Invalid warning threshold")
                    if key in {"warning_action"} and value not in {"ban","kick","mute","none"}: raise ValueError("Invalid warning action")
                    if key in {"abuse_action"} and value not in {"warn","ban","kick","mute","delete"}: raise ValueError("Invalid abuse action")
                    if key in {"blocklist_action"} and value not in {"delete","warn","mute","kick","ban"}: raise ValueError("Invalid blocklist action")
                    if key in {"flood_action"} and value not in {"delete","warn","mute","ban"}: raise ValueError("Invalid flood action")
                    if key == "flood_limit" and (not isinstance(value,int) or not 3<=value<=30): raise ValueError("Invalid flood limit")
                    if key == "flood_window_seconds" and (not isinstance(value,int) or not 2<=value<=60): raise ValueError("Invalid flood window")
                    if key == "number_game_interval_minutes" and (not isinstance(value,int) or not 30<=value<=1440): raise ValueError("Invalid game interval")
                    if key == "group_ai_chance" and (not isinstance(value,(int,float)) or not 0<=value<=1): raise ValueError("Invalid AI chance")
                    if key in {"welcome_text","goodbye_text"} and (not isinstance(value,str) or len(value)>3500): raise ValueError(f"Invalid length for {key}")
                    if key == "rules_text" and (not isinstance(value,str) or len(value)>3500): raise ValueError("Invalid length for rules_text")
                    if key == "slowmode_seconds" and (not isinstance(value,int) or not 0<=value<=300): raise ValueError("Invalid slow-mode interval")
                    await db.execute(f"UPDATE groups SET {key}=? WHERE chat_id=?", (value,msg.chat.id))
                for table in ("group_message_locks","group_abuse_words","group_filters","group_blocklist"):
                    await db.execute(f"DELETE FROM {table} WHERE chat_id=?", (msg.chat.id,))
                await db.executemany("INSERT INTO group_message_locks(chat_id,lock_type,set_by) VALUES (?,?,?)", [(msg.chat.id,x,msg.from_user.id) for x in locks])
                await db.executemany("INSERT INTO group_abuse_words(chat_id,word) VALUES (?,?)", [(msg.chat.id,x.casefold()) for x in set(words)])
                await db.executemany("INSERT INTO group_filters(chat_id,keyword,response) VALUES (?,?,?)", [(msg.chat.id,x['keyword'].casefold(),x['response']) for x in filters_data])
                await db.executemany("INSERT INTO group_blocklist(chat_id,phrase,added_by) VALUES (?,?,?)", [(msg.chat.id,x.casefold(),msg.from_user.id) for x in set(blocklist)])
                await db.commit()
            g["_ABUSE_REGEX_CACHE"].pop(msg.chat.id,None)
            await msg.reply("✅ Group settings imported. Existing users, balances, bot admins, bans, notes, warnings, games, and reports were not changed.")
            await audit(msg.chat.id,"settings",f"Settings imported by `{msg.from_user.id}`")
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            await msg.reply(f"❌ Import rejected; no changes were committed: {exc}")
        except Exception as exc:
            print(f"Settings import failed: {exc}")
            await msg.reply("❌ Import failed. No partial settings were applied.")
        finally:
            try: os.remove(path)
            except Exception: pass
        return True

    g["import_settings_document"] = import_settings_document

    # This handler is in a later Pyrogram group so other document helpers may safely decline it.
    @app.on_message(filters.document & filters.group, group=2)
    async def import_settings_file(_, msg):
        await import_settings_document(msg)

    @app.on_message(filters.command(["disable", "enable", "disabled"]) & filters.group, group=2)
    async def cmd_disabled(_, msg):
        if not await admin_only(msg):
            return
        command = msg.command[0].casefold()
        protected = {"enable","disable","disabled","panel","settings","help","start"}
        if command == "disabled":
            async with aiosqlite.connect(g["DB_PATH"]) as db:
                rows = await (await db.execute("SELECT command FROM group_disabled_commands WHERE chat_id=? ORDER BY command", (msg.chat.id,))).fetchall()
            return await msg.reply("🚫 **Disabled commands**\n\n" + (", ".join(f"`/{r[0]}`" for r in rows) if rows else "No commands are disabled."))
        if len(msg.command) < 2:
            return await msg.reply(f"Use `/{command} <command_name>` without the leading slash.")
        name = msg.command[1].lstrip("/").split("@",1)[0].casefold()
        if name not in g["ALL_CMDS"] or name in protected:
            return await msg.reply("That is not a registered command, or it is protected so admins can restore access.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            if command == "disable":
                await db.execute("INSERT OR IGNORE INTO group_disabled_commands(chat_id,command,set_by) VALUES (?,?,?)", (msg.chat.id,name,msg.from_user.id))
            else:
                await db.execute("DELETE FROM group_disabled_commands WHERE chat_id=? AND command=?", (msg.chat.id,name))
            await db.commit()
        await msg.reply(f"✅ `/{name}` {'disabled' if command == 'disable' else 'enabled'} for non-admin members.")

    @app.on_message(filters.command("logcategories") & filters.group, group=2)
    async def cmd_logcategories(_, msg):
        if not await admin_only(msg):
            return
        categories = ["moderation", "reports", "settings", "joins"]
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            for category in categories:
                await db.execute("INSERT OR IGNORE INTO group_log_settings(chat_id,category,enabled) VALUES (?,?,0)", (msg.chat.id,category))
            rows = await (await db.execute("SELECT category,enabled FROM group_log_settings WHERE chat_id=? ORDER BY category", (msg.chat.id,))).fetchall()
            dest = await (await db.execute("SELECT audit_log_chat_id FROM groups WHERE chat_id=?", (msg.chat.id,))).fetchone()
            await db.commit()
        body = "\n".join(f"• `{name}`: {'ON' if enabled else 'OFF'}" for name,enabled in rows)
        await msg.reply("🧾 **Log categories**\n\n" + body + f"\n\nDestination: `{dest[0] if dest and dest[0] else 'not set'}`\nUse `/logcategory <name> on|off` and `/setlog here|off`.")

    @app.on_message(filters.command("logcategory") & filters.group, group=2)
    async def cmd_logcategory(_, msg):
        if not await admin_only(msg):
            return
        if len(msg.command)<3:
            return await msg.reply("Use `/logcategory moderation|reports|settings|joins on|off`.")
        category, choice = msg.command[1].casefold(), msg.command[2].casefold()
        if category not in {"moderation","reports","settings","joins"} or choice not in {"on","off"}:
            return await msg.reply("Use `/logcategory moderation|reports|settings|joins on|off`.")
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("INSERT OR REPLACE INTO group_log_settings(chat_id,category,enabled) VALUES (?,?,?)", (msg.chat.id,category,choice=="on"))
            await db.commit()
        await msg.reply(f"✅ `{category}` logging {choice.upper()}.")

    @app.on_message(filters.command("setlog") & filters.group, group=2)
    async def cmd_setlog(_, msg):
        if not await admin_only(msg):
            return
        choice = msg.command[1].casefold() if len(msg.command)>1 else ""
        if choice not in {"here","off"}:
            return await msg.reply("Use `/setlog here` to send enabled audit categories to this group, or `/setlog off` to disable delivery.")
        value = msg.chat.id if choice == "here" else None
        async with aiosqlite.connect(g["DB_PATH"]) as db:
            await db.execute("UPDATE groups SET audit_log_chat_id=? WHERE chat_id=?", (value,msg.chat.id))
            await db.commit()
        await msg.reply(f"✅ Audit log destination {'set to this group' if value else 'disabled'}.")

    async def panel_keyboard(chat_id, settings):
        words = len(await g["group_words"](chat_id))
        flood = "ON" if settings["flood_enabled"] else "OFF"
        abuse = "ON" if settings["abuse_enabled"] else "OFF"
        games = "ON" if settings["games_enabled"] else "OFF"
        number = "ON" if settings["number_game_enabled"] else "OFF"
        word = "ON" if settings["word_game_enabled"] else "OFF"
        welcome = "ON" if settings["welcome_enabled"] else "OFF"
        goodbye = "ON" if settings["goodbye_enabled"] else "OFF"
        ai = "ON" if settings["group_ai_enabled"] else "OFF"
        return InlineKeyboardMarkup([
            [InlineKeyboardButton(g["ff"](f"Abuse filter · {abuse}"), callback_data="gp:abuse"), InlineKeyboardButton(g["ff"](f"Flood · {flood}"), callback_data="gp:flood")],
            [InlineKeyboardButton(g["ff"](f"Games · {games}"), callback_data="gp:games"), InlineKeyboardButton(g["ff"](f"Number game · {number}"), callback_data="gp:numbergame")],
            [InlineKeyboardButton(g["ff"](f"Word Seek · {word}"), callback_data="gp:wordgame"), InlineKeyboardButton(g["ff"](f"Group companion · {ai}"), callback_data="gp:ai")],
            [InlineKeyboardButton(g["ff"](f"Welcome · {welcome}"), callback_data="gp:welcome"), InlineKeyboardButton(g["ff"](f"Goodbye · {goodbye}"), callback_data="gp:goodbye")],
            [InlineKeyboardButton(g["ff"](f"Abuse action · {settings['abuse_action']}"), callback_data="gp:abuseaction"), InlineKeyboardButton(g["ff"](f"Flood action · {settings['flood_action']}"), callback_data="gp:floodaction")],
            [InlineKeyboardButton(g["ff"](f"Warnings − · {settings['warning_limit']}"), callback_data="gp:warnminus"), InlineKeyboardButton(g["ff"]("Warning +"), callback_data="gp:warnplus"), InlineKeyboardButton(g["ff"](f"Number game · {settings['number_game_interval_minutes']}m"), callback_data="gp:interval")],
            [InlineKeyboardButton(g["ff"](f"Abuse words · {words}"), callback_data="gp:words"), InlineKeyboardButton(g["ff"]("Moderation guide"), callback_data="gp:guide")],
            [InlineKeyboardButton(g["ff"](f"Flood limit · {settings['flood_limit']}/{settings['flood_window_seconds']}s"), callback_data="gp:floodlimit"), InlineKeyboardButton(g["ff"](f"Reply chance · {round(float(settings['group_ai_chance']) * 100)}%"), callback_data="gp:aichance")],
            [InlineKeyboardButton(g["ff"](f"Warning action · {settings['warning_action']}"), callback_data="gp:warnaction"), InlineKeyboardButton(g["ff"](f"Slow mode · {settings['slowmode_seconds']}s" if settings["slowmode_seconds"] else "Slow mode · OFF"), callback_data="gp:slowmode")],
            [InlineKeyboardButton(g["ff"]("Locks & restrictions"), callback_data="gp:locks"), InlineKeyboardButton(g["ff"]("Rules & messages"), callback_data="gp:ruleshelp")],
        ])

    async def show_panel(message, chat_id):
        settings = await g["group_settings"](chat_id)
        await message.reply(
            f"⚙️ **{g['ff']('Group Settings')}**\n\nToggle features, adjust moderation thresholds, or open the lock controls. Command-based settings remain available.\n\nAbuse: `{settings['abuse_action']}` · Flood: `{settings['flood_action']}` · Warning threshold: `{settings['warning_limit']}` · Slow mode: `{settings['slowmode_seconds']}s`",
            reply_markup=await panel_keyboard(chat_id, settings),
        )

    @app.on_message(filters.command(["settings", "panel"]) & filters.group, group=2)
    async def cmd_panel(_, msg):
        if not msg.from_user or not await g["is_admin"](msg.chat.id, msg.from_user.id):
            return await msg.reply("Only group administrators can open /settings.")
        await show_panel(msg, msg.chat.id)

    async def handle_panel_callback(cq, namespace):
        msg = cq.message
        if not msg or not msg.chat or msg.chat.type not in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
            await cq.answer("Open the panel in the group where you want to manage settings.", show_alert=True)
            return True
        allowed = bool(cq.from_user and await namespace["is_admin"](msg.chat.id, cq.from_user.id))
        if not allowed:
            await cq.answer("Only group administrators can use these settings.", show_alert=True)
            return True
        action = (cq.data or "").split(":",1)[-1]
        chat_id = msg.chat.id
        settings = await namespace["group_settings"](chat_id)
        columns = {
            "abuse": ("abuse_enabled", "abuse filter"),
            "flood": ("flood_enabled", "flood protection"),
            "games": ("games_enabled", "all games"),
            "numbergame": ("number_game_enabled", "Number Vault"),
            "wordgame": ("word_game_enabled", "Word Seek"),
            "ai": ("group_ai_enabled", "Gulabo's group conversation"),
            "welcome": ("welcome_enabled", "welcome messages"),
            "goodbye": ("goodbye_enabled", "goodbye messages"),
        }
        if action == "locks":
            locked = await namespace["get_group_locks"](chat_id)
            lock_names = [
                ("media", "Media"), ("photos", "Photos"), ("videos", "Videos"), ("gif", "GIFs"),
                ("stickers", "Stickers"), ("vn", "Voice notes"), ("audio", "Audio"),
                ("documents", "Documents"), ("text", "Text"), ("links", "Links"),
                ("forwards", "Forwards"), ("polls", "Polls"), ("contacts", "Contacts"),
                ("locations", "Locations"), ("all", "All messages"),
            ]
            rows = []
            for index in range(0, len(lock_names), 2):
                row = []
                for lock_type, label in lock_names[index:index + 2]:
                    state = "LOCKED" if lock_type in locked else "OPEN"
                    row.append(InlineKeyboardButton(f"{label} · {state}", callback_data=f"gp:lock:{lock_type}"))
                rows.append(row)
            rows.extend([
                [InlineKeyboardButton("Unlock all", callback_data="gp:unlockall")],
                [InlineKeyboardButton("Back to settings", callback_data="gp:back")],
            ])
            await msg.edit_text("🔒 **Message locks**\n\nChoose a type to toggle its lock. Locked content from non-admin members is removed; administrators and approved users are exempt.", reply_markup=InlineKeyboardMarkup(rows))
            await cq.answer()
            return True
        if action.startswith("lock:"):
            lock_type = action.split(":", 1)[1]
            if lock_type not in namespace["LOCK_TYPES"]:
                await cq.answer("Unknown lock type.", show_alert=True)
                return True
            locked = await namespace["get_group_locks"](chat_id)
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                if lock_type == "all" and lock_type in locked:
                    await db.execute("DELETE FROM group_message_locks WHERE chat_id=?", (chat_id,))
                    result = "All locks cleared."
                elif lock_type in locked:
                    await db.execute("DELETE FROM group_message_locks WHERE chat_id=? AND lock_type=?", (chat_id, lock_type))
                    result = f"{lock_type.title()} unlocked."
                else:
                    await db.execute("INSERT OR REPLACE INTO group_message_locks(chat_id,lock_type,set_by) VALUES (?,?,?)", (chat_id, lock_type, cq.from_user.id))
                    result = f"{lock_type.title()} locked."
                await db.commit()
            locked = await namespace["get_group_locks"](chat_id)
            lock_names = [
                ("media", "Media"), ("photos", "Photos"), ("videos", "Videos"), ("gif", "GIFs"),
                ("stickers", "Stickers"), ("vn", "Voice notes"), ("audio", "Audio"),
                ("documents", "Documents"), ("text", "Text"), ("links", "Links"),
                ("forwards", "Forwards"), ("polls", "Polls"), ("contacts", "Contacts"),
                ("locations", "Locations"), ("all", "All messages"),
            ]
            rows = []
            for index in range(0, len(lock_names), 2):
                rows.append([InlineKeyboardButton(f"{label} · {'LOCKED' if kind in locked else 'OPEN'}", callback_data=f"gp:lock:{kind}") for kind, label in lock_names[index:index + 2]])
            rows.extend([[InlineKeyboardButton("Unlock all", callback_data="gp:unlockall")], [InlineKeyboardButton("Back to settings", callback_data="gp:back")]])
            await msg.edit_text(f"🔒 **Message locks**\n\n{result}\n\nChoose a type to toggle its lock.", reply_markup=InlineKeyboardMarkup(rows))
            await audit(chat_id, "settings", f"Lock {lock_type} toggled by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "unlockall":
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("DELETE FROM group_message_locks WHERE chat_id=?", (chat_id,))
                await db.commit()
            locked = set()
            lock_names = [
                ("media", "Media"), ("photos", "Photos"), ("videos", "Videos"), ("gif", "GIFs"),
                ("stickers", "Stickers"), ("vn", "Voice notes"), ("audio", "Audio"),
                ("documents", "Documents"), ("text", "Text"), ("links", "Links"),
                ("forwards", "Forwards"), ("polls", "Polls"), ("contacts", "Contacts"),
                ("locations", "Locations"), ("all", "All messages"),
            ]
            rows = [[InlineKeyboardButton(f"{label} · OPEN", callback_data=f"gp:lock:{kind}") for kind, label in lock_names[index:index + 2]] for index in range(0, len(lock_names), 2)]
            rows.extend([[InlineKeyboardButton("Unlock all", callback_data="gp:unlockall")], [InlineKeyboardButton("Back to settings", callback_data="gp:back")]])
            await msg.edit_text("🔓 **All message locks cleared.**\n\nChoose a type to lock it.", reply_markup=InlineKeyboardMarkup(rows))
            await audit(chat_id, "settings", f"All content locks cleared by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "ruleshelp":
            await msg.edit_text("**Rules and message settings**\n\n• `/setrules <text>` saves group rules; members can use `/rules` to read them.\n• `/dlrules` clears the saved rules.\n• `/setslowmode <1–300 seconds|off>` controls how often each non-admin member may post.\n• `/setwelcome` and `/setgoodbye` edit join and leave messages.\n• `/abusewords` accepts a UTF-8 `.txt` upload for the custom phrase list.\n\nThese commands are also available without opening this panel.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to settings", callback_data="gp:back")]]))
            await cq.answer()
            return True
        if action == "slowmode":
            choices = [0, 5, 10, 15, 30, 60, 120, 300]
            current = int(settings["slowmode_seconds"] or 0)
            index = choices.index(current) if current in choices else 0
            value = choices[(index + 1) % len(choices)]
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET slowmode_seconds=? WHERE chat_id=?", (value, chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            label = "off" if value == 0 else f"{value} seconds per member"
            await msg.edit_text(f"⚙️ **{namespace['ff']('Group Settings')}**\n\nSlow mode set to **{label}**.", reply_markup=await panel_keyboard(chat_id, settings))
            await audit(chat_id, "settings", f"Slow mode set to {value}s by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "words":
            count = len(await namespace["group_words"](chat_id))
            text = (f"📄 **Abuse-word list ({count} custom entries)**\n\n"
                    "Add one phrase with `/addabuselist <word or phrase>`, or reply to a text message with `/addabuselist`. For bulk updates, upload a `.txt` document in this group with caption `/abusewords append` to add entries or `/abusewords replace` to replace the custom list. Use one phrase per line; `#` comments are ignored.\n\n"
                    "Buttons below let you view the list or request a clear confirmation.")
            markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("View list", callback_data="gp:listwords"), InlineKeyboardButton("Clear list…", callback_data="gp:clearask")],
                [InlineKeyboardButton("Back", callback_data="gp:back")],
            ])
            await msg.edit_text(text, reply_markup=markup)
            await cq.answer()
            return True
        if action == "listwords":
            words = await namespace["group_words"](chat_id)
            excerpt = "\n".join(f"• `{namespace['html'].escape(x)}`" for x in words[:40]) or "No custom phrases saved."
            extra = f"\n…plus {len(words)-40} more" if len(words)>40 else ""
            await msg.edit_text(f"**Custom abuse phrases**\n\n{excerpt}{extra}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="gp:words")]]))
            await cq.answer()
            return True
        if action == "clearask":
            await msg.edit_text("⚠️ **Clear all custom abuse phrases for this group?** Built-in terms are not changed.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Confirm clear", callback_data="gp:clearconfirm"),InlineKeyboardButton("Cancel", callback_data="gp:words")]]))
            await cq.answer()
            return True
        if action == "clearconfirm":
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                cur = await db.execute("DELETE FROM group_abuse_words WHERE chat_id=?", (chat_id,))
                await db.commit()
            namespace["_ABUSE_REGEX_CACHE"].pop(chat_id,None)
            await msg.edit_text(f"✅ Cleared {cur.rowcount} custom phrases. Add one phrase with `/addabuselist <word or phrase>` (or reply to text with `/addabuselist`), or upload a `.txt` with `/abusewords append` or `/abusewords replace`.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to settings", callback_data="gp:back")]]))
            await cq.answer()
            return True
        if action == "guide":
            await msg.edit_text("**Moderation quick controls**\n\n`/ban @username`, `/kick @username`, `/warn @username [reason]` · replies and numeric IDs also work\n`/tban` or `/dban` · temporary/delete ban\n`/tmute` or `/dmute` · timed/delete mute\n`/warnlimit` · threshold; `/warnaction` · automatic action; `/warnhistory`\n`/addblacklist`, `/rmblacklist`, `/blacklistaction`\n`/note`, `/get`, `/notes`, `/clear` · saved notes\n`/approve`, `/unapprove`, `/approved` · trusted-user list\n`/report` (reply), `/reports`, `/reportdone`\n`/exportsettings` · export; upload JSON with caption `/importsettings`\n`/disable`, `/enable`, `/disabled` · per-group command toggles\n`/logcategories`, `/logcategory`, `/setlog`\n`/adminlist`, `/promote`, `/demote`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to settings", callback_data="gp:back")]]))
            await cq.answer()
            return True
        if action == "back":
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nChoose a setting. Abuse: `{settings['abuse_action']}` · Flood: `{settings['flood_action']}` · Warnings: `{settings['warning_limit']}", reply_markup=await panel_keyboard(chat_id,settings))
            await cq.answer()
            return True
        if action in {"abuseaction", "floodaction"}:
            field, options = (("abuse_action", ["warn", "delete", "mute", "kick", "ban"]) if action == "abuseaction" else ("flood_action", ["delete", "warn", "mute", "ban"]))
            current = settings[field]
            new_value = options[(options.index(current) + 1) % len(options)] if current in options else options[0]
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute(f"UPDATE groups SET {field}=? WHERE chat_id=?", (new_value, chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\n{field.replace('_',' ').title()} changed to **{new_value.upper()}**.", reply_markup=await panel_keyboard(chat_id,settings))
            await audit(chat_id,"settings",f"{field} changed to {new_value} by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "floodlimit":
            choices = [(3, 5), (6, 8), (10, 10), (15, 15), (20, 20)]
            current = (int(settings["flood_limit"]), int(settings["flood_window_seconds"]))
            index = choices.index(current) if current in choices else -1
            count, seconds = choices[(index + 1) % len(choices)]
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET flood_limit=?,flood_window_seconds=? WHERE chat_id=?", (count, seconds, chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nFlood threshold set to **{count} messages in {seconds} seconds**.", reply_markup=await panel_keyboard(chat_id, settings))
            await audit(chat_id, "settings", f"Flood threshold changed to {count}/{seconds}s by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "aichance":
            choices = [0.0, 0.1, 0.25, 0.35, 0.5, 0.75, 0.8, 1.0]
            current = float(settings["group_ai_chance"])
            index = next((i for i, value in enumerate(choices) if abs(value - current) < 0.001), -1)
            value = choices[(index + 1) % len(choices)]
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET group_ai_chance=? WHERE chat_id=?", (value, chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            percent = round(value * 100)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nUnsolicited-reply chance is now **{percent}%** for unique substantive messages after about **40–50 group messages**. Direct mentions/replies still trigger immediately while group conversation is on.", reply_markup=await panel_keyboard(chat_id, settings))
            await audit(chat_id, "settings", f"Group companion reply chance changed to {percent}% by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "warnaction":
            choices = ["ban", "kick", "mute", "none"]
            current = str(settings["warning_action"]).casefold()
            index = choices.index(current) if current in choices else -1
            value = choices[(index + 1) % len(choices)]
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET warning_action=? WHERE chat_id=?", (value, chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nAutomatic warning action set to **{value.upper()}**.", reply_markup=await panel_keyboard(chat_id, settings))
            await audit(chat_id, "settings", f"Warning action changed to {value} by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action in {"warnminus", "warnplus"}:
            change = -1 if action == "warnminus" else 1
            value = max(1, min(20, int(settings["warning_limit"]) + change))
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET warning_limit=? WHERE chat_id=?", (value,chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nAutomatic warning threshold: **{value}**.", reply_markup=await panel_keyboard(chat_id,settings))
            await audit(chat_id,"settings",f"Warning limit changed to {value} by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action == "interval":
            choices = [30,60,120,240,360,720,1440]
            current = int(settings["number_game_interval_minutes"])
            value = choices[(choices.index(current)+1)%len(choices)] if current in choices else 120
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute("UPDATE groups SET number_game_interval_minutes=?,number_game_next_at=datetime('now',printf('+%d minutes',?)) WHERE chat_id=?", (value,value,chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\nScheduled number challenge interval: **{value} minutes**.", reply_markup=await panel_keyboard(chat_id,settings))
            await audit(chat_id,"settings",f"Number-game interval changed to {value} minutes by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        if action in columns:
            col,label=columns[action]
            new_value = 0 if settings[col] else 1
            async with aiosqlite.connect(namespace["DB_PATH"]) as db:
                await db.execute(f"UPDATE groups SET {col}=? WHERE chat_id=?", (new_value,chat_id))
                await db.commit()
            settings = await namespace["group_settings"](chat_id)
            await msg.edit_text(f"🛠 **{namespace['ff']('Group Settings')}**\n\n{label.title()} switched {'ON' if new_value else 'OFF'}.\n\nAbuse action: `{settings['abuse_action']}` · Flood action: `{settings['flood_action']}` · Warning threshold: `{settings['warning_limit']}`", reply_markup=await panel_keyboard(chat_id,settings))
            await audit(chat_id,"settings",f"{label} switched {'on' if new_value else 'off'} by `{cq.from_user.id}`")
            await cq.answer("Saved.")
            return True
        await cq.answer("Unknown panel option.", show_alert=True)
        return True

    g["handle_group_panel_callback"] = handle_panel_callback


def group_panel_callback(cq, namespace):
    return namespace["handle_group_panel_callback"](cq, namespace)
