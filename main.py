"""
Main entry point - 优化版
新增预设回调处理器
"""
from loguru import logger
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from app.config import load_config, get_proxy_url
from app.handlers import (
    start,
    help_command,
    about_command,
    sticker_to_gif,
    single_action_callback,
    single_preset_callback,
    single_format_callback,
    single_quality_callback,
    single_size_callback,
    single_fps_callback,
    set_sticker_set_flow,
    set_action_callback,
    set_preset_callback,
    set_format_callback,
    set_quality_callback,
    set_size_callback,
    set_fps_callback,
    set_emoji_set_flow,
    emoji_action_callback,
    cmd_checkin,
    cmd_balance,
    cmd_addcredit,
)


def main() -> None:
    config = load_config("config/config.json")
    bot_token = config.get("bot_token")

    proxy_enabled = config.get("proxy", {}).get("status", False)
    if proxy_enabled:
        logger.info("Bot is running with proxy support.")
        application = (Application.builder()
                       .token(bot_token)
                       .proxy(get_proxy_url(config.get("proxy", {})))
                       .connect_timeout(30000000)
                       .read_timeout(30000000)
                       .write_timeout(30000000)
                       .pool_timeout(30000000)
                       .media_write_timeout(30000000)
                       .get_updates_proxy(get_proxy_url(config.get("proxy", {})))
                       .build())
    else:
        logger.info("Bot is running without proxy.")
        application = (Application.builder()
                       .token(bot_token)
                       .connect_timeout(30000000)
                       .read_timeout(30000000)
                       .write_timeout(30000000)
                       .pool_timeout(30000000)
                       .media_write_timeout(30000000)
                       .build())

    # 命令处理器
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about_command))
    application.add_handler(CommandHandler("checkin", cmd_checkin))
    application.add_handler(CommandHandler("balance", cmd_balance))
    application.add_handler(CommandHandler("addcredit", cmd_addcredit))

    # 消息处理器
    application.add_handler(MessageHandler(filters.Sticker.ALL, sticker_to_gif))
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex(r't\.me/addemoji/'), set_emoji_set_flow))
    application.add_handler(MessageHandler(filters.TEXT, set_sticker_set_flow))

    # 单个贴纸回调
    application.add_handler(CallbackQueryHandler(single_action_callback, pattern=r"^single_action_"))
    application.add_handler(CallbackQueryHandler(single_preset_callback, pattern=r"^single_(preset_|custom|cancel)"))
    application.add_handler(CallbackQueryHandler(single_format_callback, pattern=r"^single_format_"))
    application.add_handler(CallbackQueryHandler(single_quality_callback, pattern=r"^single_quality_"))
    application.add_handler(CallbackQueryHandler(single_size_callback, pattern=r"^single_size_"))
    application.add_handler(CallbackQueryHandler(single_fps_callback, pattern=r"^single_fps_"))

    # 贴纸包回调
    application.add_handler(CallbackQueryHandler(set_action_callback, pattern=r"^set_action_"))
    application.add_handler(CallbackQueryHandler(set_preset_callback, pattern=r"^set_(preset_|custom|cancel)"))
    application.add_handler(CallbackQueryHandler(set_format_callback, pattern=r"^set_format_"))
    application.add_handler(CallbackQueryHandler(set_quality_callback, pattern=r"^set_quality_"))
    application.add_handler(CallbackQueryHandler(set_size_callback, pattern=r"^set_size_"))
    application.add_handler(CallbackQueryHandler(set_fps_callback, pattern=r"^set_fps_"))

    # Emoji 包回调
    application.add_handler(CallbackQueryHandler(emoji_action_callback, pattern=r"^emoji_"))

    logger.info("🚀 Starting bot...")
    application.run_polling(allowed_updates=None)


if __name__ == "__main__":
    main()
