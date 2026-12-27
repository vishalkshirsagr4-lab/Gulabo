#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════╗
║   ᴜ ʀ ᴀ ʀ ᴀ ᴋ ᴀ  ʙ ᴏ ᴛ  —  main.py               ║
║   Gulabo — Telegram community bot      ║
╚══════════════════════════════════════════════════════╝

HOW TO USE ON YOUR OWN PC / SERVER:
  1. pip install -r requirements.txt
  2. Fill in your credentials in the CONFIG section below
  3. python main.py

REPLIT: credentials come from Secrets (env vars)
"""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass
import asyncio
import aiosqlite
import aiohttp
import json
import random
import time
import logging
import re
import html
import inspect
import tempfile
from urllib.parse import urlsplit
from collections import Counter, defaultdict, deque
from pathlib import Path
from datetime import datetime, timedelta
from io import BytesIO

from pyrogram import Client, filters, enums, idle, StopPropagation
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, ChatPermissions, MessageEntity
)
from pyrogram.errors import FloodWait, ChatAdminRequired, UserAdminInvalid
import welcome_ui
from welcome_config import WELCOME_ANIMATION_URL

# ══════════════════════════════════════════════════════════════════
#   ██████╗ ██████╗ ███████╗██████╗ ███████╗███╗   ██╗████████╗
#  ██╔════╝██╔══██╗██╔════╝██╔══██╗██╔════╝████╗  ██║╚══██╔══╝
#  ██║     ██████╔╝█████╗  ██║  ██║█████╗  ██╔██╗ ██║   ██║
#  ██║     ██╔══██╗██╔══╝  ██║  ██║██╔══╝  ██║╚██╗██║   ██║
#  ╚██████╗██║  ██║███████╗██████╔╝███████╗██║ ╚████║   ██║
#   ╚═════╝╚═╝  ╚═╝╚══════╝╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝
#   ▼▼▼  CREDENTIALS .env YA HOST SECRETS MEIN SET KAREIN  ▼▼▼
# ══════════════════════════════════════════════════════════════════

# STEP 1 ➜ API_ID (number from https://my.telegram.org)
# Credentials must be supplied through environment variables or the host's secret store.
# Never put live tokens or API keys in source control.
API_ID = int(os.getenv("API_ID", "0") or 0)
API_HASH = os.getenv("API_HASH", "").strip()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY", "").strip()
POLLINATIONS_CHAT_MODEL = os.getenv("POLLINATIONS_CHAT_MODEL") or "openai/gpt-5.4-nano"
POLLINATIONS_TRANSCRIPTION_MODEL = os.getenv("POLLINATIONS_TRANSCRIPTION_MODEL") or "openai/whisper-large-v3"

# STEP 5 ➜ OWNER_ID (apni numeric Telegram USER ID; sirf isi ek jagah set karein)
# Example: OWNER_ID = 123456789  (bot ka ID ya group ID nahi)
OWNER_ID = os.getenv("OWNER_ID", "")

# Optional logging level: DEBUG, INFO, WARNING, ERROR
LOG_LEVEL = "INFO"


def resolve_owner_id(env_value, code_value=0) -> int:
    """Resolve owner ID from the configured integer/string value."""
    for raw in (env_value, code_value):
        text = str(raw or "").strip()
        if not text:
            continue
        try:
            user_id = int(text)
            if user_id > 0:
                return user_id
        except (TypeError, ValueError):
            continue
    return 0


OWNER_ID = resolve_owner_id(OWNER_ID)

# ══════════════════════════════════════════════════════════════════
#   ▲▲▲  SECRETS SOURCE CODE MEIN MAT RAKHEIN  ▲▲▲
# ══════════════════════════════════════════════════════════════════

_PROJECT_DIR = Path(__file__).resolve().parent
_configured_db_path = os.getenv("DB_PATH", "").strip()
_db_path = Path(_configured_db_path).expanduser() if _configured_db_path else (_PROJECT_DIR / "data" / "gulabo.db")
if not _db_path.is_absolute():
    _db_path = _PROJECT_DIR / _db_path
DB_PATH = str(_db_path.resolve())
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
ASSET_DIR = Path(__file__).resolve().parent / "assets"
NUMBER_CARD_PATH = ASSET_DIR / "number_challenge.png"
START_TIME = time.time()

# ─── VALIDATION + LOGGING ─────────────────────────────────────────
logging.basicConfig(
    level=str(LOG_LEVEL or "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gulabo")

# ─── FANCY FONT ENGINE ───────────────────────────────────────────
_SC = {
    'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ꜰ','g':'ɢ','h':'ʜ',
    'i':'ɪ','j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴩ',
    'q':'ǫ','r':'ʀ','s':'ꜱ','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x',
    'y':'ʏ','z':'ᴢ',
    '0':'𝟶','1':'𝟷','2':'𝟸','3':'𝟹','4':'𝟺','5':'𝟻',
    '6':'𝟼','7':'𝟽','8':'𝟾','9':'𝟿',
}
def ff(text: str) -> str:
    """Apply a restrained small-caps treatment to short UI labels and headings."""
    return "".join(_SC.get(char.lower(), char) for char in str(text))


_STYLE_PRESERVE = re.compile(
    r"```[\s\S]*?```|`[^`\n]*`|https?://[^\s<>()]+|tg://[^\s<>()]+|"
    r"(?<![\w])/[A-Za-z][A-Za-z0-9_]*(?:@[A-Za-z0-9_]+)?|"
    r"(?<![\w])@[A-Za-z0-9_]{3,}|"
    r"\{[A-Za-z_][A-Za-z0-9_.:-]*\}|"
    r"<[^>]+>|"
    r"&(?:[A-Za-z][A-Za-z0-9]+|#\d+|#x[0-9A-Fa-f]+);"
)


def _build_unicode_font(upper_start: int, lower_start: int) -> dict:
    upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    lower = "abcdefghijklmnopqrstuvwxyz"
    return {
        **{ord(c): chr(upper_start + i) for i, c in enumerate(upper)},
        **{ord(c): chr(lower_start + i) for i, c in enumerate(lower)},
    }


_FONT_BOLD = _build_unicode_font(0x1D400, 0x1D41A)
_FONT_SANS_BOLD = _build_unicode_font(0x1D5D4, 0x1D5EE)
_FONT_BOLD_ITALIC = _build_unicode_font(0x1D468, 0x1D482)
_FONT_MONO = _build_unicode_font(0x1D670, 0x1D68A)
_FONT_STYLES = ({ord(char): value for key, value in _SC.items() for char in (key, key.upper())}, _FONT_BOLD, _FONT_SANS_BOLD, _FONT_BOLD_ITALIC, _FONT_MONO)

def _response_style(text: str) -> int:
    """Choose a consistent font family from the response category."""
    value = str(text or "").casefold()
    if any(x in value for x in ("permission denied", "failed", "error", "invalid", "not allowed", "❌")):
        return 1
    if any(x in value for x in ("warning", "disabled", "⚠️", "caution")):
        return 2
    if any(x in value for x in ("setting", "configuration", "preferences", "⚙️")):
        return 4
    if any(x in value for x in ("command", "database", "callback", "id:", "api", "ᴅʙ")):
        return 4
    if any(x in value for x in ("welcome", "saved", "success", "completed", "✅", "🎉")):
        return 0
    if any(x in value for x in ("information", "no ", "found", "ℹ️", "rules", "notice")):
        return 3
    return 0


def stylize_output(text: str, style: int | None = None) -> str:
    """Style ordinary response prose while preserving technical and dynamic tokens."""
    if not isinstance(text, str) or not text:
        return text
    font = _FONT_STYLES[_response_style(text) if style is None else style % len(_FONT_STYLES)]
    parts, cursor = [], 0
    for match in _STYLE_PRESERVE.finditer(text):
        parts.append(text[cursor:match.start()].translate(font))
        parts.append(match.group(0))
        cursor = match.end()
    parts.append(text[cursor:].translate(font))
    return "".join(parts)


_HTML_TOKEN = re.compile(r"(<[^>]*>|&(?:[A-Za-z][A-Za-z0-9]+|#\d+|#x[0-9A-Fa-f]+);)")
def stylize_html_output(text: str, style: int | None = None) -> str:
    """Style HTML text nodes only; preserve tags, entities, links and code verbatim."""
    if not isinstance(text, str) or not text:
        return text
    if style is None:
        style = _response_style(re.sub(r"<[^>]*>", " ", text))
    else:
        style = style % len(_FONT_STYLES)
    font = _FONT_STYLES[style]
    output, cursor = [], 0
    protected = []
    for token in _HTML_TOKEN.finditer(text):
        if cursor < token.start():
            chunk = text[cursor:token.start()]
            if any(tag in protected for tag in ("code", "pre", "a")):
                output.append(chunk)
            else:
                output.append(stylize_output(chunk, style))
        value = token.group(0)
        if value.startswith("<"):
            closing = re.match(r"</\s*([a-zA-Z0-9]+)", value)
            opening = re.match(r"<\s*([a-zA-Z0-9]+)", value)
            if closing:
                tag = closing.group(1).lower()
                if tag in protected:
                    protected.reverse()
                    if tag in protected:
                        protected.remove(tag)
                    protected.reverse()
            elif opening:
                tag = opening.group(1).lower()
                if tag in {"code", "pre", "a"} and not value.rstrip().endswith("/>"):
                    protected.append(tag)
            output.append(value)
        else:
            output.append(value)
        cursor = token.end()
    if cursor < len(text):
        chunk = text[cursor:]
        output.append(chunk if any(tag in protected for tag in ("code", "pre", "a")) else stylize_output(chunk, style))
    return "".join(output)

# ─── POLLINATIONS GROUP CHAT + TRANSCRIPTION ────────────────────────
POLLINATIONS_CHAT_URL = "https://gen.pollinations.ai/v1/chat/completions"
POLLINATIONS_TRANSCRIPTION_URL = "https://gen.pollinations.ai/v1/audio/transcriptions"

GROUP_CHAT_SYSTEM = (
    "You are Gulabo, a friendly and natural member of this Telegram group. Your name is Gulabo. "
    "Write like a real chat message: short, sweet, casual and specific to what was just said. Usually use one short sentence; use two only when needed. "
    "Match the latest speaker's language and script. Understand Hinglish, Hindi, Kannada, English, slang, typos, jokes and emojis. "
    "Read the recent group conversation before replying. Remember who said each thing, answer the actual question, and use relevant context instead of giving generic explanations. "
    "For casual questions like 'kya kar rahi ho?', answer simply and naturally, not with a speech about watching the group or being a companion. "
    "Do not introduce yourself again after every message. Do not add headings, a bio, a summary, a list of conversation topics, or a follow-up question unless it genuinely fits. "
    "Avoid corporate/customer-support language, robotic phrases, repeated catchphrases, excessive emojis and fancy Unicode lettering. Use ordinary readable text. "
    "Do not announce that you are AI unless someone asks; if asked directly, be honest that you are an AI-powered bot named Gulabo. Never claim to be a human or invent real-world experiences. "
    "Keep the conversation respectful, age-appropriate and non-romantic. "
)


def split_telegram_text(text: str, limit: int = 4000) -> list[str]:
    """Split long plain-text replies at paragraph/word boundaries."""
    text = str(text or "").strip()
    if not text:
        return []
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit + 1)
        if cut < int(limit * 0.55):
            cut = text.rfind(" ", 0, limit + 1)
        if cut < int(limit * 0.55):
            cut = limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks


def configured_ai_provider_order():
    """Return the configured text provider; Pollinations is the sole provider."""
    return ["pollinations"] if POLLINATIONS_API_KEY else []


async def pollinations_chat_completion(system, messages, max_tokens=350):
    if not POLLINATIONS_API_KEY:
        raise RuntimeError("Pollinations API key is not configured")
    payload = {
        "model": POLLINATIONS_CHAT_MODEL,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_tokens": max_tokens,
        "reasoning_effort": "none",
    }
    headers = {
        "Authorization": f"Bearer {POLLINATIONS_API_KEY}",
        "Content-Type": "application/json",
    }
    timeout = aiohttp.ClientTimeout(total=45)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(POLLINATIONS_CHAT_URL, headers=headers, json=payload) as response:
            if response.status >= 400:
                detail = (await response.text())[:600]
                raise RuntimeError(f"Pollinations chat returned HTTP {response.status}: {detail}")
            data = await response.json(content_type=None)
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Pollinations returned no chat choices")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Pollinations returned an empty or invalid response")
    return content.strip()


async def generate_ai_text(system, messages, max_tokens=350, temperature=0.75, top_p=0.9):
    """Send one OpenAI-compatible Pollinations chat request without provider fallback."""
    if not configured_ai_provider_order():
        raise RuntimeError("Pollinations chat is not configured")
    try:
        return await pollinations_chat_completion(system, messages, max_tokens)
    except Exception as exc:
        logger.warning(
            "Pollinations chat completion failed (%s)", type(exc).__name__,
        )
        raise RuntimeError("Pollinations could not complete the request") from None


GROUP_CONTEXT = defaultdict(lambda: deque(maxlen=30))
GROUP_CONTEXT_LOCKS = defaultdict(asyncio.Lock)
GROUP_AI_LOCKS = defaultdict(asyncio.Lock)
DM_CONTEXT = defaultdict(lambda: deque(maxlen=20))
DM_CONTEXT_LOCKS = defaultdict(asyncio.Lock)
AI_RECENT_ANSWERS = defaultdict(lambda: deque(maxlen=6))
GROUP_AUTO_REPLY_COUNTS = defaultdict(int)
GROUP_REACTION_LAST = defaultdict(float)
GROUP_REACTION_COOLDOWN_SECONDS = 30
GROUP_REACTION_CHANCE = 0.12
GROUP_AUTO_REPLY_THRESHOLDS = defaultdict(lambda: random.randint(8, 14))
GROUP_RECENT_AUTO_REPLY_TEXTS = defaultdict(lambda: deque(maxlen=120))
LOW_EFFORT_GREETINGS = {
    "hi", "hii", "hiii", "hello", "helloo", "hey", "heyy", "heyyy", "gm",
    "good morning", "good afternoon", "good evening", "good night", "gn",
    "salam", "salaam", "assalamualaikum", "namaste", "hola",
}
BOT_USERNAME = None
BOT_USER_ID = None
BOT_PUBLIC_LINKS = {"help_url": "", "support_url": "", "updates_url": "", "discussion_url": ""}
BOT_MEDIA_SETTINGS = {"start_media": None, "group_added_media": None}
GULABO_REACTIONS = ("🌷", "🦋", "💖", "✨", "💫", "🌸")
OWNER_LINK_EDIT = {}
OWNER_MEDIA_EDIT = {}
OWNER_BROADCAST_MODE = {}
OWNER_BROADCAST_DRAFTS = {}
OWNER_PANEL_INPUT = {}
OWNER_BAN_CONFIRM = {}


async def remember_group_message(chat_id: int, user_id: int, speaker: str, content: str, role: str = "user"):
    """Persist a bounded rolling group transcript so context survives restarts."""
    clean = re.sub(r"\s+", " ", str(content or "")).strip()[:1500]
    if not clean:
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO group_conversation_memory(chat_id,user_id,speaker,role,content) VALUES (?,?,?,?,?)",
            (chat_id, user_id, speaker[:100], role, clean),
        )
        await db.execute(
            "DELETE FROM group_conversation_memory WHERE chat_id=? AND id NOT IN "
            "(SELECT id FROM group_conversation_memory WHERE chat_id=? ORDER BY id DESC LIMIT 100)",
            (chat_id, chat_id),
        )
        await db.execute("DELETE FROM group_conversation_memory WHERE ts < datetime('now','-30 days')")
        await db.commit()


async def remember_user_facts(user_id: int, chat_id: int, text: str):
    """Remember only clear first-person facts/preferences explicitly shared by the member."""
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    if not raw or len(raw) > 1200:
        return
    patterns = (
        r"\bmy name is ([^.!?,]{2,60})",
        r"\bi(?:'m| am) from ([^.!?,]{2,60})",
        r"\bi study ([^.!?,]{2,80})",
        r"\bi(?:'m| am) studying ([^.!?,]{2,80})",
        r"\bi work (?:as|at) ([^.!?,]{2,80})",
        r"\bmy favourite (?:language|food|colour|color|game|sport|subject) is ([^.!?,]{2,60})",
        r"\bmy favorite (?:language|food|color|game|sport|subject) is ([^.!?,]{2,60})",
        r"\bi like ([^.!?,]{2,80})",
        r"\bi love ([^.!?,]{2,80})",
    )
    found = []
    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)
        if match:
            fact = re.sub(r"\s+", " ", match.group(0)).strip(" .,!?:;")
            if len(fact) >= 5:
                found.append(fact[:160])
    if not found:
        return
    async with aiosqlite.connect(DB_PATH) as db:
        for fact in found:
            await db.execute(
                "INSERT INTO user_conversation_facts(user_id,fact,source_chat_id,updated_at) "
                "VALUES (?,?,?,datetime('now')) ON CONFLICT(user_id,fact) DO UPDATE SET "
                "source_chat_id=excluded.source_chat_id, updated_at=datetime('now')",
                (user_id, fact, chat_id),
            )
        await db.execute(
            "DELETE FROM user_conversation_facts WHERE user_id=? AND fact NOT IN "
            "(SELECT fact FROM user_conversation_facts WHERE user_id=? ORDER BY updated_at DESC LIMIT 20)",
            (user_id, user_id),
        )
        await db.commit()


async def load_group_memory(chat_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT speaker,role,content FROM group_conversation_memory WHERE chat_id=? ORDER BY id DESC LIMIT 18",
            (chat_id,),
        ) as cur:
            messages = [dict(row) for row in await cur.fetchall()]
        async with db.execute(
            "SELECT fact FROM user_conversation_facts WHERE user_id=? ORDER BY updated_at DESC LIMIT 12",
            (user_id,),
        ) as cur:
            facts = [row[0] for row in await cur.fetchall()]
    messages.reverse()
    return messages, facts


async def gulabo_group_reply(chat_id: int, speaker: str, user_text: str, user_id: int = None) -> str:
    """Generate a natural group reply using persistent recent chat and member-specific facts."""
    async with GROUP_AI_LOCKS[chat_id]:
        persisted, facts = await load_group_memory(chat_id, user_id) if user_id else ([], [])
        async with GROUP_CONTEXT_LOCKS[chat_id]:
            history = GROUP_CONTEXT[chat_id]
            latest = f"{speaker}: {user_text[:1500]}"
            if not history or history[-1].get("role") != "user" or history[-1].get("content") != latest:
                history.append({"role": "user", "content": latest})
            context_snapshot = [
                {"role": row["role"], "content": f"{row['speaker']}: {row['content']}" if row["role"] == "user" else row["content"]}
                for row in persisted
            ] if persisted else list(history)[-12:]
            latest_content = f"{speaker}: {user_text[:1500]}"
            if not context_snapshot or context_snapshot[-1].get("content") != latest_content:
                context_snapshot.append({"role": "user", "content": latest_content})
            context_snapshot = context_snapshot[-18:]
            recent = list(AI_RECENT_ANSWERS[chat_id])

        style = "Keep this reply compact: aim for 5–20 words for casual chat, and only go longer when the user asks for an explanation."
        system = GROUP_CHAT_SYSTEM + "\n" + style
        system += "\nUse the group transcript to understand who said what. Never attribute one member's facts to another."
        if facts:
            system += "\nUseful facts this member has explicitly shared before: " + "; ".join(facts)
        if recent:
            system += "\nAvoid repeating these recent Gulabo replies: " + " | ".join(recent[-4:])
        try:
            reply = await generate_ai_text(system, context_snapshot, max_tokens=120)
            if not reply:
                raise RuntimeError("Pollinations returned an empty response")
            async with GROUP_CONTEXT_LOCKS[chat_id]:
                AI_RECENT_ANSWERS[chat_id].append(reply[:500])
                GROUP_CONTEXT[chat_id].append({"role": "assistant", "content": reply[:4000]})
            await remember_group_message(chat_id, None, "Gulabo", reply, role="assistant")
            return reply
        except Exception as exc:
            logger.warning("Group AI failed for chat %s (%s)", chat_id, type(exc).__name__)
            return "Abhi mera reply generate nahi ho pa raha—thodi der baad phir try karna."


async def gulabo_private_reply(user_id: int, speaker: str, user_text: str) -> str:
    """Generate a private, user-specific reply from a short in-memory conversation window."""
    async with DM_CONTEXT_LOCKS[user_id]:
        history = DM_CONTEXT[user_id]
        history.append({"role": "user", "content": f"{speaker}: {user_text[:2000]}"})
        context_snapshot = list(history)[-16:]
        system = (
            "You are Gulabo, a warm, natural and thoughtful Telegram chat companion. "
            "Talk like a relaxed, attentive conversational partner, not a helpdesk or scripted chatbot. "
            "Match the user's language, script, tone and level of formality. They may use English, Hinglish, Hindi, Kannada, slang, abbreviations, typos or emojis; follow their lead without forcing slang. "
            "Remember details only from the conversation messages provided in this chat context. Use them naturally to understand follow-ups and adapt your wording, interests and level of detail. "
            "Respond to what the user actually said. Be concise for casual chat and more detailed when they ask for an explanation. "
            "Do not repeat generic greetings, overuse the user's name, or end every reply with a question. "
            "Be supportive without pretending to have human feelings, a body, offline experiences or a real-life relationship. Never claim to be human; if asked, be transparent that you are Gulabo, an AI-powered chat companion. "
            "Keep the conversation respectful, non-romantic and age-appropriate. Do not invent facts or claim to have taken actions you did not take. "
            "If you are unsure, say so naturally instead of bluffing."
        )
        try:
            reply = await generate_ai_text(system, context_snapshot, max_tokens=500)
            if not reply:
                raise RuntimeError("Pollinations returned an empty response")
            history.append({"role": "assistant", "content": reply[:4000]})
            return reply
        except Exception as exc:
            logger.warning("Private AI failed for user %s (%s)", user_id, type(exc).__name__)
            # Remove the unanswered turn so the next message is not built on a failed exchange.
            if history and history[-1].get("role") == "user":
                history.pop()
            return "I'm having trouble generating a reply right now. Please try again in a moment."


async def transcribe_voice(file_path: str) -> str:
    """Transcribe Telegram OGG/Opus voice notes using Pollinations Whisper."""
    if not POLLINATIONS_API_KEY:
        raise RuntimeError("Voice transcription requires POLLINATIONS_API_KEY.")
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError("Voice transcription requires the imageio-ffmpeg package.") from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    timeout = aiohttp.ClientTimeout(total=90)
    with tempfile.TemporaryDirectory(prefix="gulabo-audio-") as temp_dir:
        wav_path = os.path.join(temp_dir, "voice.wav")
        process = await asyncio.create_subprocess_exec(
            ffmpeg, "-nostdin", "-y", "-i", file_path,
            "-vn", "-ac", "1", "-ar", "16000", wav_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _stdout, stderr = await process.communicate()
        if process.returncode != 0 or not os.path.exists(wav_path):
            detail = stderr.decode("utf-8", errors="replace")[-500:]
            raise RuntimeError(f"Could not convert Telegram voice note for transcription: {detail}")

        headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"}
        form = aiohttp.FormData()
        with open(wav_path, "rb") as audio_file:
            form.add_field("file", audio_file, filename="voice.wav", content_type="audio/wav")
            form.add_field("model", POLLINATIONS_TRANSCRIPTION_MODEL)
            form.add_field("response_format", "json")
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(POLLINATIONS_TRANSCRIPTION_URL, headers=headers, data=form) as response:
                    if response.status >= 400:
                        detail = (await response.text())[:600]
                        raise RuntimeError(f"Pollinations transcription returned HTTP {response.status}: {detail}")
                    data = await response.json(content_type=None)
    transcript = data.get("text", "") if isinstance(data, dict) else ""
    if not isinstance(transcript, str) or not transcript.strip():
        raise RuntimeError("Pollinations returned an empty transcription")
    return transcript.strip()


# ─── DATABASE ────────────────────────────────────────────────────
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                first_name  TEXT,
                credits     INTEGER DEFAULT 30,
                coins       INTEGER DEFAULT 0,
                daily_last  TEXT,
                work_last   TEXT,
                crime_last  TEXT,
                rob_last    TEXT,
                protect_until TEXT,
                warnings    INTEGER DEFAULT 0,
                joined_at   TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS group_conversation_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                user_id INTEGER,
                speaker TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                content TEXT NOT NULL,
                ts TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_group_memory_chat_time ON group_conversation_memory(chat_id, id);
            CREATE TABLE IF NOT EXISTS user_conversation_facts (
                user_id INTEGER NOT NULL,
                fact TEXT NOT NULL,
                source_chat_id INTEGER,
                updated_at TEXT DEFAULT (datetime('now')),
                PRIMARY KEY(user_id, fact)
            );
            CREATE INDEX IF NOT EXISTS idx_user_facts_user ON user_conversation_facts(user_id);
            CREATE TABLE IF NOT EXISTS groups (
                chat_id         INTEGER PRIMARY KEY,
                welcome_enabled INTEGER DEFAULT 1,
                welcome_text    TEXT DEFAULT '🌷 <b>Welcome, {mention}!</b>\n\n<blockquote>Gulabo is happy to have you in <b>{chatname}</b>. Be kind, stay active &amp; enjoy!</blockquote>',
                welcome_media_type TEXT,
                welcome_media_file_id TEXT,
                welcome_buttons TEXT DEFAULT '[]',
                goodbye_enabled INTEGER DEFAULT 1,
                goodbye_text    TEXT DEFAULT '👋 <b>Goodbye, {mention}!</b>\n\n<blockquote>Thanks for being part of <b>{chatname}</b>. Take care!</blockquote>',
                abuse_action    TEXT DEFAULT 'warn',
                abuse_enabled   INTEGER DEFAULT 1,
                group_ai_enabled INTEGER DEFAULT 1,
                group_ai_chance  REAL DEFAULT 0.35,
                group_last_activity TEXT,
                games_enabled INTEGER DEFAULT 1,
                number_game_enabled INTEGER DEFAULT 1,
                number_game_interval_minutes INTEGER DEFAULT 120,
                number_game_next_at TEXT,
                word_game_enabled INTEGER DEFAULT 1,
                flood_enabled INTEGER DEFAULT 0,
                flood_limit INTEGER DEFAULT 6,
                flood_window_seconds INTEGER DEFAULT 8,
                flood_action TEXT DEFAULT 'delete',
                rules_text TEXT DEFAULT '',
                slowmode_seconds INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS group_message_locks (
                chat_id INTEGER NOT NULL,
                lock_type TEXT NOT NULL,
                set_by INTEGER NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                PRIMARY KEY(chat_id, lock_type)
            );
            CREATE TABLE IF NOT EXISTS group_user_warnings (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                warnings INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT DEFAULT (datetime('now')),
                PRIMARY KEY(chat_id, user_id)
            );
            CREATE INDEX IF NOT EXISTS idx_group_warnings_user ON group_user_warnings(chat_id, warnings);
            CREATE TABLE IF NOT EXISTS group_abuse_words (
                chat_id INTEGER NOT NULL,
                word TEXT NOT NULL COLLATE NOCASE,
                PRIMARY KEY(chat_id, word)
            );
            CREATE TABLE IF NOT EXISTS group_filters (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id  INTEGER,
                keyword  TEXT,
                response TEXT,
                UNIQUE(chat_id, keyword)
            );
            CREATE TABLE IF NOT EXISTS banned_users (
                user_id  INTEGER PRIMARY KEY,
                reason   TEXT,
                banned_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS chat_history (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id  INTEGER,
                role     TEXT,
                content  TEXT,
                ts       TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS group_activity (
                chat_id    INTEGER NOT NULL,
                user_id    INTEGER NOT NULL,
                username   TEXT,
                first_name TEXT,
                last_seen  TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (chat_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS bot_admins (
                user_id  INTEGER PRIMARY KEY,
                added_by INTEGER NOT NULL,
                added_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS group_games (
                chat_id INTEGER NOT NULL,
                game_type TEXT NOT NULL,
                answer TEXT NOT NULL,
                started_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1,
                PRIMARY KEY(chat_id, game_type)
            );
            CREATE TABLE IF NOT EXISTS group_game_scores (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                display_name TEXT NOT NULL,
                points INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(chat_id, user_id)
            );
            CREATE INDEX IF NOT EXISTS idx_group_games_active ON group_games(active, expires_at);
            CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        """)
        # Fail immediately if the core schema was not created in this database.
        async with db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='groups'") as cur:
            if await cur.fetchone() is None:
                raise RuntimeError(f"Database initialization did not create the groups table: {DB_PATH}")

        # Backward-compatible schema upgrades for existing databases.
        user_cols = {r[1] for r in await (await db.execute("PRAGMA table_info(users)")).fetchall()}
        for name, definition in {"credits": "INTEGER DEFAULT 30", "coins": "INTEGER DEFAULT 0"}.items():
            if name not in user_cols:
                await db.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")
        if "protect_until" not in user_cols:
            await db.execute("ALTER TABLE users ADD COLUMN protect_until TEXT")
        cols = {r[1] for r in await (await db.execute("PRAGMA table_info(groups)")).fetchall()}
        for name, definition in {
            "welcome_media_type": "TEXT",
            "welcome_media_file_id": "TEXT",
            "welcome_buttons": "TEXT DEFAULT '[]'",
            "goodbye_enabled": "INTEGER DEFAULT 1",
            "goodbye_text": "TEXT DEFAULT 'Goodbye, {first}! 👋'",
            "abuse_action": "TEXT DEFAULT 'warn'",
            "abuse_enabled": "INTEGER DEFAULT 1",
            "group_ai_enabled": "INTEGER DEFAULT 1",
            "group_ai_chance": "REAL DEFAULT 0.35",
            "group_last_activity": "TEXT",
            "games_enabled": "INTEGER DEFAULT 1",
            "number_game_enabled": "INTEGER DEFAULT 1",
            "number_game_interval_minutes": "INTEGER DEFAULT 120",
            "number_game_next_at": "TEXT",
            "word_game_enabled": "INTEGER DEFAULT 1",
            "flood_enabled": "INTEGER DEFAULT 0",
            "flood_limit": "INTEGER DEFAULT 6",
            "flood_window_seconds": "INTEGER DEFAULT 8",
            "flood_action": "TEXT DEFAULT 'delete'",
            "rules_text": "TEXT DEFAULT ''",
            "slowmode_seconds": "INTEGER DEFAULT 0",
        }.items():
            if name not in cols:
                await db.execute(f"ALTER TABLE groups ADD COLUMN {name} {definition}")
        await db.execute(
            "UPDATE groups SET welcome_text=? WHERE welcome_text LIKE '🌸 Welcome,%'",
            ("🌷 <b>Welcome, {mention}!</b>\n\n<blockquote>Gulabo is happy to have you in <b>{chatname}</b>. Be kind, stay active &amp; enjoy!</blockquote>",)
        )
        await db.execute(
            "UPDATE groups SET goodbye_text=? WHERE goodbye_text='Goodbye, {first}! 👋'",
            ("👋 <b>Goodbye, {mention}!</b>\n\n<blockquote>Thanks for being part of <b>{chatname}</b>. Take care!</blockquote>",)
        )
        for key in ("help_url", "support_url", "updates_url", "discussion_url"):
            await db.execute("INSERT OR IGNORE INTO bot_settings(key,value) VALUES (?, '')", (key,))
        async with db.execute("SELECT value FROM bot_settings WHERE key='group_ai_defaults_v2'") as cur:
            group_ai_defaults_migrated = await cur.fetchone()
        if not group_ai_defaults_migrated:
            # Upgrade groups that still had the previous untouched 35% default.
            await db.execute("UPDATE groups SET group_ai_chance=0.8 WHERE group_ai_chance=0.35")
            await db.execute("INSERT INTO bot_settings(key,value) VALUES ('group_ai_defaults_v2','1')")
        async with db.execute("SELECT value FROM bot_settings WHERE key='group_ai_defaults_v3'") as cur:
            group_ai_defaults_v3_migrated = await cur.fetchone()
        if not group_ai_defaults_v3_migrated:
            # Restore the requested 35% default for groups still on the prior untouched 80% default.
            await db.execute("UPDATE groups SET group_ai_chance=0.35 WHERE group_ai_chance=0.8")
            await db.execute("INSERT INTO bot_settings(key,value) VALUES ('group_ai_defaults_v3','1')")
        await db.commit()
    await load_bot_public_links()
    await load_custom_fun_stickers()

