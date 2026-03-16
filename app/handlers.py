"""
Telegram bot handlers - v3
- 选择器合并：5步 → 2步
- 次数系统：所有操作成功后扣除
- 全中文文案（美化版）
- 任务队列限制
"""

import re
import traceback

from loguru import logger
from telegram import (
    Update,
    Sticker,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
)
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .config import load_config
from . import user_manager
from .exporter import (
    process_single_export,
    process_set_export,
    process_single_sticker,
    process_sticker_set,
)
from .task_queue import task_queue, get_queue_message


def is_user_busy(user_id: int) -> bool:
    """检查用户是否有任务在进行"""
    return task_queue.is_user_busy(user_id)


async def send_busy_msg(message) -> None:
    """提示用户有任务在进行"""
    await message.reply_text(
        "⏳ *任务进行中*\n\n你有一个转换任务正在处理\n请等待完成后再操作哦～",
        parse_mode=ParseMode.MARKDOWN,
    )


# ============ 预设配置 ============

PRESET_OPTIONS = [
    (
        "gif_hd",
        "🎬 GIF 高清",
        {"format": "gif", "quality": 100, "width": 512, "height": 512, "fps": 30},
    ),
    (
        "gif_std",
        "📱 GIF 标准",
        {"format": "gif", "quality": 70, "width": 256, "height": 256, "fps": 24},
    ),
    (
        "png",
        "🖼️ PNG 静图",
        {"format": "png", "quality": 100, "width": 512, "height": 512, "fps": 30},
    ),
    (
        "webp",
        "🌐 WebP 通用",
        {"format": "webp", "quality": 90, "width": 512, "height": 512, "fps": 30},
    ),
    (
        "apng",
        "✨ APNG 动图",
        {"format": "apng", "quality": 90, "width": 512, "height": 512, "fps": 30},
    ),
]

FORMAT_OPTIONS = [
    ("gif", "GIF 动图"),
    ("png", "PNG 静图"),
    ("webp", "WebP 通用"),
    ("apng", "APNG 动图"),
]
QUALITY_OPTIONS = [
    ("100", "💎 无损"),
    ("90", "✨ 高清"),
    ("70", "👍 标准"),
    ("50", "📦 压缩"),
]
SIZE_OPTIONS = [
    ("256x256", "256 小"),
    ("512x512", "512 原图"),
]
FPS_OPTIONS = [24, 30, 60]

ADMIN_USERNAME = "YOUR_ADMIN_USERNAME"


def build_preset_keyboard(prefix: str) -> InlineKeyboardMarkup:
    """构建预设键盘"""
    btns = []
    row = []
    for key, label, _ in PRESET_OPTIONS:
        row.append(InlineKeyboardButton(label, callback_data=f"{prefix}_preset_{key}"))
        if len(row) == 2:
            btns.append(row)
            row = []
    if row:
        btns.append(row)
    btns.append([InlineKeyboardButton("⚙️ 自定义", callback_data=f"{prefix}_custom")])
    btns.append([InlineKeyboardButton("❌ 取消", callback_data=f"{prefix}_cancel")])
    return InlineKeyboardMarkup(btns)


def build_button_grid(options, prefix: str, columns: int = 2) -> InlineKeyboardMarkup:
    """构建按钮网格"""
    btns = []
    row = []
    for suffix, label in options:
        row.append(InlineKeyboardButton(label, callback_data=f"{prefix}_{suffix}"))
        if len(row) == columns:
            btns.append(row)
            row = []
    if row:
        btns.append(row)
    btns.append([InlineKeyboardButton("❌ 取消", callback_data=f"{prefix}_cancel")])
    return InlineKeyboardMarkup(btns)


def get_preset_config(preset_key: str) -> dict:
    """获取预设配置"""
    for key, _, config in PRESET_OPTIONS:
        if key == preset_key:
            return config
    return None


def check_credits_sync(user_id: int) -> bool:
    """同步检查次数"""
    balance = user_manager.get_balance(user_id)
    return balance["credits"] > 0


