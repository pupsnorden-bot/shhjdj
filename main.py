import asyncio
import logging
import os
from aiohttp import web

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import BOT_TOKEN
from database.db import db
from database.user_service import get_top_users, get_or_create_user
from database.models import User
from handlers.casino import router as casino_router
from handlers.duel import router as duel_router
from handlers.economy import router as economy_router
from middlewares.activity import ActivityMiddleware
from services.scheduler import setup_scheduler
from sqlalchemy import select, func

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# HTML Template for Web Preview Dashboard
HTML_DASHBOARD = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎰 Telegram Game Bot Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Plus Jakarta Sans', sans-serif; }
    </style>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen p-4 md:p-8">
    <div class="max-w-6xl mx-auto space-y-6">
        
        <!-- Header -->
        <header class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-slate-800/80 backdrop-blur border border-slate-700/60 rounded-2xl p-6 shadow-xl gap-4">
            <div class="flex items-center gap-4">
                <div class="w-14 h-14 rounded-2xl bg-gradient-to-tr from-amber-500 to-yellow-300 flex items-center justify-center text-3xl shadow-lg shadow-amber-500/20">
                    🎲
                </div>
                <div>
                    <h1 class="text-2xl font-bold text-white flex items-center gap-2">
                        Telegram Casino & PvP Duel Bot
                    </h1>
                    <p class="text-slate-400 text-sm">Игровой бот с экономикой, дуэлями и ежедневными бонусами</p>
                </div>
            </div>
            
            <div id="status-badge" class="px-4 py-2 rounded-xl text-sm font-semibold flex items-center gap-2 border bg-slate-800">
                <span class="w-2.5 h-2.5 rounded-full animate-ping bg-emerald-400"></span>
                <span>Загрузка статуса...</span>
            </div>
        </header>

        <!-- Bot Token Warning Alert if missing -->
        <div id="token-alert" class="hidden bg-amber-500/10 border border-amber-500/30 rounded-2xl p-6 text-amber-200">
            <div class="flex items-start gap-4">
                <span class="text-2xl">⚠️</span>
                <div>
                    <h3 class="text-lg font-bold text-amber-100 mb-1">Токен Telegram бота не установлен!</h3>
                    <p class="text-sm text-amber-200/90 mb-3">
                        Бот временно работает в демонстрационном веб-режиме. Для подключения к реальному Telegram чату установите переменную <code>BOT_TOKEN</code> в файле <code>.env</code> или в настройках окружения.
                    </p>
                    <div class="bg-slate-950/60 rounded-xl p-3 text-xs font-mono text-amber-300/90 border border-amber-500/20">
                        BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
                    </div>
                </div>
            </div>
        </div>

        <!-- Stats Grid -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div class="bg-slate-800/60 border border-slate-700/50 rounded-2xl p-6">
                <div class="flex justify-between items-center text-slate-400 text-sm font-medium mb-2">
                    <span>Всего игроков</span>
                    <span>👥</span>
                </div>
                <div class="text-3xl font-extrabold text-white" id="stat-users">0</div>
                <p class="text-xs text-slate-400 mt-2">Зарегистрированы в БД</p>
            </div>

            <div class="bg-slate-800/60 border border-slate-700/50 rounded-2xl p-6">
                <div class="flex justify-between items-center text-slate-400 text-sm font-medium mb-2">
                    <span>Монет в экономике</span>
                    <span>💰</span>
                </div>
                <div class="text-3xl font-extrabold text-amber-400" id="stat-coins">0 💰</div>
                <p class="text-xs text-slate-400 mt-2">Суммарный баланс пользователей</p>
            </div>

            <div class="bg-slate-800/60 border border-slate-700/50 rounded-2xl p-6">
                <div class="flex justify-between items-center text-slate-400 text-sm font-medium mb-2">
                    <span>Поддерживаемые игры</span>
                    <span>🎰</span>
                </div>
                <div class="text-3xl font-extrabold text-emerald-400">6 дисп.</div>
                <p class="text-xs text-slate-400 mt-2">🎲 Кости, 🎯 Дартс, 🎰 Слот, ⚽ Футбол, 🏀 Баскет, 🎳 Боулинг</p>
            </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Leaderboard -->
            <div class="lg:col-span-2 bg-slate-800/60 border border-slate-700/50 rounded-2xl p-6 space-y-4">
                <div class="flex justify-between items-center">
                    <h2 class="text-xl font-bold text-white flex items-center gap-2">
                        🏆 Таблица лидеров
                    </h2>
                    <span class="text-xs text-slate-400">Топ богачей</span>
                </div>

                <div id="leaderboard-list" class="space-y-2">
                    <div class="text-slate-400 text-sm text-center py-8">Загрузка рейтинга...</div>
                </div>
            </div>

            <!-- Commands & Info -->
            <div class="bg-slate-800/60 border border-slate-700/50 rounded-2xl p-6 space-y-4">
                <h2 class="text-xl font-bold text-white flex items-center gap-2">
                    📱 Команды в Telegram
                </h2>
                
                <div class="space-y-3 text-sm">
                    <div class="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40">
                        <div class="font-mono text-amber-400 font-semibold">/start</div>
                        <div class="text-xs text-slate-300 mt-0.5">Приветствие и главное интерактивное меню</div>
                    </div>

                    <div class="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40">
                        <div class="font-mono text-amber-400 font-semibold">/casino</div>
                        <div class="text-xs text-slate-300 mt-0.5">Одиночные азартные игры на выбор исхода</div>
                    </div>

                    <div class="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40">
                        <div class="font-mono text-amber-400 font-semibold">/duel</div>
                        <div class="text-xs text-slate-300 mt-0.5">Создать PvP-дуэль с кнопкой в чате</div>
                    </div>

                    <div class="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40">
                        <div class="font-mono text-amber-400 font-semibold">/profile & /bonus</div>
                        <div class="text-xs text-slate-300 mt-0.5">Статистика игрока и ежедневный бесплатный бонус</div>
                    </div>

                    <div class="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40">
                        <div class="font-mono text-amber-400 font-semibold">/give [сумма]</div>
                        <div class="text-xs text-slate-300 mt-0.5">Перевод денег ответом на сообщение соседа</div>
                    </div>
                </div>
            </div>
        </div>

    </div>

    <script>
        async function fetchStats() {
            try {
                const res = await fetch('/api/stats');
                const data = await res.json();

                const badge = document.getElementById('status-badge');
                const alertBox = document.getElementById('token-alert');

                if (data.bot_active) {
                    badge.className = 'px-4 py-2 rounded-xl text-sm font-semibold flex items-center gap-2 border border-emerald-500/30 bg-emerald-500/10 text-emerald-400';
                    badge.innerHTML = '<span class="w-2.5 h-2.5 rounded-full bg-emerald-400"></span> 🟢 Бот активен';
                    alertBox.classList.add('hidden');
                } else {
                    badge.className = 'px-4 py-2 rounded-xl text-sm font-semibold flex items-center gap-2 border border-amber-500/30 bg-amber-500/10 text-amber-300';
                    badge.innerHTML = '<span class="w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse"></span> 🟡 Нужен BOT_TOKEN';
                    alertBox.classList.remove('hidden');
                }

                document.getElementById('stat-users').innerText = data.user_count.toLocaleString();
                document.getElementById('stat-coins').innerText = data.total_coins.toLocaleString() + ' 💰';

                const lb = document.getElementById('leaderboard-list');
                if (data.top_users.length === 0) {
                    lb.innerHTML = '<div class="text-slate-400 text-sm text-center py-6">Пока нет пользователей. Используйте бота в Telegram для появления рейтинга!</div>';
                } else {
                    const medals = ['🥇', '🥈', '🥉'];
                    lb.innerHTML = data.top_users.map((u, i) => `
                        <div class="flex items-center justify-between p-3 rounded-xl bg-slate-900/60 border border-slate-700/40">
                            <div class="flex items-center gap-3">
                                <span class="text-lg w-6 text-center">${i < 3 ? medals[i] : (i + 1) + '.'}</span>
                                <div>
                                    <div class="font-medium text-slate-200">Игрок ID: ${u.user_id}</div>
                                    <div class="text-xs text-slate-400">Побед: ${u.wins} | Поражений: ${u.losses}</div>
                                </div>
                            </div>
                            <div class="font-bold text-amber-400">${u.balance.toLocaleString()} 💰</div>
                        </div>
                    `).join('');
                }
            } catch (err) {
                console.error(err);
            }
        }

        fetchStats();
        setInterval(fetchStats, 5000);
    </script>