async def load_bot_public_links():
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute("SELECT key,value FROM bot_settings")).fetchall()
    for key, value in rows:
        if key in BOT_PUBLIC_LINKS:
            BOT_PUBLIC_LINKS[key] = value or ""
        elif key in BOT_MEDIA_SETTINGS:
            if value:
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, dict) and parsed.get("media_type") in {"photo", "video", "animation"} and parsed.get("file_id"):
                        BOT_MEDIA_SETTINGS[key] = {"media_type": parsed["media_type"], "file_id": parsed["file_id"]}
                        continue
                except (TypeError, ValueError):
                    pass
            BOT_MEDIA_SETTINGS[key] = None

async def set_bot_setting(key: str, value: str):
    if key not in BOT_PUBLIC_LINKS:
        raise ValueError("Unknown bot setting")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO bot_settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        await db.commit()
    BOT_PUBLIC_LINKS[key] = value


async def set_bot_media(slot: str, media_type: str | None = None, file_id: str | None = None):
    if slot not in BOT_MEDIA_SETTINGS:
        raise ValueError("Unknown media slot")
    if not media_type or not file_id:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM bot_settings WHERE key=?", (slot,))
            await db.commit()
        BOT_MEDIA_SETTINGS[slot] = None
        return
    if media_type not in {"photo", "video", "animation"}:
        raise ValueError("Unsupported media type")
    payload = {"media_type": media_type, "file_id": file_id}
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO bot_settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (slot, json.dumps(payload)),
        )
        await db.commit()
    BOT_MEDIA_SETTINGS[slot] = payload

async def ensure_user(user_id: int, username: str = None, first_name: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?,?,?)",
            (user_id, username, first_name)
        )
        await db.execute(
            "UPDATE users SET username=COALESCE(?,username), first_name=COALESCE(?,first_name), "
            "credits=COALESCE(credits,30), coins=COALESCE(coins,0) WHERE user_id=?",
            (username, first_name, user_id)
        )
        await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

async def update_credits(user_id: int, delta: int):
    # Upsert first so an economy operation can never silently update zero rows.
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id, credits, coins) VALUES (?,30,0)", (user_id,))
        await db.execute(
            "UPDATE users SET credits=MAX(0,COALESCE(credits,0)+?) WHERE user_id=?",
            (int(delta), user_id),
        )
        await db.commit()
    return await get_user(user_id)

async def update_coins(user_id: int, delta: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id, credits, coins) VALUES (?,30,0)", (user_id,))
        await db.execute(
            "UPDATE users SET coins=MAX(0,COALESCE(coins,0)+?) WHERE user_id=?",
            (int(delta), user_id),
        )
        await db.commit()
    return await get_user(user_id)

async def set_cooldown(user_id: int, field: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {field}=datetime('now') WHERE user_id=?", (user_id,))
        await db.commit()

async def get_all_users() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id FROM users") as cur:
            return [r[0] for r in await cur.fetchall()]


async def get_all_groups() -> list:
    """Return groups known to this bot; failed sends to groups it has left count as failures."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT chat_id FROM groups ORDER BY chat_id") as cur:
            return [int(row[0]) for row in await cur.fetchall()]


async def get_broadcast_targets(audience: str) -> tuple[list, int, int]:
    if audience not in {"users", "groups", "both"}:
        raise ValueError("Unknown broadcast audience.")
    users = await get_all_users() if audience in {"users", "both"} else []
    groups = await get_all_groups() if audience in {"groups", "both"} else []
    targets = [("user", int(user_id)) for user_id in users]
    targets.extend(("group", int(chat_id)) for chat_id in groups)
    return targets, len(users), len(groups)


def parse_broadcast_button(value: str) -> tuple[str, str]:
    parts = (value or "").split("|", 1)
    if len(parts) != 2:
        raise ValueError("Use the format: Button label | https://example.com")
    label, url = (part.strip() for part in parts)
    parsed = urlsplit(url)
    if not label or len(label) > 64:
        raise ValueError("Button labels must contain 1–64 characters.")
    if (len(url) > 512 or parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or any(char.isspace() for char in url)):
        raise ValueError("Use a valid HTTPS URL, such as https://example.com.")
    return label, url


def broadcast_inline_markup(buttons: list) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None
    rows = []
    for index in range(0, len(buttons), 2):
        rows.append([InlineKeyboardButton(label, url=url) for label, url in buttons[index:index + 2]])
    return InlineKeyboardMarkup(rows)


async def detect_broadcast_format(text: str, entities=None) -> tuple[enums.ParseMode, list, str]:
    """Prefer Telegram's native entities, otherwise parse recognizable HTML/Markdown; invalid markup stays literal."""
    if entities:
        return enums.ParseMode.DISABLED, list(entities), "Telegram formatting"
    candidates = []
    if re.search(r"</?(?:b|strong|i|em|u|ins|s|strike|del|code|pre|a|blockquote|tg-spoiler)(?:\s|>|/)", text, re.IGNORECASE):
        candidates.append((enums.ParseMode.HTML, "HTML"))
    markdown_pattern = r"(?<!\\)(?:\*\*[^*\n][\s\S]*?\*\*|__[^_\n][\s\S]*?__|`[^`\n]+`|\[[^\]\n]+\]\([^)\s]+\))"
    if re.search(markdown_pattern, text):
        candidates.append((enums.ParseMode.MARKDOWN, "Telegram Markdown"))
    for mode, label in candidates:
        try:
            parsed = await app.parser.parse(text, mode)
            if parsed.get("entities"):
                return mode, [], label
        except Exception:
            continue
    return enums.ParseMode.DISABLED, [], "Plain text"


def broadcast_compose_keyboard(button_count: int, media_type: str | None = None) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton("Add URL button", callback_data="owner:broadcast_add_button")]]
    if media_type in {"photo", "video", "animation", "document", "audio", "voice"}:
        rows.append([InlineKeyboardButton("Add / edit caption", callback_data="owner:broadcast_caption")])
    if button_count:
        rows.append([InlineKeyboardButton("Remove last button", callback_data="owner:broadcast_remove_button")])
    rows.append([InlineKeyboardButton("Choose audience", callback_data="owner:broadcast_choose_audience")])
    rows.append([InlineKeyboardButton("Cancel", callback_data="owner:broadcast_cancel")])
    return InlineKeyboardMarkup(rows)


def broadcast_media_type(message: Message) -> str | None:
    for field in ("photo", "video", "animation", "document", "audio", "voice", "video_note", "sticker", "poll", "contact", "location", "venue"):
        if getattr(message, field, None) is not None:
            return field
    return None


def broadcast_preview_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Use media without caption", callback_data="owner:broadcast_skip_caption")],
        [InlineKeyboardButton("Cancel", callback_data="owner:broadcast_cancel")],
    ])


async def send_broadcast_payload(chat_id: int, draft: dict, reply_markup=None):
    if draft.get("media_source_message_id"):
        kwargs = {"reply_markup": reply_markup, "_preserve_user_content": True}
        if draft.get("caption_override"):
            kwargs["caption"] = draft.get("text", "")
            kwargs["parse_mode"] = draft.get("parse_mode", enums.ParseMode.DISABLED)
            if draft.get("entities"):
                kwargs["caption_entities"] = draft["entities"]
        return await app.copy_message(
            chat_id,
            draft["media_source_chat_id"],
            draft["media_source_message_id"],
            **kwargs,
        )
    kwargs = {
        "parse_mode": draft["parse_mode"],
        "reply_markup": reply_markup,
        "disable_web_page_preview": True,
        "_preserve_user_content": True,
    }
    if draft.get("entities"):
        kwargs["entities"] = draft["entities"]
    return await app.send_message(chat_id, draft.get("text", ""), **kwargs)

async def is_admin(chat_id: int, user_id: int) -> bool:
    """Return whether a user is a Telegram group administrator."""
    try:
        member = await app.get_chat_member(chat_id, user_id)
        return member.status in (
            enums.ChatMemberStatus.ADMINISTRATOR,
            enums.ChatMemberStatus.OWNER,
        )
    except Exception:
        # Fail closed if Telegram cannot verify the member's status.
        return False


async def is_banned(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM banned_users WHERE user_id=?", (user_id,)) as cur:
            return await cur.fetchone() is not None

async def get_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as c1:
            users = (await c1.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM groups") as c2:
            groups = (await c2.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM banned_users") as c3:
            banned = (await c3.fetchone())[0]
    return {"users": users, "groups": groups, "banned": banned}

# ─── HELPERS ─────────────────────────────────────────────────────
def is_owner(user_id: int) -> bool:
    owner_id = resolve_owner_id(OWNER_ID)
    try:
        return owner_id != 0 and int(user_id) == owner_id
    except (TypeError, ValueError):
        return False


async def is_bot_admin(user_id: int) -> bool:
    if is_owner(user_id):
        return True
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM bot_admins WHERE user_id=?", (user_id,)) as cur:
            return await cur.fetchone() is not None

def uptime_str() -> str:
    s = int(time.time() - START_TIME)
    h, r = divmod(s, 3600); m, sec = divmod(r, 60)
    return f"{h}h {m}m {sec}s"

def cooldown_left(last_str, hours: float):
    if not last_str:
        return None
    last = datetime.fromisoformat(last_str)
    delta = (last + timedelta(hours=hours)) - datetime.utcnow()
    secs = int(delta.total_seconds())
    return secs if secs > 0 else None

def mention(user) -> str:
    name = (user.first_name or "User").replace("[", "(").replace("]", ")")
    return f"[{name}](tg://user?id={user.id})"

async def get_anime_gif(action: str) -> str | None:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://nekos.best/api/v2/{action}",
                timeout=aiohttp.ClientTimeout(total=6)
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    return data["results"][0]["url"]
    except Exception:
        pass
    return None

# ─── KEYBOARDS ───────────────────────────────────────────────────
def start_keyboard(bot_username: str, admin_access: bool = False) -> InlineKeyboardMarkup:
    return welcome_ui.main_menu(bot_username, admin_access, BOT_PUBLIC_LINKS)

def welcome_text(first_name: str) -> str:
    return welcome_ui.welcome_message(first_name)
def help_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✨ Other Commands", callback_data="help_others"),
         InlineKeyboardButton("💰 Economy", callback_data="help_eco")],
        [InlineKeyboardButton("🎉 Fun & Interaction", callback_data="help_fun"),
         InlineKeyboardButton("🛡️ Group Management", callback_data="help_mod")],
        [InlineKeyboardButton("🎮 Group Games", callback_data="help_games")],
        [InlineKeyboardButton("🏠 Main Menu", callback_data="start")],
    ])

BACK_BTN = InlineKeyboardMarkup([[InlineKeyboardButton(ff("Back to help"), callback_data="help")]])
START_BACK_BTN = InlineKeyboardMarkup([[InlineKeyboardButton(ff("Back to start"), callback_data="start")]])


def support_keyboard() -> InlineKeyboardMarkup:
    rows = []
    if BOT_PUBLIC_LINKS.get("help_url"):
        rows.append([InlineKeyboardButton(ff("Help"), url=BOT_PUBLIC_LINKS["help_url"])])
    if BOT_PUBLIC_LINKS.get("support_url"):
        rows.append([InlineKeyboardButton(ff("Support"), url=BOT_PUBLIC_LINKS["support_url"])])
    elif OWNER_ID:
        rows.append([InlineKeyboardButton(ff("Contact bot owner"), url=f"tg://user?id={OWNER_ID}")])
    rows.append([InlineKeyboardButton(ff("Back to start"), callback_data="start")])
    return InlineKeyboardMarkup(rows)

def group_added_keyboard() -> InlineKeyboardMarkup | None:
    rows = []
    if BOT_PUBLIC_LINKS.get("updates_url"):
        rows.append(InlineKeyboardButton(ff("Updates"), url=BOT_PUBLIC_LINKS["updates_url"]))
    if BOT_PUBLIC_LINKS.get("discussion_url"):
        rows.append(InlineKeyboardButton(ff("Discussion"), url=BOT_PUBLIC_LINKS["discussion_url"]))
    return InlineKeyboardMarkup([rows]) if rows else None

def group_added_text() -> str:
    return stylize_html_output(
        "🌷 <b>Thanks for adding Gulabo!</b>\n\n"
        "<blockquote>I’m ready to chat, help moderate, and bring a little fun to your group. 💖</blockquote>",
        style=0,
    )


async def react_to_group_message(msg: Message) -> None:
    """Try one playful Telegram reaction; failure must never interrupt normal bot flow."""
    if not msg or not msg.chat or not msg.id:
        return
    try:
        timeout = aiohttp.ClientTimeout(total=5)
        payload = {
            "chat_id": msg.chat.id,
            "message_id": msg.id,
            "reaction": [{"type": "emoji", "emoji": random.choice(GULABO_REACTIONS)}],
            "is_big": False,
        }
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/setMessageReaction",
                json=payload,
            ) as response:
                result = await response.json()
                if response.status != 200 or not result.get("ok"):
                    logger.debug("Gulabo reaction was not applied: %s", result.get("description", response.status))
    except Exception as exc:
        logger.debug("Gulabo reaction unavailable (%s)", type(exc).__name__)


def developer_identity_reply(text: str) -> str | None:
    """Answer developer identity questions without exposing the username unsolicited."""
    value = (text or "").casefold()
    asks_developer = bool(re.search(r"\b(developer|dev|creator|created you|made you|owner)\b", value))
    if not asks_developer:
        return None
    asks_username = bool(re.search(r"\b(username|user name|telegram id|telegram username|handle)\b", value))
    asks_name = bool(re.search(r"\b(name|who|kon|kaun|naam)\b", value))
    if asks_username:
        return "My developer’s Telegram username is @ZenoPhantom."
    if asks_name or asks_developer:
        return "My developer is Zeno."
    return None

def owner_panel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(ff("Overview"), callback_data="owner:stats"), InlineKeyboardButton(ff("Bot admins"), callback_data="owner:admins")],
        [InlineKeyboardButton(ff("Groups"), callback_data="owner:groups"), InlineKeyboardButton(ff("User tools"), callback_data="owner:user_tools")],
        [InlineKeyboardButton(ff("Public links"), callback_data="owner:links"), InlineKeyboardButton(ff("Start & Group Media"), callback_data="owner:media")],
        [InlineKeyboardButton(ff("Broadcast"), callback_data="owner:broadcast")],
    ])

def owner_user_tools_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(ff("Look up user"), callback_data="owner:userop:lookup")],
        [InlineKeyboardButton(ff("Add credits"), callback_data="owner:userop:addcredits"), InlineKeyboardButton(ff("Deduct credits"), callback_data="owner:userop:deductcredits")],
        [InlineKeyboardButton(ff("Add coins"), callback_data="owner:userop:addcoins")],
        [InlineKeyboardButton(ff("Ban user"), callback_data="owner:userop:gban"), InlineKeyboardButton(ff("Unban user"), callback_data="owner:userop:ungban")],
        [InlineKeyboardButton(ff("Back to admin panel"), callback_data="owner:home")],
    ])

# Validate credentials before constructing the Pyrogram client so missing
# environment variables produce a clear startup error instead of a library traceback.
_MISSING_CONFIG = [
    name for name, value in (
        ("API_ID", API_ID),
        ("API_HASH", API_HASH),
        ("BOT_TOKEN", BOT_TOKEN),
        ("POLLINATIONS_API_KEY", POLLINATIONS_API_KEY),
    ) if not value
]
if _MISSING_CONFIG:
    raise SystemExit(
        "Missing required configuration: " + ", ".join(_MISSING_CONFIG)
        + ". Set these values in the environment or the host secret store."
    )

# ─── PYROGRAM CLIENT ─────────────────────────────────────────────
# Keep Pyrogram's session database beside the bot's persistent SQLite database.
app = Client(
    str(Path(DB_PATH).expanduser().resolve().parent / "gulabo_bot"),
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)


def _add_bold_non_overlapping(client: Client, entities: list, start_u16: int, end_u16: int):
    """Add BOLD entities over [start_u16, end_u16) avoiding CODE/PRE/BOLD overlaps."""
    if end_u16 <= start_u16:
        return
    blocked = sorted(
        (max(start_u16, int(e.offset)), min(end_u16, int(e.offset) + int(e.length)))
        for e in entities
        if e.type in {enums.MessageEntityType.CODE, enums.MessageEntityType.PRE, enums.MessageEntityType.BOLD}
        and int(e.offset) < end_u16 and int(e.offset) + int(e.length) > start_u16
    )
    cursor = start_u16
    for b_start, b_end in blocked:
        if cursor < b_start:
            entities.append(MessageEntity(
                type=enums.MessageEntityType.BOLD,
                offset=cursor,
                length=b_start - cursor,
                client=client,
            ))
        cursor = max(cursor, b_end)
    if cursor < end_u16:
        entities.append(MessageEntity(
            type=enums.MessageEntityType.BOLD,
            offset=cursor,
            length=end_u16 - cursor,
            client=client,
        ))


async def _apply_telegram_quote_and_bold(
    client: Client,
    text: str,
    mode,
    max_len: int,
    force_disabled: bool = False,
    existing_entities=None,
):
    """Make every outgoing message/caption a full bold Telegram blockquote.

    Existing formatting (links, mentions, italics, code, etc.) is retained.
    Code/pre spans are excluded from bold because Telegram forbids nested entities
    inside them; the full message still receives one blockquote entity.
    """
    if not isinstance(text, str) or not text.strip():
        return None

    if existing_entities is not None:
        plain_text = text
        entities = list(existing_entities)
    else:
        parsed = {"message": text, "entities": []} if force_disabled else await client.parser.parse(
            text, mode or client.parse_mode
        )
        plain_text = parsed["message"]
        entities = [
            MessageEntity._parse(client, entity, {})
            for entity in (parsed.get("entities") or [])
        ]
        entities = [entity for entity in entities if entity is not None]

    if not plain_text or not plain_text.strip() or _utf16_length(plain_text) > max_len:
        return None

    # Replace partial/pre-existing blockquotes with one quote covering the full output.
    entities = [
        entity for entity in entities
        if entity.type != enums.MessageEntityType.BLOCKQUOTE
    ]
    total_u16 = _utf16_length(plain_text.rstrip("\r\n"))
    if total_u16 <= 0:
        return None

    # Bold every eligible character, not just the first line or messages with no
    # pre-existing bold entity. Existing bold, code and pre spans are preserved.
    _add_bold_non_overlapping(client, entities, 0, total_u16)
    entities.append(MessageEntity(
        type=enums.MessageEntityType.BLOCKQUOTE,
        offset=0,
        length=total_u16,
        client=client,
    ))
    return plain_text, entities


def install_styled_output_wrappers(client: Client):
    """Apply small-caps styling plus bold + Telegram blockquote formatting cleanly."""
    for method_name in (
        "send_message", "send_photo", "send_animation", "send_video", "send_document",
        "send_audio", "send_voice", "send_cached_media", "copy_message", "edit_message_text", "edit_message_caption",
        "answer_callback_query",
    ):
        original = getattr(client, method_name, None)
        if not callable(original):
            continue
        try:
            parameters = list(inspect.signature(original).parameters)
        except (TypeError, ValueError):
            continue
        fields = [field for field in ("text", "caption") if field in parameters]

        async def styled_sender(*args, _original=original, _parameters=parameters, _fields=fields, _method_name=method_name, **kwargs):
            # DISABLED keeps markup literal; _preserve_user_content opts out of all styling.
            preserve_user_content = bool(kwargs.pop("_preserve_user_content", False))
            parse_mode = kwargs.get("parse_mode")
            args = list(args)
            if not preserve_user_content:
                for field in _fields:
                    value = kwargs.get(field)
                    if value is None and field in _parameters:
                        index = _parameters.index(field)
                        value = args[index] if index < len(args) else None
                    if isinstance(value, str):
                        styled_value = stylize_html_output(value) if parse_mode == enums.ParseMode.HTML else stylize_output(value)
                        if field in kwargs:
                            kwargs[field] = styled_value
                        elif field in _parameters:
                            index = _parameters.index(field)
                            if index < len(args):
                                args[index] = styled_value
            if not preserve_user_content and _method_name in {"send_message", "edit_message_text"}:
                text = _call_value(args, kwargs, _parameters, "text")
                existing_entities = _call_value(args, kwargs, _parameters, "entities")
                mode = _call_value(args, kwargs, _parameters, "parse_mode")
                if isinstance(text, str):
                    try:
                        explicit_disabled = _call_was_provided(args, kwargs, _parameters, "parse_mode") and mode == enums.ParseMode.DISABLED
                        formatted = await _apply_telegram_quote_and_bold(
                            client, text, mode, 4096,
                            force_disabled=explicit_disabled,
                            existing_entities=existing_entities if existing_entities else None,
                        )
                        if formatted is not None:
                            plain_text, entities = formatted
                            _set_call_value(args, kwargs, _parameters, "text", plain_text)
                            _set_call_value(args, kwargs, _parameters, "entities", entities)
                            _set_call_value(args, kwargs, _parameters, "parse_mode", enums.ParseMode.DISABLED)
                    except Exception as exc:
                        print(f"Quote/bold formatting skipped: {exc}")
            elif not preserve_user_content and _method_name in {
                "send_photo", "send_video", "send_animation", "send_document", "send_cached_media",
                "send_audio", "send_voice", "edit_message_caption",
            }:
                caption = _call_value(args, kwargs, _parameters, "caption")
                existing_entities = _call_value(args, kwargs, _parameters, "caption_entities")
                mode = _call_value(args, kwargs, _parameters, "parse_mode")
                if isinstance(caption, str):
                    try:
                        explicit_disabled = _call_was_provided(args, kwargs, _parameters, "parse_mode") and mode == enums.ParseMode.DISABLED
                        formatted = await _apply_telegram_quote_and_bold(
                            client, caption, mode, 1024,
                            force_disabled=explicit_disabled,
                            existing_entities=existing_entities if existing_entities else None,
                        )
                        if formatted is not None:
                            plain_caption, entities = formatted
                            _set_call_value(args, kwargs, _parameters, "caption", plain_caption)
                            _set_call_value(args, kwargs, _parameters, "caption_entities", entities)
                            _set_call_value(args, kwargs, _parameters, "parse_mode", enums.ParseMode.DISABLED)
                    except Exception as exc:
                        print(f"Caption quote/bold formatting skipped: {exc}")
            args = tuple(args)
            if _method_name in {"send_message", "edit_message_text", "copy_message", "send_photo", "send_video", "send_animation", "send_document", "send_audio", "send_voice", "send_cached_media", "edit_message_caption"}:
                try:
                    if _method_name in {"send_photo", "send_video", "send_animation", "send_document", "send_audio", "send_voice", "send_cached_media", "edit_message_caption"}:
                        styled = await _bot_api_inline_media(client, _method_name, args, kwargs, _parameters)
                    else:
                        styled = await _bot_api_inline_message(client, _method_name, args, kwargs, _parameters)
                    if styled is not None:
                        return styled
                except Exception as exc:
                    print(f"Native inline-button styling unavailable; using Pyrogram fallback: {exc}")
            return await _original(*args, **kwargs)

        setattr(client, method_name, styled_sender)


def _call_value(args, kwargs, parameters, name):
    if name in kwargs:
        return kwargs[name]
    index = parameters.index(name) if name in parameters else -1
    return args[index] if index >= 0 and index < len(args) else None


def _call_was_provided(args, kwargs, parameters, name):
    if name in kwargs:
        return True
    index = parameters.index(name) if name in parameters else -1
    return index >= 0 and index < len(args)


def _set_call_value(args, kwargs, parameters, name, value):
    if name in kwargs:
        kwargs[name] = value
        return
    index = parameters.index(name) if name in parameters else -1
    if index >= 0 and index < len(args):
        args[index] = value
    else:
        kwargs[name] = value


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def telegram_button_style(button) -> str:
    """Choose a restrained native Telegram color from a button's action semantics."""
    label = str(getattr(button, "text", "")).casefold()
    data = str(getattr(button, "callback_data", "") or "").casefold()
    semantic = f"{label} {data}"
    if any(token in semantic for token in ("unwarn", "unmute", "unban", "approve", "unlock", "enable", "add", "save", "broadcast_send", "confirm_add")) or any(state in label for state in ("· on", "· open", "· unlocked")):
        return "success"
    if any(token in semantic for token in ("remove", "delete", "clear", "ban", "kick", "cancel", "danger")) or any(state in label for state in ("· off", "· locked")):
        return "danger"
    if "confirm" in semantic and not any(token in semantic for token in ("clear", "delete", "ban", "remove")):
        return "success"
    return "primary"


def telegram_inline_keyboard(markup: InlineKeyboardMarkup) -> dict:
    rows = []
    for row in markup.inline_keyboard:
        buttons = []
        for button in row:
            item = {"text": str(button.text), "style": telegram_button_style(button)}
            callback = getattr(button, "callback_data", None)
            if callback is not None:
                item["callback_data"] = callback.decode("utf-8", "replace") if isinstance(callback, bytes) else str(callback)
            elif getattr(button, "url", None):
                item["url"] = button.url
            elif getattr(button, "switch_inline_query", None) is not None:
                item["switch_inline_query"] = button.switch_inline_query
            elif getattr(button, "switch_inline_query_current_chat", None) is not None:
                item["switch_inline_query_current_chat"] = button.switch_inline_query_current_chat
            elif getattr(button, "user_id", None):
                item["url"] = f"tg://user?id={button.user_id}"
            elif getattr(button, "web_app", None):
                item["web_app"] = {"url": button.web_app.url}
            elif getattr(button, "login_url", None):
                item["login_url"] = {"url": button.login_url.url}
            elif getattr(button, "callback_game", None):
                item["callback_game"] = {}
            buttons.append(item)
        rows.append(buttons)
    return {"inline_keyboard": rows}


def _telegram_entity_payload(entity):
    kind = getattr(getattr(entity, "type", None), "name", None)
    if not kind:
        kind = entity.__class__.__name__.removeprefix("MessageEntity").upper()
    kind = {"MENTION_NAME": "TEXT_MENTION", "TEXTLINK": "TEXT_LINK", "CUSTOMEMOJI": "CUSTOM_EMOJI"}.get(kind, kind)
    item = {"type": kind.casefold(), "offset": int(entity.offset), "length": int(entity.length)}
    if kind == "TEXT_LINK":
        item["url"] = getattr(entity, "url", None)
    elif kind == "PRE":
        item["language"] = getattr(entity, "language", "") or ""
    elif kind == "CUSTOM_EMOJI":
        item["custom_emoji_id"] = str(getattr(entity, "custom_emoji_id", None) or getattr(entity, "document_id", ""))
    elif kind == "TEXT_MENTION":
        user = getattr(entity, "user", None)
        user_id = getattr(user, "id", None) or getattr(entity, "user_id", None)
        if not user_id:
            return None
        item["user"] = {"id": int(user_id), "is_bot": bool(getattr(user, "is_bot", False)), "first_name": str(getattr(user, "first_name", "Telegram user"))}
    supported = {"bold", "italic", "underline", "strikethrough", "spoiler", "code", "pre", "text_link", "text_mention", "custom_emoji", "blockquote", "phone_number", "hashtag", "cashtag", "bot_command", "url", "email", "mention"}
    return item if item["type"] in supported else None