async def send_no_credits_msg(msg) -> None:
    """发送次数不足提示"""
    text = (
        "⚠️ *次数不足*\n\n"
        "💡 每日签到可获得 *1* 次\n"
        "💬 充值联系 @YOUR_ADMIN_USERNAME\n\n"
        "📌 /checkin 立即签到"
    )
    await msg.edit_text(text, parse_mode=ParseMode.MARKDOWN)


async def show_queue_status_if_needed(msg, user_id: int) -> bool:
    """如果需要排队，显示排队信息并返回 True"""
    if task_queue.is_queue_full():
        queue_msg = get_queue_message()
        if queue_msg:
            await msg.edit_text(queue_msg, parse_mode=ParseMode.MARKDOWN)
    return False  # 不阻塞，让 exporter 里的 acquire 去等待


# ============ 命令处理 ============


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """开始使用"""
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    user_manager.get_or_create_user(
        user.id, user.username, user.first_name, user.last_name
    )

    text = (
        "👋 *欢迎使用贴纸转换助手！*\n\n"
        "我能帮你把 Telegram 动态贴纸转成图片～\n\n"
        "📌 发一个 *动态贴纸* 给我\n"
        "📌 或发 *贴纸包链接* 批量转\n\n"
        "🎬 GIF · 🖼️ PNG · 🌐 WebP · ✨ APNG\n\n"
        "💡 每日 /checkin 签到领次数\n"
        "📖 /help 查看帮助"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """使用帮助"""
    if not update.message:
        return
    text = (
        "📖 *使用帮助*\n\n"
        "*方式一：单个贴纸*\n"
        "发一个动态贴纸给我，选择预设即可\n\n"
        "*方式二：贴纸包*\n"
        "发贴纸包链接，例如：\n"
        "`https://t.me/addstickers/xxx`\n\n"
        "*方式三：Emoji 包*\n"
        "发 Emoji 链接，例如：\n"
        "`https://t.me/addemoji/xxx`\n\n"
        "⚠️ 仅支持 *动态* 贴纸哦"
    )
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """关于"""
    if not update.message:
        return
    text = (
        "🤖 *关于本机器人*\n\n"
        "把 Telegram 动态贴纸转成图片\n\n"
        "📦 版本：*1.0.0*\n"
        "🎨 格式：GIF / PNG / WebP / APNG\n"
        "⚡ 支持单个或批量转换\n\n"
        "💬 问题反馈：@YOUR_ADMIN_USERNAME"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ============ 签到和余额 ============


async def cmd_checkin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """签到"""
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    user_manager.get_or_create_user(
        user.id, user.username, user.first_name, user.last_name
    )

    success, msg, credits = user_manager.checkin(user.id)

    if success:
        text = (
            "✅ *签到成功！*\n\n"
            "🎁 获得：*+1* 次\n"
            f"💰 余额：*{credits}* 次\n\n"
            "🎉 明天记得再来哦～"
        )
    else:
        text = f"⚠️ *今日已签到*\n\n💰 当前余额：*{credits}* 次\n\n⏰ 明天再来签到吧～"

    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """余额"""
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    user_manager.get_or_create_user(
        user.id, user.username, user.first_name, user.last_name
    )

    balance = user_manager.get_balance(user.id)

    name = user.first_name or ""
    if user.last_name:
        name += f" {user.last_name}"
    if not name:
        name = user.username or "未知"

    text = (
        "👤 *我的账户*\n\n"
        f"昵称：*{name}*\n"
        f"ID：`{user.id}`\n\n"
        f"💰 余额：*{balance['credits']}* 次\n"
        f"📅 签到：*{balance['total_checkins']}* 天\n"
        f"🔄 已用：*{balance['total_uses']}* 次\n\n"
        "💡 /checkin 签到 +1 次\n"
        "💬 充值联系 @YOUR_ADMIN_USERNAME"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_addcredit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """管理员加次数"""
    user = update.effective_user

    if user.username != ADMIN_USERNAME:
        await update.message.reply_text("⚠️ 无权限")
        return

    args = context.args
    if len(args) != 2:
        await update.message.reply_text(
            "📝 *用法*：`/addcredit <ID> <数量>`\n示例：`/addcredit 123456 10`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    try:
        target_id = int(args[0])
        amount = int(args[1])
    except ValueError:
        await update.message.reply_text("❌ 参数错误")
        return

    user_manager.get_or_create_user(target_id)
    success, new_credits = user_manager.add_credits(target_id, amount)

    if success:
        await update.message.reply_text(
            "━━━━━━━━━━━━━━━━\n"
            "✅ *操作成功*\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"👤 ID：`{target_id}`\n"
            f"➕ 增加：*{amount}* 次\n"
            f"💰 余额：*{new_credits}* 次",
            parse_mode=ParseMode.MARKDOWN,
        )
    else:
        await update.message.reply_text("❌ 操作失败")


# ============ 单个贴纸 ============


async def sticker_to_gif(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """收到贴纸"""
    if not update.message or not update.effective_user:
        return
    try:
        user = update.effective_user
        user_manager.get_or_create_user(
            user.id, user.username, user.first_name, user.last_name
        )

        # 检查用户是否有任务在进行
        if is_user_busy(user.id):
            await send_busy_msg(update.message)
            return

        sticker: Sticker = update.message.sticker
        if not sticker.is_animated:
            await update.message.reply_text(
                "━━━━━━━━━━━━━━━━\n"
                "⚠️ *不支持的贴纸*\n"
                "━━━━━━━━━━━━━━━━\n\n"
                "只支持 *动态贴纸* 哦～\n"
                "请发送一个会动的贴纸给我",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        context.user_data["single_sticker_info"] = {
            "file_id": sticker.file_id,
            "file_unique_id": sticker.file_unique_id,
            "set_name": sticker.set_name or "sticker",
        }

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "📁 导出原文件", callback_data="single_action_export"
                    ),
                    InlineKeyboardButton(
                        "🖼️ 转成图片", callback_data="single_action_convert"
                    ),
                ],
                [InlineKeyboardButton("❌ 取消", callback_data="single_action_cancel")],
            ]
        )
        await update.message.reply_text("选择操作：", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"sticker_to_gif error: {e}")
        await update.message.reply_text(
            f"❌ 出错：`{e}`", parse_mode=ParseMode.MARKDOWN
        )


async def single_action_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 选操作"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "single_action_cancel":
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    single_info = context.user_data.get("single_sticker_info")
    if not single_info:
        await query.edit_message_text("⚠️ 请重新发送贴纸")
        return

    if data == "single_action_export":
        # 检查次数
        if not check_credits_sync(user_id):
            await send_no_credits_msg(query.message)
            context.user_data.clear()
            return

        # 显示排队状态（如果有）
        await show_queue_status_if_needed(query.message, user_id)

        # 处理（成功后在 exporter 里扣次数）
        await process_single_export(context.bot, single_info, query.message, user_id)
        return

    if data == "single_action_convert":
        # 检查次数
        if not check_credits_sync(user_id):
            await send_no_credits_msg(query.message)
            context.user_data.clear()
            return

        keyboard = build_preset_keyboard("single")
        await query.edit_message_text(
            "━━━━━━━━━━━━━━━━\n"
            "🎨 *选择预设*\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "• GIF 高清 - 512px 100%\n"
            "• GIF 标准 - 256px 70%\n"
            "• PNG / WebP / APNG",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )


async def single_preset_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 选预设"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "single_cancel":
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    if data == "single_custom":
        keyboard = build_button_grid(FORMAT_OPTIONS, prefix="single_format", columns=2)
        await query.edit_message_text(
            "⚙️ *自定义*\n\n选择格式：",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )
        return

    match = re.match(r"single_preset_(\w+)", data)
    if not match:
        return

    preset_key = match.group(1)
    config = get_preset_config(preset_key)
    if not config:
        return

    single_info = context.user_data.get("single_sticker_info")
    if not single_info:
        await query.edit_message_text("⚠️ 请重新发送贴纸")
        return

    # 再次检查次数
    if not check_credits_sync(user_id):
        await send_no_credits_msg(query.message)
        context.user_data.clear()
        return

    context.user_data.clear()

    # 显示排队状态（如果有）
    await show_queue_status_if_needed(query.message, user_id)

    # 处理（成功后在 exporter 里扣次数）
    success = await process_single_sticker(
        bot=context.bot,
        single_info=single_info,
        chosen_format=config["format"],
        quality=config["quality"],
        width=config["width"],
        height=config["height"],
        fps=config["fps"],
        feedback_msg=query.message,
        user_id=user_id,
    )


async def single_format_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 自定义格式"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"single_format_(gif|png|webp|apng)", data)
    if not match:
        return

    fmt = match.group(1)
    context.user_data["single_format"] = fmt

    keyboard = build_button_grid(QUALITY_OPTIONS, prefix="single_quality", columns=2)
    await query.edit_message_text(
        f"⚙️ 格式：{fmt.upper()}\n\n选择质量：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def single_quality_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 自定义质量"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"single_quality_(\d+)", data)
    if not match:
        return

    quality = int(match.group(1))
    context.user_data["single_quality"] = quality
    fmt = context.user_data.get("single_format", "gif")

    keyboard = build_button_grid(SIZE_OPTIONS, prefix="single_size", columns=2)
    await query.edit_message_text(
        f"⚙️ {fmt.upper()} {quality}%\n\n选择尺寸：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def single_size_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 自定义尺寸"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"single_size_(\d+x\d+)", data)
    if not match:
        return

    size_str = match.group(1)
    w, h = map(int, size_str.split("x"))
    context.user_data["single_width"] = w
    context.user_data["single_height"] = h

    fmt = context.user_data.get("single_format", "gif")
    quality = context.user_data.get("single_quality", 100)

    btns = [
        [
            InlineKeyboardButton(f"⚡ {fps}帧", callback_data=f"single_fps_{fps}")
            for fps in FPS_OPTIONS
        ]
    ]
    btns.append([InlineKeyboardButton("❌ 取消", callback_data="single_fps_cancel")])
    keyboard = InlineKeyboardMarkup(btns)

    await query.edit_message_text(
        f"⚙️ {fmt.upper()} {quality}% {w}px\n\n选择帧率：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def single_fps_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """单个贴纸 - 自定义帧率"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"single_fps_(\d+)", data)
    if not match:
        return

    fps = int(match.group(1))
    single_info = context.user_data.get("single_sticker_info")
    fmt = context.user_data.get("single_format", "gif")
    quality = context.user_data.get("single_quality", 100)
    w = context.user_data.get("single_width", 512)
    h = context.user_data.get("single_height", 512)

    if not single_info:
        await query.edit_message_text("⚠️ 请重新发送贴纸")
        return

    if not check_credits_sync(user_id):
        await send_no_credits_msg(query.message)
        context.user_data.clear()
        return

    context.user_data.clear()

    # 显示排队状态（如果有）
    await show_queue_status_if_needed(query.message, user_id)

    await process_single_sticker(
        bot=context.bot,
        single_info=single_info,
        chosen_format=fmt,
        quality=quality,
        width=w,
        height=h,
        fps=fps,
        feedback_msg=query.message,
        user_id=user_id,
    )


# ============ 贴纸包 ============


async def set_sticker_set_flow(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """收到贴纸包链接"""
    if not update.message or not update.effective_user:
        return
    try:
        user = update.effective_user
        user_manager.get_or_create_user(
            user.id, user.username, user.first_name, user.last_name
        )

        # 检查用户是否有任务在进行
        if is_user_busy(user.id):
            await send_busy_msg(update.message)
            return

        text = update.message.text or ""
        match = re.search(r"t\.me/addstickers/([a-zA-Z0-9_]+)", text)
        if not match:
            await help_command(update, context)
            return

        set_name = match.group(1)
        context.user_data["sticker_set_name"] = set_name

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "📁 导出原文件", callback_data="set_action_export"
                    ),
                    InlineKeyboardButton(
                        "🖼️ 转成图片", callback_data="set_action_convert"
                    ),
                ],
                [InlineKeyboardButton("❌ 取消", callback_data="set_action_cancel")],
            ]
        )
        await update.message.reply_text(
            f"📦 `{set_name}`\n\n选择操作：",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )
    except Exception as e:
        logger.error(f"set_sticker_set_flow error: {e}")
        await update.message.reply_text(
            f"❌ 出错：`{e}`", parse_mode=ParseMode.MARKDOWN
        )


