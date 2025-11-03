# Telegram Sherlock Bot — Safe Project

This project is a safe, admin-controlled helper bot for storing and searching *public/open* records.

**Important:** This project does NOT support face recognition, automated doxxing or mass scraping of private data. Use responsibly and legally.

## Quick start (local, polling)
1. Copy `.env.example` to `.env` and fill `TELEGRAM_TOKEN` and `ADMIN_IDS`.
2. Create virtualenv and install requirements: `pip install -r requirements.txt`.
3. Run: `python telegram_sherlock_bot.py`.

## Docker
Build and run with docker-compose using `docker-compose up -d --build` after filling `.env`.

## Webhook
If using webhook mode, deploy `webhook_adapter.py` behind nginx with HTTPS (Let’s Encrypt) and set Telegram webhook API accordingly.

## Admin commands
- `/myid` — get your numeric id
- `/verify <chat_id_or_username> "msg"` — send a verification message (admins only)
- `/blastverify id1,id2,id3 "msg"` — bulk send (rate-limited, admin-only; dry-run by default)
- `/delete <id>`, `/update <id> key=val ...` — manage records (admins only)

## Notes
- Bots can only message users who started the bot or where the bot is present.
- For production, use Docker + systemd or a managed host. Keep backups of the DB.