async def _bot_api_inline_media(client, method_name, args, kwargs, parameters):
    """Apply native button styles to supported media messages that carry inline keyboards."""
    markup = _call_value(args, kwargs, parameters, "reply_markup")
    if not isinstance(markup, InlineKeyboardMarkup) or not BOT_TOKEN:
        return None

    media_methods = {
        "send_photo": ("photo", "sendPhoto"),
        "send_video": ("video", "sendVideo"),
        "send_animation": ("animation", "sendAnimation"),
        "send_document": ("document", "sendDocument"),
        "send_audio": ("audio", "sendAudio"),
        "send_voice": ("voice", "sendVoice"),
    }
    payload = {}
    media_field = None
    api_method = None
    if method_name == "edit_message_caption":
        chat_id = _call_value(args, kwargs, parameters, "chat_id")
        message_id = _call_value(args, kwargs, parameters, "message_id")
        inline_message_id = _call_value(args, kwargs, parameters, "inline_message_id")
        if inline_message_id:
            payload["inline_message_id"] = inline_message_id
        elif chat_id is not None and message_id is not None:
            payload.update({"chat_id": chat_id, "message_id": message_id})
        else:
            return None
        api_method = "editMessageCaption"
    else:
        if method_name == "send_cached_media":
            try:
                from pyrogram.file_id import FileId, FileType
                cached_type = FileId.decode(_call_value(args, kwargs, parameters, "file_id")).file_type
            except Exception:
                return None
            cached_methods = {
                FileType.PHOTO: ("photo", "sendPhoto"),
                FileType.VIDEO: ("video", "sendVideo"),
                FileType.ANIMATION: ("animation", "sendAnimation"),
                FileType.DOCUMENT: ("document", "sendDocument"),
                FileType.DOCUMENT_AS_FILE: ("document", "sendDocument"),
                FileType.AUDIO: ("audio", "sendAudio"),
                FileType.VOICE: ("voice", "sendVoice"),
                FileType.STICKER: ("sticker", "sendSticker"),
                FileType.VIDEO_NOTE: ("video_note", "sendVideoNote"),
            }
            if cached_type not in cached_methods:
                return None
            media_field, api_method = cached_methods[cached_type]
            media = _call_value(args, kwargs, parameters, "file_id")
        else:
            media_field, api_method = media_methods[method_name]
            media = _call_value(args, kwargs, parameters, media_field)
        if any(_call_value(args, kwargs, parameters, field) for field in (
            "schedule_date", "ttl_seconds", "thumb", "file_name", "unsave", "force_document",
        )):
            return None
        if not isinstance(media, str) or os.path.exists(media):
            return None
        payload.update({"chat_id": _call_value(args, kwargs, parameters, "chat_id"), media_field: media})

    caption = _call_value(args, kwargs, parameters, "caption")
    parse_mode = _call_value(args, kwargs, parameters, "parse_mode")
    supplied_entities = _call_value(args, kwargs, parameters, "caption_entities")
    if caption is not None and (caption != "" or media_field not in {"sticker", "video_note"}):
        if supplied_entities:
            plain_caption, entities = caption, list(supplied_entities)
        elif parse_mode == enums.ParseMode.DISABLED:
            plain_caption, entities = caption, []
        else:
            parsed = await client.parser.parse(caption, parse_mode or client.parse_mode)
            plain_caption, entities = parsed["message"], parsed.get("entities") or []
        serialized = [_telegram_entity_payload(entity) for entity in entities]
        if any(entity is None for entity in serialized):
            raise ValueError("A caption entity cannot be represented by the Bot API bridge.")
        payload["caption"] = plain_caption
        if serialized:
            payload["caption_entities"] = serialized

    if method_name != "edit_message_caption":
        payload["reply_markup"] = telegram_inline_keyboard(markup)
    else:
        payload["reply_markup"] = telegram_inline_keyboard(markup)
    for field in (
        "disable_notification", "reply_to_message_id", "message_thread_id", "protect_content",
        "has_spoiler", "supports_streaming", "duration", "width", "height", "performer", "title",
        "disable_content_type_detection",
    ):
        value = _call_value(args, kwargs, parameters, field)
        if isinstance(value, (str, int, float, bool)):
            payload[field] = value

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{api_method}"
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, json=payload) as response:
            result = await response.json()
    if not result.get("ok"):
        raise RuntimeError(result.get("description", "Telegram rejected the styled media keyboard."))
    return result.get("result")


async def _bot_api_inline_message(client, method_name, args, kwargs, parameters):
    """Use the Bot API only for inline-keyboard messages so newer button styles work on Pyrogram 2.0."""
    markup = _call_value(args, kwargs, parameters, "reply_markup")
    if not isinstance(markup, InlineKeyboardMarkup) or not BOT_TOKEN or method_name not in {"send_message", "edit_message_text", "copy_message"}:
        return None
    if method_name == "send_message" and _call_value(args, kwargs, parameters, "schedule_date"):
        return None
    if method_name == "copy_message":
        payload = {
            "chat_id": _call_value(args, kwargs, parameters, "chat_id"),
            "from_chat_id": _call_value(args, kwargs, parameters, "from_chat_id"),
            "message_id": _call_value(args, kwargs, parameters, "message_id"),
        }
        caption = _call_value(args, kwargs, parameters, "caption")
        parse_mode = _call_value(args, kwargs, parameters, "parse_mode")
        supplied_entities = _call_value(args, kwargs, parameters, "caption_entities")
        if caption is not None:
            if supplied_entities:
                plain_caption, entities = caption, list(supplied_entities)
            elif parse_mode == enums.ParseMode.DISABLED:
                plain_caption, entities = caption, []
            else:
                parsed = await client.parser.parse(caption, parse_mode or client.parse_mode)
                plain_caption, entities = parsed["message"], parsed.get("entities") or []
            serialized = [_telegram_entity_payload(entity) for entity in entities]
            if any(entity is None for entity in serialized):
                raise ValueError("A caption entity cannot be represented by the Bot API bridge.")
            payload["caption"] = plain_caption
            if serialized:
                payload["caption_entities"] = serialized
        api_method = "copyMessage"
    else:
        text = _call_value(args, kwargs, parameters, "text")
        if not isinstance(text, str):
            return None
        parse_mode = _call_value(args, kwargs, parameters, "parse_mode")
        supplied_entities = _call_value(args, kwargs, parameters, "entities")
        if supplied_entities:
            plain_text, entities = text, list(supplied_entities)
        elif parse_mode == enums.ParseMode.DISABLED:
            plain_text, entities = text, []
        else:
            parsed = await client.parser.parse(text, parse_mode or client.parse_mode)
            plain_text = parsed["message"]
            entities = parsed.get("entities") or []
        serialized_entities = [_telegram_entity_payload(entity) for entity in entities]
        if any(entity is None for entity in serialized_entities):
            raise ValueError("An entity in this message cannot be represented by the Bot API bridge.")

    if method_name == "send_message":
        payload = {"chat_id": _call_value(args, kwargs, parameters, "chat_id"), "text": plain_text}
        api_method = "sendMessage"
    elif method_name == "edit_message_text":
        payload = {
            "chat_id": _call_value(args, kwargs, parameters, "chat_id"),
            "message_id": _call_value(args, kwargs, parameters, "message_id"),
            "text": plain_text,
        }
        api_method = "editMessageText"
    if method_name != "copy_message" and serialized_entities:
        payload["entities"] = serialized_entities
    optional = {
        "disable_web_page_preview": "disable_web_page_preview",
        "disable_notification": "disable_notification",
        "reply_to_message_id": "reply_to_message_id",
        "protect_content": "protect_content",
    }
    for source, target in optional.items():
        value = _call_value(args, kwargs, parameters, source)
        if value is not None:
            payload[target] = value
    if method_name == "copy_message":
        value = _call_value(args, kwargs, parameters, "caption_entities")
        if value and "caption_entities" not in payload:
            payload["caption_entities"] = [_telegram_entity_payload(entity) for entity in value]
    payload["reply_markup"] = telegram_inline_keyboard(markup)
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{api_method}"
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, json=payload) as response:
            result = await response.json()
    if not result.get("ok"):
        raise RuntimeError(result.get("description", "Telegram rejected styled inline buttons."))
    return result.get("result")


install_styled_output_wrappers(app)

# ══════════════════════════════════════════════════════════════════
#  HANDLERS
# ══════════════════════════════════════════════════════════════════

def owner_media_view() -> tuple[str, InlineKeyboardMarkup]:
    def _label(slot: str) -> str:
        item = BOT_MEDIA_SETTINGS.get(slot)
        if not item:
            return "<i>Not set (instant text mode)</i>"
        kind = {"photo": "🖼️ Photo", "video": "🎬 Video", "animation": "🎞️ GIF"}.get(item.get("media_type"), "Media")
        return f"<b>{kind}</b> (saved)"

    text = (
        "🖼️ <b>Start &amp; Group Media</b>\n\n"
        "<blockquote>Send any <b>photo</b>, <b>video</b>, or <b>GIF</b> directly from here — no URL needed.\n\n"
        f"• <b>/start Banner:</b> {_label('start_media')}\n"
        f"• <b>Group Added Banner:</b> {_label('group_added_media')}</blockquote>"
    )
    rows = [
        [InlineKeyboardButton("🖼️ " + ff("Set /start media"), callback_data="owner:setmedia:start_media")],
        [InlineKeyboardButton("🎬 " + ff("Set group-added media"), callback_data="owner:setmedia:group_added_media")],
    ]
    clear_row = []
    if BOT_MEDIA_SETTINGS.get("start_media"):
        clear_row.append(InlineKeyboardButton("🗑️ " + ff("Clear /start"), callback_data="owner:clearmedia:start_media"))
    if BOT_MEDIA_SETTINGS.get("group_added_media"):
        clear_row.append(InlineKeyboardButton("🗑️ " + ff("Clear group"), callback_data="owner:clearmedia:group_added_media"))
    if clear_row:
        rows.append(clear_row)
    rows.append([InlineKeyboardButton(ff("Back to admin panel"), callback_data="owner:home")])
    return text, InlineKeyboardMarkup(rows)


async def send_configured_media_or_text(
    chat_id: int,
    slot: str,
    text: str,
    reply_markup=None,
    reply_to_message_id: int | None = None,
    fallback_message: Message | None = None,
):
    """Send cached Telegram media (photo/video/animation) for a slot, or instant text when unset."""
    media = BOT_MEDIA_SETTINGS.get(slot)
    extra = {"reply_to_message_id": reply_to_message_id} if reply_to_message_id else {}
    if isinstance(media, dict) and media.get("file_id") and media.get("media_type") in {"photo", "video", "animation"}:
        media_type = media["media_type"]
        file_id = media["file_id"]
        try:
            if media_type == "photo":
                return await app.send_photo(chat_id, photo=file_id, caption=text, reply_markup=reply_markup, parse_mode=enums.ParseMode.HTML, **extra)
            if media_type == "video":
                return await app.send_video(chat_id, video=file_id, caption=text, reply_markup=reply_markup, parse_mode=enums.ParseMode.HTML, **extra)
            return await app.send_animation(chat_id, animation=file_id, caption=text, reply_markup=reply_markup, parse_mode=enums.ParseMode.HTML, **extra)
        except Exception as exc:
            logger.warning("Configured %s media (%s) failed, falling back to text (%s)", slot, media_type, type(exc).__name__)
    if fallback_message is not None:
        return await fallback_message.reply(
            text,
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML,
            disable_web_page_preview=True,
        )
    return await app.send_message(
        chat_id,
        text,
        reply_markup=reply_markup,
        parse_mode=enums.ParseMode.HTML,
        disable_web_page_preview=True,
        **extra,
    )


async def edit_callback_message(cq: CallbackQuery, text: str, **kwargs):
    """Edit text callback messages in place, or send a fresh text reply when triggered on media."""
    msg = cq.message
    has_media = bool(msg and any(getattr(msg, field, None) for field in ("photo", "video", "animation", "document", "audio", "voice", "media")))
    if has_media:
        return await app.send_message(msg.chat.id, text, **kwargs)
    try:
        return await cq.edit_message_text(text, **kwargs)
    except Exception as exc:
        err = str(exc).lower()
        if "message is not modified" in err:
            return None
        if "no text in the message to edit" in err or "message can't be edited" in err:
            return await app.send_message(msg.chat.id, text, **kwargs)
        raise


# /start
@app.on_message(filters.command("start") & filters.private)
async def start_command(_, msg: Message):
    try:
        await ensure_user(
            msg.from_user.id,
            msg.from_user.username,
            msg.from_user.first_name
        )
        if await is_banned(msg.from_user.id):
            return await msg.reply(ff("You are not allowed to use this bot."))

        me = await app.get_me()
        welcome = welcome_text(msg.from_user.first_name)
        keyboard = start_keyboard(me.username, await is_bot_admin(msg.from_user.id))
        configured_start_media = BOT_MEDIA_SETTINGS.get("start_media")
        if isinstance(configured_start_media, dict) and configured_start_media.get("file_id"):
            # Owner-uploaded Telegram media always takes priority over optional URL fallback.
            await send_configured_media_or_text(
                msg.chat.id, "start_media", welcome,
                reply_markup=keyboard, reply_to_message_id=msg.id,
                fallback_message=msg,
            )
        elif WELCOME_ANIMATION_URL:
            await app.send_animation(
                msg.chat.id, WELCOME_ANIMATION_URL, caption=welcome,
                reply_markup=keyboard, parse_mode=enums.ParseMode.HTML,
                reply_to_message_id=msg.id,
            )
        else:
            await send_configured_media_or_text(
                msg.chat.id, "start_media", welcome,
                reply_markup=keyboard, reply_to_message_id=msg.id,
                fallback_message=msg,
            )
    except Exception:
        logger.exception("Unhandled handler exception")
        await msg.reply("❌ Something went wrong. Please try again.")


@app.on_message(filters.sticker, group=5)
async def collect_sticker_pack(_, msg: Message):
    try:
        await welcome_ui.track_sticker(DB_PATH, msg)
    except Exception:
        logger.exception("Could not index sticker pack metadata")

@app.on_message(filters.command("stickersearch") & filters.private)
async def cmd_stickersearch(_, msg: Message):
    try:
        query = " ".join(msg.command[1:]).strip()
        if not query:
            return await msg.reply("Use <code>/stickersearch keyword</code> to search indexed sticker packs.", parse_mode=enums.ParseMode.HTML)
        rows = await welcome_ui.search_packs(DB_PATH, query)
        if not rows:
            return await msg.reply("No indexed sticker packs matched that search yet. Share a sticker from a public pack with Gulabo first.")
        lines = ["{}. <a href=\"https://t.me/addstickers/{}\">{}</a> · {} shares".format(i, name, html.escape(title or name), count) for i, (name, title, count) in enumerate(rows, 1)]
        await msg.reply("🔎 <b>Sticker pack results</b>\n\n" + "\n".join(lines), parse_mode=enums.ParseMode.HTML, disable_web_page_preview=True)
    except Exception:
        logger.exception("Sticker pack search failed")
        await msg.reply("Could not search sticker packs right now. Please try again.")

@app.on_message(filters.command("admin") & filters.private)
async def cmd_admin(_, msg: Message):
    try:
        if not msg.from_user or not await is_bot_admin(msg.from_user.id):
            return await msg.reply("⛔ Bot administrators only.")
        stats = await get_stats()
        text = (
            f"📊 <b>{ff('Admin Dashboard')}</b>\n\n"
            f"<blockquote>👥 Users: <code>{stats['users']}</code>\n"
            f"💬 Groups: <code>{stats['groups']}</code>\n"
            f"🚫 Bot-wide bans: <code>{stats['banned']}</code>\n"
            f"⏱️ Uptime: <code>{uptime_str()}</code>\n\n"
            "Choose an area to manage below.</blockquote>"
        )
        await msg.reply(text, reply_markup=owner_panel_keyboard(), parse_mode=enums.ParseMode.HTML)
    except Exception:
        logger.exception("Unhandled handler exception")
        await msg.reply("❌ Could not open admin panel.")

# /help
@app.on_message(filters.regex(r"(?i)^/help(?:@[A-Za-z0-9_]+)?(?:\s|$)"))
async def cmd_help(_, msg: Message):
    try:
        await msg.reply(
            "**Gulabo Help**\n\nChoose a category below. Group-only commands must be used in a group chat.",
            reply_markup=help_keyboard()
        )
    except Exception:
        logger.exception("Unhandled handler exception")

# Callback queries
@app.on_callback_query()
async def on_callback(_, cq: CallbackQuery):
    try:
        d = cq.data
        me = await app.get_me()

        if d and d.startswith("ui:"):
            await welcome_ui.button_callback(app, cq, DB_PATH, me.username, bool(cq.from_user and await is_bot_admin(cq.from_user.id)), BOT_PUBLIC_LINKS)
            return

        if d and d.startswith("unwarn:"):
            if not cq.message or cq.message.chat.type not in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
                return await cq.answer("This warning control is only available in its group.", show_alert=True)
            if not cq.from_user or not await is_admin(cq.message.chat.id, cq.from_user.id):
                return await cq.answer("Only group administrators can reverse a warning.", show_alert=True)
            try:
                _, target_raw, event_raw = d.split(":", 2)
                target_id, event_id = int(target_raw), int(event_raw)
            except (ValueError, TypeError):
                return await cq.answer("This warning control is invalid.", show_alert=True)
            async with aiosqlite.connect(DB_PATH) as db:
                cur = await db.execute(
                    "DELETE FROM group_warning_events WHERE id=? AND chat_id=? AND user_id=?",
                    (event_id, cq.message.chat.id, target_id),
                )
                if cur.rowcount:
                    await db.execute(
                        "UPDATE group_user_warnings SET warnings=MAX(0,warnings-1),updated_at=datetime('now') WHERE chat_id=? AND user_id=?",
                        (cq.message.chat.id, target_id),
                    )
                    await db.commit()
            if not cur.rowcount:
                return await cq.answer("This warning was already reversed or is no longer active.", show_alert=True)
            original = cq.message.text or cq.message.caption or "Warning issued."
            await cq.edit_message_text(original + "\n\n✅ Warning reversed by a group administrator.", reply_markup=None)
            return await cq.answer("Warning removed.")
        elif d and d.startswith("gp:"):
            await group_panel_callback(cq, globals())
            return
        elif d and d.startswith("owner:"):
            if not cq.from_user or not await is_bot_admin(cq.from_user.id):
                return await cq.answer("Bot administrators only.", show_alert=True)
            if not cq.message or cq.message.chat.type != enums.ChatType.PRIVATE:
                return await cq.answer("Open the admin panel in a private chat.", show_alert=True)
            section = d.split(":", 1)[1]
            owner_only = (
                section.startswith("broadcast")
                or section in {"admins", "addadmin", "user_tools", "tools", "links", "media"}
                or section.startswith(("editlink:", "setmedia:", "clearmedia:", "removeadmin", "userop:", "userban_"))
            )
            if owner_only and not is_owner(cq.from_user.id):
                return await cq.answer("Only the bot owner can use this control.", show_alert=True)
            if section in {"home", "stats", "admins", "user_tools", "tools", "groups", "links", "media", "broadcast"}:
                OWNER_PANEL_INPUT.pop(cq.from_user.id, None)
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
            if section in {"home", "stats"}:
                stats = await get_stats()
                heading = "Admin Dashboard" if section == "home" else "Gulabo Overview"
                text = (f"📊 **{ff(heading)}**\n\n"
                        f"👥 Users: `{stats['users']}`\n💬 Groups: `{stats['groups']}`\n"
                        f"🚫 Bot-wide bans: `{stats['banned']}`\n⏱️ Uptime: `{uptime_str()}`\n\n"
                        "Choose an area to manage below.")
                await edit_callback_message(cq, text, reply_markup=owner_panel_keyboard())
            elif section == "admins":
                async with aiosqlite.connect(DB_PATH) as db:
                    rows = await (await db.execute("SELECT user_id,added_at FROM bot_admins WHERE user_id<>? ORDER BY added_at", (OWNER_ID,))).fetchall()
                body = "\n".join(f"• `{uid}` — added {when}" for uid, when in rows) or "No additional bot administrators."
                buttons = [[InlineKeyboardButton("Add bot administrator", callback_data="owner:addadmin")]]
                buttons.extend([[InlineKeyboardButton(f"Remove · {uid}", callback_data=f"owner:removeadminask:{uid}")] for uid, _ in rows[:30]])
                buttons.append([InlineKeyboardButton("Back to admin panel", callback_data="owner:home")])
                await edit_callback_message(cq, "👑 **Bot administrators**\n\n" + body, reply_markup=InlineKeyboardMarkup(buttons))
            elif section == "addadmin":
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_PANEL_INPUT[cq.from_user.id] = "addadmin"
                await edit_callback_message(cq, "Send the Telegram user ID to grant bot-admin access. No command is needed.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner:cancel_input")]]))
            elif section.startswith("removeadminask:"):
                target_id = int(section.split(":", 1)[1])
                if target_id == OWNER_ID:
                    return await cq.answer("The owner cannot be removed.", show_alert=True)
                await edit_callback_message(cq, f"Remove bot-admin access for <code>{target_id}</code>?", parse_mode=enums.ParseMode.HTML, reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Confirm removal", callback_data=f"owner:removeadminconfirm:{target_id}")],
                    [InlineKeyboardButton("Cancel", callback_data="owner:admins")],
                ]))
            elif section.startswith("removeadminconfirm:"):
                target_id = int(section.split(":", 1)[1])
                if target_id == OWNER_ID:
                    return await cq.answer("The owner cannot be removed.", show_alert=True)
                async with aiosqlite.connect(DB_PATH) as db:
                    cursor = await db.execute("DELETE FROM bot_admins WHERE user_id=?", (target_id,))
                    await db.commit()
                await edit_callback_message(cq, f"Bot-admin access {'removed' if cursor.rowcount else 'was already absent'} for {target_id}.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to bot admins", callback_data="owner:admins")], [InlineKeyboardButton("Admin panel", callback_data="owner:home")]]))
            elif section in {"user_tools", "tools"}:
                await edit_callback_message(cq, "👤 **User tools**\n\nChoose a user operation. Gulabo will ask for the required ID or amount.", reply_markup=owner_user_tools_keyboard())
            elif section.startswith("userop:"):
                action = section.split(":", 1)[1]
                prompts = {
                    "lookup": "Send the user's numeric Telegram ID to view their Gulabo profile and status.",
                    "addcredits": "Send a Telegram user ID and positive credit amount, separated by a space.",
                    "deductcredits": "Send a Telegram user ID and positive credit amount, separated by a space.",
                    "addcoins": "Send a Telegram user ID and positive coin amount, separated by a space.",
                    "gban": "Send a Telegram user ID and optional ban reason. Gulabo will ask you to confirm the ban.",
                    "ungban": "Send the numeric Telegram user ID to remove a Gulabo-wide ban.",
                }
                if action not in prompts:
                    return await cq.answer("Unknown user operation.", show_alert=True)
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_PANEL_INPUT[cq.from_user.id] = action
                await edit_callback_message(cq, prompts[action], reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner:cancel_input")]]))
            elif section.startswith("userban_confirm"):
                pending = OWNER_BAN_CONFIRM.pop(cq.from_user.id, None)
                if not pending:
                    return await cq.answer("This confirmation has expired.", show_alert=True)
                target_id, reason = pending
                async with aiosqlite.connect(DB_PATH) as db:
                    await db.execute("INSERT OR REPLACE INTO banned_users(user_id,reason) VALUES (?,?)", (target_id, reason or "No reason provided"))
                    await db.commit()
                await edit_callback_message(cq, f"User {target_id} is now blocked from using Gulabo.\nReason: {html.escape(reason or 'No reason provided')}", reply_markup=owner_user_tools_keyboard(), parse_mode=enums.ParseMode.HTML)
            elif section.startswith("userban_cancel"):
                OWNER_BAN_CONFIRM.pop(cq.from_user.id, None)
                await edit_callback_message(cq, "Ban cancelled.", reply_markup=owner_user_tools_keyboard())
            elif section == "groups":
                async with aiosqlite.connect(DB_PATH) as db:
                    rows = await (await db.execute("SELECT chat_id FROM groups ORDER BY chat_id DESC LIMIT 30")).fetchall()
                body = "\n".join(f"• `{row[0]}`" for row in rows) or "No groups are registered yet."
                await edit_callback_message(cq, f"💬 **Registered groups** (latest {len(rows)})\n\n{body}", reply_markup=owner_panel_keyboard())
            elif section == "links":
                labels = {"help_url": "Help", "support_url": "Support", "updates_url": "Updates", "discussion_url": "Discussion"}
                text = "🔗 <b>Public links</b>\n\n"
                for key, label in labels.items():
                    value = BOT_PUBLIC_LINKS.get(key, "")
                    text += f"<b>{label}:</b> {html.escape(value) if value else '<i>Not set</i>'}\n"
                rows = [[InlineKeyboardButton(f"Edit {label}", callback_data=f"owner:editlink:{key}")] for key, label in labels.items()]
                rows.append([InlineKeyboardButton("Back to admin panel", callback_data="owner:home")])
                await edit_callback_message(cq, text, reply_markup=InlineKeyboardMarkup(rows), parse_mode=enums.ParseMode.HTML, disable_web_page_preview=True)
            elif section.startswith("editlink:"):
                key = section.split(":", 1)[1]
                if key not in BOT_PUBLIC_LINKS:
                    return await cq.answer("Unknown link setting.", show_alert=True)
                OWNER_PANEL_INPUT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_LINK_EDIT[cq.from_user.id] = key
                label = {"help_url":"Help", "support_url":"Support", "updates_url":"Updates", "discussion_url":"Discussion"}[key]
                await edit_callback_message(cq, f"Send the HTTPS URL for <b>{label}</b>. Send <code>clear</code> to remove it.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner:cancel_input")]]), parse_mode=enums.ParseMode.HTML)
            elif section == "media":
                text, markup = owner_media_view()
                await edit_callback_message(cq, text, reply_markup=markup, parse_mode=enums.ParseMode.HTML)
            elif section.startswith("setmedia:"):
                slot = section.split(":", 1)[1]
                if slot not in BOT_MEDIA_SETTINGS:
                    return await cq.answer("Unknown media slot.", show_alert=True)
                OWNER_PANEL_INPUT.pop(cq.from_user.id, None)
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT[cq.from_user.id] = slot
                label = "/start Banner" if slot == "start_media" else "Group Added Banner"
                await edit_callback_message(
                    cq,
                    f"🖼️ <b>Set {label}</b>\n\n"
                    "<blockquote>Send any <b>Photo</b>, <b>Video</b>, or <b>GIF</b> right here in this chat.\n"
                    "No URL required — Gulabo caches the Telegram media for instant replies.\n\n"
                    "Send <code>clear</code> to remove it, or <code>cancel</code> to go back.</blockquote>",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner:media")]]),
                    parse_mode=enums.ParseMode.HTML,
                )
            elif section.startswith("clearmedia:"):
                slot = section.split(":", 1)[1]
                if slot not in BOT_MEDIA_SETTINGS:
                    return await cq.answer("Unknown media slot.", show_alert=True)
                await set_bot_media(slot, None, None)
                text, markup = owner_media_view()
                await edit_callback_message(cq, text, reply_markup=markup, parse_mode=enums.ParseMode.HTML)
                await cq.answer("Media cleared.")
                return
            elif section == "cancel_input":
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_PANEL_INPUT.pop(cq.from_user.id, None)
                await edit_callback_message(cq, "Admin panel", reply_markup=owner_panel_keyboard())
            elif section == "broadcast":
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                OWNER_BROADCAST_DRAFTS.pop(cq.from_user.id, None)
                OWNER_PANEL_INPUT.pop(cq.from_user.id, None)
                OWNER_LINK_EDIT.pop(cq.from_user.id, None)
                OWNER_MEDIA_EDIT.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "text"}
                await edit_callback_message(cq, "📣 <b>Bʀᴏᴀᴅᴄᴀꜱᴛ</b>\n\n<blockquote>Send text or any Telegram media. Captions, Telegram formatting and URL buttons are supported; send a caption after media if you prefer.</blockquote>", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner:broadcast_cancel")]]), parse_mode=enums.ParseMode.HTML)
            elif section == "broadcast_choose_audience":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft:
                    return await cq.answer("This broadcast draft has expired.", show_alert=True)
                if draft.get("preview_message_id"):
                    try:
                        await app.delete_messages(cq.message.chat.id, draft["preview_message_id"])
                    except Exception:
                        pass
                    draft.pop("preview_message_id", None)
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "audience"}
                audience_buttons = InlineKeyboardMarkup([
                    [InlineKeyboardButton("Users", callback_data="owner:broadcast_audience:users"), InlineKeyboardButton("Groups", callback_data="owner:broadcast_audience:groups")],
                    [InlineKeyboardButton("Both", callback_data="owner:broadcast_audience:both")],
                    [InlineKeyboardButton("Back to buttons", callback_data="owner:broadcast_compose"), InlineKeyboardButton("Cancel", callback_data="owner:broadcast_cancel")],
                ])
                await edit_callback_message(cq, "**Choose recipients** · Users, Groups, or Both.", reply_markup=audience_buttons)
            elif section.startswith("broadcast_audience:"):
                audience = section.rsplit(":", 1)[1]
                if audience not in {"users", "groups", "both"}:
                    return await cq.answer("Unknown broadcast audience.", show_alert=True)
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft:
                    return await cq.answer("Send a broadcast message first.", show_alert=True)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                result = await stage_owner_broadcast(
                    cq.message, cq.from_user.id, draft.get("text", ""), draft["parse_mode"], audience,
                    draft["buttons"], draft.get("entities"), draft.get("format_label"),
                    media_source_chat_id=draft.get("media_source_chat_id"),
                    media_source_message_id=draft.get("media_source_message_id"),
                    media_type=draft.get("media_type"), caption_override=draft.get("caption_override", False),
                )
                if result:
                    await cq.answer("Preview ready. Review it, then confirm delivery.")
                else:
                    await cq.answer("Could not prepare the preview.", show_alert=True)
                return
            elif section == "broadcast_caption":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft or not draft.get("media_source_message_id"):
                    return await cq.answer("There is no media draft to caption.", show_alert=True)
                if draft.get("media_type") not in {"photo", "video", "animation", "document", "audio", "voice"}:
                    return await cq.answer("Telegram does not support captions for this media type.", show_alert=True)
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "caption"}
                await edit_callback_message(cq, "Send the caption as a text message (up to 1,024 characters). It replaces the current caption.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to composer", callback_data="owner:broadcast_compose")], [InlineKeyboardButton("Cancel broadcast", callback_data="owner:broadcast_cancel")]]))
            elif section == "broadcast_skip_caption":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft or not draft.get("media_source_message_id"):
                    return await cq.answer("This media draft has expired.", show_alert=True)
                draft.update({"text": "", "parse_mode": enums.ParseMode.DISABLED, "entities": [], "format_label": "Media without caption", "caption_override": False})
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "compose"}
                await edit_callback_message(cq, "Media saved without a caption. Add URL buttons or choose the audience.", reply_markup=broadcast_compose_keyboard(len(draft["buttons"]), draft.get("media_type")))
            elif section == "broadcast_add_button":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft:
                    return await cq.answer("This broadcast draft has expired.", show_alert=True)
                if len(draft["buttons"]) >= 8:
                    return await cq.answer("A broadcast can have at most 8 URL buttons.", show_alert=True)
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "button"}
                await edit_callback_message(cq, "Send one button as: <code>Button label | https://example.com</code>\n\nThe label may be up to 64 characters. Only HTTPS links are accepted.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to composer", callback_data="owner:broadcast_compose")], [InlineKeyboardButton("Cancel broadcast", callback_data="owner:broadcast_cancel")]]), parse_mode=enums.ParseMode.HTML)
            elif section == "broadcast_remove_button":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft or not draft["buttons"]:
                    return await cq.answer("There are no buttons to remove.", show_alert=True)
                draft["buttons"].pop()
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "compose"}
                await edit_callback_message(cq, f"Broadcast draft · {draft.get('format_label', 'Telegram formatting')} · {len(draft['buttons'])} inline URL button(s). Add buttons or choose the audience.", reply_markup=broadcast_compose_keyboard(len(draft["buttons"]), draft.get("media_type")))
            elif section == "broadcast_compose":
                draft = OWNER_BROADCAST_DRAFTS.get(cq.from_user.id)
                if not draft:
                    return await cq.answer("This broadcast draft has expired.", show_alert=True)
                if draft.get("preview_message_id"):
                    try:
                        await app.delete_messages(cq.message.chat.id, draft["preview_message_id"])
                    except Exception:
                        pass
                    draft.pop("preview_message_id", None)
                OWNER_BROADCAST_MODE[cq.from_user.id] = {"step": "compose"}
                await edit_callback_message(cq, f"Broadcast draft · {draft.get('format_label', 'Telegram formatting')} · {len(draft['buttons'])} inline URL button(s). Add buttons or choose the audience.", reply_markup=broadcast_compose_keyboard(len(draft["buttons"]), draft.get("media_type")))
            elif section == "broadcast_cancel":
                draft = OWNER_BROADCAST_DRAFTS.pop(cq.from_user.id, None)
                OWNER_BROADCAST_MODE.pop(cq.from_user.id, None)
                if draft and draft.get("preview_message_id"):
                    try:
                        await app.delete_messages(cq.message.chat.id, draft["preview_message_id"])
                    except Exception:
                        pass
                await edit_callback_message(cq, "Broadcast cancelled.", reply_markup=owner_panel_keyboard())
            elif section == "broadcast_send":
                draft = OWNER_BROADCAST_DRAFTS.pop(cq.from_user.id, None)
                if not draft:
                    return await cq.answer("This preview has expired. Start a new broadcast.", show_alert=True)
                await cq.answer("Sending broadcast…")
                targets, users_count, groups_count = await get_broadcast_targets(draft["audience"])
                inline_markup = broadcast_inline_markup(draft["buttons"])
                ok = fail = 0
                for target_type, target_id in targets:
                    try:
                        await send_broadcast_payload(target_id, draft, inline_markup)
                        ok += 1
                        await asyncio.sleep(0.05)
                    except Exception as delivery_error:
                        fail += 1
                        print(f"Broadcast delivery failed for recipient {target_id}: {type(delivery_error).__name__}: {delivery_error}")
                await edit_callback_message(cq, f"Broadcast complete. Audience: {users_count} user(s) · {groups_count} group(s). Delivered: {ok} · Failed: {fail}.", reply_markup=owner_panel_keyboard())
                return
            elif section == "help":
                await edit_callback_message(cq, "All owner operations are available from the buttons in this private panel. Enter an ID, amount, URL, or message only when the panel asks for it.", reply_markup=owner_panel_keyboard())
            else:
                await edit_callback_message(cq, "Choose an admin-panel section below.", reply_markup=owner_panel_keyboard())
            await cq.answer()
            return
        elif d == "start":
            await edit_callback_message(
                cq,
                welcome_text(cq.from_user.first_name if cq.from_user else "there"),
                reply_markup=start_keyboard(
                    me.username,
                    bool(cq.from_user and await is_bot_admin(cq.from_user.id)),
                ),
                parse_mode=enums.ParseMode.HTML,
            )
        elif d == "about_me":
            await edit_callback_message(
                cq,
                stylize_html_output("🌹 <b>About Gulabo</b>\n\n<blockquote>Gulabo is an all-in-one Telegram group companion built to keep communities safer, more organized, and more fun.\n\n<b>🛡 Moderation &amp; protection</b>\nWarnings with history and automatic actions, timed or message-removing bans and mutes, member removal, flood protection, configurable abuse and phrase blocklists, content locks, member approvals and trusted-user exemptions, reports, and moderation records.\n\n<b>⚙️ Group controls</b>\nA button-based administrator panel, group rules, slow mode, customizable welcome and goodbye replies, text and media filters, saved notes, settings import and export, command availability controls, audit-log options, and group staff utilities.\n\n<b>🎮 Games &amp; community</b>\nWord Seek, illustrated Number Vault challenges, scheduled group rounds, shared attempts, hints, and group leaderboards.\n\n<b>🤝 Participation &amp; rewards</b>\nMember tagging in controlled batches, recent-activity tools, coins, rewards, and friendly community interactions.\n\n<b>💬 Conversation &amp; creative tools</b>\nContext-aware group conversation, voice-note transcription, image creation, and one-way private message delivery. Gulabo joins ordinary group conversation and replies directly when mentioned or replied to; it does not start private free-text conversations.\n\n<b>🌷 Built for admins and members</b>\nConfigurable public links, help resources, support access, and group-friendly controls. Moderation actions require Gulabo to have the corresponding Telegram admin permissions.</blockquote>", style=0),
                reply_markup=START_BACK_BTN,
                parse_mode=enums.ParseMode.HTML,
            )
        elif d == "settings":
            await edit_callback_message(
                cq,
                stylize_html_output("⚙️ <b>Group settings</b>\n\n<blockquote>Group administrators can use <code>/settings</code> to manage moderation, abuse-word lists, flood protection, games, AI chat, and welcome settings.</blockquote>", style=0),
                reply_markup=start_keyboard(
                    me.username,
                    bool(cq.from_user and await is_bot_admin(cq.from_user.id)),
                ),
                parse_mode=enums.ParseMode.HTML,
            )
        elif d == "updates":
            target = BOT_PUBLIC_LINKS.get("updates_url", "")
            text = "📢 <b>Gulabo Updates</b>\n\nOpen the official updates channel below." if target else "📢 <b>Gulabo Updates</b>\n\nThe updates channel has not been configured yet. Please check back later."
            buttons = [[InlineKeyboardButton("Open Updates", url=target)]] if target else []
            buttons.append([InlineKeyboardButton("🏠 Main Menu", callback_data="start")])
            await edit_callback_message(cq, stylize_html_output(text, style=0), reply_markup=InlineKeyboardMarkup(buttons), parse_mode=enums.ParseMode.HTML)
        elif d == "discussion":
            target = BOT_PUBLIC_LINKS.get("discussion_url", "")
            text = "🗣 <b>Gulabo Discussion</b>\n\nJoin the community discussion below." if target else "🗣 <b>Gulabo Discussion</b>\n\nThe discussion group has not been configured yet. Please check back later."
            buttons = [[InlineKeyboardButton("Join Discussion", url=target)]] if target else []
            buttons.append([InlineKeyboardButton("🏠 Main Menu", callback_data="start")])
            await edit_callback_message(cq, stylize_html_output(text, style=0), reply_markup=InlineKeyboardMarkup(buttons), parse_mode=enums.ParseMode.HTML)
        elif d == "support":
            support_text = "💬 <b>Gulabo Support</b>\n\n<blockquote>Use Help &amp; Commands for feature guidance. For group settings, contact a group administrator.</blockquote>"
            await edit_callback_message(cq, stylize_html_output(support_text, style=0), reply_markup=support_keyboard(), parse_mode=enums.ParseMode.HTML)
        elif d == "help":
            await edit_callback_message(
                cq,
                "**Gulabo Help**\n\nChoose a category below.",
                reply_markup=help_keyboard()
            )
        elif d == "help_others":
            await edit_callback_message(
                cq,
                "**Others**\n\n• `/img <prompt>` generates an image (5 credits).\n• Gulabo chats in groups: mention her or reply to one of her messages; she may also join ordinary conversation.\n• Voice notes can be transcribed in private chat.",
                reply_markup=BACK_BTN
            )
        elif d == "help_eco":
            await edit_callback_message(
                cq,
                "**Economy**\n\n• `/credit`, `/credits`, `/wallet`, `/wallets` show your own credits and coins.\n• `/daily` claims the daily reward; `/work` earns coins.\n• `/crime` is a chance-based coin activity.\n• `/rob` and `/pay` work with a replied-to user.\n• `/protect` protects your coins from `/rob` for 24 hours (10 coins).",
                reply_markup=BACK_BTN
            )
        elif d == "help_fun":
            await edit_callback_message(
                cq,
                "**Fun**\n\n• Reply to a member with `/kiss`, `/slap`, `/hug`, `/punch`, `/playkick`, `/cheer`, `/wave`, `/highfive`, `/dance`, `/pat`, `/cuddle`, `/smile`, `/laugh`, `/wink`, `/celebrate`, `/clap`, `/comfort`, `/boop`, `/thank`, or `/greet`. Only the bot owner can configure stickers: reply to a sticker with `/setkiss`, `/setslap`, or the matching `/set<action>` command; use `/set<action> clear` to reset that action.\n• `/ship` works with a replied-to user.\n• `/roll` rolls a die; `/trivia` starts a question.\n• In groups, `/new` starts Word Seek; enter any 5-letter word in CAPITALS directly in chat—no guess command.\n• `/g <number>` answers an active Number Vault round. `/gameleaderboard` shows the group's points.",
                reply_markup=BACK_BTN
            )
        elif d == "help_games":
            await edit_callback_message(
                cq,
                "**Group Games**\n\n• Gulabo posts an illustrated Number Vault challenge every 2 hours by default. Guess from 100 to 500 with `/g <number>` for higher/lower hints; the first correct guess wins 1,303 coins and one point. Each round lasts 60 minutes.\n• `/new` starts Word Seek. Send a 5-letter word in CAPITALS directly to the group—no command is needed. The group shares 20 guesses.\n• `/gameleaderboard` shows the top players.\n• Group administrators can use `/games on|off`, `/numbergame on|off|now|status`, `/numbergame interval <minutes>`, and `/wordgame on|off|status` to control games.",
                reply_markup=BACK_BTN
            )
        elif d == "help_mod":
            await edit_callback_message(
                cq,
                "**Group Management** _(group administrators)_\n\n• `/settings` opens the group control panel. `/admins` or `/adminlist` lists group admins. Use `/id` or `/info` for group/member details; reply to a message with `/pin`, or use `/unpin`.\n• `/rules` displays rules; admins use `/setrules <text>` and `/dlrules`. `/setslowmode <1-300|off>` sets per-member posting intervals.\n• `/groupchat on|off` controls Gulabo’s group conversation; `/chatrate 0-100` sets the chance (default 35%) for selective unsolicited replies after about 8–14 group messages. Only unique, substantive messages are considered; direct mentions/replies remain immediate.\n• `/games on|off`, `/numbergame on|off|now|status`, `/numbergame interval <minutes>`, `/wordgame on|off|status` control group games. Start Word Seek with `/new`; guess by posting a 5-letter word in CAPITALS. Use `/g <number>` for Number Vault.\n• `/purge <1-100>` (or reply to the first message with `/purge <count>`) and `/del` or `/dl` (reply to one message) delete messages.\n• `/warn` (its warning has an admin Unwarn button), `/warns`, `/warnings`, `/warnhistory`, `/dwarn`, `/resetwarns`, `/warnlimit 1-20`, `/warnaction ban|kick|mute|none`, `/mute`, `/tmute`, `/dmute`, `/unmute`, `/kick`, `/kickuser`, `/ban`, `/tban`, `/dban`, and `/unban`. Target by reply, `@username`, or numeric user ID; temporary durations use `15m`, `2h`, or `1d`.\n• `/flood on|off|status`, `/floodlimit <count> <seconds>`, `/floodwait <2-60>`, `/floodaction delete|warn|mute|ban`; flood protection is opt-in, default threshold 6 messages in 8 seconds.\n• `/abusefilter on|off`, `/abuseaction warn|ban|kick|mute|delete`, `/addabuselist <word or phrase>` (or reply to text with `/addabuselist`), `/setabuseword <phrase>`, `/delabuseword <phrase>`, `/abusewords [clear]`. The `/settings` buttons also manage the list. Upload UTF-8 `.txt` here with caption `/abusewords append` or `/abusewords replace`.\n• `/lock media|vn|stickers|gif|photos|videos|audio|documents|text|links|forwards|polls|contacts|locations|all`; `/unlock <type>` or `/unlock all`.\n• `/filter <keyword> <response>`; reply to text or media with `/filter <keyword>` to save its response; `/filters`, `/stop <trigger>`, `/removeallfilters`. Notes: admins use `/note <name> <text>` or reply-to-media with `/note <name>`; retrieve with `/get <name>`, list with `/notes`, remove with `/clear <name>`.\n• Blocklist: `/addblacklist <phrase>`, `/rmblacklist <phrase>`, `/unblacklist <phrase>`, `/blocklist`, `/blacklistaction delete|warn|mute|kick|ban`. Trusted exceptions: `/approve`, `/unapprove`, `/approved`. Reports: `/report <reason>` (optionally reply) or `@admin <reason>` notifies group admins; admins use `/reports` and `/reportdone <id>`.\n• `/adminlist`, `/promote`, `/demote`, `/exportsettings`; upload JSON with caption `/importsettings`. Command/log controls: `/disable`, `/enable`, `/disabled`, `/logcategories`, `/logcategory`, `/setlog`.\n• `/tagall`, `/tagadmins`, `/tagactive` mention members in controlled batches. `/setwelcome`, `/welcome`, `/previewwelcome`, `/setwelcomemedia`, `/delwelcomemedia`, `/welcomebutton`, `/delwelcomebutton`, `/resetwelcome` manage welcome messages, media, and buttons. `/setgoodbye`, `/goodbye` manage leave messages.\n\nGulabo needs to be promoted to a Telegram group admin with Delete Messages, Ban Users, and Restrict Members rights for the moderation actions you enable.",
                reply_markup=BACK_BTN
            )
        await cq.answer()
    except Exception:
        logger.exception("Unhandled handler exception")

