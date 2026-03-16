# Deployment Guide (AI-Friendly)

This guide is designed for AI assistants or operators. Every step has exact commands, expected outputs, and error handling.

---

## Requirements

- Linux server (Ubuntu 20.04+ / Debian 11+ / CentOS 8+)
- Docker 20.10+ with Docker Compose V2
- At least 1 GB RAM, 5 GB disk
- Server must reach `api.telegram.org` (or configure a proxy)

---

## Pre-flight Checks

Run each command and verify the output:

```bash
# Check Docker
docker --version
# Expected: Docker version 24.x.x

# Check Docker Compose V2
docker compose version
# Expected: Docker Compose version v2.x.x

# If missing, install Docker:
# curl -fsSL https://get.docker.com | sh
# systemctl enable --now docker

# Check network connectivity to Telegram
curl -s -o /dev/null -w "%{http_code}" https://api.telegram.org
# Expected: 200 (if not 200, configure proxy — see Section 4)
```

---

## 1. Get a Bot Token

1. Open Telegram, search for `@BotFather`
2. Send `/newbot`
3. Follow prompts to name and username your bot
4. Copy the token (e.g. `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`)

---

## 2. Deploy (pick one)

### Option A: Docker Compose — Build from Source (Recommended)

Best for: having the full codebase locally.

```bash
# 1. Clone
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot

# 2. Create config
cp config/config.json.example config/config.json

# 3. Write config (replace values)
cat > config/config.json << 'CONF'
{
  "bot_name": "Sticker Converter",
  "bot_token": "REPLACE_WITH_YOUR_BOT_TOKEN",
  "bot_username": "@REPLACE_WITH_YOUR_BOT_USERNAME",
  "convert_workers": 5,
  "download_workers": 5,
  "allow_sticker_sets": true,
  "proxy": {
    "status": false,
    "type": "http",
    "host": "127.0.0.1",
    "port": 10803,
    "username": "",
    "password": ""
  }
}
CONF

# 4. Set admin username
sed -i 's/YOUR_ADMIN_USERNAME/REPLACE_WITH_YOUR_TELEGRAM_USERNAME/' app/handlers.py

# 5. Build and start
docker compose up -d --build

# 6. Verify
docker compose ps
# Expected: sticker-bot status Up
docker compose logs --tail=20
# Expected: "Starting bot..." with no errors
```

### Option B: Pre-built Image (Easiest)

Every push to `main` auto-builds an image to GitHub Container Registry.

```bash
# 1. Create directories
mkdir -p ~/sticker-bot/config ~/sticker-bot/data
cd ~/sticker-bot

# 2. Download config template
curl -sL https://raw.githubusercontent.com/xiaolajiaoyyds/TgStickerBot/main/config/config.json.example -o config/config.json

# 3. Write config (replace values)
cat > config/config.json << 'CONF'
{
  "bot_name": "Sticker Converter",
  "bot_token": "REPLACE_WITH_YOUR_BOT_TOKEN",
  "bot_username": "@REPLACE_WITH_YOUR_BOT_USERNAME",
  "convert_workers": 5,
  "download_workers": 5,
  "allow_sticker_sets": true,
  "proxy": {
    "status": false,
    "type": "http",
    "host": "127.0.0.1",
    "port": 10803,
    "username": "",
    "password": ""
  }
}
CONF

# 4. Pull and run
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  -e TZ=Asia/Shanghai \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# 5. Verify
docker ps --filter name=sticker-bot
# Expected: STATUS is Up
docker logs sticker-bot --tail=20
# Expected: "Starting bot..." with no errors
```

### Option C: Run Locally (Development)

```bash
# 1. Clone
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot

# 2. System dependencies
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv python3-pip ffmpeg libcairo2-dev imagemagick apngasm curl build-essential

# 3. Install gifski
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source ~/.cargo/env
cargo install gifski

# 4. Virtual environment
python3.11 -m venv venv
source venv/bin/activate

# 5. Python dependencies
pip install -r requirements.txt

# 6. Configure
cp config/config.json.example config/config.json
# Edit config/config.json — set bot_token
# Edit app/handlers.py — set ADMIN_USERNAME

# 7. Permissions
chmod +x lib/linux_amd64/*

# 8. Start
python main.py
```

---

## 3. Post-deploy Verification Checklist

Run these after deployment:

```bash
# 1. Container running?
docker ps --filter name=sticker-bot --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
# Expected: sticker-bot   Up X minutes

# 2. No errors in logs?
docker logs sticker-bot --tail=5 2>&1 | grep -i "error"
# Expected: no output

# 3. Startup message present?
docker logs sticker-bot --tail=10 2>&1 | grep -i "starting"
# Expected: contains "Starting bot..."

# 4. Test in Telegram
# Send /start to your bot   → expect welcome message
# Send /checkin              → expect check-in success
# Send an animated sticker   → expect action keyboard
```

