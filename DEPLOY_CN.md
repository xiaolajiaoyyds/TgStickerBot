# 部署指南（AI 友好版）

本文档面向 AI 助手或运维人员，提供完整的一键部署流程。每一步都有明确的命令、预期结果和错误处理。

---

## 环境要求

- Linux 服务器（Ubuntu 20.04+ / Debian 11+ / CentOS 8+）
- Docker 20.10+（含 Docker Compose V2）
- 至少 1GB 内存、5GB 磁盘
- 服务器能访问 Telegram API（即能访问 `api.telegram.org`）

---

## 部署前检查

逐条执行以下命令，确认环境就绪：

```bash
# 检查 Docker 是否安装
docker --version
# 预期输出示例：Docker version 24.x.x

# 检查 Docker Compose V2
docker compose version
# 预期输出示例：Docker Compose version v2.x.x

# 如果上面命令失败，安装 Docker：
# curl -fsSL https://get.docker.com | sh
# systemctl enable --now docker

# 检查网络连通性
curl -s -o /dev/null -w "%{http_code}" https://api.telegram.org
# 预期输出：200（如果不是 200，需要配置代理）
```

---

## 一、获取 Bot Token

1. 打开 Telegram，搜索 `@BotFather`
2. 发送 `/newbot`
3. 按提示输入 Bot 名称和用户名
4. 获得类似 `123456789:ABCdefGHIjklMNOpqrsTUVwxyz` 的 Token
5. 记录下来，后续填入配置

---

## 二、部署（三选一）

### 方式 A：Docker Compose 本地构建（推荐）

适合：有完整项目代码的场景。

```bash
# 1. 克隆项目
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot

# 2. 创建配置文件
cp config/config.json.example config/config.json

# 3. 编辑配置（替换下面的值）
cat > config/config.json << 'CONF'
{
  "bot_name": "Sticker Converter",
  "bot_token": "替换为你的Bot Token",
  "bot_username": "@替换为你的Bot用户名",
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

# 4. 修改管理员用户名
sed -i 's/YOUR_ADMIN_USERNAME/替换为你的Telegram用户名/' app/handlers.py

# 5. 构建并启动
docker compose up -d --build

# 6. 验证
docker compose ps
# 预期：sticker-bot 状态为 Up
docker compose logs --tail=20
# 预期：看到 "Starting bot..." 且没有报错
```

### 方式 B：拉取预构建镜像（最简单）

适合：不需要修改代码，纯部署的场景。

```bash
# 1. 创建项目目录
mkdir -p ~/sticker-bot/config ~/sticker-bot/data
cd ~/sticker-bot

# 2. 下载配置模板
curl -sL https://raw.githubusercontent.com/xiaolajiaoyyds/TgStickerBot/main/config/config.json.example -o config/config.json

# 3. 编辑配置（替换下面的值）
cat > config/config.json << 'CONF'
{
  "bot_name": "Sticker Converter",
  "bot_token": "替换为你的Bot Token",
  "bot_username": "@替换为你的Bot用户名",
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

# 4. 拉取并运行
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  -e TZ=Asia/Shanghai \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# 5. 验证
docker ps --filter name=sticker-bot
# 预期：STATUS 为 Up
docker logs sticker-bot --tail=20
# 预期：看到 "Starting bot..." 且没有报错
```

### 方式 C：本地运行（开发调试用）

```bash
# 1. 克隆项目
git clone https://github.com/xiaolajiaoyyds/TgStickerBot.git
cd TgStickerBot

# 2. 安装系统依赖
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv python3-pip ffmpeg libcairo2-dev imagemagick apngasm curl build-essential

# 3. 安装 gifski
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source ~/.cargo/env
cargo install gifski

# 4. 创建虚拟环境
python3.11 -m venv venv
source venv/bin/activate

# 5. 安装依赖
pip install -r requirements.txt

# 6. 配置
cp config/config.json.example config/config.json
# 编辑 config/config.json 填入 Bot Token
# 编辑 app/handlers.py 修改 ADMIN_USERNAME

# 7. 设置工具权限
chmod +x lib/linux_amd64/*

# 8. 启动
python main.py
```

---

## 三、部署验证清单

部署完成后，逐条检查：

```bash
# 1. 容器运行状态
docker ps --filter name=sticker-bot --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
# 预期：sticker-bot   Up X minutes

# 2. 日志无报错
docker logs sticker-bot --tail=5 2>&1 | grep -i "error"
# 预期：无输出（没有错误）

# 3. 日志显示启动成功
docker logs sticker-bot --tail=10 2>&1 | grep -i "starting"
# 预期：包含 "Starting bot..."

# 4. 在 Telegram 中测试
# 找到你的 Bot，发送 /start
# 预期：收到欢迎消息
# 发送 /checkin
# 预期：收到签到成功消息
# 发送一个动态贴纸
# 预期：收到操作选择键盘
```

---

## 四、配置代理（如果服务器无法直连 Telegram）

如果服务器在中国大陆或其他无法访问 Telegram 的地区，需要配置代理。

### 方式一：在 config.json 中配置代理

```json
{
  "proxy": {
    "status": true,
    "type": "http",
    "host": "代理服务器IP",
    "port": 7890,
    "username": "",
    "password": ""
  }
}
```

支持的代理类型：`http`、`socks4`、`socks5`

### 方式二：使用本地代理软件

如果服务器上运行了 clash / v2ray 等代理软件：