async def stage_owner_broadcast(message: Message, owner_id: int, text: str, parse_mode, audience="users", buttons=None, entities=None, format_label=None, *, media_source_chat_id=None, media_source_message_id=None, media_type=None, caption_override=False):
    async def notify_owner(body, **kwargs):
        return await app.send_message(owner_id, body, **kwargs)

    text = text or ""
    is_media = media_source_message_id is not None
    limit = 1024 if is_media else 4096
    if (not is_media and not text.strip()) or (is_media and not media_source_chat_id):
        await notify_owner("The broadcast is empty. Send text or Telegram media, then continue.")
        return False
    if _utf16_length(text) > limit:
        await notify_owner(f"Broadcast text/caption must be {limit:,} characters or fewer.")
        return False
    if audience not in {"users", "groups", "both"}:
        await notify_owner("Choose Users, Groups, or Both as the broadcast audience.")
        return False
    buttons = list(buttons or [])
    if len(buttons) > 8:
        await notify_owner("A broadcast can have at most 8 URL buttons.")
        return False
    try:
        buttons = [parse_broadcast_button(f"{label} | {url}") for label, url in buttons]
    except (TypeError, ValueError):
        await notify_owner("One of the broadcast buttons is invalid. Use a label and an HTTPS URL.")
        return False
    targets, users_count, groups_count = await get_broadcast_targets(audience)
    if not targets:
        await notify_owner("There are no registered recipients for that audience yet.")
        return False
    inline_markup = broadcast_inline_markup(buttons)
    staged = {
        "text": text,
        "parse_mode": parse_mode,
        "audience": audience,
        "buttons": buttons,
        "entities": list(entities or []),
        "format_label": format_label or "Telegram formatting",
        "media_source_chat_id": media_source_chat_id,
        "media_source_message_id": media_source_message_id,
        "media_type": media_type,
        "caption_override": bool(caption_override),
    }
    preview_error = None
    buttons_visible = True
    try:
        preview = await send_broadcast_payload(owner_id, staged, inline_markup)
    except Exception as first_error:
        preview_error = first_error
        print(f"Broadcast preview send failed for owner {owner_id}: {type(first_error).__name__}: {first_error}")
        logger.exception("Unhandled handler exception")
        if parse_mode != enums.ParseMode.DISABLED or entities:
            staged["parse_mode"] = enums.ParseMode.DISABLED
            staged["entities"] = []
            if is_media:
                staged["caption_override"] = True
            staged["format_label"] = "Plain text fallback"
            try:
                preview = await send_broadcast_payload(owner_id, staged, inline_markup)
                preview_error = None
                format_label = staged["format_label"]
                parse_mode = staged["parse_mode"]
                entities = []
            except Exception as plain_error:
                preview_error = plain_error
                print(f"Broadcast plain-format retry failed for owner {owner_id}: {type(plain_error).__name__}: {plain_error}")
                logger.exception("Unhandled handler exception")
        if preview_error is not None and inline_markup:
            try:
                preview = await send_broadcast_payload(owner_id, staged, None)
                preview_error = None
                buttons_visible = False
                try:
                    message_id = getattr(preview, "id", None)
                    if message_id is None and isinstance(preview, dict):
                        message_id = preview.get("message_id")
                    if message_id is None:
                        raise RuntimeError("Telegram did not return a preview message ID")
                    await app.edit_message_reply_markup(owner_id, message_id, reply_markup=inline_markup)
                    buttons_visible = True
                except Exception as button_error:
                    print(f"Broadcast URL-button preview failed for owner {owner_id}: {type(button_error).__name__}: {button_error}")
                    logger.exception("Unhandled handler exception")
            except Exception as final_error:
                preview_error = final_error
                print(f"Broadcast preview failed after retries for owner {owner_id}: {type(final_error).__name__}: {final_error}")
                logger.exception("Unhandled handler exception")
        if preview_error is not None:
            detail = html.escape(str(preview_error)[:240])
            await notify_owner(
                f"<b>Preview failed.</b> The draft was not sent. Telegram error: <code>{detail}</code>",
                parse_mode=enums.ParseMode.HTML,
            )
            return False
    if audience == "users":
        audience_summary = f"{users_count} user(s)"
    elif audience == "groups":
        audience_summary = f"{groups_count} group(s)"
    else:
        audience_summary = f"{users_count} user(s) + {groups_count} group(s)"
    send_label = f"Send to {len(targets)} recipient(s)"
    controls = InlineKeyboardMarkup([
        [InlineKeyboardButton(send_label, callback_data="owner:broadcast_send")],
        [InlineKeyboardButton("Edit buttons / caption", callback_data="owner:broadcast_compose"), InlineKeyboardButton("Cancel", callback_data="owner:broadcast_cancel")],
    ])
    button_note = "" if buttons_visible or not buttons else " · URL buttons not shown"
    media_label = f"{media_type} media · " if is_media else ""
    try:
        await notify_owner(
            f"<b>Bʀᴏᴀᴅᴄᴀꜱᴛ ᴩʀᴇᴠɪᴇᴡ</b>\n<blockquote>{html.escape(media_label + (format_label or 'Telegram formatting'))} · {html.escape(audience_summary)} · {len(buttons)} button(s){button_note}</blockquote>",
            reply_markup=controls,
            parse_mode=enums.ParseMode.HTML,
        )
    except Exception as controls_error:
        print(f"Broadcast confirmation controls failed for owner {owner_id}: {type(controls_error).__name__}: {controls_error}")
        logger.exception("Unhandled handler exception")
        await notify_owner("The message preview is ready, but Telegram rejected the confirmation buttons. The draft was not sent.")
        return False
    staged["format_label"] = format_label or staged["format_label"]
    staged["parse_mode"] = parse_mode if staged["format_label"] != "Plain text fallback" else enums.ParseMode.DISABLED
    staged["entities"] = list(entities or []) if staged["format_label"] != "Plain text fallback" else []
    staged["preview_message_id"] = getattr(preview, "id", None) or (preview.get("message_id") if isinstance(preview, dict) else None)
    OWNER_BROADCAST_DRAFTS[owner_id] = staged
    return preview


@app.on_message(filters.private & (filters.text | filters.media), group=2)
async def owner_panel_text_input(_, msg: Message):
    if not msg.from_user:
        return
    user_id = msg.from_user.id
    text = (msg.text or "").strip()
    if user_id in OWNER_PANEL_INPUT:
        if not is_owner(user_id):
            OWNER_PANEL_INPUT.pop(user_id, None)
            return
        if text.casefold() in {"cancel", "/cancel"}:
            OWNER_PANEL_INPUT.pop(user_id, None)
            return await msg.reply("Cancelled.", reply_markup=owner_panel_keyboard())
        action = OWNER_PANEL_INPUT[user_id]
        try:
            if action == "addadmin":
                target_id = int(text)
                if target_id <= 0 or target_id > 2**63 - 1 or target_id == OWNER_ID:
                    raise ValueError
                async with aiosqlite.connect(DB_PATH) as db:
                    cur = await db.execute("INSERT OR IGNORE INTO bot_admins(user_id,added_by) VALUES (?,?)", (target_id, user_id))
                    await db.commit()
                OWNER_PANEL_INPUT.pop(user_id, None)
                outcome = f"Bot-admin access {'granted' if cur.rowcount else 'already active'} for {target_id}."
                return await msg.reply(outcome, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Bot admins", callback_data="owner:admins")], [InlineKeyboardButton("Admin panel", callback_data="owner:home")]]))
            if action == "lookup":
                target_id = int(text)
                if target_id <= 0 or target_id > 2**63 - 1:
                    raise ValueError
                user = await get_user(target_id)
                if not user:
                    return await msg.reply("No Gulabo profile was found for that ID. The person must have started the bot first.")
                banned = await is_banned(target_id)
                name = html.escape(user.get("first_name") or "Unknown")
                username = f"@{html.escape(user['username'])}" if user.get("username") else "Not set"
                OWNER_PANEL_INPUT.pop(user_id, None)
                return await msg.reply(f"<b>User profile</b>\nName: {name}\nUsername: {username}\nID: <code>{target_id}</code>\nCredits: {user['credits']} · Coins: {user['coins']}\nStatus: {'Blocked' if banned else 'Active'}", parse_mode=enums.ParseMode.HTML, reply_markup=owner_user_tools_keyboard())
            if action in {"addcredits", "deductcredits", "addcoins"}:
                parts = text.split()
                if len(parts) != 2:
                    raise ValueError
                target_id, amount = map(int, parts)
                if target_id <= 0 or target_id > 2**63 - 1 or not 1 <= amount <= 1_000_000_000:
                    raise ValueError
                await ensure_user(target_id)
                if action == "addcredits":
                    await update_credits(target_id, amount)
                    label = "credits added"
                elif action == "deductcredits":
                    await update_credits(target_id, -amount)
                    label = "credits deducted (balance cannot go below zero)"
                else:
                    await update_coins(target_id, amount)
                    label = "coins added"
                OWNER_PANEL_INPUT.pop(user_id, None)
                balance = await get_user(target_id)
                return await msg.reply(f"{amount} {label} for {target_id}. Current balance: {balance['credits']} credits · {balance['coins']} coins.", reply_markup=owner_user_tools_keyboard())
            if action == "gban":
                parts = text.split(maxsplit=1)
                target_id = int(parts[0])
                if target_id <= 0 or target_id > 2**63 - 1 or target_id == OWNER_ID:
                    raise ValueError
                reason = parts[1] if len(parts) > 1 else "No reason provided"
                if len(reason) > 500:
                    raise ValueError
                OWNER_PANEL_INPUT.pop(user_id, None)
                OWNER_BAN_CONFIRM[user_id] = (target_id, reason)
                return await msg.reply(f"Block user {target_id} from Gulabo?\nReason: {html.escape(reason)}", parse_mode=enums.ParseMode.HTML, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Confirm ban", callback_data="owner:userban_confirm")], [InlineKeyboardButton("Cancel", callback_data="owner:userban_cancel")]]))
            if action == "ungban":
                target_id = int(text)
                if target_id <= 0 or target_id > 2**63 - 1:
                    raise ValueError
                async with aiosqlite.connect(DB_PATH) as db:
                    cur = await db.execute("DELETE FROM banned_users WHERE user_id=?", (target_id,))
                    await db.commit()
                OWNER_PANEL_INPUT.pop(user_id, None)
                return await msg.reply(f"Gulabo-wide block {'removed' if cur.rowcount else 'was not active'} for {target_id}.", reply_markup=owner_user_tools_keyboard())
        except (ValueError, TypeError, OverflowError):
            examples = {
                "addadmin": "Send one numeric Telegram user ID.",
                "lookup": "Send one numeric Telegram user ID.",
                "addcredits": "Send: user ID and amount (maximum 1,000,000,000), separated by a space.",
                "deductcredits": "Send: user ID and amount (maximum 1,000,000,000), separated by a space.",
                "addcoins": "Send: user ID and amount (maximum 1,000,000,000), separated by a space.",
                "gban": "Send: user ID and an optional reason up to 500 characters.",
                "ungban": "Send one numeric Telegram user ID.",
            }
            return await msg.reply(examples.get(action, "That input is not valid. Try again."))
    if user_id in OWNER_MEDIA_EDIT:
        if not is_owner(user_id):
            OWNER_MEDIA_EDIT.pop(user_id, None)
            return
        slot = OWNER_MEDIA_EDIT[user_id]
        if text.casefold() in {"cancel", "/cancel"}:
            OWNER_MEDIA_EDIT.pop(user_id, None)
            view_text, view_markup = owner_media_view()
            return await msg.reply(view_text, reply_markup=view_markup, parse_mode=enums.ParseMode.HTML)
        if text.casefold() in {"clear", "off", "none", "remove"}:
            await set_bot_media(slot, None, None)
            OWNER_MEDIA_EDIT.pop(user_id, None)
            view_text, view_markup = owner_media_view()
            return await msg.reply(view_text, reply_markup=view_markup, parse_mode=enums.ParseMode.HTML)
        media_type = None
        file_id = None
        if getattr(msg, "photo", None):
            media_type, file_id = "photo", msg.photo.file_id
        elif getattr(msg, "video", None):
            media_type, file_id = "video", msg.video.file_id
        elif getattr(msg, "animation", None):
            media_type, file_id = "animation", msg.animation.file_id
        if not media_type or not file_id:
            return await msg.reply(
                "Send a <b>Photo</b>, <b>Video</b>, or <b>GIF</b> (compressed media, not as a file). "
                "Or send <code>clear</code> / <code>cancel</code>.",
                parse_mode=enums.ParseMode.HTML,
            )
        await set_bot_media(slot, media_type, file_id)
        OWNER_MEDIA_EDIT.pop(user_id, None)
        label = "/start Banner" if slot == "start_media" else "Group Added Banner"
        kind_label = {"photo": "Photo", "video": "Video", "animation": "GIF"}[media_type]
        return await msg.reply(
            f"✅ <b>{label} saved!</b>\n\n<blockquote>Type: <b>{kind_label}</b> (cached Telegram media ID — instant replies, no URL needed).</blockquote>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🖼️ " + ff("Media settings"), callback_data="owner:media")],
                [InlineKeyboardButton(ff("Admin panel"), callback_data="owner:home")],
            ]),
            parse_mode=enums.ParseMode.HTML,
        )
    if user_id in OWNER_LINK_EDIT:
        if not is_owner(user_id):
            OWNER_LINK_EDIT.pop(user_id, None)
            return
        if text.casefold() in {"cancel", "/cancel"}:
            OWNER_LINK_EDIT.pop(user_id, None)
            return await msg.reply("Link edit cancelled.", reply_markup=owner_panel_keyboard())
        key = OWNER_LINK_EDIT[user_id]
        value = "" if text.casefold() in {"clear", "off", "none"} else text
        if value:
            parsed = urlsplit(value)
            if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or any(ch.isspace() for ch in value):
                return await msg.reply("Send a valid HTTPS link (for example, https://t.me/yourchannel), or send clear.")
        await set_bot_setting(key, value)
        OWNER_LINK_EDIT.pop(user_id, None)
        label = {"help_url":"Help", "support_url":"Support", "updates_url":"Updates", "discussion_url":"Discussion"}[key]
        result = f"{label} link {'cleared' if not value else 'saved'}."
        return await msg.reply(result, reply_markup=owner_panel_keyboard())
    if user_id in OWNER_BROADCAST_MODE:
        if not is_owner(user_id):
            OWNER_BROADCAST_MODE.pop(user_id, None)
            return
        state = OWNER_BROADCAST_MODE[user_id]
        step = state.get("step") if isinstance(state, dict) else "text"
        if text.casefold() in {"cancel", "/cancel"}:
            if step == "button":
                OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
                draft = OWNER_BROADCAST_DRAFTS.get(user_id, {})
                return await msg.reply("Button entry cancelled. Your broadcast draft is unchanged.", reply_markup=broadcast_compose_keyboard(len(draft.get("buttons", []))))
            OWNER_BROADCAST_MODE.pop(user_id, None)
            OWNER_BROADCAST_DRAFTS.pop(user_id, None)
            return await msg.reply("Broadcast cancelled.", reply_markup=owner_panel_keyboard())
        if step == "text":
            media_type = broadcast_media_type(msg)
            if media_type:
                caption = msg.caption or ""
                if _utf16_length(caption) > 1024:
                    return await msg.reply("Telegram captions must be 1,024 characters or fewer.")
                caption_mode, caption_entities, caption_label = await detect_broadcast_format(caption, getattr(msg, "caption_entities", None)) if caption else (enums.ParseMode.DISABLED, [], "Media without caption")
                native_caption = bool(getattr(msg, "caption_entities", None))
                caption_override = bool(caption and not native_caption and caption_mode != enums.ParseMode.DISABLED)
                draft = {
                    "text": caption,
                    "parse_mode": caption_mode,
                    "entities": caption_entities,
                    "format_label": caption_label,
                    "buttons": [],
                    "media_source_chat_id": msg.chat.id,
                    "media_source_message_id": msg.id,
                    "media_type": media_type,
                    "caption_override": caption_override,
                }
                OWNER_BROADCAST_DRAFTS[user_id] = draft
                if not caption and media_type in {"photo", "video", "animation", "document", "audio", "voice"}:
                    OWNER_BROADCAST_MODE[user_id] = {"step": "caption"}
                    return await msg.reply(
                        "Media saved. Send a caption now, or choose to continue without one.",
                        reply_markup=broadcast_preview_keyboard(),
                    )
                OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
                return await msg.reply(
                    f"**Media saved** · {media_type} · {caption_label}. Add URL buttons or choose recipients.",
                    reply_markup=broadcast_compose_keyboard(0, media_type),
                )
            broadcast_text = msg.text or ""
            if not broadcast_text.strip():
                return await msg.reply("Send message text or Telegram media, or cancel the broadcast.")
            if _utf16_length(broadcast_text) > 4096:
                return await msg.reply("Broadcast text must be 4,096 characters or fewer.")
            parse_mode, entities, format_label = await detect_broadcast_format(broadcast_text, getattr(msg, "entities", None))
            OWNER_BROADCAST_DRAFTS[user_id] = {
                "text": broadcast_text,
                "parse_mode": parse_mode,
                "entities": entities,
                "format_label": format_label,
                "buttons": [],
                "caption_override": False,
            }
            OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
            return await msg.reply(f"**Message saved** · {format_label}. Add URL buttons or choose recipients.", reply_markup=broadcast_compose_keyboard(0))
        if step == "caption":
            draft = OWNER_BROADCAST_DRAFTS.get(user_id)
            if not draft or not draft.get("media_source_message_id"):
                OWNER_BROADCAST_MODE.pop(user_id, None)
                return await msg.reply("This media draft expired. Start a new broadcast from the admin panel.")
            if not msg.text:
                return await msg.reply("Send the caption as a text message, or choose Use media without caption.")
            if _utf16_length(msg.text) > 1024:
                return await msg.reply("Telegram captions must be 1,024 characters or fewer.")
            parse_mode, entities, format_label = await detect_broadcast_format(msg.text, getattr(msg, "entities", None))
            draft.update({"text": msg.text, "parse_mode": parse_mode, "entities": entities, "format_label": format_label, "caption_override": True})
            OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
            return await msg.reply(f"**Caption saved** · {format_label}. Add URL buttons or choose recipients.", reply_markup=broadcast_compose_keyboard(len(draft.get("buttons", [])), draft.get("media_type")))
        if step == "button":
            if not msg.text:
                return await msg.reply("Send the button label and HTTPS URL as text: Button label | https://example.com")
            draft = OWNER_BROADCAST_DRAFTS.get(user_id)
            if not draft:
                OWNER_BROADCAST_MODE.pop(user_id, None)
                return await msg.reply("This broadcast draft has expired. Start a new one from the admin panel.")
            if len(draft["buttons"]) >= 8:
                OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
                return await msg.reply("A broadcast can have at most 8 URL buttons.", reply_markup=broadcast_compose_keyboard(len(draft["buttons"]), draft.get("media_type")))
            try:
                button = parse_broadcast_button(text)
            except ValueError as exc:
                return await msg.reply(f"{html.escape(str(exc))}\n\nSend the button again, /cancel to return to the composer, or use the Back to composer button.", parse_mode=enums.ParseMode.HTML)
            draft["buttons"].append(button)
            OWNER_BROADCAST_MODE[user_id] = {"step": "compose"}
            return await msg.reply(f"Button added: <b>{html.escape(button[0])}</b> · {len(draft['buttons'])}/8. Add another or choose the audience.", reply_markup=broadcast_compose_keyboard(len(draft["buttons"]), draft.get("media_type")), parse_mode=enums.ParseMode.HTML)
        if step == "compose":
            draft = OWNER_BROADCAST_DRAFTS.get(user_id, {})
            return await msg.reply("Use the inline composer buttons to add or remove URL buttons, edit the caption, choose an audience, or cancel.", reply_markup=broadcast_compose_keyboard(len(draft.get("buttons", [])), draft.get("media_type")))
        if step == "audience":
            return await msg.reply("Choose Users, Groups, or Both using the inline buttons.")
        return await msg.reply("Use the broadcast panel buttons to continue, or send /cancel to close the draft.")


