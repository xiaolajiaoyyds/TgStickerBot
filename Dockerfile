FROM python:3.11-slim

WORKDIR /bot

# 安装系统依赖和 Rust (gifski 需要)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libcairo2-dev \
    libgirepository1.0-dev \
    webp \
    imagemagick \
    apngasm \
    curl \
    build-essential \
    && curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y \
    && . /root/.cargo/env \
    && cargo install gifski \
    && cp /root/.cargo/bin/gifski /usr/local/bin/ \
    && rm -rf /var/lib/apt/lists/* /root/.cargo /root/.rustup

# 先装依赖（利用 Docker 缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制源码
COPY app/ app/
COPY lib/ lib/
COPY main.py .

# 创建运行时目录
RUN mkdir -p data config \
    && chmod +x lib/linux_amd64/*

VOLUME ["/bot/config", "/bot/data"]

CMD ["python", "main.py"]
