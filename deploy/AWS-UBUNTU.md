# Deploy Gulabo on AWS Ubuntu

This guide runs Gulabo as a persistent systemd service. It restarts after crashes and starts again after an EC2 reboot.

## 1. Prepare the instance

Connect to your Ubuntu EC2 instance, then run:

    sudo apt update
    sudo apt install -y git python3 python3-venv python3-pip build-essential

Use a currently supported Ubuntu LTS image. Keep the instance patched.

## 2. Create the service account and clone the repository

    sudo useradd --system --home /opt/gulabo --shell /usr/sbin/nologin gulabo
    sudo install -d -o root -g root -m 0755 /opt/gulabo
    sudo git clone https://github.com/vishalkshirsagr4-lab/Gulabo.git /opt/gulabo
    sudo install -d -o gulabo -g gulabo -m 0750 /opt/gulabo/data

If /opt/gulabo already exists, inspect it before cloning; do not overwrite an existing database or session.

## 3. Create the Python environment

    cd /opt/gulabo
    sudo python3 -m venv .venv
    sudo .venv/bin/pip install --upgrade pip
    sudo .venv/bin/pip install -r requirements.txt

## 4. Configure secrets

Create the private environment file:

    sudo install -d -o root -g gulabo -m 0750 /etc/gulabo
    sudo install -o gulabo -g gulabo -m 0600 /dev/null /etc/gulabo/gulabo.env
    sudo nano /etc/gulabo/gulabo.env

Add these entries, replacing each placeholder with newly rotated credentials:

    API_ID=YOUR_TELEGRAM_API_ID
    API_HASH=YOUR_NEW_TELEGRAM_API_HASH
    BOT_TOKEN=YOUR_NEW_BOT_TOKEN
    OWNER_ID=YOUR_NUMERIC_TELEGRAM_USER_ID
    POLLINATIONS_API_KEY=YOUR_NEW_POLLINATIONS_API_KEY
    POLLINATIONS_CHAT_MODEL=openai/gpt-5.4-nano
    POLLINATIONS_TRANSCRIPTION_MODEL=openai/whisper-large-v3
    DB_PATH=/opt/gulabo/data/gulabo.db

Do not add quotes around values unless they are part of the credential. Do not commit this file or share it in screenshots. The credentials previously present in the public source must be rotated before starting the service.

## 5. Install and start systemd

    sudo install -o root -g root -m 0644 deploy/systemd/gulabo.service /etc/systemd/system/gulabo.service
    sudo systemctl daemon-reload
    sudo systemctl enable --now gulabo

## 6. Check status and logs

    sudo systemctl status gulabo --no-pager
    sudo journalctl -u gulabo -n 100 --no-pager
    sudo journalctl -u gulabo -f

The bot should report that it has started and show its Telegram username. Add it to a test group and grant only the group permissions needed for the moderation features you intend to use.

## 7. Update after pulling new code

Back up the database and session first. Then:

    sudo systemctl stop gulabo
    cd /opt/gulabo
    sudo git pull --ff-only origin main
    sudo .venv/bin/pip install -r requirements.txt
    sudo systemctl start gulabo
    sudo systemctl status gulabo --no-pager

If you are deploying a feature branch instead of main, replace main with that branch name. Never delete /opt/gulabo/data; it contains persistent bot state and the Pyrogram session.

## Operations

- Restart: sudo systemctl restart gulabo
- Stop: sudo systemctl stop gulabo
- Start: sudo systemctl start gulabo
- Live logs: sudo journalctl -u gulabo -f
- Boot startup: already enabled by systemctl enable

This is a long-polling Telegram bot; it does not need an inbound public web port. Keep SSH restricted to trusted IP addresses and do not expose the environment file.