async def set_action_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """贴纸包 - 选操作"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "set_action_cancel":
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    set_name = context.user_data.get("sticker_set_name")
    if not set_name:
        await query.edit_message_text("⚠️ 请重新发送链接")
        return

    if data == "set_action_export":
        # 检查次数
        if not check_credits_sync(user_id):
            await send_no_credits_msg(query.message)
            context.user_data.clear()
            return

        try:
            # 显示排队状态（如果有）
            await show_queue_status_if_needed(query.message, user_id)

            sticker_set = await context.bot.get_sticker_set(set_name)
            await process_set_export(
                context.bot, sticker_set, set_name, query.message, user_id
            )
        except Exception as e:
            await query.edit_message_text(
                f"❌ 获取失败：`{e}`", parse_mode=ParseMode.MARKDOWN
            )
        return

    if data == "set_action_convert":
        if not check_credits_sync(user_id):
            await send_no_credits_msg(query.message)
            context.user_data.clear()
            return

        keyboard = build_preset_keyboard("set")
        await query.edit_message_text(
            f"📦 `{set_name}`\n\n━━━━━━━━━━━━━━━━\n🎨 *选择预设*\n━━━━━━━━━━━━━━━━",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )


async def set_preset_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """贴纸包 - 选预设"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "set_cancel":
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    if data == "set_custom":
        keyboard = build_button_grid(FORMAT_OPTIONS, prefix="set_format", columns=2)
        await query.edit_message_text(
            "⚙️ *自定义*\n\n选择格式：",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )
        return

    match = re.match(r"set_preset_(\w+)", data)
    if not match:
        return

    preset_key = match.group(1)
    config = get_preset_config(preset_key)
    if not config:
        return

    set_name = context.user_data.get("sticker_set_name")
    if not set_name:
        await query.edit_message_text("⚠️ 请重新发送链接")
        return

    if not check_credits_sync(user_id):
        await send_no_credits_msg(query.message)
        context.user_data.clear()
        return

    context.user_data.clear()

    try:
        # 显示排队状态（如果有）
        await show_queue_status_if_needed(query.message, user_id)

        sticker_set = await context.bot.get_sticker_set(set_name)
        await process_sticker_set(
            bot=context.bot,
            sticker_set=sticker_set,
            sticker_set_name=set_name,
            chosen_format=config["format"],
            quality=config["quality"],
            width=config["width"],
            height=config["height"],
            fps=config["fps"],
            feedback_msg=query.message,
            user_id=user_id,
        )
    except Exception as e:
        await query.edit_message_text(
            f"❌ 获取失败：`{e}`", parse_mode=ParseMode.MARKDOWN
        )


