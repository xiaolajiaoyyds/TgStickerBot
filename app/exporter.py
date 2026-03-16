"""
Export and convert stickers - v3
- 所有操作成功后扣次数
- 集成任务队列
"""

import os
import zipfile
import asyncio
import shutil
from time import time as get_time

from httpx import ConnectError
from telegram.error import RetryAfter, TimedOut
from loguru import logger

from .config import load_config
from .retry_utils import retry_on_exception
from .utils import split_and_upload_document
from .converter import tgs_convert
from typing import Dict, Any
from . import user_manager
from .task_queue import task_queue


_config = load_config()
DOWNLOAD_WORKERS = _config.get("download_workers", 15)
CONVERT_WORKERS = _config.get("convert_workers", 5)


def get_script_path(format_type: str) -> str:
    """获取转换脚本路径"""
    import platform

    PLAT = f"{platform.system().lower()}_{platform.machine().lower()}"
    if PLAT == "linux_x86_64":
        PLAT = "linux_amd64"
    if PLAT not in ["linux_amd64", "windows_amd64"]:
        raise ValueError(f"不支持的平台: {PLAT}")

    script_map = {
        "gif": f"lib/{PLAT}/lottie_to_gif.sh",
        "png": f"lib/{PLAT}/lottie_to_png.sh",
        "webp": f"lib/{PLAT}/lottie_to_webp.sh",
        "apng": f"lib/{PLAT}/lottie_to_apng.sh",
    }
    if format_type not in script_map:
        raise ValueError(f"无效格式: {format_type}")
    return script_map[format_type]


@retry_on_exception((ConnectError, TimedOut, Exception), max_retries=None)
async def get_file_retry(bot, file_id):
    return await bot.get_file(file_id)


@retry_on_exception((ConnectError, TimedOut, Exception), max_retries=None)
async def download_to_drive_retry(file_obj, path):
    return await file_obj.download_to_drive(path)


async def process_single_export(
    bot, single_info: Dict[str, Any], feedback_msg, user_id: int
) -> bool:
    """导出单个贴纸 .tgs（成功后扣次数）"""
    sticker_file_id = single_info["file_id"]
    unique_id = single_info["file_unique_id"]
    set_name = single_info["set_name"]

    tmp_dir = f"tmp/{set_name}-{user_id}-{unique_id}-export"
    os.makedirs(tmp_dir, exist_ok=True)
    success = False
    start_time = get_time()

    try:
        # 获取队列执行权
        await task_queue.acquire(user_id)

        await feedback_msg.edit_text("📥 下载中...", parse_mode="Markdown")
        tgs_path = f"{tmp_dir}/{unique_id}.tgs"

        for attempt in range(3):
            try:
                file = await get_file_retry(bot, sticker_file_id)
                await download_to_drive_retry(file, tgs_path)
                break
            except (RetryAfter, TimedOut) as e:
                wait_time = getattr(e, "retry_after", 60)
                await feedback_msg.reply_text(f"⚠️ 等 {wait_time} 秒 ({attempt + 1}/3)")
                await asyncio.sleep(wait_time)

        if not os.path.exists(tgs_path):
            await feedback_msg.edit_text("❌ 下载失败")
            return False

        zip_name = f"{set_name}_{unique_id}_tgs.zip"
        zip_path = f"{tmp_dir}/{zip_name}"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(tgs_path, arcname=f"{set_name}/{unique_id}.tgs")

        await feedback_msg.edit_text("📤 发送中...", parse_mode="Markdown")
        await split_and_upload_document(
            feedback_msg,
            caption=f"✅ *导出完成！*\n`{set_name}`",
            zip_path=zip_path,
            chunk_size=50_000_000,
        )

        # 成功后扣次数
        user_manager.use_credit(user_id)
        success = True

    except Exception as e:
        logger.error(f"process_single_export: {e}")
        await feedback_msg.reply_text(f"❌ 出错：`{e}`", parse_mode="Markdown")
    finally:
        # 释放队列
        task_queue.release(user_id, get_time() - start_time)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return success


