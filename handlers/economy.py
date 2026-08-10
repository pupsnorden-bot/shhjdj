from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database.db import db
from database.models import User
from database.user_service import claim_daily_bonus, get_or_create_user, get_top_users

router = Router()


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👤 Профиль", callback_data="eco_profile"),
                InlineKeyboardButton(text="🎁 Бонус", callback_data="eco_bonus"),
            ],
            [
                InlineKeyboardButton(text="🎰 Казино", callback_data="eco_casino_menu"),
                InlineKeyboardButton(text="⚔️ Дуэль", callback_data="eco_duel_menu"),
            ],
            [
                InlineKeyboardButton(text="🏆 Топ игроков", callback_data="eco_top"),
            ],
        ]
    )


def get_user_rank(balance: int) -> str:
    if balance >= 50000:
        return "👑 Властелин Монет"
    elif balance >= 20000:
        return "💎 Легенда"
    elif balance >= 5000:
        return "🥇 Магнат"
    elif balance >= 1500:
        return "🥈 Азартный"
    else:
        return "🥉 Новичок"


@router.message(Command("start", "help"))
async def start_command(message: Message):
    text = (
        "🎲 <b>ДОБРО ПОЖАЛОВАТЬ В ИГРОВОЙ БОТ!</b>\n"
        "──────────────────────────────\n"
        "Здесь ты можешь испытать удачу в одиночных играх, "
        "сразиться с друзьями в <b>PvP-дуэлях</b> и зарабатывать монеты за активность в чате!\n\n"
        "📌 <b>Основные команды:</b>\n"
        "• <code>/profile</code> — Ваш профиль и статистика\n"
        "• <code>/bonus</code> — Ежедневный бесплатный бонус\n"
        "• <code>/casino</code> — Одиночные азартные игры\n"
        "• <code>/duel</code> — Создать дуэль с игроком\n"
        "• <code>/top</code> — Таблица лидеров богачей\n"
        "• <code>/give [сумма]</code> — Перевод денег (ответом на сообщение)\n\n"
        "👇 <i>Используйте интерактивное меню ниже для быстрого доступа:</i>"
    )
    await message.answer(text, reply_markup=get_main_menu_keyboard())


@router.message(Command("profile", "me"))
async def profile_command(message: Message):
    if message.from_user is None:
        return

    user_id = message.from_user.id
    chat_id = message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        total_games = user.wins + user.losses
        winrate = (user.wins / total_games * 100) if total_games > 0 else 0.0
        rank = get_user_rank(user.balance)

        user_tag = f"@{message.from_user.username}" if message.from_user.username else message.from_user.full_name

        text = (
            f"👤 <b>ПРОФИЛЬ ИГРОКА</b>: {user_tag}\n"
            f"──────────────────────────────\n"
            f"💰 <b>Баланс:</b> <code>{user.balance:,} 💰</code>\n"
            f"🎖 <b>Ранг:</b> {rank}\n\n"
            f"📊 <b>Статистика игр:</b>\n"
            f"• Всего игр: <code>{total_games}</code>\n"
            f"• 🏆 Побед: <code>{user.wins}</code> | ❌ Поражений: <code>{user.losses}</code>\n"
            f"• 📈 Всего выиграно: <code>{user.total_earned:,} 💰</code>\n"
            f"• 🎯 Винрейт: <code>{winrate:.1f}%</code>\n\n"
            f"💬 <b>Слов в чате сегодня:</b> <code>{user.daily_words}</code>"
        )

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="🎁 Забрать бонус", callback_data="eco_bonus"),
                    InlineKeyboardButton(text="🎰 Играть", callback_data="eco_casino_menu"),
                ],
                [
                    InlineKeyboardButton(text="⚔️ Дуэль", callback_data="eco_duel_menu"),
                    InlineKeyboardButton(text="🏆 Топ", callback_data="eco_top"),
                ],
                [
                    InlineKeyboardButton(text="🔄 Обновить профиль", callback_data="eco_profile"),
                ],
            ]
        )

        await message.answer(text, reply_markup=keyboard)


