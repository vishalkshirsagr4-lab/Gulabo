# Gulabo

Gulabo is a Telegram community bot built with Python, Pyrogram, SQLite and Pollinations AI.

## Features

- AI-assisted group conversation
- Voice-message transcription
- Welcome and goodbye messages
- Group moderation, warnings, timed mutes and bans
- Admin settings panel, message locks and slow mode
- Notes, filters, reports and approved-member controls
- Group games and persistent SQLite storage

## Requirements

- Python 3.10 or newer
- Telegram application credentials and a bot token
- Pollinations API key for AI chat and voice transcription

## Local setup

    git clone https://github.com/vishalkshirsagr4-lab/Gulabo.git
    cd Gulabo
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    cp .env.example .env

Edit .env and provide your own credentials. Then run:

    set -a
    . ./.env
    set +a
    python GULABOMAIN.PY

On Windows PowerShell, set the variables in the terminal or use a local environment loader; never commit .env.

## AWS hosting

For an always-running Ubuntu EC2 deployment with automatic restart after crashes and reboots, follow deploy/AWS-UBUNTU.md. The supplied systemd unit is deploy/systemd/gulabo.service.

## Important credential notice

Credentials that have ever been committed to a public repository must be considered compromised. Rotate the Telegram bot token, Telegram API hash and AI provider key, then store the replacements in environment variables or the host's secret manager. Never put credentials in Python source, README files, screenshots or chat messages.

## Persistent data

The bot stores its SQLite database and Pyrogram session in the directory containing DB_PATH. Back up that directory before upgrades. Do not delete it when pulling new code.

## Privacy

When AI replies or voice transcription are enabled, the relevant group message context or audio is sent to the configured AI provider for processing. Group administrators should make members aware of AI features and configure them according to the group's expectations.