async def process_set_export(
    bot, sticker_set, sticker_set_name: str, feedback_msg, user_id: int
) -> bool:
    """导出贴纸包 .tgs（成功后扣次数）"""
    tmp_dir = f"tmp/{sticker_set_name}-{user_id}-export"
    os.makedirs(tmp_dir, exist_ok=True)
    success = False
    start_time = get_time()

    try:
        # 获取队列执行权
        await task_queue.acquire(user_id)

        await feedback_msg.edit_text(
            f"🚀 开始导出 `{sticker_set_name}`", parse_mode="Markdown"
        )

        animated = [s for s in sticker_set.stickers if s.is_animated]
        if not animated:
            await feedback_msg.edit_text("ℹ️ 没有动态贴纸")
            return False

        total = len(animated)
        await feedback_msg.edit_text(f"📥 下载中 (0/{total})...", parse_mode="Markdown")

        sem_dl = asyncio.Semaphore(DOWNLOAD_WORKERS)

        async def download_one(idx: int, sticker):
            async with sem_dl:
                out_path = f"{tmp_dir}/{sticker.file_unique_id}.tgs"
                for attempt in range(3):
                    try:
                        file = await bot.get_file(sticker.file_id)
                        await download_to_drive_retry(file, out_path)
                        break
                    except (RetryAfter, TimedOut) as e:
                        wait_time = getattr(e, "retry_after", 60)
                        await feedback_msg.reply_text(
                            f"⚠️ 等 {wait_time} 秒 ({attempt + 1}/3)"
                        )
                        await asyncio.sleep(wait_time)
                    except Exception as ex:
                        logger.error(f"下载失败 {sticker.file_unique_id}: {ex}")

        await asyncio.gather(*(download_one(i, st) for i, st in enumerate(animated)))

        zip_path = f"{tmp_dir}/{sticker_set_name}_tgs.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            for st in animated:
                tgs_path = f"{tmp_dir}/{st.file_unique_id}.tgs"
                if os.path.exists(tgs_path):
                    zf.write(
                        tgs_path, f"{sticker_set_name}/tgs/{st.file_unique_id}.tgs"
                    )

        await feedback_msg.edit_text("📤 发送中...", parse_mode="Markdown")
        await split_and_upload_document(
            feedback_msg,
            caption=f"✅ *导出完成！* {total} 个\n`{sticker_set_name}`",
            zip_path=zip_path,
            chunk_size=50_000_000,
        )

        # 成功后扣次数
        user_manager.use_credit(user_id)
        success = True

    except Exception as e:
        logger.error(f"process_set_export: {e}")
        await feedback_msg.reply_text(f"❌ 出错：`{e}`", parse_mode="Markdown")
    finally:
        # 释放队列
        task_queue.release(user_id, get_time() - start_time)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return success


async def process_single_sticker(
    bot,
    single_info: Dict[str, Any],
    chosen_format: str,
    quality: int,
    width: int,
    height: int,
    fps: int,
    feedback_msg,
    user_id: int,
) -> bool:
    """转换单个贴纸，成功后扣次数"""
    sticker_file_id = single_info["file_id"]
    unique_id = single_info["file_unique_id"]
    set_name = single_info["set_name"]

    tmp_dir = f"tmp/{set_name}-{user_id}-{unique_id}"
    os.makedirs(tmp_dir, exist_ok=True)
    success = False
    start_time = get_time()

    try:
        # 获取队列执行权
        await task_queue.acquire(user_id)

        await feedback_msg.edit_text(
            f"🚀 *处理中*\n"
            f"格式：`{chosen_format.upper()}`\n"
            f"尺寸：`{width}×{height}`\n"
            f"质量：`{quality}%`\n"
            f"帧率：`{fps}`",
            parse_mode="Markdown",
        )

        await feedback_msg.edit_text("📥 下载中...", parse_mode="Markdown")
        tgs_path = f"{tmp_dir}/{unique_id}.tgs"
        for attempt in range(3):
            try:
                file = await bot.get_file(sticker_file_id)
                await download_to_drive_retry(file, tgs_path)
                break
            except (RetryAfter, TimedOut) as e:
                wait_time = getattr(e, "retry_after", 60)
                await feedback_msg.reply_text(f"⚠️ 等 {wait_time} 秒 ({attempt + 1}/3)")
                await asyncio.sleep(wait_time)

        if not os.path.exists(tgs_path):
            await feedback_msg.edit_text("❌ 下载失败")
            return False

        await feedback_msg.edit_text(
            f"⚙️ 转换为 {chosen_format.upper()}...", parse_mode="Markdown"
        )
        out_path = f"{tmp_dir}/{unique_id}.{chosen_format}"
        script_path = get_script_path(chosen_format)
        await asyncio.to_thread(
            tgs_convert, tgs_path, out_path, width, height, fps, quality, script_path
        )

        if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
            await feedback_msg.edit_text("❌ 转换失败")
            return False

        zip_path = f"{tmp_dir}/{set_name}_{unique_id}.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(
                out_path, f"{set_name}/{chosen_format}/{unique_id}.{chosen_format}"
            )
            zf.write(tgs_path, f"{set_name}/tgs/{unique_id}.tgs")

        await feedback_msg.edit_text("📤 上传中...", parse_mode="Markdown")
        await split_and_upload_document(
            feedback_msg,
            caption=f"✅ *搞定！*\n`{set_name}`",
            zip_path=zip_path,
            chunk_size=50_000_000,
        )

        # 成功后扣次数
        user_manager.use_credit(user_id)
        success = True

    except Exception as e:
        logger.error(f"process_single_sticker: {e}")
        await feedback_msg.reply_text(f"❌ 出错：`{e}`", parse_mode="Markdown")
    finally:
        # 释放队列
        task_queue.release(user_id, get_time() - start_time)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return success