@router.callback_query(F.data == "eco_profile")
async def profile_callback(callback: CallbackQuery):
    if callback.message is None or callback.from_user is None:
        return

    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        total_games = user.wins + user.losses
        winrate = (user.wins / total_games * 100) if total_games > 0 else 0.0
        rank = get_user_rank(user.balance)

        user_tag = f"@{callback.from_user.username}" if callback.from_user.username else callback.from_user.full_name

        text = (
            f"👤 <b>ПРОФИЛЬ ИГРОКА</b>: {user_tag}\n"
            f"──────────────────────────────\n"
            f"💰 <b>Баланс:</b> <code>{user.balance:,} 💰</code>\n"
            f"🎖 <b>Ранг:</b> {rank}\n\n"
            f"📊 <b>Статистика игр:</b>\n"
            f"• Всего игр: <code>{total_games}</code>\n"
            f"• 🏆 Побед: <code>{user.wins}</code> | ❌ Поражений: <code>{user.losses}</code>\n"
            f"• 📈 Всего выиграно: <code>{user.total_earned:,} 💰</code>\n"
            f"• 🎯 Винрейт: <code>{winrate:.1f}%</code>\n\n"
            f"💬 <b>Слов в чате сегодня:</b> <code>{user.daily_words}</code>"
        )

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="🎁 Забрать бонус", callback_data="eco_bonus"),
                    InlineKeyboardButton(text="🎰 Играть", callback_data="eco_casino_menu"),
                ],
                [
                    InlineKeyboardButton(text="⚔️ Дуэль", callback_data="eco_duel_menu"),
                    InlineKeyboardButton(text="🏆 Топ", callback_data="eco_top"),
                ],
                [
                    InlineKeyboardButton(text="🔄 Обновить профиль", callback_data="eco_profile"),
                ],
            ]
        )

        try:
            await callback.message.edit_text(text, reply_markup=keyboard)
        except Exception:
            pass

        await callback.answer("Профиль обновлен!")


@router.message(Command("bonus"))
async def bonus_command(message: Message):
    if message.from_user is None:
        return

    async with db.session_factory() as session:
        success, amount, msg = await claim_daily_bonus(session, message.from_user.id, message.chat.id)
        await message.answer(msg)


@router.callback_query(F.data == "eco_bonus")
async def bonus_callback(callback: CallbackQuery):
    if callback.message is None or callback.from_user is None:
        return

    async with db.session_factory() as session:
        success, amount, msg = await claim_daily_bonus(session, callback.from_user.id, callback.message.chat.id)
        await callback.answer(f"{'✅' if success else '⏳'} {msg.replace('<b>', '').replace('</b>', '')}", show_alert=True)
        if success:
            # Refresh profile if possible
            try:
                await profile_callback(callback)
            except Exception:
                pass


@router.message(Command("top"))
async def top_command(message: Message):
    async with db.session_factory() as session:
        users = await get_top_users(session, chat_id=message.chat.id, limit=10)

        lines = ["🏆 <b>ТОП 10 БОГАЧЕЙ ЧАТА</b>", "──────────────────────────────"]
        medals = ["🥇", "🥈", "🥉"]

        if not users:
            lines.append("<i>Пока здесь пусто... Будьте первым!</i>")
        else:
            for idx, user in enumerate(users, start=1):
                icon = medals[idx - 1] if idx <= 3 else f"{idx}."
                lines.append(f"{icon} ID <code>{user.user_id}</code> — <b>{user.balance:,} 💰</b>")

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="👤 Мой профиль", callback_data="eco_profile"),
                    InlineKeyboardButton(text="🔄 Обновить", callback_data="eco_top"),
                ]
            ]
        )

        await message.answer("\n".join(lines), reply_markup=keyboard)


@router.callback_query(F.data == "eco_top")
async def top_callback(callback: CallbackQuery):
    if callback.message is None:
        return

    async with db.session_factory() as session:
        users = await get_top_users(session, chat_id=callback.message.chat.id, limit=10)

        lines = ["🏆 <b>ТОП 10 БОГАЧЕЙ ЧАТА</b>", "──────────────────────────────"]
        medals = ["🥇", "🥈", "🥉"]

        if not users:
            lines.append("<i>Пока здесь пусто... Будьте первым!</i>")
        else:
            for idx, user in enumerate(users, start=1):
                icon = medals[idx - 1] if idx <= 3 else f"{idx}."
                lines.append(f"{icon} ID <code>{user.user_id}</code> — <b>{user.balance:,} 💰</b>")

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="👤 Мой профиль", callback_data="eco_profile"),
                    InlineKeyboardButton(text="🔄 Обновить", callback_data="eco_top"),
                ]
            ]
        )

        try:
            await callback.message.edit_text("\n".join(lines), reply_markup=keyboard)
        except Exception:
            pass

        await callback.answer("Топ игроков обновлен!")


