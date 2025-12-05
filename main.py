import asyncio
import logging
import sys
from bot.bot import dp, bot, send_notification
from core.monitor import monitor_loop
from core.database import init_db
from core.exchange_manager import exchange_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout
)

async def main():
    # Initialize DB
    await init_db()
    
    # Start spread monitor in background
    monitor_task = asyncio.create_task(monitor_loop(send_notification, dp, bot))
    # Start bot polling
    print("Бот запущен...")
    try:
        await dp.start_polling(bot)
    finally:
        # Cleanup
        monitor_task.cancel()
        await exchange_manager.close()
        await bot.session.close()
        print("Бот остановлен, ресурсы очищены.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