```json
{
  "proxy": {
    "status": true,
    "type": "http",
    "host": "127.0.0.1",
    "port": 7890
  }
}
```

修改配置后重启容器：

```bash
docker restart sticker-bot
```

---

## 五、常用运维命令

```bash
# 查看实时日志
docker logs -f sticker-bot

# 重启
docker restart sticker-bot

# 停止
docker stop sticker-bot

# 启动（已创建的容器）
docker start sticker-bot

# 完全删除重建
docker stop sticker-bot && docker rm sticker-bot
docker compose up -d --build  # 方式 A
# 或重新 docker run ...         # 方式 B

# 更新到最新版本（方式 A）
cd TgStickerBot
git pull
docker compose up -d --build

# 更新到最新版本（方式 B）
docker pull ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
docker stop sticker-bot && docker rm sticker-bot
docker run -d \
  --name sticker-bot \
  --restart unless-stopped \
  -v $(pwd)/config:/bot/config:ro \
  -v $(pwd)/data:/bot/data \
  -e TZ=Asia/Shanghai \
  ghcr.io/xiaolajiaoyyds/tgstickerbot:latest

# 备份用户数据
cp data/users.db data/users.db.bak.$(date +%Y%m%d)

# 设置定时清理临时文件
(crontab -l 2>/dev/null; echo "0 3 * * * docker exec sticker-bot find /tmp -mtime +1 -delete 2>/dev/null") | crontab -
```

---

## 六、次数系统 & 管理员充值

Bot 使用**次数（credits）**控制用户的转换额度。每次成功转换或导出消耗 1 次。

### 次数获取方式

| 方式 | 说明 |
|------|------|
| 每日签到 | 用户发送 `/checkin`，每天领 **1 次** |
| 管理员充值 | 管理员通过 `/addcredit` 命令给任意用户加次数 |

### 如何给自己（或他人）充值

**第一步：确认你是管理员**

`app/handlers.py` 第 95 行的 `ADMIN_USERNAME` 必须设为你的 Telegram 用户名（不带 @）：

```python
ADMIN_USERNAME = "你的用户名"   # 例如 "zhangsan"
```

> 只有这个用户名的账号才能执行 `/addcredit`，其他人会提示「无权限」。

**第二步：获取用户 ID**

- 给 Bot 发送 `/balance`，回复中会显示 `ID: 123456789`
- 或者转发用户消息给 [@userinfobot](https://t.me/userinfobot) 获取

**第三步：执行充值**

在 Telegram 中给 Bot 发送：

```
/addcredit 用户ID 次数
```

示例：

```
/addcredit 123456789 100
```

Bot 会回复：

```
✅ 操作成功
👤 ID：123456789
➕ 增加：100 次
💰 余额：101 次
```

### 给自己充值的完整流程

```
1. 给 Bot 发 /start        ← 注册账号
2. 给 Bot 发 /balance       ← 查看自己的 ID
3. 记下 ID（如 123456789）
4. 给 Bot 发 /addcredit 123456789 999
5. 完成！你现在有 999 次额度
```

### 查看余额

发送 `/balance`，Bot 回复：

```
👤 我的账户

昵称：张三
ID：123456789

💰 余额：999 次
📅 签到：5 天
🔄 已用：10 次
```

---

## 七、故障排查

### 问题：容器启动后立刻退出

```bash
# 查看退出原因
docker logs sticker-bot
```

| 错误信息 | 原因 | 解决方法 |
|---------|------|---------|
| `Invalid token` | Bot Token 错误 | 检查 config/config.json 中的 bot_token |
| `Connection refused` / `Network unreachable` | 网络不通 | 配置代理，参考第四节 |
| `ModuleNotFoundError` | 依赖缺失 | 重新构建镜像 `docker compose up -d --build` |
| `Permission denied` | 文件权限 | `chmod -R 755 config/ data/` |

### 问题：Bot 不响应消息

```bash
# 1. 检查容器是否在运行
docker ps --filter name=sticker-bot

# 2. 查看最新日志
docker logs sticker-bot --tail=50

# 3. 检查网络
docker exec sticker-bot curl -s https://api.telegram.org/bot<YOUR_TOKEN>/getMe
# 预期：返回 JSON，包含 Bot 信息

# 4. 重启
docker restart sticker-bot
```

### 问题：转换失败

```bash
# 检查工具链是否正常
docker exec sticker-bot ls -la lib/linux_amd64/
docker exec sticker-bot which ffmpeg gifski
docker exec sticker-bot ffmpeg -version | head -1

# 检查磁盘空间
docker exec sticker-bot df -h /tmp
```

---

## 八、AI 部署快速指令

> 以下是精简到极致的部署命令，复制给 AI 即可执行。

**给 AI 的部署提示词：**

```
请在我的服务器上部署 TgStickerBot。

服务器信息：
- IP: xxx.xxx.xxx.xxx
- 用户: root
- 系统: Ubuntu

Bot 配置：
- Bot Token: 这里填你的Token
- Bot 用户名: @这里填你的用户名
- 管理员用户名: 这里填你的Telegram用户名
- 需要代理: 否（或：是，代理地址 127.0.0.1:7890）

部署步骤：
1. 安装 Docker（如果没装）
2. 用预构建镜像部署 ghcr.io/xiaolajiaoyyds/tgstickerbot:latest
3. 挂载 config/ 和 data/ 目录
4. 配置自动重启
5. 设置每日临时文件清理
6. 部署完成后验证 Bot 正常响应
```