async def set_format_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """贴纸包 - 自定义格式"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"set_format_(gif|png|webp|apng)", data)
    if not match:
        return

    fmt = match.group(1)
    context.user_data["set_format"] = fmt

    keyboard = build_button_grid(QUALITY_OPTIONS, prefix="set_quality", columns=2)
    await query.edit_message_text(
        f"⚙️ 格式：{fmt.upper()}\n\n选择质量：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def set_quality_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """贴纸包 - 自定义质量"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"set_quality_(\d+)", data)
    if not match:
        return

    quality = int(match.group(1))
    context.user_data["set_quality"] = quality
    fmt = context.user_data.get("set_format", "gif")

    keyboard = build_button_grid(SIZE_OPTIONS, prefix="set_size", columns=2)
    await query.edit_message_text(
        f"⚙️ {fmt.upper()} {quality}%\n\n选择尺寸：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def set_size_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """贴纸包 - 自定义尺寸"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"set_size_(\d+x\d+)", data)
    if not match:
        return

    size_str = match.group(1)
    w, h = map(int, size_str.split("x"))
    context.user_data["set_width"] = w
    context.user_data["set_height"] = h

    fmt = context.user_data.get("set_format", "gif")
    quality = context.user_data.get("set_quality", 100)

    btns = [
        [
            InlineKeyboardButton(f"⚡ {fps}帧", callback_data=f"set_fps_{fps}")
            for fps in FPS_OPTIONS
        ]
    ]
    btns.append([InlineKeyboardButton("❌ 取消", callback_data="set_fps_cancel")])
    keyboard = InlineKeyboardMarkup(btns)

    await query.edit_message_text(
        f"⚙️ {fmt.upper()} {quality}% {w}px\n\n选择帧率：",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def set_fps_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """贴纸包 - 自定义帧率"""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data.endswith("_cancel"):
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    match = re.match(r"set_fps_(\d+)", data)
    if not match:
        return

    fps = int(match.group(1))
    set_name = context.user_data.get("sticker_set_name")
    fmt = context.user_data.get("set_format", "gif")
    quality = context.user_data.get("set_quality", 100)
    w = context.user_data.get("set_width", 512)
    h = context.user_data.get("set_height", 512)

    if not set_name:
        await query.edit_message_text("⚠️ 请重新发送链接")
        return

    if not check_credits_sync(user_id):
        await send_no_credits_msg(query.message)
        context.user_data.clear()
        return

    context.user_data.clear()

    try:
        # 显示排队状态（如果有）
        await show_queue_status_if_needed(query.message, user_id)

        sticker_set = await context.bot.get_sticker_set(set_name)
        await process_sticker_set(
            bot=context.bot,
            sticker_set=sticker_set,
            sticker_set_name=set_name,
            chosen_format=fmt,
            quality=quality,
            width=w,
            height=h,
            fps=fps,
            feedback_msg=query.message,
            user_id=user_id,
        )
    except Exception as e:
        await query.edit_message_text(
            f"❌ 获取失败：`{e}`", parse_mode=ParseMode.MARKDOWN
        )


# ============ Emoji 包 ============


async def set_emoji_set_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """收到 Emoji 链接"""
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    user_manager.get_or_create_user(
        user.id, user.username, user.first_name, user.last_name
    )

    # 检查用户是否有任务在进行
    if is_user_busy(user.id):
        await send_busy_msg(update.message)
        return

    text = update.message.text or ""
    match = re.search(r"t\.me/addemoji/([a-zA-Z0-9_]+)", text)
    if not match:
        return

    emoji_name = match.group(1)
    context.user_data["emoji_set_name"] = emoji_name

    if not check_credits_sync(user.id):
        await update.message.reply_text(
            "━━━━━━━━━━━━━━━━\n"
            "⚠️ *次数不足*\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "💡 每日签到可获得 *1* 次\n"
            "💬 充值请联系 @YOUR_ADMIN_USERNAME\n\n"
            "━━━━━━━━━━━━━━━━\n"
            "📌 输入 /checkin 立即签到",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    keyboard = build_preset_keyboard("emoji")
    await update.message.reply_text(
        f"✨ `{emoji_name}`\n\n━━━━━━━━━━━━━━━━\n🎨 *选择预设*\n━━━━━━━━━━━━━━━━",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )


async def emoji_action_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Emoji - 选预设"""
    import os
    import time
    import asyncio
    import zipfile
    import shutil
    from converter import tgs_convert
    from task_queue import task_queue
    from time import time as get_time

    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "emoji_cancel":
        await query.edit_message_text("❌ 已取消")
        context.user_data.clear()
        return

    if data == "emoji_custom":
        keyboard = build_button_grid(FORMAT_OPTIONS, prefix="emoji_format", columns=2)
        await query.edit_message_text(
            "⚙️ *自定义*\n\n选择格式：",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )
        return

    match = re.match(r"emoji_preset_(\w+)", data)
    if not match:
        match = re.match(r"emoji_(gif|png|webp|apng)", data)
        if match:
            fmt = match.group(1)
            config = {
                "format": fmt,
                "quality": 80,
                "width": 512,
                "height": 512,
                "fps": 30,
            }
        else:
            return
    else:
        preset_key = match.group(1)
        config = get_preset_config(preset_key)
        if not config:
            return

    emoji_name = context.user_data.get("emoji_set_name")
    if not emoji_name:
        await query.edit_message_text("⚠️ 请重新发送链接")
        return

    if not check_credits_sync(user_id):
        await send_no_credits_msg(query.message)
        context.user_data.clear()
        return

    context.user_data.clear()
    fmt = config["format"]

    SCRIPT_MAP = {
        "gif": "lib/linux_amd64/lottie_to_gif.sh",
        "png": "lib/linux_amd64/lottie_to_png.sh",
        "webp": "lib/linux_amd64/lottie_to_webp.sh",
        "apng": "lib/linux_amd64/lottie_to_apng.sh",
    }
    script_path = SCRIPT_MAP.get(fmt, SCRIPT_MAP["gif"])

    # 显示排队状态（如果有）
    await show_queue_status_if_needed(query.message, user_id)

    await query.edit_message_text(
        f"🔍 获取 `{emoji_name}`...", parse_mode=ParseMode.MARKDOWN
    )

    start_time = get_time()

    try:
        # 获取队列执行权
        await task_queue.acquire(user_id)

        sticker_set = await context.bot.get_sticker_set(emoji_name)
        title = sticker_set.title
        stickers = sticker_set.stickers
        total = len(stickers)

        await query.edit_message_text(
            f"📥 下载 `{title}` (0/{total})...", parse_mode=ParseMode.MARKDOWN
        )
        tmp_dir = f"/tmp/emoji_{emoji_name}_{int(time.time())}"
        os.makedirs(tmp_dir, exist_ok=True)

        downloaded = []
        for i, sticker in enumerate(stickers):
            try:
                file = await context.bot.get_file(sticker.file_id)
                fpath = f"{tmp_dir}/{sticker.file_unique_id}.tgs"
                await file.download_to_drive(fpath)
                downloaded.append((sticker.file_unique_id, fpath))
                if (i + 1) % 10 == 0 or i == total - 1:
                    await query.edit_message_text(
                        f"📥 下载 `{title}` ({i + 1}/{total})...",
                        parse_mode=ParseMode.MARKDOWN,
                    )
            except Exception as e:
                logger.error(f"下载失败: {e}")

        await query.edit_message_text(
            f"⚙️ 转换 `{title}` (0/{len(downloaded)})...", parse_mode=ParseMode.MARKDOWN
        )

        converted = []
        for i, (uid, tgs_path) in enumerate(downloaded):
            try:
                out_path = f"{tmp_dir}/{uid}.{fmt}"
                await asyncio.to_thread(
                    tgs_convert,
                    tgs_path,
                    out_path,
                    config["width"],
                    config["height"],
                    config["fps"],
                    config["quality"],
                    script_path,
                )
                if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                    converted.append(out_path)
                if (i + 1) % 10 == 0 or i == len(downloaded) - 1:
                    await query.edit_message_text(
                        f"⚙️ 转换 `{title}` ({i + 1}/{len(downloaded)})...",
                        parse_mode=ParseMode.MARKDOWN,
                    )
            except Exception as e:
                logger.error(f"转换失败: {e}")

        if not converted:
            await query.edit_message_text("❌ 转换失败，没有成功的文件")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return

        await query.edit_message_text(
            f"📦 打包 {len(converted)} 个...", parse_mode=ParseMode.MARKDOWN
        )

        zip_path = f"{tmp_dir}/{emoji_name}.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            for f in converted:
                zf.write(f, os.path.basename(f))

        await context.bot.send_document(
            chat_id=query.message.chat_id,
            document=open(zip_path, "rb"),
            filename=f"{emoji_name}.zip",
            caption=f"✅ *搞定！* `{title}`\n\n共 {len(converted)} 个 {fmt.upper()}",
            parse_mode=ParseMode.MARKDOWN,
        )

        # 成功后扣次数
        user_manager.use_credit(user_id)

        await query.edit_message_text(f"✅ 完成！{len(converted)} 个文件")
        shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        logger.error(f"Emoji处理失败: {e}")
        await query.edit_message_text(
            f"❌ 失败：`{str(e)}`", parse_mode=ParseMode.MARKDOWN
        )
    finally:
        # 释放队列
        task_queue.release(user_id, get_time() - start_time)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """错误处理"""
    logger.error(f"Error: {context.error}")
    traceback.print_exc()
