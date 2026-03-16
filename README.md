# TgStickerBot

[English](#english) | [中文](#中文)

---

<a id="中文"></a>

## 中文

Telegram 动态贴纸转换机器人 — 将 TGS (Lottie) 动态贴纸转换为 GIF / PNG / WebP / APNG 格式。

### 功能特性

- **单个贴纸转换** — 发送动态贴纸，选择预设或自定义参数导出
- **贴纸包批量转换** — 发送贴纸包链接，一键打包下载
- **Emoji 包导出** — 支持自定义 Emoji 包批量导出
- **多格式支持** — GIF / PNG / WebP / APNG
- **自定义参数** — 分辨率、帧率、质量自由调节
- **用户系统** — 每日签到领次数、余额管理、管理员充值
- **任务队列** — 并发控制，防止服务器过载
- **大文件分片** — 超过 50MB 自动分片上传
- **CI/CD** — 推送代码自动构建 Docker 镜像到 GHCR

### 项目结构

```
TgStickerBot/
├── main.py                      # 入口文件
├── app/                         # 核心业务代码
│   ├── __init__.py
│   ├── handlers.py              # Telegram 消息 & 回调处理
│   ├── converter.py             # TGS → 图片格式转换
│   ├── exporter.py              # 贴纸导出（单个 + 批量打包）
│   ├── task_queue.py            # 异步任务队列
│   ├── user_manager.py          # 用户管理（SQLite）
│   ├── utils.py                 # 上传重试 & 大文件分片
│   ├── retry_utils.py           # 通用异步重试装饰器
│   └── config.py                # 配置加载 & 代理
├── config/                      # 配置目录
│   ├── config.json.example      # 配置模板
│   └── config.json              # 实际配置（gitignore）
├── data/                        # 运行时数据（gitignore）
├── lib/linux_amd64/             # Lottie 转换工具链
├── scripts/cleanup.sh           # 定时清理脚本
├── .github/workflows/           # GitHub Actions CI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── LICENSE
```

### 快速部署

#### 前置准备

| 凭证 | 获取方式 |
|------|---------|
| Bot Token | Telegram [@BotFather](https://t.me/BotFather) 创建机器人获取 |
| API ID & Hash | [my.telegram.org](https://my.telegram.org) 创建应用获取 |

#### 第一步：配置

```bash
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot
cp config/config.json.example config/config.json
```

编辑 `config/config.json`，填入你的凭证：

```json
{
  "bot_name": "Sticker Converter",
  "bot_token": "你的Bot Token",
  "bot_username": "@你的Bot用户名",
  "convert_workers": 5,
  "download_workers": 5,
  "allow_sticker_sets": true,
  "api_id": 12345678,
  "api_hash": "你的api_hash",
  "proxy": {
    "status": false,
    "type": "http",
    "host": "127.0.0.1",
    "port": 10803,
    "username": "",
    "password": ""
  }
}
```

修改 `app/handlers.py` 中的 `ADMIN_USERNAME` 为你的 Telegram 用户名（用于管理员命令）。

#### 第二步：部署

**方式一：Docker Compose 一键部署（推荐）**

```bash
docker compose up -d
```

**方式二：使用预构建镜像（最简单）**

每次推送到 `main` 分支会自动构建镜像到 GitHub Container Registry。

```bash
# 拉取镜像
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# 创建配置
mkdir -p config data
cp config/config.json.example config/config.json
# 编辑 config/config.json 填入你的凭证

# 运行
docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
```

**方式三：本地运行**

```bash
# 安装系统依赖（Ubuntu/Debian）
sudo apt-get install -y ffmpeg libcairo2-dev imagemagick apngasm

# 安装 gifski（需要 Rust 环境）
cargo install gifski

# 安装 Python 依赖
pip install -r requirements.txt

# 设置工具权限
chmod +x lib/linux_amd64/*

# 启动
python main.py
```

### 配置说明

| 字段 | 说明 | 默认值 |
|------|------|--------|
| `bot_token` | BotFather 提供的 Token | 必填 |
| `bot_username` | Bot 用户名（带 @） | 必填 |
| `api_id` | Telegram API ID | 必填 |
| `api_hash` | Telegram API Hash | 必填 |
| `convert_workers` | 转换并发数 | `5` |
| `download_workers` | 下载并发数 | `5` |
| `allow_sticker_sets` | 允许贴纸包批量转换 | `true` |
| `proxy.status` | 是否启用代理 | `false` |
| `proxy.type` | 代理类型 http / socks4 / socks5 | `http` |

### Bot 命令

| 命令 | 说明 |
|------|------|
| `/start` | 开始使用 |
| `/help` | 使用帮助 |
| `/about` | 关于机器人 |
| `/checkin` | 每日签到（+1 次） |
| `/balance` | 查看余额 |
| `/addcredit <用户ID> <数量>` | 管理员充值 |

### 转换预设

| 预设 | 格式 | 分辨率 | 帧率 | 质量 |
|------|------|--------|------|------|
| GIF 高清 | GIF | 512x512 | 30fps | 100% |
| GIF 标准 | GIF | 256x256 | 24fps | 70% |
| PNG 静图 | PNG | 512x512 | — | 100% |
| WebP 通用 | WebP | 512x512 | 30fps | 90% |
| APNG 动图 | APNG | 512x512 | 30fps | 90% |

### 运维

定时清理容器内临时文件（配合 cron）：

```bash
0 3 * * * /path/to/scripts/cleanup.sh >> /var/log/sticker-cleanup.log 2>&1
```

查看日志：

```bash
docker compose logs -f
```

---

<a id="english"></a>

## English

A Telegram bot that converts TGS (Lottie) animated stickers to GIF / PNG / WebP / APNG formats.

### Features

- **Single sticker conversion** — Send a sticker, pick a preset or customize parameters
- **Batch sticker pack export** — Send a sticker pack link, download as ZIP
- **Emoji pack export** — Batch export custom emoji packs
- **Multiple formats** — GIF / PNG / WebP / APNG
- **Custom parameters** — Resolution, FPS, quality
- **User system** — Daily check-in for credits, balance management, admin top-up
- **Task queue** — Concurrency control to prevent overload
- **Large file splitting** — Auto-split uploads over 50 MB
- **CI/CD** — Auto-build Docker image to GHCR on push

### Project Structure

```
TgStickerBot/
├── main.py                      # Entry point
├── app/                         # Core application code
│   ├── __init__.py
│   ├── handlers.py              # Telegram message & callback handlers
│   ├── converter.py             # TGS → image format conversion
│   ├── exporter.py              # Sticker export (single + batch ZIP)
│   ├── task_queue.py            # Async task queue
│   ├── user_manager.py          # User management (SQLite)
│   ├── utils.py                 # Upload retry & file splitting
│   ├── retry_utils.py           # Generic async retry decorator
│   └── config.py                # Config loading & proxy
├── config/                      # Configuration
│   ├── config.json.example      # Template (copy to config.json)
│   └── config.json              # Actual config (gitignored)
├── data/                        # Runtime data (gitignored)
├── lib/linux_amd64/             # Lottie conversion toolchain
├── scripts/cleanup.sh           # Temp file cleanup script
├── .github/workflows/           # GitHub Actions CI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── LICENSE
```

### Quick Start

#### Prerequisites

| Credential | How to get |
|-----------|-----------|
| Bot Token | Create a bot via [@BotFather](https://t.me/BotFather) |
| API ID & Hash | Create an app at [my.telegram.org](https://my.telegram.org) |

#### Step 1: Configure

```bash
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot
cp config/config.json.example config/config.json
```

Edit `config/config.json` with your credentials:

```json
{
  "bot_name": "Sticker Converter",
  "bot_token": "YOUR_BOT_TOKEN",
  "bot_username": "@YOUR_BOT",
  "convert_workers": 5,
  "download_workers": 5,
  "allow_sticker_sets": true,
  "api_id": 12345678,
  "api_hash": "your_api_hash",
  "proxy": {
    "status": false,
    "type": "http",
    "host": "127.0.0.1",
    "port": 10803,
    "username": "",
    "password": ""
  }
}
```

Set `ADMIN_USERNAME` in `app/handlers.py` to your Telegram username.

#### Step 2: Deploy

**Option A: Docker Compose (recommended)**

```bash
docker compose up -d
```

**Option B: Pre-built image (easiest)**

Every push to `main` auto-builds a Docker image to GitHub Container Registry.

```bash
# Pull image
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# Prepare config
mkdir -p config data
cp config/config.json.example config/config.json
# Edit config/config.json with your credentials

# Run
docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
```

**Option C: Run locally**

```bash
# Install system dependencies (Ubuntu/Debian)
sudo apt-get install -y ffmpeg libcairo2-dev imagemagick apngasm

# Install gifski (requires Rust)
cargo install gifski

# Install Python dependencies
pip install -r requirements.txt

# Set tool permissions
chmod +x lib/linux_amd64/*

# Start
python main.py
```

### Configuration

| Field | Description | Default |
|-------|-------------|---------|
| `bot_token` | Token from BotFather | Required |
| `bot_username` | Bot username (with @) | Required |
| `api_id` | Telegram API ID | Required |
| `api_hash` | Telegram API Hash | Required |
| `convert_workers` | Conversion concurrency | `5` |
| `download_workers` | Download concurrency | `5` |
| `allow_sticker_sets` | Allow batch sticker pack conversion | `true` |
| `proxy.status` | Enable proxy | `false` |
| `proxy.type` | Proxy type: http / socks4 / socks5 | `http` |

### Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Get started |
| `/help` | Usage help |
| `/about` | About the bot |
| `/checkin` | Daily check-in (+1 credit) |
| `/balance` | Check balance |
| `/addcredit <uid> <amount>` | Admin: add credits |

### Conversion Presets

| Preset | Format | Resolution | FPS | Quality |
|--------|--------|-----------|-----|---------|
| GIF HD | GIF | 512x512 | 30 | 100% |
| GIF Standard | GIF | 256x256 | 24 | 70% |
| PNG Still | PNG | 512x512 | — | 100% |
| WebP Universal | WebP | 512x512 | 30 | 90% |
| APNG Animated | APNG | 512x512 | 30 | 90% |

### Maintenance

Schedule temp file cleanup with cron:

```bash
0 3 * * * /path/to/scripts/cleanup.sh >> /var/log/sticker-cleanup.log 2>&1
```

View logs:

```bash
docker compose logs -f
```

## Tech Stack

- [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot) — Bot API framework
- [Pyrogram](https://github.com/pyrogram/pyrogram) — Telegram MTProto (sticker pack download)
- [lottie](https://pypi.org/project/lottie/) — Lottie animation parser
- [gifski](https://github.com/ImageOptim/gifski) — High-quality GIF encoder
- [Pillow](https://python-pillow.org/) — Image processing
- SQLite — User data storage

## License

[MIT](LICENSE)