# Commands remain available in DMs; ordinary private text also gets contextual AI replies.
ALL_CMDS = [
    "start","admin","help","img","credit","credits","wallet","wallets","daily","work",
    "crime","rob","pay","protect","ship","roll","trivia","kiss","slap","setslap","hug",
    "punch","playkick","cheer","wave","highfive","dance","pat","cuddle","smile","laugh","wink","celebrate","clap","comfort","boop","thank","greet", "kick","setwelcome","setwelcomemedia","delwelcomemedia","welcomebutton","delwelcomebutton","welcome","resetwelcome","delwelcome","setgoodbye","goodbye","resetgoodbye",
    "abuseaction","abusefilter","setabuseword","addabuselist","delabuseword","abusewords","save","stop","filters",
    "purge","del","dl","warn","warnings","resetwarns","mute","unmute","kickuser","ban","unban","flood","floodwait","floodlimit","floodaction","lock","unlock","filter",
    "tagall","tagadmins","tagactive",
    "groupchat","chatrate","admins","games","numbergame","wordgame","new","g","guess","gameleaderboard"
]

async def acknowledge_command(msg: Message) -> None:
    """Give commands a lightweight Telegram-native acknowledgement in DMs and groups."""
    if not msg or not msg.chat or not msg.from_user or msg.from_user.is_bot:
        return
    try:
        await msg.reply_chat_action(enums.ChatAction.TYPING)
    except Exception as exc:
        logger.debug("Command typing indicator unavailable (%s)", type(exc).__name__)
    try:
        timeout = aiohttp.ClientTimeout(total=4)
        payload = {
            "chat_id": msg.chat.id,
            "message_id": msg.id,
            "reaction": [{"type": "emoji", "emoji": "👀"}],
            "is_big": False,
        }
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/setMessageReaction",
                json=payload,
            ) as response:
                result = await response.json(content_type=None)
                if response.status != 200 or not result.get("ok"):
                    logger.debug("Command reaction unavailable: %s", result.get("description", response.status))
    except Exception as exc:
        logger.debug("Command reaction failed (%s)", type(exc).__name__)


@app.on_message(
    (filters.private | filters.group)
    & filters.incoming
    & filters.regex(r"^/[A-Za-z0-9_]+(?:@[A-Za-z0-9_]+)?(?:\\s|$)"),
    group=-2,
)
async def command_interaction_acknowledgement(_, msg: Message):
    """Acknowledge every slash command before its command handler runs."""
    await acknowledge_command(msg)


@app.on_message(filters.private & filters.text, group=3)
async def private_conversation_handler(_, msg: Message):
    """Handle ordinary DM text after command and owner-panel handlers have had priority."""
    if not msg.from_user or msg.from_user.is_bot or not msg.text:
        return
    text = msg.text.strip()
    if not text or text.startswith("/"):
        return
    user_id = msg.from_user.id
    # Do not consume messages intended for an active owner/admin workflow.
    if is_owner(user_id) and (
        user_id in OWNER_PANEL_INPUT
        or user_id in OWNER_BROADCAST_MODE
        or user_id in OWNER_LINK_EDIT
        or user_id in OWNER_MEDIA_EDIT
    ):
        return
    try:
        if await is_banned(user_id):
            return
        await ensure_user(user_id, msg.from_user.username, msg.from_user.first_name)
        await msg.reply_chat_action(enums.ChatAction.TYPING)
        reply = await gulabo_private_reply(
            user_id,
            msg.from_user.first_name or msg.from_user.username or "User",
            text,
        )
        for chunk in split_telegram_text(reply, 3600):
            if chunk:
                try:
                    await msg.reply(
                        format_ai_reply_html(chunk, include_header=False),
                        parse_mode=enums.ParseMode.HTML,
                    )
                except Exception:
                    await msg.reply(chunk, parse_mode=enums.ParseMode.DISABLED)
    except Exception:
        logger.exception("Private conversation handler failed for user %s", user_id)
        try:
            await msg.reply("I couldn't process that message just now. Please try again.")
        except Exception:
            pass


# ─── VOICE DECODER ────────────────────────────────────────────────
@app.on_message(filters.voice)
async def voice_handler(_, msg: Message):
    try:
        if not msg.from_user or await is_banned(msg.from_user.id):
            return
        if is_owner(msg.from_user.id) and msg.from_user.id in OWNER_BROADCAST_MODE:
            return  # Owner voice notes are broadcast media, not transcription requests.
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        status = await msg.reply(f"🎙️ {ff('transcribing...')}")
        path = await msg.download()
        transcript = await transcribe_voice(path)
        os.remove(path)
        await status.edit(
            f"🎙️ {ff('Transcription')}:\n{transcript}",
            parse_mode=enums.ParseMode.DISABLED,
        )
    except Exception:
        logger.exception("Unhandled handler exception")
        try:
            await msg.reply(ff("Voice transcription failed. Please try again later."))
        except Exception:
            pass

# ─── /img ─────────────────────────────────────────────────────────
@app.on_message(filters.command("img"))
async def cmd_img(_, msg: Message):
    try:
        if not msg.from_user:
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        if await is_banned(msg.from_user.id):
            return
        prompt = " ".join(msg.command[1:]).strip()
        if not prompt:
            return await msg.reply(ff("Add a prompt. Example: /img a watercolor garden at sunrise"))
        user = await get_user(msg.from_user.id)
        if not user or user["credits"] < 5:
            return await msg.reply("You need 5 credits to generate an image.")
        if not POLLINATIONS_API_KEY:
            return await msg.reply("Image generation is not configured yet. Ask the bot owner to add POLLINATIONS_API_KEY.")
        status = await msg.reply(f"🎨 {ff('generating...')} ✨")
        import urllib.parse
        url = "https://gen.pollinations.ai/image/" + urllib.parse.quote(prompt, safe="")
        headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"}
        params = {"model": "black-forest-labs/flux.1-schnell", "width": 1024, "height": 1024}
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, params=params,
                                   timeout=aiohttp.ClientTimeout(total=90)) as response:
                content_type = (response.headers.get("Content-Type") or "").lower()
                if response.status != 200 or not content_type.startswith("image/"):
                    detail = (await response.text())[:300]
                    raise RuntimeError(f"Pollinations response {response.status}: {detail}")
                image_data = await response.read()
        await status.delete()
        await msg.reply_photo(
            BytesIO(image_data),
            caption=f"🎨 **{ff('AI Image')}**\n_{html.escape(prompt)}_\n\n_-5 credits · Balance: {user['credits']-5}_",
            parse_mode=enums.ParseMode.HTML,
        )
        await update_credits(msg.from_user.id, -5)
    except Exception:
        logger.exception("Image generation failed")
        try:
            await msg.reply(ff("Image generation failed. Please try again later."))
        except Exception:
            pass

# ─── /credit /credits /wallet ──────────────────────────────────────
@app.on_message(filters.command(["credit", "credits", "wallet", "wallets"]))
async def cmd_credits(_, msg: Message):
    if not msg.from_user:
        return
    try:
        user_id = int(msg.from_user.id)
        await ensure_user(user_id, msg.from_user.username, msg.from_user.first_name)
        # Read through a fresh connection and COALESCE legacy NULL balances.
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO users(user_id, username, first_name, credits, coins) VALUES (?,?,?,?,?)",
                (user_id, msg.from_user.username, msg.from_user.first_name, 30, 0),
            )
            await db.execute(
                "UPDATE users SET credits=COALESCE(credits,30), coins=COALESCE(coins,0) WHERE user_id=?",
                (user_id,),
            )
            async with db.execute(
                "SELECT COALESCE(credits,30), COALESCE(coins,0) FROM users WHERE user_id=?",
                (user_id,),
            ) as cur:
                balance = await cur.fetchone()
            await db.commit()
        if not balance:
            raise RuntimeError("Wallet row could not be created")
        display_name = html.escape(msg.from_user.first_name or "Member", quote=True)
        wallet_text = (
            f"💼 <b>{ff('Wallet')}</b> — <a href=\"tg://user?id={user_id}\">{display_name}</a>\n\n"
            f"<blockquote>🪙 <b>{ff('Credits')}:</b> <code>{int(balance[0]):,}</code>\n"
            f"💰 <b>{ff('Coins')}:</b> <code>{int(balance[1]):,}</code></blockquote>\n\n"
            f"<blockquote>{ff('Earn more coins with /daily, /work, or /crime.')}</blockquote>"
        )
        return await app.send_message(
            chat_id=msg.chat.id, text=wallet_text, reply_to_message_id=msg.id,
            parse_mode=enums.ParseMode.HTML, disable_web_page_preview=True,
        )
    except Exception:
        logger.exception("Wallet command failed")
        try:
            return await app.send_message(
                chat_id=msg.chat.id,
                text="💼 <b>Wallet</b>\n\n<blockquote>Wallet load nahi ho paaya. Please dobara try karo.</blockquote>",
                reply_to_message_id=msg.id, parse_mode=enums.ParseMode.HTML,
            )
        except Exception:
            logger.exception("Wallet error message could not be delivered")

# ─── ECONOMY ──────────────────────────────────────────────────────
WORK_JOBS = [
    ("delivered pizza to 47 houses 🍕", 80, 150),
    ("coded someone's assignment 💻",   100, 200),
    ("sold chai on the street ☕",       60, 120),
    ("walked someone's dog in rain 🐕", 50, 100),
    ("moderated a Discord for 6h 😭",  90, 180),
]
CRIME_JOBS = [
    ("stole a politician's speech 📄",  200, 400, True),
    ("hacked into a WiFi router 🕵️",   150, 350, True),
    ("scammed a scammer 😈",            300, 500, True),
    ("got caught shoplifting 🚓",      -100, -50, False),
    ("slipped mid-heist on banana 🍌",  -80, -20, False),
]

@app.on_message(filters.command("daily"))
async def cmd_daily(_, msg: Message):
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        user = await get_user(msg.from_user.id)
        cd = cooldown_left(user["daily_last"], 24)
        if cd:
            h, r = divmod(cd, 3600); m = r // 60
            return await msg.reply(ff(f"Your next daily reward is available in {h}h {m}m."))
        reward = random.randint(150, 300)
        await update_coins(msg.from_user.id, reward)
        await set_cooldown(msg.from_user.id, "daily_last")
        await msg.reply(
            f"🎁 **{ff('Daily Reward')}**\n\n"
            f"+`{reward}` {ff('coins')} credited! 💰\n"
            f"_{ff('Claim again in 24 hours.')}_"
        )
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("work"))
async def cmd_work(_, msg: Message):
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        user = await get_user(msg.from_user.id)
        cd = cooldown_left(user["work_last"], 1)
        if cd:
            return await msg.reply(ff(f"Work is on cooldown. Try again in {cd//60}m {cd%60}s."))
        desc, lo, hi = random.choice(WORK_JOBS)
        earned = random.randint(lo, hi)
        await update_coins(msg.from_user.id, earned)
        await set_cooldown(msg.from_user.id, "work_last")
        await msg.reply(
            f"💼 **{ff('Work Done')}**\n\nYou {desc}\n+`{earned}` {ff('coins')}! 💰"
        )
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("crime"))
async def cmd_crime(_, msg: Message):
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        user = await get_user(msg.from_user.id)
        cd = cooldown_left(user["crime_last"], 2)
        if cd:
            return await msg.reply(ff(f"Crime is on cooldown. Try again in {cd//60}m."))
        desc, lo, hi, success = random.choice(CRIME_JOBS)
        amount = abs(random.randint(lo, hi))
        await set_cooldown(msg.from_user.id, "crime_last")
        if success:
            await update_coins(msg.from_user.id, amount)
            await msg.reply(f"😈 **{ff('Crime Win')}**\nYou {desc}\n+`{amount}` {ff('coins')}! 💰")
        else:
            await update_coins(msg.from_user.id, -amount)
            await msg.reply(f"🚓 **{ff('Crime Fail')}**\nYou {desc}\n-`{amount}` {ff('coins')} fine 😭")
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("rob"))
async def cmd_rob(_, msg: Message):
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        user = await get_user(msg.from_user.id)
        cd = cooldown_left(user["rob_last"], 6)
        if cd:
            h, r = divmod(cd, 3600); m = r // 60
            return await msg.reply(ff(f"Robbery is on cooldown. Try again in {h}h {m}m."))
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target:
            return await msg.reply(ff("Reply to the user you want to rob."))
        if target.id == msg.from_user.id:
            return await msg.reply(ff("You cannot rob yourself."))
        t_data = await get_user(target.id)
        if t_data and t_data.get("protect_until"):
            try:
                protected_until = datetime.fromisoformat(t_data["protect_until"])
                if protected_until > datetime.now():
                    return await msg.reply(f"🛡️ {mention(target)} is protected from robbery for 24 hours.")
            except (TypeError, ValueError):
                pass
        if not t_data or t_data["coins"] < 50:
            return await msg.reply(ff("That user does not have enough coins to rob."))
        await set_cooldown(msg.from_user.id, "rob_last")
        amount = random.randint(30, min(200, t_data["coins"]))
        if random.random() < 0.5:
            await update_coins(msg.from_user.id, amount)
            await update_coins(target.id, -amount)
            await msg.reply(
                f"💸 **{ff('Robbery!')}**\n"
                f"You took `{amount}` {ff('coins')} from {mention(target)}."
            )
        else:
            fine = random.randint(20, 80)
            await update_coins(msg.from_user.id, -fine)
            await msg.reply(
                f"🚓 **{ff('Caught!')}**\n"
                f"{mention(target)} caught you. 💀\n-`{fine}` {ff('coins')} fine!"
            )
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("protect"))
async def cmd_protect(_, msg: Message):
    try:
        if not msg.from_user:
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        user = await get_user(msg.from_user.id)
        now = datetime.now()
        current = user.get("protect_until")
        if current:
            try:
                expiry = datetime.fromisoformat(current)
                if expiry > now:
                    remaining = expiry - now
                    hours = max(1, int(remaining.total_seconds() // 3600))
                    return await msg.reply(f"🛡️ **Protection active!**\nYour coins are safe from `/rob` for about {hours} more hour(s).")
            except ValueError:
                pass
        if user["coins"] < 10:
            return await msg.reply("You need **10 coins** to activate 24-hour protection.")
        expiry = now + timedelta(hours=24)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET coins=coins-10, protect_until=? WHERE user_id=?",
                             (expiry.isoformat(timespec="seconds"), msg.from_user.id))
            await db.commit()
        await msg.reply("🛡️ **Protection activated!**\nYour coins are safe from `/rob` for **24 hours**.\n\n-10 coins.")
    except Exception:
        logger.exception("Protect command failed")

@app.on_message(filters.command("pay"))
async def cmd_pay(_, msg: Message):
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target:
            return await msg.reply(ff("Reply to a user and enter /pay <amount>."))
        try:
            amount = int(msg.command[-1]); assert amount > 0
        except Exception:
            return await msg.reply(ff("Enter a valid positive amount."))
        sender = await get_user(msg.from_user.id)
        if sender["coins"] < amount:
            return await msg.reply(ff("You do not have enough coins for that transfer."))
        await update_coins(msg.from_user.id, -amount)
        await update_coins(target.id, amount)
        await msg.reply(
            f"✅ `{amount}` {ff('coins')} → {mention(target)} ✨"
        )
    except Exception:
        logger.exception("Unhandled handler exception")

# ─── GLOBAL CUSTOM FUN STICKERS ────────────────────────────────────
# Owner-configured stickers are stored in bot_settings and shared by every chat.
FUN_CUSTOM_STICKERS = {}


async def load_custom_fun_stickers():
    """Load globally configured fun stickers from the persistent settings table."""
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute(
            "SELECT key, value FROM bot_settings WHERE key LIKE 'fun_sticker:%'"
        )).fetchall()
    FUN_CUSTOM_STICKERS.clear()
    for key, value in rows:
        command = key.split(":", 1)[1].strip().lower()
        if command in FUN_ACTION_SPECS and value:
            FUN_CUSTOM_STICKERS[command] = value


async def set_custom_fun_sticker(command: str, file_id: str | None):
    """Persist or clear one custom sticker for a fun command."""
    if command not in FUN_ACTION_SPECS:
        raise ValueError("Unknown fun command")
    key = f"fun_sticker:{command}"
    async with aiosqlite.connect(DB_PATH) as db:
        if file_id:
            await db.execute(
                "INSERT INTO bot_settings(key,value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, file_id),
            )
        else:
            await db.execute("DELETE FROM bot_settings WHERE key=?", (key,))
        await db.commit()
    if file_id:
        FUN_CUSTOM_STICKERS[command] = file_id
    else:
        FUN_CUSTOM_STICKERS.pop(command, None)


# ─── FUN ACTIONS ──────────────────────────────────────────────────
ROASTS = {
    "kiss": ["A little dramatic, but sweet.", "Romance unlocked."],
    "slap": ["That was dramatic. Keep it playful.", "A playful slap."],
    "hug": ["A wholesome moment.", "Sending good vibes."],
    "punch": ["That may have started a rivalry.", "Keep it friendly."],
    "playkick": ["That was bold.", "What happened there?"],
    "cheer": ["Your personal hype squad has arrived.", "You have got this."],
    "wave": ["A friendly hello, delivered.", "Well, hello there."],
    "highfive": ["Perfect timing.", "That one deserved a high-five."],
    "dance": ["The floor is yours.", "No choreography required."],
    "pat": ["A little encouragement goes a long way.", "You are doing just fine."],
    "cuddle": ["Soft moment, no questions asked.", "A cozy little reset."],
    "smile": ["There it is.", "A smile looks good on you."],
    "laugh": ["That got a laugh out of the room.", "Good energy is contagious."],
    "wink": ["Subtle. Very subtle.", "A little wink for the plot."],
    "celebrate": ["This calls for a tiny celebration.", "A win is a win."],
    "clap": ["A round of applause for you.", "Well played."],
    "comfort": ["Take a breath; you do not have to solve it all at once.", "Here for a little support."],
    "boop": ["Boop. Consider that a tiny mood reset.", "A gentle boop, delivered."],
    "thank": ["That kindness did not go unnoticed.", "A little appreciation, right back at you."],
    "greet": ["Glad you are here.", "You are officially part of the fun."],
}

FUN_ACTION_SPECS = {
    "kiss": ("kiss", "💋", "kisses", True),
    "slap": ("slap", "👋", "slaps", True),
    "hug": ("hug", "🤗", "hugs", True),
    "punch": ("punch", "👊", "punches", True),
    "playkick": ("kick", "🦵", "playfully kicks", True),
    "cheer": (None, "📣", "cheers for", False),
    "wave": (None, "👋", "waves at", False),
    "highfive": (None, "🙌", "high-fives", False),
    "dance": (None, "💃", "dances with", False),
    "pat": (None, "🫳", "gives a friendly pat to", False),
    "cuddle": (None, "🧸", "shares a cozy cuddle with", False),
    "smile": (None, "😊", "smiles at", False),
    "laugh": (None, "😂", "shares a laugh with", False),
    "wink": (None, "😉", "winks at", False),
    "celebrate": (None, "🎉", "celebrates with", False),
    "clap": (None, "👏", "applauds", False),
    "comfort": (None, "💛", "offers comfort to", False),
    "boop": (None, "👉", "boops", False),
    "thank": (None, "🙏", "thanks", False),
    "greet": (None, "🌷", "welcomes", False),
}

ALL_CMDS.extend(f"set{command}" for command in FUN_ACTION_SPECS if f"set{command}" not in ALL_CMDS)


def html_mention(user):
    label = html.escape(user.first_name or "Telegram user")
    return f'<a href="tg://user?id={user.id}">{label}</a>'


@app.on_message(filters.command([f"set{command}" for command in FUN_ACTION_SPECS]), group=-2)
async def configure_fun_sticker(_, msg: Message):
    """Only the configured owner can set/clear any shared fun-action sticker."""
    if not msg.from_user or not is_owner(msg.from_user.id):
        await msg.reply("🌷 <b>Only Gulabo's owner can change fun stickers.</b>", parse_mode=enums.ParseMode.HTML)
        raise StopPropagation

    setter = (msg.command[0] if getattr(msg, "command", None) else "").split("@", 1)[0].casefold()
    command = setter[3:] if setter.startswith("set") else ""
    if command not in FUN_ACTION_SPECS:
        return
    args = msg.command[1:] if getattr(msg, "command", None) else []
    if args and args[0].casefold() in {"clear", "reset", "remove", "off"}:
        await set_custom_fun_sticker(command, None)
        await msg.reply(
            f"🌷 <b>Custom /{command} sticker cleared.</b>\n"
            f"<blockquote>The default /{command} response is active again.</blockquote>",
            parse_mode=enums.ParseMode.HTML,
        )
        raise StopPropagation

    sticker = getattr(msg.reply_to_message, "sticker", None) if msg.reply_to_message else None
    if sticker and getattr(sticker, "file_id", None):
        await set_custom_fun_sticker(command, sticker.file_id)
        await msg.reply(
            f"✅ <b>Custom /{command} sticker saved!</b>\n"
            f"<blockquote>Everyone can use /{command} to send it. Reply to another sticker with /set{command} to replace it, or use /set{command} clear to restore the default.</blockquote>",
            parse_mode=enums.ParseMode.HTML,
        )
        raise StopPropagation

    await msg.reply(
        f"Reply to a sticker with /set{command} to save it, or use /set{command} clear to reset it.",
        parse_mode=enums.ParseMode.HTML,
    )
    raise StopPropagation



def make_action(cmd, action_name, emoji, verb, use_gif=False):
    @app.on_message(filters.command(cmd))
    async def _h(_, msg: Message):
        try:
            target_message = msg.reply_to_message
            target = target_message.from_user if target_message else None
            if not msg.from_user:
                return
            if not target:
                return await msg.reply(ff(f"Reply to a user to use /{cmd}."))
            if target.id == msg.from_user.id:
                return await msg.reply(ff("You cannot use this action on yourself."))
            gif = None
            if use_gif and action_name:
                try:
                    gif = await get_anime_gif(action_name)
                except Exception:
                    logger.warning("GIF lookup failed for /%s; using text fallback", cmd, exc_info=True)
            caption = (
                f"{emoji} <b>{html_mention(msg.from_user)}</b> {ff(verb)} <b>{html_mention(target)}</b>\n"
                f"<blockquote>{ff(random.choice(ROASTS[cmd]))}</blockquote>"
            )
            custom_sticker = FUN_CUSTOM_STICKERS.get(cmd)
            if custom_sticker:
                try:
                    await app.send_sticker(
                        msg.chat.id,
                        custom_sticker,
                        reply_to_message_id=target_message.id,
                    )
                    await app.send_message(
                        msg.chat.id,
                        caption,
                        parse_mode=enums.ParseMode.HTML,
                        reply_to_message_id=target_message.id,
                    )
                    return
                except Exception:
                    # A stale/deleted custom file_id must never break the original action.
                    logger.warning("Custom sticker delivery failed for /%s; using default response", cmd, exc_info=True)
            try:
                if gif:
                    await app.send_animation(
                        msg.chat.id,
                        gif,
                        caption=caption,
                        parse_mode=enums.ParseMode.HTML,
                        reply_to_message_id=target_message.id,
                    )
                else:
                    await app.send_message(
                        msg.chat.id,
                        caption,
                        parse_mode=enums.ParseMode.HTML,
                        reply_to_message_id=target_message.id,
                    )
            except Exception:
                await app.send_message(
                    msg.chat.id,
                    caption,
                    parse_mode=enums.ParseMode.HTML,
                    reply_to_message_id=target_message.id,
                )
        except Exception:
            logger.exception("Unhandled handler exception")
    return _h


for _fun_cmd, (_gif_action, _emoji, _verb, _use_gif) in FUN_ACTION_SPECS.items():
    make_action(_fun_cmd, _gif_action, _emoji, _verb, _use_gif)

@app.on_message(filters.command("ship"))
async def cmd_ship(_, msg: Message):
    try:
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target:
            return await msg.reply(ff("Reply to a user to calculate a compatibility score."))
        score = random.randint(0, 100)
        bar = "❤️" * (score // 10) + "🖤" * (10 - score // 10)
        verdict = (
            ff("A strong match.")   if score > 85 else
            ff("A promising match.")       if score > 65 else
            ff("There is room to grow.")   if score > 40 else
            ff("Not the strongest match.")
        )
        await msg.reply(
            f"💕 **{ff('Ship Score')}**\n\n"
            f"{mention(msg.from_user)} + {mention(target)}\n\n"
            f"**{score}%** {bar}\n\n_{verdict}_"
        )
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("roll"))
async def cmd_roll(_, msg: Message):
    try:
        val = random.randint(1, 6)
        faces = ["⚀","⚁","⚂","⚃","⚄","⚅"]
        await msg.reply(
            f"🎲 **{ff('Dice Roll')}**\n\n{faces[val-1]} ᴛᴜ ʀᴏʟʟᴇᴅ **{val}**!"
        )
    except Exception:
        logger.exception("Unhandled handler exception")

TRIVIA_Q = [
    ("Capital of Japan?",          "Tokyo",      ["Beijing","Seoul","Tokyo","Bangkok"]),
    ("Sides of a hexagon?",        "6",          ["5","6","7","8"]),
    ("Red Planet?",                "Mars",       ["Venus","Mars","Jupiter","Saturn"]),
    ("7 × 8 = ?",                  "56",         ["48","54","56","63"]),
    ("Who wrote Harry Potter?",    "J.K. Rowling",["Tolkien","J.K. Rowling","Rowling","King"]),
    ("Gas plants absorb?",         "CO2",        ["O2","N2","CO2","H2"]),
    ("Number of continents?",      "7",          ["5","6","7","8"]),
    ("Largest ocean?",             "Pacific",    ["Atlantic","Pacific","Indian","Arctic"]),
]

_ACTIVE_TRIVIA = {}

@app.on_message(filters.command("trivia"))
async def cmd_trivia(_, msg: Message):
    try:
        q, ans, original_choices = random.choice(TRIVIA_Q)
        choices = list(original_choices)
        random.shuffle(choices)
        correct_number = choices.index(ans) + 1
        opts = "\n".join(f"  **{i+1}.** {c}" for i, c in enumerate(choices))
        question = await msg.reply(
            f"❓ **{ff('Trivia Time')}**\n\n**{q}**\n\n{opts}\n\n_{ff('reply with the number!')}_"
        )
        _ACTIVE_TRIVIA[(msg.chat.id, question.id)] = {
            "answer": correct_number, "expires": time.time() + 300
        }
    except Exception:
        logger.exception("Trivia start failed")

@app.on_message(filters.group & filters.regex(r"^[1-4]$"), group=0)
async def trivia_answer(_, msg: Message):
    try:
        if not msg.reply_to_message or not msg.from_user:
            return
        key = (msg.chat.id, msg.reply_to_message.id)
        active = _ACTIVE_TRIVIA.get(key)
        if not active:
            return
        if active["expires"] < time.time():
            _ACTIVE_TRIVIA.pop(key, None)
            return
        chosen = int(msg.text.strip())
        _ACTIVE_TRIVIA.pop(key, None)
        if chosen == active["answer"]:
            await msg.reply(f"✅ **Correct!** {mention(msg.from_user)} got it right.", parse_mode=enums.ParseMode.HTML)
        else:
            await msg.reply(f"❌ **Not quite!** Correct option: **{active['answer']}**.")
    except Exception:
        logger.exception("Trivia answer failed")

# ─── PRIVATE DELIVERY AND MEMBER TAGGING ────────────────────────────
TAG_BATCH_SIZE = 5
TAG_COOLDOWN_SECONDS = 90
TAG_BATCH_DELAY_SECONDS = 3.6
ACTIVE_DAYS = 7
_tag_locks = {}
_tag_last_run = {}


def display_name(user) -> str:
    return " ".join(part for part in (user.first_name, user.last_name) if part).strip() or "Member"


async def resolve_saved_user(selector: str):
    selector = selector.strip()
    if selector.startswith("@"):
        username = selector[1:].casefold()
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT user_id, username, first_name FROM users WHERE lower(username)=? LIMIT 1",
                (username,),
            ) as cur:
                row = await cur.fetchone()
        return dict(row) if row else None
    if selector.isdigit():
        row = await get_user(int(selector))
        return row
    return None