async def process_sticker_set(
    bot,
    sticker_set,
    sticker_set_name: str,
    chosen_format: str,
    quality: int,
    width: int,
    height: int,
    fps: int,
    feedback_msg,
    user_id: int,
) -> bool:
    """转换贴纸包，成功后扣次数"""
    tmp_dir = f"tmp/{sticker_set_name}-{user_id}"
    os.makedirs(tmp_dir, exist_ok=True)
    success = False
    start_time = get_time()

    try:
        # 获取队列执行权
        await task_queue.acquire(user_id)

        await feedback_msg.edit_text(
            f"🚀 *处理 `{sticker_set_name}`*\n"
            f"格式：`{chosen_format.upper()}`\n"
            f"尺寸：`{width}×{height}`\n"
            f"质量：`{quality}%`\n"
            f"帧率：`{fps}`",
            parse_mode="Markdown",
        )

        animated = [s for s in sticker_set.stickers if s.is_animated]
        total = len(animated)
        if not animated:
            await feedback_msg.edit_text("ℹ️ 没有动态贴纸")
            return False

        await feedback_msg.edit_text(f"📥 下载中 (0/{total})...", parse_mode="Markdown")

        sem_dl = asyncio.Semaphore(DOWNLOAD_WORKERS)

        async def download_one(idx: int, sticker):
            async with sem_dl:
                out_path = f"{tmp_dir}/{sticker.file_unique_id}.tgs"
                for attempt in range(3):
                    try:
                        file = await get_file_retry(bot, sticker.file_id)
                        await download_to_drive_retry(file, out_path)
                        break
                    except (RetryAfter, TimedOut) as e:
                        wait_time = getattr(e, "retry_after", 60)
                        await feedback_msg.reply_text(
                            f"⚠️ 等 {wait_time} 秒 ({attempt + 1}/3)"
                        )
                        await asyncio.sleep(wait_time)
                    except Exception as ex:
                        logger.error(f"下载失败 {sticker.file_unique_id}: {ex}")

        await asyncio.gather(*(download_one(i, st) for i, st in enumerate(animated)))

        await feedback_msg.edit_text(f"⚙️ 转换中 (0/{total})...", parse_mode="Markdown")
        script_path = get_script_path(chosen_format)
        sem_conv = asyncio.Semaphore(CONVERT_WORKERS)

        # 进度计数器
        progress_count = [0]  # 用列表以便在闭包中修改
        progress_lock = asyncio.Lock()
        last_update = [0]  # 上次更新的数量

        async def convert_one(idx: int, sticker_obj):
            nonlocal progress_count, last_update
            async with sem_conv:
                in_tgs = f"{tmp_dir}/{sticker_obj.file_unique_id}.tgs"
                out_img = f"{tmp_dir}/{sticker_obj.file_unique_id}.{chosen_format}"
                await asyncio.to_thread(
                    tgs_convert,
                    in_tgs,
                    out_img,
                    width,
                    height,
                    fps,
                    quality,
                    script_path,
                )

                # 更新进度
                async with progress_lock:
                    progress_count[0] += 1
                    # 每5个或完成时更新一次界面
                    if (
                        progress_count[0] - last_update[0] >= 5
                        or progress_count[0] == total
                    ):
                        last_update[0] = progress_count[0]
                        try:
                            await feedback_msg.edit_text(
                                f"⚙️ 转换中 ({progress_count[0]}/{total})...",
                                parse_mode="Markdown",
                            )
                        except Exception:
                            pass  # 忽略编辑失败

        await asyncio.gather(*(convert_one(i, st) for i, st in enumerate(animated)))

        # 检查转换结果
        converted_count = 0
        for st in animated:
            img_path = f"{tmp_dir}/{st.file_unique_id}.{chosen_format}"
            if os.path.exists(img_path) and os.path.getsize(img_path) > 0:
                converted_count += 1

        if converted_count == 0:
            await feedback_msg.edit_text("❌ 转换失败")
            return False

        await feedback_msg.edit_text("📦 打包中...", parse_mode="Markdown")
        zip_path = f"{tmp_dir}/{sticker_set_name}.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            for sticker_obj in animated:
                img_path = f"{tmp_dir}/{sticker_obj.file_unique_id}.{chosen_format}"
                tgs_path = f"{tmp_dir}/{sticker_obj.file_unique_id}.tgs"
                if os.path.exists(img_path):
                    zf.write(
                        img_path,
                        f"{sticker_set_name}/{chosen_format}/{sticker_obj.file_unique_id}.{chosen_format}",
                    )
                if os.path.exists(tgs_path):
                    zf.write(
                        tgs_path,
                        f"{sticker_set_name}/tgs/{sticker_obj.file_unique_id}.tgs",
                    )

        await feedback_msg.edit_text("📤 上传中...", parse_mode="Markdown")
        await split_and_upload_document(
            feedback_msg,
            caption=f"✅ *搞定！* {converted_count} 个\n`{sticker_set_name}`",
            zip_path=zip_path,
            chunk_size=50_000_000,
        )

        # 成功后扣次数
        user_manager.use_credit(user_id)
        success = True

    except Exception as e:
        logger.error(f"process_sticker_set: {e}")
        await feedback_msg.reply_text(f"❌ 出错：`{e}`", parse_mode="Markdown")
    finally:
        # 释放队列
        task_queue.release(user_id, get_time() - start_time)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return success