</body>
</html>
"""

async def handle_index(request):
    return web.Response(text=HTML_DASHBOARD, content_type="text/html")

IS_BOT_POLLING = False

async def handle_stats(request):
    async with db.session_factory() as session:
        user_count_res = await session.execute(select(func.count(User.user_id)))
        user_count = user_count_res.scalar() or 0

        coins_res = await session.execute(select(func.sum(User.balance)))
        total_coins = coins_res.scalar() or 0

        top_users_objs = await get_top_users(session, limit=10)
        top_users = [
            {
                "user_id": u.user_id,
                "balance": u.balance,
                "wins": u.wins,
                "losses": u.losses,
            }
            for u in top_users_objs
        ]

    return web.json_response({
        "bot_active": IS_BOT_POLLING,
        "user_count": user_count,
        "total_coins": total_coins,
        "top_users": top_users,
    })

async def main() -> None:
    await db.init_db()

    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/stats", handle_stats)

    port = 3000
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"🌐 HTTP Web Dashboard running on http://0.0.0.0:{port}")

    scheduler = setup_scheduler()
    scheduler.start()

    bot_task = None
    if BOT_TOKEN:
        try:
            bot = Bot(
                token=BOT_TOKEN,
                default=DefaultBotProperties(parse_mode=ParseMode.HTML),
            )
            dp = Dispatcher()
            dp.message.middleware(ActivityMiddleware())
            dp.include_router(economy_router)
            dp.include_router(casino_router)
            dp.include_router(duel_router)

            await bot.delete_webhook(drop_pending_updates=True)
            logging.info("🤖 Starting Telegram Bot polling...")
            bot_task = asyncio.create_task(dp.start_polling(bot))
            global IS_BOT_POLLING
            IS_BOT_POLLING = True
        except Exception as e:
            logging.error(f"❌ Failed to start Bot polling (Invalid or missing BOT_TOKEN): {e}")
    else:
        logging.warning("⚠️ BOT_TOKEN is empty. Set BOT_TOKEN in .env to run Telegram polling.")

    try:
        # Keep running
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)
        if runner:
            await runner.cleanup()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