async def _tag_group_members(msg: Message, mode: str):
    """Mention members known to this group, in rate-limited Telegram-safe batches."""
    if not msg.from_user:
        return
    if not (is_owner(msg.from_user.id) or await is_admin(msg.chat.id, msg.from_user.id)):
        return await msg.reply("Group administrators only.")
    chat_id = msg.chat.id
    now = time.monotonic()
    lock = _tag_locks.setdefault(chat_id, asyncio.Lock())
    async with lock:
        last = _tag_last_run.get(chat_id, 0)
        remaining = TAG_COOLDOWN_SECONDS - (now - last)
        if remaining > 0:
            return await msg.reply(f"Tagging cooldown is active. Please wait {int(remaining) + 1}s.")
        async with aiosqlite.connect(DB_PATH) as db:
            if mode == "admins":
                # Telegram supplies the authoritative current admin list.
                candidates = []
                async for member in app.get_chat_members(
                    chat_id, filter=enums.ChatMembersFilter.ADMINISTRATORS
                ):
                    user = member.user
                    if user and not user.is_bot:
                        candidates.append((user.id, display_name(user)))
            else:
                query = (
                    "SELECT user_id, COALESCE(first_name,'Member') FROM group_activity "
                    "WHERE chat_id=?"
                )
                params = [chat_id]
                if mode == "active":
                    query += " AND last_seen >= datetime('now', ?)"
                    params.append(f"-{ACTIVE_DAYS} days")
                query += " ORDER BY last_seen DESC LIMIT 200"
                rows = await (await db.execute(query, params)).fetchall()
                candidates = [(int(uid), str(name or "Member")) for uid, name in rows]
        # De-duplicate while preserving the newest/authoritative ordering.
        seen = set()
        candidates = [(uid, name) for uid, name in candidates
                      if uid not in seen and not seen.add(uid)]
        if not candidates:
            return await msg.reply("No known members found for this tag.")
        _tag_last_run[chat_id] = now
        total = len(candidates)
        for offset in range(0, total, TAG_BATCH_SIZE):
            batch = candidates[offset:offset + TAG_BATCH_SIZE]
            mentions = [
                f'<a href="tg://user?id={uid}">{html.escape(name)}</a>'
                for uid, name in batch
            ]
            body = " · ".join(mentions)
            try:
                await app.send_message(
                    chat_id,
                    f"<b>{ff('Members')} · {offset + 1}-{offset + len(batch)}/{total}</b>\n"
                    f"<blockquote>{body}</blockquote>",
                    parse_mode=enums.ParseMode.HTML,
                    reply_to_message_id=msg.id if offset == 0 else None,
                    disable_web_page_preview=True,
                )
            except FloodWait as exc:
                await asyncio.sleep(min(int(exc.value), 30))
                await app.send_message(
                    chat_id, f"<blockquote>{body}</blockquote>",
                    parse_mode=enums.ParseMode.HTML,
                    disable_web_page_preview=True,
                )
            if offset + TAG_BATCH_SIZE < total:
                await asyncio.sleep(TAG_BATCH_DELAY_SECONDS)


@app.on_message(filters.command("tagall") & filters.group)
async def cmd_tagall(_, msg: Message):
    await _tag_group_members(msg, "all")


@app.on_message(filters.command("tagactive") & filters.group)
async def cmd_tagactive(_, msg: Message):
    await _tag_group_members(msg, "active")


@app.on_message(filters.command("tagadmins") & filters.group)
async def cmd_tagadmins(_, msg: Message):
    await _tag_group_members(msg, "admins")


# ─── ADMIN PANEL ──────────────────────────────────────────────────
# ─── GROUP CONFIG / ABUSE WORD HELPERS ─────────────────────────────
async def group_settings(chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("INSERT OR IGNORE INTO groups(chat_id) VALUES (?)", (chat_id,))
        await db.commit()
        async with db.execute("SELECT * FROM groups WHERE chat_id=?", (chat_id,)) as cur:
            return await cur.fetchone()


# ─── GROUP MINI-GAMES ──────────────────────────────────────────────
NUMBER_GAME_DEFAULT_MINUTES = 120
NUMBER_GAME_MIN_MINUTES = 30
NUMBER_GAME_MAX_MINUTES = 1440
NUMBER_GAME_MIN_VALUE = 100
NUMBER_GAME_MAX_VALUE = 500
NUMBER_GAME_PRIZE_COINS = 1303
NUMBER_GAME_TTL_MINUTES = 60
WORD_GAME_TTL_MINUTES = 15
WORD_GAME_MAX_GUESSES = 20
GAME_LOCKS = {}
WORD_BANK = (
    "apple beach bread chair charm cloud dance dream earth flame flora fruit ghost grape green heart honey house laugh lemon light magic maple music night ocean peach peace piano plant prize radio river robot smile snake space spice sport stone storm sugar tiger train trust water whale wheat world youth"
).split()


async def get_active_game(chat_id: int, game_type: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM group_games WHERE chat_id=? AND game_type=? AND active=1",
            (chat_id, game_type),
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def start_number_game(chat_id: int) -> bool:
    lock = GAME_LOCKS.setdefault((chat_id, "number"), asyncio.Lock())
    async with lock:
        settings = await group_settings(chat_id)
        if not settings["games_enabled"] or not settings["number_game_enabled"]:
            return False
        if await get_active_game(chat_id, "number"):
            return False
        now = datetime.utcnow()
        answer = str(random.randint(NUMBER_GAME_MIN_VALUE, NUMBER_GAME_MAX_VALUE))
        expires = now + timedelta(minutes=NUMBER_GAME_TTL_MINUTES)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO group_games(chat_id,game_type,answer,started_at,expires_at,attempts,active) "
                "VALUES (?,'number',?,?,?,0,1) ON CONFLICT(chat_id,game_type) DO UPDATE SET "
                "answer=excluded.answer, started_at=excluded.started_at, expires_at=excluded.expires_at, "
                "attempts=0, active=1",
                (chat_id, answer, now.strftime("%Y-%m-%d %H:%M:%S"), expires.strftime("%Y-%m-%d %H:%M:%S")),
            )
            await db.commit()
        try:
            caption = (
                "🎁 **New event dropped: Guess the secret 3-digit number to win the coins.**\n\n"
                f"💰 **Prize:** `{NUMBER_GAME_PRIZE_COINS:,}` coins\n"
                f"🎯 **Range:** `[ {NUMBER_GAME_MIN_VALUE} ━━━ {NUMBER_GAME_MAX_VALUE} ]`\n"
                "🎮 **Guess using:** `/g <number>`\n"
                f"⏳ **Time limit:** {NUMBER_GAME_TTL_MINUTES} minutes\n\n"
                "_First person to guess the right number wins!_"
            )
            if NUMBER_CARD_PATH.is_file():
                await app.send_photo(chat_id, str(NUMBER_CARD_PATH), caption=caption)
            else:
                await app.send_message(chat_id, caption)
            return True
        except Exception as exc:
            print(f"Could not post number game in {chat_id}: {exc}")
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    "UPDATE group_games SET active=0 WHERE chat_id=? AND game_type='number'",
                    (chat_id,),
                )
                await db.commit()
            return False


async def start_word_game(chat_id: int) -> bool:
    lock = GAME_LOCKS.setdefault((chat_id, "word"), asyncio.Lock())
    async with lock:
        settings = await group_settings(chat_id)
        if not settings["games_enabled"] or not settings["word_game_enabled"]:
            return False
        if await get_active_game(chat_id, "word"):
            return False
        now = datetime.utcnow()
        answer = random.choice(WORD_BANK)
        expires = now + timedelta(minutes=WORD_GAME_TTL_MINUTES)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO group_games(chat_id,game_type,answer,started_at,expires_at,attempts,active) "
                "VALUES (?,'word',?,?,?,0,1) ON CONFLICT(chat_id,game_type) DO UPDATE SET "
                "answer=excluded.answer, started_at=excluded.started_at, expires_at=excluded.expires_at, "
                "attempts=0, active=1",
                (chat_id, answer, now.strftime("%Y-%m-%d %H:%M:%S"), expires.strftime("%Y-%m-%d %H:%M:%S")),
            )
            await db.commit()
        try:
            await app.send_message(
                chat_id,
                f"<blockquote>🔤 <b>Wᴏʀᴅ Sᴇᴇᴋ</b> · <b>{ff(WORD_GAME_MAX_GUESSES)} guesses</b>\n"
                "Guess the 5-letter word.\n"
                "🟩 correct spot · 🟨 elsewhere · ⬛ not in word</blockquote>",
                parse_mode=enums.ParseMode.HTML,
            )
            return True
        except Exception as exc:
            print(f"Could not post word game in {chat_id}: {exc}")
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    "UPDATE group_games SET active=0 WHERE chat_id=? AND game_type='word'",
                    (chat_id,),
                )
                await db.commit()
            return False


async def award_game_point(msg: Message):
    user = msg.from_user
    await ensure_user(user.id, user.username, user.first_name)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO group_game_scores(chat_id,user_id,username,display_name,points) "
            "VALUES (?,?,?,?,1) ON CONFLICT(chat_id,user_id) DO UPDATE SET "
            "username=excluded.username, display_name=excluded.display_name, points=points+1",
            (msg.chat.id, user.id, user.username, display_name(user)),
        )
        await db.commit()


def word_feedback(answer: str, guess: str) -> str:
    tiles = ["⬛"] * 5
    remaining = Counter(answer)
    for index, letter in enumerate(guess):
        if letter == answer[index]:
            tiles[index] = "🟩"
            remaining[letter] -= 1
    for index, letter in enumerate(guess):
        if tiles[index] != "🟩" and remaining[letter] > 0:
            tiles[index] = "🟨"
            remaining[letter] -= 1
    return "".join(tiles)


async def stop_group_games(chat_id: int, game_type: str | None = None):
    async with aiosqlite.connect(DB_PATH) as db:
        if game_type:
            await db.execute(
                "UPDATE group_games SET active=0 WHERE chat_id=? AND game_type=? AND active=1",
                (chat_id, game_type),
            )
        else:
            await db.execute(
                "UPDATE group_games SET active=0 WHERE chat_id=? AND active=1", (chat_id,)
            )
        await db.commit()


async def expire_group_games():
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute(
            "SELECT chat_id,game_type,answer FROM group_games "
            "WHERE active=1 AND expires_at<=datetime('now')"
        )).fetchall()
        for chat_id, game_type, answer in rows:
            await db.execute(
                "UPDATE group_games SET active=0 WHERE chat_id=? AND game_type=? AND active=1",
                (chat_id, game_type),
            )
        await db.commit()
    for chat_id, game_type, answer in rows:
        label = "Number Vault" if game_type == "number" else "Word Seek"
        answer_text = str(answer).upper() if game_type == "word" else str(answer)
        try:
            await app.send_message(
                chat_id,
                stylize_output(f"⌛ **{label} · ROUND CLOSED**\n\nThe answer was {answer_text}. Better luck in the next round!"),
            )
        except Exception as exc:
            print(f"Could not announce expired {label} game in {chat_id}: {exc}")


async def game_scheduler_loop():
    """Post number challenges on persistent per-group intervals and close expired rounds."""
    while True:
        try:
            async with aiosqlite.connect(DB_PATH) as db:
                # Newly discovered groups get their first scheduled round two hours later.
                await db.execute(
                    "UPDATE groups SET number_game_next_at=datetime('now', "
                    "printf('+%d minutes', number_game_interval_minutes)) "
                    "WHERE games_enabled=1 AND number_game_enabled=1 AND number_game_next_at IS NULL"
                )
                due = await (await db.execute(
                    "SELECT chat_id,number_game_interval_minutes FROM groups "
                    "WHERE games_enabled=1 AND number_game_enabled=1 "
                    "AND number_game_next_at IS NOT NULL AND number_game_next_at<=datetime('now')"
                )).fetchall()
                for chat_id, interval in due:
                    await db.execute(
                        "UPDATE groups SET number_game_next_at=datetime('now', ?) WHERE chat_id=?",
                        (f"+{int(interval)} minutes", chat_id),
                    )
                await db.commit()
            await expire_group_games()
            for chat_id, _interval in due:
                await start_number_game(chat_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Unhandled handler exception")
        await asyncio.sleep(30)


@app.on_message(filters.command("games") & filters.group)
async def cmd_games(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    settings = await group_settings(msg.chat.id)
    choice = msg.command[1].lower() if len(msg.command) > 1 else "status"
    if choice not in {"on", "off", "status"}:
        return await msg.reply("Use `/games on|off|status`. This is the master switch for both group games.")
    if choice == "off":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET games_enabled=0, number_game_next_at=NULL WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
        await stop_group_games(msg.chat.id)
        return await msg.reply("Group games are OFF. Active rounds have been closed.")
    if choice == "on":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET games_enabled=1, number_game_next_at=CASE "
                "WHEN number_game_enabled=1 THEN datetime('now', printf('+%d minutes', number_game_interval_minutes)) "
                "ELSE NULL END WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
        settings = await group_settings(msg.chat.id)
    master = "ON" if settings["games_enabled"] else "OFF"
    number = "ON" if settings["number_game_enabled"] else "OFF"
    word = "ON" if settings["word_game_enabled"] else "OFF"
    return await msg.reply(f"Games master switch: {master}\nNumber game: {number}\nWord game: {word}")


@app.on_message(filters.command("numbergame") & filters.group)
async def cmd_numbergame(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    settings = await group_settings(msg.chat.id)
    choice = msg.command[1].lower() if len(msg.command) > 1 else "status"
    if choice == "status":
        active = await get_active_game(msg.chat.id, "number")
        next_at = settings["number_game_next_at"] or "not scheduled"
        return await msg.reply(
            f"Number game: {'ON' if settings['number_game_enabled'] else 'OFF'}\n"
            f"Games master switch: {'ON' if settings['games_enabled'] else 'OFF'}\n"
            f"Interval: every {settings['number_game_interval_minutes']} minutes\n"
            f"Next round: {next_at}\nActive round: {'yes' if active else 'no'}"
        )
    if choice == "on":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET number_game_enabled=1, number_game_next_at=CASE "
                "WHEN games_enabled=1 THEN datetime('now', printf('+%d minutes', number_game_interval_minutes)) "
                "ELSE NULL END WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
        return await msg.reply("Automatic number game is ON. The next challenge will be posted after the configured interval.")
    if choice == "off":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET number_game_enabled=0, number_game_next_at=NULL WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
        await stop_group_games(msg.chat.id, "number")
        return await msg.reply("Automatic number game is OFF, and any active number round has been closed.")
    if choice == "interval":
        try:
            minutes = int(msg.command[2])
            if not NUMBER_GAME_MIN_MINUTES <= minutes <= NUMBER_GAME_MAX_MINUTES:
                raise ValueError
        except (IndexError, ValueError):
            return await msg.reply(
                f"Use `/numbergame interval <minutes>` from {NUMBER_GAME_MIN_MINUTES} to {NUMBER_GAME_MAX_MINUTES}. Default: 120."
            )
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET number_game_interval_minutes=?, number_game_next_at=CASE "
                "WHEN games_enabled=1 AND number_game_enabled=1 THEN datetime('now', ?) ELSE number_game_next_at END "
                "WHERE chat_id=?",
                (minutes, f"+{minutes} minutes", msg.chat.id),
            )
            await db.commit()
        return await msg.reply(f"Number game interval set to {minutes} minutes.")
    if choice == "now":
        if not settings["games_enabled"] or not settings["number_game_enabled"]:
            return await msg.reply("Turn on `/games` and `/numbergame` before starting a number round.")
        if not await start_number_game(msg.chat.id):
            return await msg.reply("A number round is already active, or I could not post a new round.")
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET number_game_next_at=datetime('now', printf('+%d minutes', number_game_interval_minutes)) WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
        return
    await msg.reply("Use `/numbergame on|off|now|status` or `/numbergame interval <minutes>`.")


@app.on_message(filters.command(["wordgame", "new"]) & filters.group)
async def cmd_wordgame(_, msg: Message):
    if not msg.from_user:
        return
    settings = await group_settings(msg.chat.id)
    command_name = (msg.command[0].split("@", 1)[0].lstrip("/").casefold() if msg.command else "wordgame")
    if command_name == "new" and len(msg.command) > 1:
        return await msg.reply("Use `/new` on its own to start a fresh Word Seek round.")
    choice = msg.command[1].lower() if len(msg.command) > 1 else "start"
    if command_name == "new":
        choice = "start"
    if choice == "status":
        active = await get_active_game(msg.chat.id, "word")
        return await msg.reply(
            f"Word game: {'ON' if settings['word_game_enabled'] else 'OFF'}\n"
            f"Games master switch: {'ON' if settings['games_enabled'] else 'OFF'}\n"
            f"Active puzzle: {'yes' if active else 'no'}"
        )
    if choice in {"on", "off"}:
        if not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply("Group administrators only.")
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET word_game_enabled=? WHERE chat_id=?",
                (1 if choice == "on" else 0, msg.chat.id),
            )
            await db.commit()
        if choice == "off":
            await stop_group_games(msg.chat.id, "word")
        return await msg.reply(f"Word game is {choice.upper()} for this group.")
    if choice not in {"start", "new"}:
        return await msg.reply("Use `/new` to start Word Seek, or `/wordgame on|off|status` to manage it.")
    if not settings["games_enabled"] or not settings["word_game_enabled"]:
        return await msg.reply("Word game is disabled in this group. Ask a group administrator to turn it on.")
    if not await start_word_game(msg.chat.id):
        return await msg.reply("A Word Seek round is already active.")


async def submit_number_guess(msg: Message, raw_guess: str):
    if not msg.from_user or not raw_guess.isascii() or not raw_guess.isdigit():
        return await msg.reply(
            f"Use `/g <number>` with a whole number from {NUMBER_GAME_MIN_VALUE} to {NUMBER_GAME_MAX_VALUE}."
        )
    if not NUMBER_GAME_MIN_VALUE <= int(raw_guess) <= NUMBER_GAME_MAX_VALUE:
        return await msg.reply(f"Choose a whole number from {NUMBER_GAME_MIN_VALUE} to {NUMBER_GAME_MAX_VALUE}.")
    lock = GAME_LOCKS.setdefault((msg.chat.id, "number"), asyncio.Lock())
    async with lock:
        game = await get_active_game(msg.chat.id, "number")
        if not game:
            return await msg.reply("There is no active Number Vault round in this group.")
        answer = int(game["answer"])
        value = int(raw_guess)
        if value == answer:
            async with aiosqlite.connect(DB_PATH) as db:
                cursor = await db.execute(
                    "UPDATE group_games SET active=0 WHERE chat_id=? AND game_type='number' AND active=1",
                    (msg.chat.id,),
                )
                await db.commit()
            if not cursor.rowcount:
                return await msg.reply("That round has already ended.")
            await award_game_point(msg)
            await update_coins(msg.from_user.id, NUMBER_GAME_PRIZE_COINS)
            return await msg.reply(
                stylize_output(
                    f"🏆 {display_name(msg.from_user)} won the Number Vault! The answer was {answer}. "
                    f"+1 point · +{NUMBER_GAME_PRIZE_COINS:,} coins added to your wallet."
                ),
                parse_mode=enums.ParseMode.DISABLED,
            )
        hint = "⬆️ Too low — try a higher number." if value < answer else "⬇️ Too high — try a lower number."
        return await msg.reply(stylize_output(hint), parse_mode=enums.ParseMode.DISABLED)


async def submit_word_guess(msg: Message, raw_guess: str):
    if not msg.from_user:
        return
    guess = raw_guess.strip().casefold()
    if not re.fullmatch(r"[a-z]{5}", guess):
        return await msg.reply("Enter a 5-letter English word.")
    lock = GAME_LOCKS.setdefault((msg.chat.id, "word"), asyncio.Lock())
    async with lock:
        game = await get_active_game(msg.chat.id, "word")
        if not game:
            return await msg.reply("No Word Seek round is active. Start one with /new.")
        answer = game["answer"]
        attempts = int(game["attempts"]) + 1
        if guess == answer:
            async with aiosqlite.connect(DB_PATH) as db:
                cursor = await db.execute(
                    "UPDATE group_games SET attempts=?, active=0 WHERE chat_id=? AND game_type='word' AND active=1",
                    (attempts, msg.chat.id),
                )
                await db.commit()
            if not cursor.rowcount:
                return await msg.reply("That puzzle has already ended.")
            await award_game_point(msg)
            winner = html.escape(display_name(msg.from_user))
            return await msg.reply(
                f"<blockquote>🌹 <b>{winner}</b> solved it in <b>{attempts}</b> {('guess' if attempts == 1 else 'guesses')} · +1 point</blockquote>",
                parse_mode=enums.ParseMode.HTML,
            )
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE group_games SET attempts=?, active=? WHERE chat_id=? AND game_type='word' AND active=1",
                (attempts, 0 if attempts >= WORD_GAME_MAX_GUESSES else 1, msg.chat.id),
            )
            await db.commit()
        if attempts >= WORD_GAME_MAX_GUESSES:
            return await msg.reply(
                f"<blockquote>{word_feedback(answer, guess)} · <b>Round over</b> · {answer.upper()}</blockquote>",
                parse_mode=enums.ParseMode.HTML,
            )
        await msg.reply(
            f"<blockquote>{word_feedback(answer, guess)} · <b>{attempts}/{WORD_GAME_MAX_GUESSES}</b> · {WORD_GAME_MAX_GUESSES - attempts} left</blockquote>",
            parse_mode=enums.ParseMode.HTML,
        )


@app.on_message(filters.command(["g", "guess"]) & filters.group)
async def cmd_guess(_, msg: Message):
    if not msg.from_user:
        return
    command_name = (msg.command[0].split("@", 1)[0].lstrip("/").casefold() if msg.command else "g")
    if len(msg.command) < 2:
        return await msg.reply(
            f"Use `/g <number>` from {NUMBER_GAME_MIN_VALUE} to {NUMBER_GAME_MAX_VALUE}. "
            "Word Seek accepts 5-letter CAPITAL words directly in chat."
        )
    raw_guess = msg.command[1].strip()
    if raw_guess.isascii() and raw_guess.isdigit():
        return await submit_number_guess(msg, raw_guess)
    if command_name == "guess" and re.fullmatch(r"[A-Za-z]{5}", raw_guess):
        return await submit_word_guess(msg, raw_guess)
    return await msg.reply(
        f"Use `/g <number>` from {NUMBER_GAME_MIN_VALUE} to {NUMBER_GAME_MAX_VALUE}. "
        "For Word Seek, send a 5-letter word in CAPITALS without a command."
    )


@app.on_message(filters.command("gameleaderboard") & filters.group)
async def cmd_gameleaderboard(_, msg: Message):
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute(
            "SELECT display_name,points FROM group_game_scores WHERE chat_id=? "
            "ORDER BY points DESC, display_name COLLATE NOCASE LIMIT 10",
            (msg.chat.id,),
        )).fetchall()
    if not rows:
        return await msg.reply("No game scores yet. Start Word Seek with `/new` or wait for the next Number Vault round.")
    lines = [f"{index}. {name} — {points} point{'s' if points != 1 else ''}" for index, (name, points) in enumerate(rows, 1)]
    await msg.reply(stylize_output("🏆 Group Game Leaderboard\n\n" + "\n".join(lines)), parse_mode=enums.ParseMode.DISABLED)


@app.on_message(filters.command("ask") & filters.group)
async def cmd_group_ask(_, msg: Message):
    """Explicit group AI entry point; bypasses the unsolicited-reply sampling logic."""
    if not msg.from_user or msg.from_user.is_bot:
        return
    parts = (msg.text or "").split(maxsplit=1)
    prompt = parts[1].strip() if len(parts) > 1 else ""
    if not prompt:
        return await msg.reply("Ask me something like: /ask explain this in simple words")
    settings = await group_settings(msg.chat.id)
    if not settings["group_ai_enabled"]:
        return await msg.reply("Group AI is currently OFF. A group admin can enable it with /groupchat on.")
    try:
        await msg.reply_chat_action(enums.ChatAction.TYPING)
        reply = await gulabo_group_reply(msg.chat.id, display_name(msg.from_user), prompt, msg.from_user.id)
        chunks = split_telegram_text(reply, 3600)
        for index, chunk in enumerate(chunks):
            if not chunk:
                continue
            try:
                await msg.reply(
                    format_ai_reply_html(chunk, include_header=(index == 0)),
                    parse_mode=enums.ParseMode.HTML,
                )
            except Exception:
                await msg.reply(chunk, parse_mode=enums.ParseMode.DISABLED)
    except Exception:
        logger.exception("Explicit group AI request failed in chat %s", msg.chat.id)
        await msg.reply("I couldn't complete that reply just now. Please try again.")


@app.on_message(filters.command("groupchat") & filters.group)
async def cmd_groupchat(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    settings = await group_settings(msg.chat.id)
    choice = msg.command[1].lower() if len(msg.command) > 1 else ""
    if choice not in {"on", "off"}:
        state = "ON" if settings["group_ai_enabled"] else "OFF"
        chance = round(float(settings["group_ai_chance"]) * 100)
        return await msg.reply(
            f"Group chat is {state}. Direct mentions/replies get an immediate response; unsolicited replies are selective, require about 8–14 group messages between replies, and use the current {chance}% chance on unique substantive messages. Use `/groupchat on|off`."
        )
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE groups SET group_ai_enabled=? WHERE chat_id=?",
            (1 if choice == "on" else 0, msg.chat.id),
        )
        await db.commit()
    await msg.reply(f"Gulabo's group conversation is now {choice.upper()} for this chat.")


@app.on_message(filters.command("chatrate") & filters.group)
async def cmd_chatrate(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    settings = await group_settings(msg.chat.id)
    if len(msg.command) < 2:
        current = round(float(settings["group_ai_chance"]) * 100)
        return await msg.reply(
            f"Current unsolicited-reply chance: {current}% after about 8–14 group messages, on unique substantive messages only. Direct mentions/replies remain immediate. Use `/chatrate 0-100`."
        )
    try:
        percent = float(msg.command[1])
        if not 0 <= percent <= 100:
            raise ValueError
    except ValueError:
        return await msg.reply("Choose a number from 0 to 100. The default is 35. For example: `/chatrate 35`.")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE groups SET group_ai_chance=? WHERE chat_id=?",
            (percent / 100, msg.chat.id),
        )
        await db.commit()
    await msg.reply(
        f"Unsolicited-reply chance is now {percent:g}% for unique substantive messages after about 8–14 group messages. Direct mentions and replies to Gulabo still trigger immediately while `/groupchat` is on."
    )

async def group_words(chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT word FROM group_abuse_words WHERE chat_id=?", (chat_id,)) as cur:
            return [r[0] for r in await cur.fetchall()]


_ABUSE_REGEX_CACHE = {}
def abuse_regex(chat_id: int, words: list[str]):
    signature = tuple(dict.fromkeys(w.casefold() for w in words if w))
    cached = _ABUSE_REGEX_CACHE.get(chat_id)
    if cached and cached[0] == signature:
        return cached[1]
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in sorted(signature, key=len, reverse=True)) + r")(?!\w)", re.IGNORECASE) if signature else None
    _ABUSE_REGEX_CACHE[chat_id] = (signature, pattern)
    return pattern


async def maybe_enforce_flood(msg: Message, settings) -> bool:
    if not settings["flood_enabled"] or not msg.from_user or msg.from_user.is_bot:
        return False
    if msg.text and msg.text.lstrip().startswith("/"):
        return False
    if await is_admin(msg.chat.id, msg.from_user.id):
        return False
    if await is_group_approved(msg.chat.id, msg.from_user.id):
        return False
    key = (msg.chat.id, msg.from_user.id)
    now = time.monotonic()
    window = max(2, int(settings["flood_window_seconds"]))
    events = FLOOD_WINDOWS[key]
    events.append(now)
    while events and now - events[0] > window:
        events.popleft()
    if len(events) < int(settings["flood_limit"]):
        return False
    # Enforce only once per rolling window to avoid flooding the group with warnings.
    if now - FLOOD_LAST_ACTION.get(key, 0) < window:
        try:
            await msg.delete()
        except FloodWait:
            pass
        except Exception:
            pass
        return True
    FLOOD_LAST_ACTION[key] = now
    try:
        await msg.delete()
    except FloodWait as exc:
        print(f"Flood cleanup in {msg.chat.id} hit FloodWait: {exc.value}s")
    except Exception as exc:
        print(f"Flood cleanup failed in {msg.chat.id}: {exc}")
    action = settings["flood_action"] or "delete"
    try:
        if action == "warn":
            count, banned, _ = await apply_warning(msg.chat.id, msg.from_user.id, reason="Repeated messages", source="flood")
            if banned:
                await msg.reply(f"🚫 {mention(msg.from_user)} reached the configured warning threshold and received the automatic action.")
            else:
                await msg.reply(f"🛑 {mention(msg.from_user)} please slow down. Flood warning {count}/{settings['warning_limit']}.")
        elif action == "mute":
            await app.restrict_chat_member(
                msg.chat.id, msg.from_user.id,
                ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                                can_send_other_messages=False, can_add_web_page_previews=False),
                until_date=int(time.time()) + 300,
            )
            await msg.reply(f"🔇 {mention(msg.from_user)} was muted for 5 minutes for flooding.")
        elif action == "ban":
            await restrict_group_member(msg.chat.id, msg.from_user.id)
            await msg.reply(f"🚫 {mention(msg.from_user)} was restricted from posting for flooding.")
    except FloodWait as exc:
        print(f"Flood action in {msg.chat.id} rate-limited for {exc.value}s")
    except Exception as exc:
        print(f"Flood action failed in {msg.chat.id}: {exc}")
    events.clear()
    return True

def render_template(text: str, member, chat) -> str:
    """Render safe welcome placeholders; {mention}/[MENTION] is always clickable."""
    first_raw = getattr(member, "first_name", None) or "friend"
    last_raw = getattr(member, "last_name", None) or ""
    full_raw = " ".join(x for x in (first_raw, last_raw) if x).strip() or "friend"
    username_raw = getattr(member, "username", None)
    user_id = int(member.id)
    first = html.escape(first_raw)
    last = html.escape(last_raw)
    full = html.escape(full_raw)
    username = html.escape("@" + username_raw) if username_raw else first
    mention_html = f'<a href="tg://user?id={user_id}">{first}</a>'
    chat_title = html.escape(getattr(chat, "title", None) or "this group")
    values = {
        "[MENTION]": mention_html,
        "{mention}": mention_html,
        "{first}": first,
        "{last}": last,
        "{fullname}": full,
        "{username}": username,
        "{id}": str(user_id),
        "{chatname}": chat_title,
    }
    rendered = str(text or "").strip()
    has_mention_token = "[MENTION]" in rendered or "{mention}" in rendered
    for key, value in values.items():
        rendered = rendered.replace(key, value)
    if not rendered:
        return f"🌷 <b>Welcome, {mention_html}!</b>"
    # Every welcome must contain a clickable member mention, even if the admin
    # forgot to add the placeholder in their custom text.
    if not has_mention_token:
        rendered = f"{rendered}\n\n{mention_html}"
    return rendered


