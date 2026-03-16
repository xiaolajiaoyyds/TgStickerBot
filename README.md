# TgStickerBot

A Telegram bot that converts TGS (Lottie) animated stickers to GIF / PNG / WebP / APNG.

**[中文文档](README_CN.md)** | **[Deployment Guide](DEPLOY.md)** | **[部署指南](DEPLOY_CN.md)**

## Features

- **Single sticker conversion** — Send a sticker, pick a preset or customize parameters
- **Batch sticker pack export** — Send a sticker pack link, download as ZIP
- **Emoji pack export** — Batch export custom emoji packs
- **Multiple formats** — GIF / PNG / WebP / APNG
- **Custom parameters** — Resolution, FPS, quality
- **User system** — Daily check-in for credits, balance management, admin top-up
- **Task queue** — Concurrency control to prevent overload
- **Large file splitting** — Auto-split uploads over 50 MB
- **CI/CD** — Auto-build Docker image to GHCR on every push

## Project Structure

```
TgStickerBot/
├── main.py                      # Entry point
├── app/                         # Core application
│   ├── __init__.py
│   ├── handlers.py              # Telegram message & callback handlers
│   ├── converter.py             # TGS → image conversion
│   ├── exporter.py              # Sticker export (single + batch ZIP)
│   ├── task_queue.py            # Async task queue
│   ├── user_manager.py          # User management (SQLite)
│   ├── utils.py                 # Upload retry & file splitting
│   ├── retry_utils.py           # Async retry decorator
│   └── config.py                # Config loading & proxy
├── config/                      # Configuration
│   ├── config.json.example      # Template
│   └── config.json              # Actual config (gitignored)
├── data/                        # Runtime data (gitignored)
├── lib/linux_amd64/             # Lottie conversion toolchain
├── scripts/cleanup.sh           # Temp file cleanup
├── .github/workflows/           # GitHub Actions CI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── LICENSE
```

## Quick Start

### Prerequisites

| Credential | How to get |
|-----------|-----------|
| Bot Token | Create a bot via [@BotFather](https://t.me/BotFather) on Telegram |

### Step 1: Configure

```bash
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot
cp config/config.json.example config/config.json
```

Edit `config/config.json`:

```json
{
  "bot_name": "Sticker Converter",
  "bot_token": "123456:ABC-DEF...",
  "bot_username": "@YourBot",
  "convert_workers": 5,
  "download_workers": 5,
  "allow_sticker_sets": true,
  "proxy": {
    "status": false,
    "type": "http",
    "host": "127.0.0.1",
    "port": 10803
  }
}
```

Set `ADMIN_USERNAME` in `app/handlers.py` to your Telegram username for admin commands.

### Step 2: Deploy

#### Option A: Docker Compose (Recommended)

```bash
docker compose up -d
```

#### Option B: Pre-built Image (Easiest)

Every push to `main` auto-builds a Docker image to GitHub Container Registry.

```bash
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

mkdir -p config data
cp config/config.json.example config/config.json
# Edit config/config.json

docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
```

#### Option C: Run Locally

```bash
# System dependencies (Ubuntu/Debian)
sudo apt-get install -y ffmpeg libcairo2-dev imagemagick apngasm

# gifski (requires Rust)
cargo install gifski

# Python dependencies
pip install -r requirements.txt

# Permissions
chmod +x lib/linux_amd64/*

# Start
python main.py
```

## Configuration

| Field | Description | Default |
|-------|-------------|---------|
| `bot_token` | Token from BotFather | Required |
| `bot_username` | Bot username (with @) | Required |
| `convert_workers` | Conversion concurrency | `5` |
| `download_workers` | Download concurrency | `5` |
| `allow_sticker_sets` | Allow batch sticker pack conversion | `true` |
| `proxy.status` | Enable proxy | `false` |
| `proxy.type` | Proxy type: http / socks4 / socks5 | `http` |

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Get started |
| `/help` | Usage help |
| `/about` | About the bot |
| `/checkin` | Daily check-in (+1 credit) |
| `/balance` | Check balance and user ID |
| `/addcredit <uid> <n>` | **Admin only**: add `n` credits to user `uid` |

### Credit System

Each conversion costs **1 credit**. Users get credits by:

- `/checkin` — **+1 credit** per day
- Admin top-up — `/addcredit <user_id> <amount>`

**How to give yourself credits:**

1. Send `/start` to the bot (register)
2. Send `/balance` — note your `ID`
3. Send `/addcredit <your_id> 999`

> Only the account matching `ADMIN_USERNAME` in `app/handlers.py` can use `/addcredit`. See [Deployment Guide](DEPLOY.md) for details.

## Conversion Presets

| Preset | Format | Resolution | FPS | Quality |
|--------|--------|-----------|-----|---------|
| GIF HD | GIF | 512x512 | 30 | 100% |
| GIF Standard | GIF | 256x256 | 24 | 70% |
| PNG Still | PNG | 512x512 | — | 100% |
| WebP Universal | WebP | 512x512 | 30 | 90% |
| APNG Animated | APNG | 512x512 | 30 | 90% |

## Maintenance

Schedule temp file cleanup with cron:

```bash
0 3 * * * /path/to/scripts/cleanup.sh >> /var/log/sticker-cleanup.log 2>&1
```

View logs:

```bash
docker compose logs -f
```

## Tech Stack

- [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot) — Bot API
- [lottie](https://pypi.org/project/lottie/) — Lottie animation parser
- [gifski](https://github.com/ImageOptim/gifski) — High-quality GIF encoder
- [Pillow](https://python-pillow.org/) — Image processing
- SQLite — User data

## License

[MIT](LICENSE)