---

## 4. Proxy Configuration

If the server cannot reach `api.telegram.org` directly.

### In config.json

```json
{
  "proxy": {
    "status": true,
    "type": "http",
    "host": "PROXY_HOST",
    "port": 7890,
    "username": "",
    "password": ""
  }
}
```

Supported types: `http`, `socks4`, `socks5`

After editing, restart:

```bash
docker restart sticker-bot
```

---

## 5. Common Operations

```bash
# Live logs
docker logs -f sticker-bot

# Restart
docker restart sticker-bot

# Stop
docker stop sticker-bot

# Start (existing container)
docker start sticker-bot

# Full rebuild (Option A)
cd TgStickerBot && git pull && docker compose up -d --build

# Update image (Option B)
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
docker stop sticker-bot && docker rm sticker-bot
docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  -e TZ=Asia/Shanghai \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# Backup user data
cp data/users.db data/users.db.bak.$(date +%Y%m%d)

# Schedule daily cleanup
(crontab -l 2>/dev/null; echo "0 3 * * * docker exec sticker-bot find /tmp -mtime +1 -delete 2>/dev/null") | crontab -
```

---

## 6. Credit System & Admin Top-up

The bot uses a **credits** system. Each successful conversion or export costs 1 credit.

### How Users Get Credits

| Method | Description |
|--------|-------------|
| Daily check-in | User sends `/checkin` — gets **1 credit** per day |
| Admin top-up | Admin uses `/addcredit` to grant credits to any user |

### How to Add Credits (for yourself or others)

**Step 1: Make sure you are the admin**

In `app/handlers.py` line 95, set `ADMIN_USERNAME` to your Telegram username (without @):

```python
ADMIN_USERNAME = "your_username"   # e.g. "zhangsan"
```

> Only this username can run `/addcredit`. Others will get a "no permission" error.

**Step 2: Get the user ID**

- Send `/balance` to the bot — the reply shows `ID: 123456789`
- Or forward a user's message to [@userinfobot](https://t.me/userinfobot)

**Step 3: Add credits**

Send this to your bot in Telegram:

```
/addcredit <user_id> <amount>
```

Example:

```
/addcredit 123456789 100
```

Bot replies:

```
✅ Success
👤 ID: 123456789
➕ Added: 100 credits
💰 Balance: 101 credits
```

### Give Yourself Credits — Full Flow

```
1. Send /start to the bot       ← register
2. Send /balance                 ← see your user ID
3. Note your ID (e.g. 123456789)
4. Send /addcredit 123456789 999
5. Done! You now have 999 credits
```

### Check Balance

Send `/balance`:

```
👤 My Account

Name: Zhang San
ID: 123456789

💰 Balance: 999 credits
📅 Check-ins: 5 days
🔄 Used: 10 times
```

---

## 7. Troubleshooting

### Container exits immediately

```bash
docker logs sticker-bot
```

| Error | Cause | Fix |
|-------|-------|-----|
| `Invalid token` | Wrong Bot Token | Check `config/config.json` → `bot_token` |
| `Connection refused` / `Network unreachable` | Cannot reach Telegram | Configure proxy (Section 4) |
| `ModuleNotFoundError` | Missing dependency | Rebuild: `docker compose up -d --build` |
| `Permission denied` | File permissions | `chmod -R 755 config/ data/` |

### Bot does not respond

```bash
# 1. Is it running?
docker ps --filter name=sticker-bot

# 2. Recent logs
docker logs sticker-bot --tail=50

# 3. Network test from inside container
docker exec sticker-bot curl -s https://api.telegram.org/bot<TOKEN>/getMe
# Expected: JSON with bot info

# 4. Restart
docker restart sticker-bot
```

### Conversion fails

```bash
# Check toolchain
docker exec sticker-bot ls -la lib/linux_amd64/
docker exec sticker-bot which ffmpeg gifski
docker exec sticker-bot ffmpeg -version | head -1

# Check disk space
docker exec sticker-bot df -h /tmp
```

---

## 8. AI Deployment Quick Prompt

> Copy the prompt below and give it to any AI assistant to deploy.

```
Deploy TgStickerBot on my server.

Server info:
- Host: xxx.xxx.xxx.xxx
- User: root
- OS: Ubuntu

Bot config:
- Bot Token: PASTE_YOUR_TOKEN_HERE
- Bot Username: @YOUR_BOT_USERNAME
- Admin Username: YOUR_TELEGRAM_USERNAME
- Proxy needed: no (or: yes, proxy at 127.0.0.1:7890)

Steps:
1. Install Docker if not present
2. Deploy with pre-built image ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
3. Mount config/ and data/ volumes
4. Configure auto-restart
5. Set up daily /tmp cleanup cron
6. Verify bot responds to /start in Telegram
```