def _welcome_reply_markup(button_data) -> InlineKeyboardMarkup | None:
    """Build only valid HTTPS welcome buttons from stored JSON."""
    try:
        items = json.loads(button_data or "[]")
    except (TypeError, ValueError):
        items = []
    rows = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "").strip()[:50]
        url = str(item.get("url") or "").strip()
        parsed = urlsplit(url)
        if label and parsed.scheme == "https" and parsed.netloc:
            rows.append([InlineKeyboardButton(label, url=url)])
        if len(rows) >= 4:
            break
    return InlineKeyboardMarkup(rows) if rows else None


async def send_welcome_for_member(chat_id: int, member, chat, grp=None):
    """Send welcome as HTML; text-mention remains a clickable Telegram mention."""
    grp = grp or await group_settings(chat_id)
    text = render_template(grp["welcome_text"], member, chat)
    markup = _welcome_reply_markup(grp["welcome_buttons"])
    media_type = grp["welcome_media_type"]
    file_id = grp["welcome_media_file_id"]
    try:
        if media_type == "photo" and file_id:
            await app.send_photo(chat_id, file_id, caption=text,
                                 parse_mode=enums.ParseMode.HTML, reply_markup=markup)
        elif media_type == "video" and file_id:
            await app.send_video(chat_id, file_id, caption=text,
                                 parse_mode=enums.ParseMode.HTML, reply_markup=markup)
        else:
            await app.send_message(chat_id, text, parse_mode=enums.ParseMode.HTML,
                                   disable_web_page_preview=True, reply_markup=markup)
    except Exception:
        logger.exception("Welcome send failed in chat %s; trying plain-text fallback", chat_id)
        # Preserve the clickable mention even if custom HTML in the saved template is invalid.
        safe_text = html.escape(re.sub(r"<[^>]*>", "", text))
        name = html.escape(getattr(member, "first_name", None) or "friend")
        fallback_mention = f'<a href="tg://user?id={int(member.id)}">{name}</a>'
        if "[MENTION]" in safe_text or "{mention}" in safe_text:
            safe_text = safe_text.replace("[MENTION]", fallback_mention).replace("{mention}", fallback_mention)
        elif name in safe_text:
            safe_text = safe_text.replace(name, fallback_mention, 1)
        await app.send_message(chat_id, f"<b>🌷 Wᴇʟᴄᴏᴍᴇ</b>\n\n<blockquote>{safe_text}</blockquote>",
                               parse_mode=enums.ParseMode.HTML, disable_web_page_preview=True,
                               reply_markup=markup)


# ─── GROUP MODERATION ─────────────────────────────────────────────
@app.on_message(filters.group & filters.new_chat_members)
async def on_new_member(_, msg: Message):
    try:
        if not msg.new_chat_members:
            return
        grp = await group_settings(msg.chat.id)
        for member in msg.new_chat_members:
            if member.is_bot:
                if BOT_USER_ID and member.id == BOT_USER_ID:
                    await send_configured_media_or_text(msg.chat.id, "group_added_media",
                                                        group_added_text(), reply_markup=group_added_keyboard())
                continue
            await ensure_user(member.id, member.username, member.first_name)
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    "INSERT INTO group_activity(chat_id,user_id,username,first_name,last_seen) "
                    "VALUES (?,?,?,?,datetime('now')) ON CONFLICT(chat_id,user_id) DO UPDATE SET "
                    "username=excluded.username, first_name=excluded.first_name, last_seen=datetime('now')",
                    (msg.chat.id, member.id, member.username, member.first_name),
                )
                await db.commit()
            if grp["welcome_enabled"]:
                await send_welcome_for_member(msg.chat.id, member, msg.chat, grp)
            await audit_group_event(msg.chat.id, "joins", f"Member `{member.id}` joined.")
    except Exception:
        logger.exception("Unhandled new-member welcome handler exception")


@app.on_message(filters.left_chat_member)
async def on_left_member(_, msg: Message):
    try:
        member = msg.left_chat_member
        if not member or member.is_bot:
            return
        grp = await group_settings(msg.chat.id)
        if grp["goodbye_enabled"]:
            text = render_template(grp["goodbye_text"], member, msg.chat)
            await msg.reply(text, parse_mode=enums.ParseMode.HTML, disable_web_page_preview=True)
        await audit_group_event(msg.chat.id, "joins", f"Member `{member.id}` left.")
    except Exception:
        logger.exception("Unhandled goodbye handler exception")


def _welcome_admin_only(msg: Message) -> bool:
    return bool(msg.from_user)


