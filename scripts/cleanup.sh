#!/bin/bash
docker exec sticker-bot find /tmp -name "*.gif" -mtime +1 -delete 2>/dev/null
docker exec sticker-bot find /tmp -name "*.png" -mtime +1 -delete 2>/dev/null
docker exec sticker-bot find /tmp -name "*.webp" -mtime +1 -delete 2>/dev/null
docker exec sticker-bot find /tmp -name "*.zip" -mtime +1 -delete 2>/dev/null
docker exec sticker-bot find /tmp -name "*.tgs" -mtime +1 -delete 2>/dev/null
docker exec sticker-bot find /tmp -type d -name "sticker_*" -mtime +1 -exec rm -rf {} + 2>/dev/null
echo "[$(date)] Cleanup completed"