def _parse_amount(value: str) -> Optional[int]:
    if value is None or not value.isdigit():
        return None
    amount = int(value)
    return amount if amount > 0 else None


@router.message(Command("give"))
async def give_command(message: Message):
    if message.from_user is None:
        return

    text = message.text or ""
    args = text.split()[1:]
    sender_id = message.from_user.id
    chat_id = message.chat.id

    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.answer(
            "💡 <b>Для перевода:</b>\n"
            "Ответьте на сообщение получателя и введите команду: <code>/give 100</code>"
        )
        return

    recipient_id = message.reply_to_message.from_user.id
    amount = _parse_amount(args[0]) if len(args) >= 1 else None

    if recipient_id == sender_id:
        await message.answer("❌ Вы не можете переводить монеты самому себе.")
        return

    if amount is None:
        await message.answer("❌ Сумма должна быть целым положительным числом (например: <code>/give 500</code>).")
        return

    async with db.session_factory() as session:
        sender = await get_or_create_user(session, sender_id, chat_id)
        recipient = await get_or_create_user(session, recipient_id, chat_id)

        if sender.balance < amount:
            await message.answer(
                f"❌ У вас недостаточно монет!\nВаш баланс: <code>{sender.balance:,} 💰</code>"
            )
            return

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"✅ Принять перевод ({amount:,} 💰)",
                        callback_data=f"give_accept:{sender_id}:{recipient_id}:{amount}",
                    )
                ]
            ]
        )

        recipient_username = (
            f"@{message.reply_to_message.from_user.username}"
            if message.reply_to_message.from_user.username
            else message.reply_to_message.from_user.full_name
        )
        sender_username = (
            f"@{message.from_user.username}"
            if message.from_user.username
            else message.from_user.full_name
        )

        await message.answer(
            f"💸 <b>ПЕРЕВОД МОНЕТ</b>\n"
            f"──────────────────────────────\n"
            f"<b>От кого:</b> {sender_username}\n"
            f"<b>Кому:</b> {recipient_username}\n"
            f"<b>Сумма:</b> <code>{amount:,} 💰</code>\n\n"
            f"👇 <i>Получатель должен нажать кнопку ниже:</i>",
            reply_markup=keyboard,
        )


@router.callback_query(F.data.startswith("give_accept:"))
async def give_accept(callback: CallbackQuery):
    if callback.message is None or callback.from_user is None:
        return

    data = callback.data.split(":")
    if len(data) != 4:
        return

    _, sender_id_raw, recipient_id_raw, amount_raw = data
    sender_id = int(sender_id_raw)
    recipient_id = int(recipient_id_raw)
    amount = int(amount_raw)

    if callback.from_user.id != recipient_id:
        await callback.answer("⛔ Этот перевод предназначен не для вас!", show_alert=True)
        return

    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        sender = await session.get(User, (sender_id, chat_id))
        recipient = await session.get(User, (recipient_id, chat_id))

        if sender is None or recipient is None:
            await callback.answer("❌ Ошибка: участники перевода не найдены.", show_alert=True)
            return

        if sender.balance < amount:
            await callback.answer("❌ У отправителя недостаточно монет на балансе.", show_alert=True)
            return

        sender.balance -= amount
        recipient.balance += amount
        await session.commit()

    recipient_tag = f"@{callback.from_user.username}" if callback.from_user.username else callback.from_user.full_name
    await callback.message.edit_text(
        f"✅ <b>ПЕРЕВОД УСПЕШНО ВЫПОЛНЕН!</b>\n"
        f"──────────────────────────────\n"
        f"<b>Получатель:</b> {recipient_tag}\n"
        f"<b>Зачислено:</b> <code>+{amount:,} 💰</code>",
        reply_markup=None,
    )
    await callback.answer("Перевод получен!")