@app.on_message(filters.command("setwelcome") & filters.group)
async def cmd_setwelcome(_, msg: Message):
    try:
        if not _welcome_admin_only(msg) or not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can change the welcome message.</blockquote>", parse_mode=enums.ParseMode.HTML)
        parts = msg.text.split(maxsplit=1)
        welcome = parts[1].strip() if len(parts) > 1 else ""
        if not welcome:
            return await msg.reply("<b>ᴜꜱᴀɢᴇ</b>\n\n<blockquote><code>/setwelcome</code> Welcome [MENTION]\n\nPlace <code>[MENTION]</code> or <code>{mention}</code> wherever you want the clickable new-member mention. Telegram HTML is supported.</blockquote>", parse_mode=enums.ParseMode.HTML)
        await group_settings(msg.chat.id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE groups SET welcome_text=? WHERE chat_id=?", (welcome, msg.chat.id))
            await db.commit()
        await msg.reply("<b>✅ Wᴇʟᴄᴏᴍᴇ Tᴇxᴛ Sᴀᴠᴇᴅ</b>\n\n<blockquote>New members will see the updated welcome message. Use <code>/previewwelcome</code> to test it.</blockquote>", parse_mode=enums.ParseMode.HTML)
    except Exception:
        logger.exception("Set welcome failed")
        await msg.reply("<b>⚠️ Wᴇʟᴄᴏᴍᴇ Uᴘᴅᴀᴛᴇ Fᴀɪʟᴇᴅ</b>\n\n<blockquote>Please try again.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("previewwelcome") & filters.group)
async def cmd_previewwelcome(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can preview the welcome message.</blockquote>", parse_mode=enums.ParseMode.HTML)
    grp = await group_settings(msg.chat.id)
    await send_welcome_for_member(msg.chat.id, msg.from_user, msg.chat, grp)


@app.on_message(filters.command("setwelcomemedia") & filters.group)
async def cmd_setwelcomemedia(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can change welcome media.</blockquote>", parse_mode=enums.ParseMode.HTML)
    media = msg.reply_to_message
    if not media:
        return await msg.reply("<b>ᴜꜱᴀɢᴇ</b>\n\n<blockquote>Reply to a photo or video with <code>/setwelcomemedia</code>.</blockquote>", parse_mode=enums.ParseMode.HTML)
    media_type, file_id = None, None
    if media.photo:
        media_type, file_id = "photo", media.photo.file_id
    elif media.video:
        media_type, file_id = "video", media.video.file_id
    if not file_id:
        return await msg.reply("<b>⚠️ Iɴᴠᴀʟɪᴅ Mᴇᴅɪᴀ</b>\n\n<blockquote>Please reply to a photo or video.</blockquote>", parse_mode=enums.ParseMode.HTML)
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET welcome_media_type=?, welcome_media_file_id=? WHERE chat_id=?",
                         (media_type, file_id, msg.chat.id))
        await db.commit()
    await msg.reply("<b>✅ Wᴇʟᴄᴏᴍᴇ Mᴇᴅɪᴀ Sᴀᴠᴇᴅ</b>\n\n<blockquote>Your welcome photo/video is ready.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("delwelcomemedia") & filters.group)
async def cmd_delwelcomemedia(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can remove welcome media.</blockquote>", parse_mode=enums.ParseMode.HTML)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET welcome_media_type=NULL, welcome_media_file_id=NULL WHERE chat_id=?", (msg.chat.id,))
        await db.commit()
    await msg.reply("<b>✅ Wᴇʟᴄᴏᴍᴇ Mᴇᴅɪᴀ Rᴇᴍᴏᴠᴇᴅ</b>\n\n<blockquote>Welcome messages will be sent as text.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("welcomebutton") & filters.group)
async def cmd_welcomebutton(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can manage welcome buttons.</blockquote>", parse_mode=enums.ParseMode.HTML)
    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2 or "|" not in parts[1]:
        return await msg.reply("<b>ᴜꜱᴀɢᴇ</b>\n\n<blockquote><code>/welcomebutton Label | https://example.com</code></blockquote>", parse_mode=enums.ParseMode.HTML)
    label, url = [part.strip() for part in parts[1].split("|", 1)]
    parsed = urlsplit(url)
    if not label or parsed.scheme != "https" or not parsed.netloc:
        return await msg.reply("<b>⚠️ Iɴᴠᴀʟɪᴅ Bᴜᴛᴛᴏɴ</b>\n\n<blockquote>Enter a button label and a valid HTTPS link.</blockquote>", parse_mode=enums.ParseMode.HTML)
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute("SELECT welcome_buttons FROM groups WHERE chat_id=?", (msg.chat.id,))).fetchone()
        try:
            buttons = json.loads(row[0] or "[]")
        except (TypeError, ValueError):
            buttons = []
        if len(buttons) >= 4:
            return await msg.reply("<b>⚠️ Bᴜᴛᴛᴏɴ Lɪᴍɪᴛ</b>\n\n<blockquote>Maximum 4 welcome buttons allowed.</blockquote>", parse_mode=enums.ParseMode.HTML)
        buttons.append({"label": label[:50], "url": url})
        await db.execute("UPDATE groups SET welcome_buttons=? WHERE chat_id=?", (json.dumps(buttons), msg.chat.id))
        await db.commit()
    await msg.reply("<b>✅ Wᴇʟᴄᴏᴍᴇ Bᴜᴛᴛᴏɴ Aᴅᴅᴇᴅ</b>\n\n<blockquote>The button will appear below the welcome message.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("delwelcomebutton") & filters.group)
async def cmd_delwelcomebutton(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can manage welcome buttons.</blockquote>", parse_mode=enums.ParseMode.HTML)
    parts = msg.text.split(maxsplit=1)
    label = parts[1].strip().casefold() if len(parts) > 1 else ""
    if not label:
        return await msg.reply("<b>ᴜꜱᴀɢᴇ</b>\n\n<blockquote><code>/delwelcomebutton Label</code></blockquote>", parse_mode=enums.ParseMode.HTML)
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute("SELECT welcome_buttons FROM groups WHERE chat_id=?", (msg.chat.id,))).fetchone()
        try:
            buttons = json.loads(row[0] or "[]") if row else []
        except (TypeError, ValueError):
            buttons = []
        updated = [item for item in buttons if str(item.get("label", "")).casefold() != label]
        await db.execute("UPDATE groups SET welcome_buttons=? WHERE chat_id=?", (json.dumps(updated), msg.chat.id))
        await db.commit()
    if len(updated) < len(buttons):
        return await msg.reply("<b>✅ Bᴜᴛᴛᴏɴ Rᴇᴍᴏᴠᴇᴅ</b>\n\n<blockquote>The selected welcome button has been removed.</blockquote>", parse_mode=enums.ParseMode.HTML)
    await msg.reply("<b>ℹ️ Bᴜᴛᴛᴏɴ Nᴏᴛ Fᴏᴜɴᴅ</b>\n\n<blockquote>No welcome button matches that label.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("welcome") & filters.group)
async def cmd_welcome(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can change welcome settings.</blockquote>", parse_mode=enums.ParseMode.HTML)
    grp = await group_settings(msg.chat.id)
    arg = msg.command[1].lower() if len(msg.command) > 1 else "status"
    if arg == "status":
        state = "ON" if grp["welcome_enabled"] else "OFF"
        return await msg.reply(f"<b>🌷 Wᴇʟᴄᴏᴍᴇ: {state}</b>\n\n<blockquote>Use <code>/welcome on</code> or <code>/welcome off</code>. Test with <code>/previewwelcome</code>.</blockquote>", parse_mode=enums.ParseMode.HTML)
    if arg not in ("on", "off"):
        return await msg.reply("<b>ᴜꜱᴀɢᴇ</b>\n\n<blockquote><code>/welcome on</code> or <code>/welcome off</code></blockquote>", parse_mode=enums.ParseMode.HTML)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET welcome_enabled=? WHERE chat_id=?", (arg == "on", msg.chat.id))
        await db.commit()
    state = "Eɴᴀʙʟᴇᴅ" if arg == "on" else "Dɪꜱᴀʙʟᴇᴅ"
    await msg.reply(f"<b>🌷 Wᴇʟᴄᴏᴍᴇ {state}</b>\n\n<blockquote>Welcome messages are now {arg.upper()}.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command(["resetwelcome", "delwelcome"]) & filters.group)
async def cmd_resetwelcome(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("<b>🔒 Aᴅᴍɪɴꜱ Oɴʟʏ</b>\n\n<blockquote>Only group admins can reset the welcome message.</blockquote>", parse_mode=enums.ParseMode.HTML)
    await group_settings(msg.chat.id)
    default_text = "🌷 <b>Welcome, {mention}!</b>\n\n<blockquote>Gulabo is happy to have you in <b>{chatname}</b>. Be kind, stay active &amp; enjoy!</blockquote>"
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET welcome_text=? WHERE chat_id=?", (default_text, msg.chat.id))
        await db.commit()
    await msg.reply("<b>✅ Wᴇʟᴄᴏᴍᴇ Rᴇꜱᴇᴛ</b>\n\n<blockquote>Default welcome text restored. Your media and buttons are unchanged.</blockquote>", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("setgoodbye") & filters.group)
async def cmd_setgoodbye(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    text = msg.text.split(maxsplit=1)[1].strip() if len(msg.text.split(maxsplit=1)) > 1 else ""
    if not text:
        return await msg.reply("Usage: /setgoodbye Bye [MENTION] (Telegram HTML supported)")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET goodbye_text=? WHERE chat_id=?", (text, msg.chat.id))
        await db.commit()
    await msg.reply("✅ Goodbye message saved.")

@app.on_message(filters.command("goodbye") & filters.group)
async def cmd_goodbye(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    grp = await group_settings(msg.chat.id)
    arg = msg.command[1].lower() if len(msg.command) > 1 else ""
    if arg not in ("on", "off"):
        return await msg.reply(f"Goodbye is {'ON' if grp['goodbye_enabled'] else 'OFF'}. Use /goodbye on|off")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET goodbye_enabled=? WHERE chat_id=?", (arg == "on", msg.chat.id))
        await db.commit()
    await msg.reply(f"✅ Goodbye {arg.upper()}")

@app.on_message(filters.command("resetgoodbye") & filters.group)
async def cmd_resetgoodbye(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET goodbye_text='Goodbye, {first}! 👋' WHERE chat_id=?", (msg.chat.id,))
        await db.commit()
    await msg.reply("✅ Goodbye message reset.")

@app.on_message(filters.command("abuseaction") & filters.group)
async def cmd_abuseaction(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    action = msg.command[1].lower() if len(msg.command) > 1 else ""
    if action not in {"warn", "ban", "kick", "mute", "delete"}:
        return await msg.reply("Usage: /abuseaction warn|ban|kick|mute|delete")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET abuse_action=? WHERE chat_id=?", (action, msg.chat.id))
        await db.commit()
    await msg.reply(f"✅ Abuse action set to: {action.upper()}")

@app.on_message(filters.command("abusefilter") & filters.group)
async def cmd_abusefilter(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    arg = msg.command[1].lower() if len(msg.command) > 1 else ""
    if arg not in ("on", "off"):
        return await msg.reply("Usage: /abusefilter on|off")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET abuse_enabled=? WHERE chat_id=?", (arg == "on", msg.chat.id))
        await db.commit()
    await msg.reply(f"✅ Abuse filter {arg.upper()}")

@app.on_message(filters.command(["setabuseword", "addabuselist"]) & filters.group)
async def cmd_setabuseword(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    parts = (msg.text or "").split(maxsplit=1)
    word = parts[1].strip() if len(parts) > 1 else ""
    if not word and msg.reply_to_message:
        word = (msg.reply_to_message.text or msg.reply_to_message.caption or "").strip()
    if not word:
        return await msg.reply("Send `/addabuselist <word or phrase>`, or reply to a text message with `/addabuselist`.")
    if len(word) > 100 or "\n" in word or "\r" in word:
        return await msg.reply("Add one word or phrase per action (up to 100 characters). For longer lists, upload a `.txt` file.")
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("INSERT OR IGNORE INTO group_abuse_words(chat_id,word) VALUES (?,?)", (msg.chat.id, word.casefold()))
        await db.commit()
    _ABUSE_REGEX_CACHE.pop(msg.chat.id, None)
    await msg.reply("Custom abuse phrase added." if cur.rowcount else "That custom abuse phrase is already on the list.")

@app.on_message(filters.command("delabuseword") & filters.group)
async def cmd_delabuseword(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Group admins only.")
    word = msg.text.split(maxsplit=1)[1].strip().lower() if len(msg.text.split(maxsplit=1)) > 1 else ""
    if not word:
        return await msg.reply("Usage: /delabuseword word")
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM group_abuse_words WHERE chat_id=? AND word=? COLLATE NOCASE",
            (msg.chat.id, word.casefold()),
        )
        await db.commit()
    _ABUSE_REGEX_CACHE.pop(msg.chat.id, None)
    await msg.reply(
        "✅ Word removed." if cur.rowcount else "That word was not in this group's custom abuse list."
    )

@app.on_message(filters.command("abusewords") & filters.group)
async def cmd_abusewords(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    action = msg.command[1].casefold() if len(msg.command) > 1 else "list"
    if action == "clear":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM group_abuse_words WHERE chat_id=?", (msg.chat.id,))
            await db.commit()
        return await msg.reply("✅ All custom abuse phrases cleared for this group.")
    if action in {"append", "replace"}:
        return await msg.reply(f"Upload a UTF-8 `.txt` file with caption `/abusewords {action}`. Use one phrase per line; lines starting with `#` are ignored.")
    words = await group_words(msg.chat.id)
    preview = "\n".join(f"• `{w}`" for w in words[:80]) if words else "No custom phrases."
    more = f"\n…plus {len(words)-80} more" if len(words) > 80 else ""
    await msg.reply("**Custom abuse phrases**\n" + preview + more + "\n\nSend a UTF-8 `.txt` with `/abusewords append` or `/abusewords replace`; use `/abusewords clear` to remove all.")

@app.on_message(filters.document & filters.group)
async def upload_abuse_words(_, msg: Message):
    # Only an admin's explicitly named .txt file is imported as this group's abuse list.
    if not msg.document or not (msg.document.file_name or "").lower().endswith(".txt"):
        return
    caption_tokens = (msg.caption or "").casefold().split()
    if not caption_tokens or caption_tokens[0].split("@")[0] != "/abusewords":
        return await msg.reply("To import this list, resend the UTF-8 `.txt` with caption `/abusewords append` or `/abusewords replace`.")
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("❌ Only group admins can upload an abuse-word .txt file.")
    if msg.document.file_size and msg.document.file_size > 1024 * 1024:
        return await msg.reply("❌ TXT file max size is 1 MB.")
    path = await msg.download()
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
        words = sorted({line.strip().casefold() for line in raw.splitlines() if line.strip() and not line.lstrip().startswith("#")})
        if not words:
            return await msg.reply("The TXT file is empty. Add one word or phrase per line.")
        if len(words) > 5000 or any(len(w) > 100 for w in words):
            return await msg.reply("❌ Limit: 5000 entries, max 100 characters each.")
        if len(caption_tokens) < 2 or caption_tokens[1] not in {"append", "replace"}:
            return await msg.reply("Use caption `/abusewords append` to add phrases or `/abusewords replace` to replace the custom list.")
        replace_list = caption_tokens[1] == "replace"
        async with aiosqlite.connect(DB_PATH) as db:
            if replace_list:
                await db.execute("DELETE FROM group_abuse_words WHERE chat_id=?", (msg.chat.id,))
            await db.executemany(
                "INSERT OR IGNORE INTO group_abuse_words(chat_id,word) VALUES (?,?)",
                [(msg.chat.id, w) for w in words],
            )
            await db.commit()
        _ABUSE_REGEX_CACHE.pop(msg.chat.id, None)
        mode = "replaced with" if replace_list else "updated; entries appended"
        await msg.reply(f"✅ Custom abuse list {mode}: {len(words)} unique entries. Matching messages use `/abuseaction`.")
    except UnicodeDecodeError:
        await msg.reply("❌ The TXT file must use UTF-8 encoding.")
    except Exception:
        logger.exception("Unhandled handler exception")
        await msg.reply("❌ TXT import failed.")
    finally:
        try: os.remove(path)
        except Exception: pass

FILTER_MEDIA_PREFIX = "GULABO_FILTER_MEDIA:"


def filter_response_payload(message: Message) -> str:
    """Serialize a replied-to text or Telegram file_id for a reusable group filter."""
    media_fields = ("photo", "video", "animation", "audio", "voice", "video_note", "sticker", "document")
    for media_type in media_fields:
        item = getattr(message, media_type, None)
        file_id = getattr(item, "file_id", None) if item else None
        if file_id:
            payload = {
                "media_type": media_type,
                "file_id": file_id,
                "caption": getattr(message, "caption", None) or "",
            }
            return FILTER_MEDIA_PREFIX + json.dumps(payload, ensure_ascii=False)
    return message.text or message.caption or ""


async def send_filter_response(trigger_message: Message, response: str):
    if not response.startswith(FILTER_MEDIA_PREFIX):
        return await trigger_message.reply(response)
    try:
        payload = json.loads(response[len(FILTER_MEDIA_PREFIX):])
        kwargs = {"parse_mode": enums.ParseMode.DISABLED, "reply_to_message_id": trigger_message.id}
        if payload.get("caption") and payload.get("media_type") not in {"sticker", "video_note"}:
            kwargs["caption"] = payload["caption"]
        return await app.send_cached_media(trigger_message.chat.id, payload["file_id"], **kwargs)
    except Exception as exc:
        print(f"Saved media filter delivery failed in {trigger_message.chat.id}: {exc}")
        return await trigger_message.reply("I could not resend the saved media. Please ask an administrator to update this filter.")


@app.on_message(filters.command(["save", "filter"]) & filters.group)
async def cmd_save(_, msg: Message):
    try:
        if not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply(ff("Group administrators only."))
        args = msg.command[1:]
        if not args:
            return await msg.reply(ff("/filter [keyword|emoji|sticker|gif] [response] (or /save [keyword] [response])"))
        kw = args[0].casefold().strip()
        if not kw or len(kw) > 100:
            return await msg.reply(ff("Filter triggers must be 1–100 characters."))
        resp = " ".join(args[1:]).strip() if len(args) > 1 else (
            filter_response_payload(msg.reply_to_message) if msg.reply_to_message else ""
        )
        if not resp:
            return await msg.reply(ff("Please provide a response or reply to a message."))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR REPLACE INTO group_filters (chat_id,keyword,response) VALUES (?,?,?)",
                (msg.chat.id, kw, resp)
            )
            await db.commit()
        await msg.reply(ff(f"Saved the filter: '{kw}'."))
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("stop") & filters.group)
async def cmd_stop(_, msg: Message):
    try:
        if not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply(ff("Group administrators only."))
        if len(msg.command) < 2:
            return await msg.reply(ff("/stop [keyword]"))
        kw = " ".join(msg.command[1:]).casefold().strip()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM group_filters WHERE chat_id=? AND keyword=?", (msg.chat.id, kw)
            )
            await db.commit()
        await msg.reply(ff(f"Removed the filter: '{kw}'."))
    except Exception:
        logger.exception("Unhandled handler exception")

@app.on_message(filters.command("filters") & filters.group)
async def cmd_filters(_, msg: Message):
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT keyword FROM group_filters WHERE chat_id=?", (msg.chat.id,)
            ) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await msg.reply(ff("No saved filters are configured in this group."))
        kws = "\n".join(f"• `{r[0]}`" for r in rows)
        await msg.reply(f"🔍 **{ff('Active Filters')}**\n\n{kws}")
    except Exception:
        logger.exception("Unhandled handler exception")

# ─── GROUP CONTENT LOCKS ──────────────────────────────────────────
LOCK_ALIASES = {
    "photo": "photos", "video": "videos", "sticker": "stickers",
    "animation": "gif", "voice": "vn", "voicenote": "vn", "voice_note": "vn",
}
LOCK_TYPES = {"all", "media", "photos", "videos", "gif", "stickers", "vn", "audio", "documents", "text", "links", "forwards", "polls", "contacts", "locations"}
MEDIA_LOCK_TYPES = {"photos", "videos", "gif", "stickers", "vn", "audio", "documents"}


async def get_group_locks(chat_id: int) -> set[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT lock_type FROM group_message_locks WHERE chat_id=?", (chat_id,)) as cur:
            return {row[0] for row in await cur.fetchall()}


def locked_content_types(msg: Message) -> set[str]:
    types=set()
    if msg.photo: types.add("photos")
    if msg.video: types.add("videos")
    if msg.animation: types.add("gif")
    if msg.sticker: types.add("stickers")
    if msg.voice or msg.video_note: types.add("vn")
    if msg.audio: types.add("audio")
    if msg.document: types.add("documents")
    if msg.text or msg.caption: types.add("text")
    if msg.poll: types.add("polls")
    if msg.contact: types.add("contacts")
    if msg.location or msg.venue: types.add("locations")
    if msg.forward_date or msg.forward_from or msg.forward_from_chat or getattr(msg, "forward_origin", None): types.add("forwards")
    content=f"{msg.text or ''}\n{msg.caption or ''}"
    if re.search(r"(?:https?://|www\.|t\.me/)", content, re.IGNORECASE): types.add("links")
    if types & MEDIA_LOCK_TYPES: types.add("media")
    return types


async def enforce_group_locks(msg: Message) -> bool:
    if not msg.from_user or msg.from_user.is_bot or await is_admin(msg.chat.id, msg.from_user.id):
        return False
    if await is_group_approved(msg.chat.id, msg.from_user.id):
        return False
    locks=await get_group_locks(msg.chat.id)
    kinds=locked_content_types(msg)
    blocked="all" in locks or bool(locks & kinds)
    if not blocked and "media" in locks and kinds & MEDIA_LOCK_TYPES:
        blocked=True
    if not blocked:
        return False
    try:
        await msg.delete()
    except FloodWait as exc:
        print(f"Locked-message deletion in {msg.chat.id} rate-limited for {exc.value}s")
    except Exception as exc:
        print(f"Locked-message deletion failed in {msg.chat.id}: {exc}")
    return True


@app.on_message(filters.command("lock") & filters.group)
async def cmd_lock(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    token=msg.command[1].casefold().replace("-", "_") if len(msg.command)>1 else ""
    lock_type=LOCK_ALIASES.get(token, token)
    if lock_type not in LOCK_TYPES:
        return await msg.reply("Use `/lock media|vn|stickers|gif|photos|videos|audio|documents|text|links|forwards|polls|contacts|locations|all`.")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO group_message_locks(chat_id,lock_type,set_by) VALUES (?,?,?)", (msg.chat.id, lock_type, msg.from_user.id))
        await db.commit()
    label="all message types" if lock_type=="all" else ("photos, videos, GIFs, stickers, voice notes, audio, and documents" if lock_type=="media" else lock_type)
    await msg.reply(f"🔒 **{label.title()} locked.** Non-admin messages of this type will be removed. Gulabo needs Delete Messages permission.")


@app.on_message(filters.command("unlock") & filters.group)
async def cmd_unlock(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    token=msg.command[1].casefold().replace("-", "_") if len(msg.command)>1 else ""
    lock_type=LOCK_ALIASES.get(token, token)
    if lock_type not in LOCK_TYPES:
        return await msg.reply("Use `/unlock media|vn|stickers|gif|photos|videos|audio|documents|text|links|forwards|polls|contacts|locations|all`.")
    async with aiosqlite.connect(DB_PATH) as db:
        if lock_type=="all":
            await db.execute("DELETE FROM group_message_locks WHERE chat_id=?", (msg.chat.id,))
        else:
            await db.execute("DELETE FROM group_message_locks WHERE chat_id=? AND lock_type=?", (msg.chat.id, lock_type))
        await db.commit()
    await msg.reply("🔓 All message locks cleared." if lock_type=="all" else f"🔓 **{lock_type.title()} unlocked.**")


# ─── PRACTICAL GROUP MODERATION TOOLKIT ───────────────────────────
FLOOD_WINDOWS = defaultdict(deque)
FLOOD_LAST_ACTION = {}
FLOOD_ACTIONS = {"delete", "warn", "mute", "ban"}
SLOWMODE_LAST = defaultdict(dict)
SLOWMODE_NOTICE_AT = {}


async def maybe_enforce_slowmode(msg: Message, settings) -> bool:
    """Delete non-admin messages sent before the group's slow-mode interval expires."""
    seconds = max(0, int(settings["slowmode_seconds"] or 0))
    user = msg.from_user
    if seconds < 1 or not user or user.is_bot:
        return False
    text = msg.text or msg.caption or ""
    if text.lstrip().startswith("/"):
        return False
    if is_owner(user.id) or await is_admin(msg.chat.id, user.id):
        return False
    if await is_group_approved(msg.chat.id, user.id):
        return False

    now = time.monotonic()
    per_user = SLOWMODE_LAST[msg.chat.id]
    last = per_user.get(user.id)
    if last is None or now - last >= seconds:
        per_user[user.id] = now
        if len(per_user) > 5000:
            cutoff = now - max(seconds * 4, 300)
            for old_id, sent_at in list(per_user.items()):
                if sent_at < cutoff:
                    per_user.pop(old_id, None)
        return False

    try:
        await msg.delete()
    except Exception as exc:
        print(f"Slow-mode deletion failed in {msg.chat.id}: {exc}")
    key = (msg.chat.id, user.id)
    if now - SLOWMODE_NOTICE_AT.get(key, 0) >= 8:
        SLOWMODE_NOTICE_AT[key] = now
        try:
            remaining = max(1, int(seconds - (now - last)))
            await msg.reply(f"Slow mode is enabled. Please wait {remaining}s before posting again.")
        except Exception:
            pass
    return True


async def moderation_target_id(msg: Message, allow_nonmember: bool = False):
    """Resolve a moderation target from a replied-to user, numeric ID, or current-group @username."""
    if msg.reply_to_message and msg.reply_to_message.from_user:
        return msg.reply_to_message.from_user.id
    args = getattr(msg, "command", None) or []
    if len(args) < 2:
        return None
    selector = str(args[1]).rstrip(",;:!?)")
    if selector.isdigit():
        return int(selector)
    if not selector.startswith("@"):
        return None
    username = selector[1:]
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
        return None
    try:
        user = await app.get_users(username)
    except Exception:
        return None
    if not user or not getattr(user, "id", None):
        return None
    user_id = int(user.id)
    if not allow_nonmember:
        try:
            member = await app.get_chat_member(msg.chat.id, user_id)
        except Exception:
            return None
        if member.status in (enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED):
            return None
    return user_id


def parse_duration(token: str, default_seconds: int = 3600):
    if not token:
        return default_seconds
    match = re.fullmatch(r"(\d+)([smhd])", token.casefold())
    if not match:
        raise ValueError("Use a duration such as 15m, 2h, or 1d.")
    amount = int(match.group(1))
    unit = {"s": 1, "m": 60, "h": 3600, "d": 86400}[match.group(2)]
    seconds = amount * unit
    if seconds < 60 or seconds > 30 * 86400:
        raise ValueError("Mute duration must be from 1 minute to 30 days.")
    return seconds


async def get_group_warning_count(chat_id: int, user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT warnings FROM group_user_warnings WHERE chat_id=? AND user_id=?",
            (chat_id, user_id),
        ) as cur:
            row = await cur.fetchone()
    return int(row[0]) if row else 0


async def add_group_warning(chat_id: int, user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO group_user_warnings(chat_id,user_id,warnings,updated_at) "
            "VALUES (?,?,1,datetime('now')) ON CONFLICT(chat_id,user_id) DO UPDATE SET "
            "warnings=warnings+1, updated_at=datetime('now')",
            (chat_id, user_id),
        )
        await db.commit()
    return await get_group_warning_count(chat_id, user_id)


async def clear_group_warnings(chat_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM group_user_warnings WHERE chat_id=? AND user_id=?",
            (chat_id, user_id),
        )
        await db.commit()


async def apply_warning(chat_id: int, user_id: int, actor_id: int = 0, reason: str = "", source: str = "automatic") -> tuple[int, bool, int]:
    count = await add_group_warning(chat_id, user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        event = await db.execute(
            "INSERT INTO group_warning_events(chat_id,user_id,actor_id,reason,source) VALUES (?,?,?,?,?)",
            (chat_id, user_id, actor_id or 0, reason[:300], source[:32]),
        )
        event_id = int(event.lastrowid)
        await db.commit()
    settings = await group_settings(chat_id)
    limit = max(1, int(settings["warning_limit"] or 3))
    action = (settings["warning_action"] or "ban").casefold()
    if count >= limit and action in {"ban", "kick", "mute"}:
        try:
            if action == "ban":
                await restrict_group_member(chat_id, user_id)
            elif action == "kick":
                await app.ban_chat_member(chat_id, user_id)
                await app.unban_chat_member(chat_id, user_id)
            else:
                await app.restrict_chat_member(
                    chat_id, user_id,
                    ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                                    can_send_other_messages=False, can_add_web_page_previews=False),
                    until_date=int(time.time()) + 3600,
                )
            await clear_group_warnings(chat_id, user_id)
            return count, True, event_id
        except FloodWait:
            raise
        except Exception:
            return count, False
    return count, False, event_id


async def moderation_failure(msg: Message, exc: Exception):
    if isinstance(exc, FloodWait):
        seconds = max(1, int(getattr(exc, "value", 1)))
        return await msg.reply(f"Telegram rate-limited this action. Please retry in {seconds} seconds.")
    return await msg.reply(
        "I could not complete that action. Check that Gulabo is an administrator with the required permission, and that the target is not an administrator."
    )


def restricted_member_permissions():
    return ChatPermissions(
        can_send_messages=False,
        can_send_media_messages=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
    )


async def restrict_group_member(chat_id: int, user_id: int, until_date=None):
    kwargs = {"until_date": until_date} if until_date is not None else {}
    return await app.restrict_chat_member(chat_id, user_id, restricted_member_permissions(), **kwargs)


async def restore_group_member(chat_id: int, user_id: int):
    await app.unban_chat_member(chat_id, user_id)
    chat = await app.get_chat(chat_id)
    permissions = chat.permissions or ChatPermissions(
        can_send_messages=True,
        can_send_media_messages=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )
    return await app.restrict_chat_member(chat_id, user_id, permissions)


@app.on_message(filters.command("purge") & filters.group)
async def cmd_purge(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    try:
        if msg.reply_to_message:
            start_id = msg.reply_to_message.id
            amount = int(msg.command[1]) if len(msg.command) > 1 else max(1, min(100, msg.id - start_id))
            if amount < 1 or amount > 100:
                return await msg.reply("Choose 1–100 messages. Telegram can bulk-delete up to 100 at a time.")
            target_ids = list(range(start_id, min(msg.id, start_id + amount)))
        else:
            amount = int(msg.command[1]) if len(msg.command) > 1 else 10
            if amount < 1 or amount > 100:
                return await msg.reply("Usage: `/purge 1-100` (or reply to the first message and use `/purge <count>`).")
            target_ids = list(range(max(1, msg.id - amount), msg.id))
        for offset in range(0, len(target_ids), 100):
            await app.delete_messages(msg.chat.id, target_ids[offset:offset + 100], revoke=True)
        # Always remove the purge command too; no success message is left behind.
        await app.delete_messages(msg.chat.id, [msg.id], revoke=True)
    except ValueError:
        return await msg.reply("Usage: `/purge 1-100` (or reply to the first message and use `/purge <count>`).")
    except Exception as exc:
        await moderation_failure(msg, exc)

@app.on_message(filters.command(["del", "dl"]) & filters.group)
async def cmd_delete_replied(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    if not msg.reply_to_message:
        return await msg.reply("Reply to the message you want removed, then use `/del`.")
    try:
        await app.delete_messages(msg.chat.id, [msg.reply_to_message.id, msg.id], revoke=True)
    except Exception as exc:
        await moderation_failure(msg, exc)


@app.on_message(filters.command("warn") & filters.group)
async def cmd_warn(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/warn @username [reason]`, or use `/warn <user_id> [reason]`.")
    if await is_admin(msg.chat.id, target_id):
        return await msg.reply("Gulabo will not warn a group administrator.")
    try:
        reason_start = 1 if msg.reply_to_message else 2
        reason = " ".join(msg.command[reason_start:]).strip()
        count, banned, event_id = await apply_warning(msg.chat.id, target_id, actor_id=msg.from_user.id, reason=reason, source="manual")
        if banned:
            return await msg.reply(f"🚫 User `{target_id}` reached the configured warning threshold and received the automatic action. Their counter was reset after success.")
        settings = await group_settings(msg.chat.id)
        suffix = f"\nReason: {reason}" if reason else ""
        await msg.reply(
            f"⚠️ Warning **{count}/{settings['warning_limit']}** issued to `{target_id}`.{suffix}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Unwarn", callback_data=f"unwarn:{target_id}:{event_id}")]]),
        )
    except FloodWait as exc:
        await moderation_failure(msg, exc)


@app.on_message(filters.command("warnings") & filters.group)
async def cmd_warnings(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/warnings @username`, or use `/warnings <user_id>`.")
    count = await get_group_warning_count(msg.chat.id, target_id)
    settings = await group_settings(msg.chat.id)
    await msg.reply(f"Member `{target_id}` has **{count}/{settings['warning_limit']}** active warnings in this group.")


@app.on_message(filters.command("resetwarns") & filters.group)
async def cmd_reset_warnings(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/resetwarns @username`, or use `/resetwarns <user_id>`.")
    await clear_group_warnings(msg.chat.id, target_id)
    await msg.reply(f"✅ Warnings cleared for `{target_id}` in this group.")


@app.on_message(filters.command("mute") & filters.group)
async def cmd_mute(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/mute @username [15m|2h|1d]`, or use `/mute <user_id> [15m|2h|1d]`.")
    if await is_admin(msg.chat.id, target_id):
        return await msg.reply("Gulabo will not mute a group administrator.")
    duration_args = list(msg.command[1:])
    if not msg.reply_to_message and duration_args and (duration_args[0].isdigit() or duration_args[0].startswith("@")):
        duration_args.pop(0)
    duration_token = duration_args[0] if duration_args else ""
    try:
        seconds = parse_duration(duration_token)
        until = int(time.time()) + seconds
        await app.restrict_chat_member(
            msg.chat.id, target_id,
            ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                            can_send_other_messages=False, can_add_web_page_previews=False),
            until_date=until,
        )
        await msg.reply(f"🔇 User `{target_id}` muted for {duration_token or '1h'}.")
    except ValueError as exc:
        await msg.reply(str(exc))
    except Exception as exc:
        await moderation_failure(msg, exc)


@app.on_message(filters.command("unmute") & filters.group)
async def cmd_unmute(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/unmute @username`, or use `/unmute <user_id>`.")
    try:
        chat = await app.get_chat(msg.chat.id)
        permissions = chat.permissions or ChatPermissions(
            can_send_messages=True, can_send_media_messages=True,
            can_send_other_messages=True, can_add_web_page_previews=True,
        )
        await app.restrict_chat_member(msg.chat.id, target_id, permissions)
        await msg.reply(f"🔊 User `{target_id}` has been unmuted; group-default permissions restored.")
    except Exception as exc:
        await moderation_failure(msg, exc)


@app.on_message(filters.command(["kickuser", "kick"]) & filters.group)
async def cmd_kick(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    target_id = await moderation_target_id(msg)
    if not target_id:
        return await msg.reply("Reply to the member, use `/kick @username`, `/kickuser @username`, or use the matching numeric user-ID form.")
    if await is_admin(msg.chat.id, target_id):
        return await msg.reply("Gulabo will not kick a group administrator.")
    try:
        await app.ban_chat_member(msg.chat.id, target_id)
        await app.unban_chat_member(msg.chat.id, target_id)
        await msg.reply(f"👢 User `{target_id}` was removed from the group and may rejoin.")
    except Exception as exc:
        await moderation_failure(msg, exc)


@app.on_message(filters.command(["flood", "floodwait"]) & filters.group)
async def cmd_flood(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    settings = await group_settings(msg.chat.id)
    choice = msg.command[1].casefold() if len(msg.command) > 1 else "status"
    if choice.isdigit():
        seconds = int(choice)
        if not 2 <= seconds <= 60:
            return await msg.reply("Use `/floodwait <2-60>` to set the flood detection window in seconds.")
        await group_settings(msg.chat.id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE groups SET flood_window_seconds=? WHERE chat_id=?", (seconds, msg.chat.id))
            await db.commit()
        return await msg.reply(f"✅ Flood wait window set to {seconds} seconds. Current message threshold is unchanged.")
    if choice not in {"on", "off", "status"}:
        return await msg.reply("Use `/flood on|off|status` or `/floodwait <2-60>`.")
    if choice in {"on", "off"}:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE groups SET flood_enabled=? WHERE chat_id=?", (choice == "on", msg.chat.id))
            await db.commit()
        settings = await group_settings(msg.chat.id)
    state = "ON" if settings["flood_enabled"] else "OFF"
    await msg.reply(
        f"🛡️ **Flood protection: {state}**\n"
        f"Threshold: {settings['flood_limit']} messages / {settings['flood_window_seconds']} seconds\n"
        f"Action: {settings['flood_action'].upper()}\n"
        "Configure with `/floodlimit <messages> <seconds>` and `/floodaction delete|warn|mute|ban`."
    )


@app.on_message(filters.command("floodlimit") & filters.group)
async def cmd_floodlimit(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    if len(msg.command) == 1:
        settings = await group_settings(msg.chat.id)
        return await msg.reply(f"Current limit: {settings['flood_limit']} messages in {settings['flood_window_seconds']} seconds. Use `/floodlimit <messages> <seconds>`.")
    try:
        count, seconds = int(msg.command[1]), int(msg.command[2])
        if not (3 <= count <= 30 and 2 <= seconds <= 60):
            raise ValueError
    except (IndexError, ValueError):
        return await msg.reply("Use `/floodlimit <messages> <seconds>`; messages: 3–30, seconds: 2–60. Example: `/floodlimit 6 8`.")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET flood_limit=?, flood_window_seconds=? WHERE chat_id=?", (count, seconds, msg.chat.id))
        await db.commit()
    await msg.reply(f"✅ Flood threshold set to {count} messages in {seconds} seconds.")


@app.on_message(filters.command("floodaction") & filters.group)
async def cmd_floodaction(_, msg: Message):
    if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
        return await msg.reply("Group administrators only.")
    choice = msg.command[1].casefold() if len(msg.command) > 1 else ""
    if choice not in FLOOD_ACTIONS:
        return await msg.reply("Use `/floodaction delete|warn|mute|ban`.")
    await group_settings(msg.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET flood_action=? WHERE chat_id=?", (choice, msg.chat.id))
        await db.commit()
    await msg.reply(f"✅ Flood action set to **{choice.upper()}**.")


@app.on_message(filters.command("ban") & filters.group)
async def cmd_ban(_, msg: Message):
    try:
        if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply(ff("Group administrators only."))
        target_id = await moderation_target_id(msg)
        if not target_id:
            return await msg.reply("Reply to the member, use `/ban @username [reason]`, or use `/ban <user_id> [reason]`.")
        if target_id == msg.from_user.id or await is_admin(msg.chat.id, target_id):
            return await msg.reply("Gulabo will not ban the invoking administrator or another group administrator.")
        await restrict_group_member(msg.chat.id, target_id)
        await msg.reply(f"🚫 Member `{target_id}` is restricted from sending messages.")
        await audit_group_event(msg.chat.id, "moderation", f"Posting restricted for `{target_id}` by `{msg.from_user.id}`")
    except FloodWait as exc:
        await moderation_failure(msg, exc)
    except Exception as exc:
        await moderation_failure(msg, exc)

@app.on_message(filters.command("unban") & filters.group)
async def cmd_unban(_, msg: Message):
    try:
        if not msg.from_user or not await is_admin(msg.chat.id, msg.from_user.id):
            return await msg.reply(ff("Group administrators only."))
        target_id = await moderation_target_id(msg, allow_nonmember=True)
        if not target_id:
            return await msg.reply("Reply to a member, use `/unban @username`, or use `/unban <user_id>`.")
        await restore_group_member(msg.chat.id, target_id)
        await msg.reply(f"✅ Posting restriction removed for `{target_id}`; group-default permissions restored.")
        await audit_group_event(msg.chat.id, "moderation", f"Posting restriction removed for `{target_id}` by `{msg.from_user.id}`")
    except FloodWait as exc:
        await moderation_failure(msg, exc)
    except Exception as exc:
        await moderation_failure(msg, exc)

# ─── ANTI-ABUSE + FILTERS (group messages) ────────────────────────
ADULT_MEDIA_MARKERS = (
    "nsfw", "18+", "18plus", "adult", "xxx", "porn", "hentai",
    "explicit", "nude", "nudes", "sex", "lewd",
)

def has_explicit_adult_media_marker(msg: Message) -> bool:
    """Best-effort metadata/caption filter; Telegram does not expose visual NSFW labels."""
    parts = [msg.caption or "", msg.text or ""]
    for media in (msg.sticker, msg.animation, msg.document, msg.video):
        if media:
            parts.extend([
                str(getattr(media, "set_name", "") or ""),
                str(getattr(media, "file_name", "") or ""),
            ])
    metadata = " ".join(parts).casefold()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", metadata) for term in ADULT_MEDIA_MARKERS)

GAALI = [
    "fuck","shit","bitch","bastard","asshole","chutiya","madarchod",
    "bhenchod","gaandu","randi","haramzada","kamina","saala","kutte",
    "harami","madar",
]

def format_ai_reply_html(text: str, include_header: bool = True) -> str:
    """Format AI replies with safe HTML bold/code + Telegram blockquote."""
    escaped = html.escape(str(text or "").strip(), quote=False)
    escaped = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^\n*][\s\S]*?)\*\*", r"<b>\1</b>", escaped)
    if include_header:
        return f"🌷 <b>Gᴜʟᴀʙᴏ</b>\n<blockquote>{escaped}</blockquote>"
    return f"<blockquote>{escaped}</blockquote>"


def is_unique_substantive_group_message(chat_id: int, text: str) -> bool:
    """Reject recent duplicates and low-effort greetings for unsolicited replies."""
    normalized = re.sub(r"https?://\S+|www\.\S+|@\w+", " ", text.casefold())
    normalized = " ".join(re.sub(r"[^\w\s]", " ", normalized).split())
    if not normalized:
        return False
    recent = GROUP_RECENT_AUTO_REPLY_TEXTS[chat_id]
    if normalized in recent:
        return False
    recent.append(normalized)
    words = normalized.split()
    if normalized in LOW_EFFORT_GREETINGS or len(words) < 4 or len(normalized) < 18:
        return False
    return True


async def maybe_reply_in_group(msg: Message, settings, previous_group_activity):
    if not msg.from_user or msg.from_user.is_bot or not msg.text:
        return
    if not settings["group_ai_enabled"] or msg.text.lstrip().startswith("/"):
        return

    chat_id = msg.chat.id
    mentioned = bool(
        BOT_USERNAME
        and re.search(rf"(?<!\w)@{re.escape(BOT_USERNAME)}\b", msg.text, flags=re.IGNORECASE)
    )
    called_by_name = bool(re.search(r"(?<![\w])gulabo(?![\w])", msg.text, flags=re.IGNORECASE))
    replied_to_bot = bool(
        msg.reply_to_message
        and msg.reply_to_message.from_user
        and BOT_USER_ID
        and msg.reply_to_message.from_user.id == BOT_USER_ID
    )
    normalized_greeting = " ".join(re.sub(r"[^\w\s]", " ", msg.text.casefold()).split())
    is_greeting = normalized_greeting in LOW_EFFORT_GREETINGS
    direct = mentioned or called_by_name or replied_to_bot or is_greeting
    GROUP_AUTO_REPLY_COUNTS[chat_id] += 1
    unique_substantive = is_unique_substantive_group_message(chat_id, msg.text)

    if not direct:
        chance = max(0.0, min(1.0, float(settings["group_ai_chance"])))
        if not chance:
            return
        if GROUP_AUTO_REPLY_COUNTS[chat_id] < GROUP_AUTO_REPLY_THRESHOLDS[chat_id]:
            return
        if not unique_substantive:
            return
        if random.random() >= chance:
            return
    try:
        identity_reply = developer_identity_reply(msg.text) if direct else None
        if identity_reply:
            await msg.reply(format_ai_reply_html(identity_reply), parse_mode=enums.ParseMode.HTML)
            return
        await msg.reply_chat_action(enums.ChatAction.TYPING)
        reply = await gulabo_group_reply(chat_id, display_name(msg.from_user), msg.text, msg.from_user.id)
        chunks = split_telegram_text(reply, 3600)
        delivered = False
        for index, chunk in enumerate(chunks):
            if chunk:
                try:
                    await msg.reply(
                        format_ai_reply_html(chunk, include_header=(index == 0)),
                        parse_mode=enums.ParseMode.HTML,
                    )
                except Exception:
                    await msg.reply(chunk, parse_mode=enums.ParseMode.DISABLED)
                delivered = True
        if not direct and delivered:
            GROUP_AUTO_REPLY_COUNTS[chat_id] = 0
            GROUP_AUTO_REPLY_THRESHOLDS[chat_id] = random.randint(8, 14)
    except Exception as exc:
        logger.exception("Group AI Telegram delivery failed for chat %s (%s)", chat_id, type(exc).__name__)


@app.on_message(filters.group & filters.incoming, group=-1)
async def group_security_gate(_, msg: Message):
    """Apply configured group flood/lock rules before command handlers can process updates."""
    if not msg.from_user or msg.from_user.is_bot:
        return
    try:
        if await is_group_command_disabled(msg):
            raise StopPropagation
        settings = await group_settings(msg.chat.id)
        blocked = await maybe_enforce_flood(msg, settings)
        if not blocked:
            blocked = await enforce_group_locks(msg)
        if not blocked:
            blocked = await maybe_enforce_slowmode(msg, settings)
        if blocked:
            raise StopPropagation
    except StopPropagation:
        raise
    except Exception:
        logger.exception("Unhandled handler exception")


@app.on_message(filters.group & filters.incoming)
async def group_msg(_, msg: Message):
    try:
        if not msg.from_user or msg.from_user.is_bot:
            return
        chat_id = msg.chat.id
        text = msg.text or msg.caption or ""
        text_lo = text.casefold()
        settings_before_message = await group_settings(chat_id)
        previous_group_activity = settings_before_message["group_last_activity"]
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE groups SET group_last_activity=datetime('now') WHERE chat_id=?",
                (chat_id,),
            )
            await db.commit()

        # Track only observed group messages; Telegram does not expose a member's live online status.
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO group_activity(chat_id,user_id,username,first_name,last_seen) "
                "VALUES (?,?,?,?,datetime('now')) ON CONFLICT(chat_id,user_id) DO UPDATE SET "
                "username=excluded.username, first_name=excluded.first_name, last_seen=datetime('now')",
                (chat_id, msg.from_user.id, msg.from_user.username, msg.from_user.first_name),
            )
            await db.commit()

        # Register group
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT OR IGNORE INTO groups (chat_id) VALUES (?)", (chat_id,))
            await db.commit()

        if text and not text.lstrip().startswith("/"):
            await remember_group_message(chat_id, msg.from_user.id, display_name(msg.from_user), text)
            await remember_user_facts(msg.from_user.id, chat_id, text)

        if text and not text.lstrip().startswith("/") and re.search(r"(?<![\w])@admin(?![\w])", text, flags=re.IGNORECASE):
            report_fn = globals().get("submit_group_report")
            if report_fn:
                details = re.sub(r"(?<![\w])@admin(?![\w])", "", text, flags=re.IGNORECASE).strip()
                await report_fn(msg, details=details)
                return

        # The configurable per-group phrase blocklist is evaluated before reply filters.
        if await enforce_group_blocklist(msg):
            return

        # Keyword filters
        filter_matched = False
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT keyword,response FROM group_filters WHERE chat_id=?", (chat_id,)
            ) as cur:
                for kw, resp in await cur.fetchall():
                    trigger = kw.casefold()
                    if trigger == "sticker":
                        matched_filter = bool(msg.sticker)
                    elif trigger == "gif":
                        matched_filter = bool(msg.animation)
                    elif trigger == "emoji":
                        matched_filter = bool(re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", text))
                    else:
                        matched_filter = trigger in text_lo
                    if matched_filter:
                        await send_filter_response(msg, resp)
                        filter_matched = True
                        break

        # Remove clearly labelled adult media for regular members. Admins and owner are exempt.
        if not is_owner(msg.from_user.id) and not await is_admin(chat_id, msg.from_user.id):
            if has_explicit_adult_media_marker(msg):
                deleted = False
                try:
                    await msg.delete()
                    deleted = True
                except Exception as exc:
                    logger.warning("Adult-media deletion failed in %s: %s", chat_id, exc)
                if deleted:
                    try:
                        warns, banned, _ = await apply_warning(
                            chat_id, msg.from_user.id,
                            reason="Adult-labelled media", source="adult_media",
                        )
                        if banned:
                            await app.send_message(chat_id, f"🚫 {mention(msg.from_user)} reached the warning limit after posting adult-labelled media.")
                        else:
                            await app.send_message(
                                chat_id,
                                f"⚠️ {mention(msg.from_user)} adult/18+ media isn't allowed here. Message deleted. Warning {warns}/{(await group_settings(chat_id))['warning_limit']}.",
                            )
                    except Exception:
                        logger.exception("Adult-media warning failed in %s", chat_id)
                else:
                    try:
                        await msg.reply("⚠️ Please don't post adult-labelled media here. I couldn't delete it; check Gulabo's Delete Messages permission.")
                    except Exception:
                        pass
                return

        # Run the custom + built-in abuse filter only for messages that actually contain text.
        grp = await group_settings(chat_id)
        if text_lo and grp["abuse_enabled"] and not msg.from_user.is_bot and not is_owner(msg.from_user.id) and not await is_admin(chat_id, msg.from_user.id):
            custom = await group_words(chat_id)
            pattern = abuse_regex(chat_id, GAALI + custom)
            matched = bool(pattern and pattern.search(text_lo))
            if matched:
                action = grp["abuse_action"] or "warn"
                deleted = False
                try:
                    await msg.delete()
                    deleted = True
                except FloodWait as exc:
                    print(f"Abuse message deletion in {chat_id} rate-limited for {exc.value}s")
                except Exception as exc:
                    print(f"Abuse message deletion failed in {chat_id}: {exc}")
                try:
                    if action == "warn":
                        warns, banned, _ = await apply_warning(chat_id, msg.from_user.id, reason="Matched abuse phrase", source="abuse")
                        if banned:
                            await msg.reply(f"🚫 {mention(msg.from_user)} received the configured automatic action after repeated abuse warnings.")
                        else:
                            suffix = "Matched content removed." if deleted else "I could not delete the matched content; check Delete Messages permission."
                            await msg.reply(f"⚠️ {mention(msg.from_user)} warning {warns}/{grp['warning_limit']}. {suffix}")
                    elif action == "ban":
                        await restrict_group_member(chat_id, msg.from_user.id)
                        await msg.reply(f"🚫 {mention(msg.from_user)} was restricted from posting for a matched phrase.")
                    elif action == "kick":
                        await app.ban_chat_member(chat_id, msg.from_user.id)
                        await app.unban_chat_member(chat_id, msg.from_user.id)
                        await msg.reply(f"👢 {mention(msg.from_user)} was removed for a matched phrase.")
                    elif action == "mute":
                        await app.restrict_chat_member(
                            chat_id, msg.from_user.id,
                            ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                                            can_send_other_messages=False, can_add_web_page_previews=False),
                            until_date=int(time.time()) + 3600,
                        )
                        await msg.reply(f"🔇 {mention(msg.from_user)} was muted for 1 hour for a matched phrase.")
                    elif action == "delete" and not deleted:
                        await msg.reply("⚠️ I could not delete the matched message; check Delete Messages permission.")
                except FloodWait as exc:
                    print(f"Abuse action in {chat_id} rate-limited for {exc.value}s")
                except Exception as exc:
                    print(f"Abuse action failed in {chat_id}: {exc}")
                    try:
                        await msg.reply("⚠️ I could not finish that moderation action. Check Gulabo's admin rights and the selected action.")
                    except Exception:
                        pass
                return

        if not filter_matched and msg.text:
            word_guess = msg.text.strip()
            if re.fullmatch(r"[A-Z]{5}", word_guess) and await get_active_game(chat_id, "word"):
                await submit_word_guess(msg, word_guess)
                return

        # Add an occasional reaction to ordinary group messages without flooding chats.
        # Telegram may reject a reaction when the group does not allow that emoji.
        if text and not text.lstrip().startswith("/") and not filter_matched:
            now = time.monotonic()
            if (
                now - GROUP_REACTION_LAST[chat_id] >= GROUP_REACTION_COOLDOWN_SECONDS
                and random.random() < GROUP_REACTION_CHANCE
            ):
                await react_to_group_message(msg)
                GROUP_REACTION_LAST[chat_id] = now

        if not filter_matched:
            if text and not msg.from_user.is_bot and not text.lstrip().startswith("/"):
                async with GROUP_CONTEXT_LOCKS[chat_id]:
                    GROUP_CONTEXT[chat_id].append({
                        "role": "user",
                        "content": f"{display_name(msg.from_user)}: {text[:1500]}",
                    })
            await maybe_reply_in_group(msg, grp, previous_group_activity)
    except Exception:
        logger.exception("Unhandled handler exception")


@app.on_message(filters.group & filters.text, group=1)
async def track_group_command_activity(_, msg: Message):
    """Command handlers run in group 0, so record their messages in a later group."""
    if not msg.from_user or msg.from_user.is_bot or not msg.text or not msg.text.lstrip().startswith("/"):
        return
    try:
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO group_activity(chat_id,user_id,username,first_name,last_seen) "
                "VALUES (?,?,?,?,datetime('now')) ON CONFLICT(chat_id,user_id) DO UPDATE SET "
                "username=excluded.username, first_name=excluded.first_name, last_seen=datetime('now')",
                (msg.chat.id, msg.from_user.id, msg.from_user.username, msg.from_user.first_name),
            )
            await db.execute(
                "INSERT OR IGNORE INTO groups(chat_id) VALUES (?)", (msg.chat.id,)
            )
            await db.execute(
                "UPDATE groups SET group_last_activity=datetime('now') WHERE chat_id=?",
                (msg.chat.id,),
            )
            await db.commit()
    except Exception:
        logger.exception("Unhandled handler exception")

# ══════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════
from gulabo_extra import EXT_COMMANDS, register_handlers, group_panel_callback
register_handlers(app, globals())
ALL_CMDS.extend(command for command in EXT_COMMANDS if command not in ALL_CMDS)

async def main():
    global BOT_USERNAME, BOT_USER_ID, OWNER_ID
    OWNER_ID = resolve_owner_id(OWNER_ID)
    missing_config = [
        name for name, value in (
            ("API_ID", API_ID), ("API_HASH", API_HASH),
            ("BOT_TOKEN", BOT_TOKEN), ("POLLINATIONS_API_KEY", POLLINATIONS_API_KEY),
        ) if not value
    ]
    if missing_config:
        logger.critical("Configuration incomplete; set these values in .env or host Secrets: %s", ", ".join(missing_config))
        raise SystemExit(1)
    await init_db()
    extra_db_initializer = globals().get("init_extra_db")
    if not callable(extra_db_initializer):
        raise RuntimeError("Gulabo extension database initializer was not registered")
    await extra_db_initializer(DB_PATH)
    print("=" * 55)
    print("  Gulabo — Starting up...")
    print(f"  DB      : {DB_PATH}")
    print(f"  Owner   : {OWNER_ID if OWNER_ID else 'NOT SET (admin panel disabled)'}")
    if not OWNER_ID:
        logger.error(
            "Admin panel is disabled: set OWNER_ID to your numeric Telegram user ID in .env or host Secrets."
        )
    print("=" * 55)

    # Delete any existing webhook so long-polling works
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/deleteWebhook?drop_pending_updates=true"
            ) as r:
                data = await r.json()
                print(f"  Webhook : deleted → {data.get('result', data)}")
            # Also log webhook info for debug
            async with session.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getWebhookInfo"
            ) as r:
                wh = await r.json()
                print(f"  WebhookInfo: {wh.get('result', {})}")
    except Exception as exc:
        logger.warning("Telegram webhook cleanup failed (%s)", type(exc).__name__)

    await app.start()
    scheduler_task = None
    try:
        me = await app.get_me()
        BOT_USERNAME = me.username
        BOT_USER_ID = me.id
        print(f"  Bot     : @{me.username} (ID: {me.id})")
        print("  Status  : Bot is running. Send /start in Telegram.")
        print("  Games   : per-group number challenge scheduler is active")
        print("=" * 55)
        scheduler_task = asyncio.create_task(game_scheduler_loop(), name="gulabo-game-scheduler")
        await idle()
    finally:
        if scheduler_task:
            scheduler_task.cancel()
            await asyncio.gather(scheduler_task, return_exceptions=True)
        await app.stop()

if __name__ == "__main__":
    # Pyrogram creates its dispatcher on the current loop during Client construction.
    # Client.run(coroutine) reuses that loop; asyncio.run() would create a different one,
    # leaving decorator-registered handlers and dispatcher workers idle.
    app.run(main())
