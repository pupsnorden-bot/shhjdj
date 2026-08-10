import asyncio
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database.db import db
from database.models import User
from database.user_service import get_or_create_user, record_game_result
from states.casino import CasinoStates
from utils.casino_logic import GAMES_INFO, check_win

router = Router()


def get_games_menu_keyboard(user_id: int) -> InlineKeyboardMarkup:
    keyboard = []
    games = [
        ("🎲 Кости", "🎲"),
        ("🎯 Дартс", "🎯"),
        ("🎰 Слот-машина", "🎰"),
        ("🏀 Баскетбол", "🏀"),
        ("⚽ Футбол", "⚽"),
        ("🎳 Боулинг", "🎳"),
    ]

    for i in range(0, len(games), 2):
        row = []
        for name, emoji in games[i : i + 2]:
            row.append(
                InlineKeyboardButton(text=name, callback_data=f"casino_select_game:{emoji}:{user_id}")
            )
        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton(text="👤 Профиль", callback_data="eco_profile"),
        InlineKeyboardButton(text="❌ Закрыть", callback_data=f"casino_cancel:{user_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_outcomes_keyboard(emoji: str, user_id: int) -> InlineKeyboardMarkup:
    game_info = GAMES_INFO.get(emoji, {})
    outcomes = game_info.get("outcomes", {})

    buttons = []
    for outcome, data in outcomes.items():
        mult = data["mult"]
        btn_text = f"{outcome} (x{mult})"
        buttons.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=f"casino_select_outcome:{emoji}:{outcome}:{user_id}",
            )
        )

    # Group buttons 2 per row
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([
        InlineKeyboardButton(text="⬅️ Выбор игры", callback_data=f"casino_back_to_games:{user_id}"),
        InlineKeyboardButton(text="❌ Отмена", callback_data=f"casino_cancel:{user_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_bet_keyboard(user_id: int, user_balance: int) -> InlineKeyboardMarkup:
    half_bal = max(1, user_balance // 2)
    all_in = max(1, user_balance)

    keyboard = [
        [
            InlineKeyboardButton(text="100 💰", callback_data=f"casino_quick_bet:100:{user_id}"),
            InlineKeyboardButton(text="500 💰", callback_data=f"casino_quick_bet:500:{user_id}"),
            InlineKeyboardButton(text="1,000 💰", callback_data=f"casino_quick_bet:1000:{user_id}"),
        ],
        [
            InlineKeyboardButton(text="5,000 💰", callback_data=f"casino_quick_bet:5000:{user_id}"),
            InlineKeyboardButton(text=f"50% ({half_bal:,})", callback_data=f"casino_quick_bet:{half_bal}:{user_id}"),
            InlineKeyboardButton(text=f"ALL-IN 🔥 ({all_in:,})", callback_data=f"casino_quick_bet:{all_in}:{user_id}"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад к исходам", callback_data=f"casino_back_to_outcomes:{user_id}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"casino_cancel:{user_id}"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@router.message(Command("casino", "dice", "slots", "roulette", "bowling", "darts"))
async def casino_start(message: Message, state: FSMContext):
    if message.from_user is None:
        return

    await state.clear()
    user_id = message.from_user.id
    chat_id = message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        balance = user.balance

    text = (
        f"🎰 <b>ИГРОВОЙ ЗАЛ КАЗИНО</b>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите интересующую игру из списка:</i>"
    )

    msg = await message.answer(text, reply_markup=get_games_menu_keyboard(user_id))
    await state.set_state(CasinoStates.waiting_for_game)
    await state.update_data(menu_message_id=msg.message_id)


@router.callback_query(F.data == "eco_casino_menu")
async def casino_menu_callback(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    await state.clear()
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        balance = user.balance

    text = (
        f"🎰 <b>ИГРОВОЙ ЗАЛ КАЗИНО</b>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите интересующую игру из списка:</i>"
    )

    try:
        await callback.message.edit_text(text, reply_markup=get_games_menu_keyboard(user_id))
    except Exception:
        pass

    await state.set_state(CasinoStates.waiting_for_game)
    await state.update_data(menu_message_id=callback.message.message_id)
    await callback.answer()


@router.callback_query(F.data.startswith("casino_select_game:"))
@router.callback_query(F.data.startswith("casino_back_to_outcomes:"))
async def casino_select_game(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    creator_id = int(parts[-1])

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша меню-сессия! Запустите /casino", show_alert=True)
        return

    if callback.data.startswith("casino_back_to_outcomes:"):
        data = await state.get_data()
        emoji = data.get("game", "🎲")
    else:
        emoji = parts[1]

    game_info = GAMES_INFO.get(emoji, {})
    game_name = game_info.get("name", emoji)
    game_desc = game_info.get("description", "")

    async with db.session_factory() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.message.chat.id)
        balance = user.balance

    text = (
        f"{emoji} <b>ИГРА: {game_name.upper()}</b>\n"
        f"<i>{game_desc}</i>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите предполагаемый исход:</i>"
    )

    await state.update_data(game=emoji, creator_id=creator_id)
    await state.set_state(CasinoStates.waiting_for_outcome)

    try:
        await callback.message.edit_text(text, reply_markup=get_outcomes_keyboard(emoji, creator_id))
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("casino_back_to_games:"))
async def casino_back_to_games(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    creator_id = int(callback.data.split(":")[-1])
    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия! Запустите /casino", show_alert=True)
        return

    return await casino_menu_callback(callback, state)


@router.callback_query(F.data.startswith("casino_cancel:"))
async def casino_cancel(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    creator_id = int(callback.data.split(":")[-1])
    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия!", show_alert=True)
        return

    await state.clear()
    try:
        await callback.message.edit_text("❌ Игра отменена.", reply_markup=None)
    except Exception:
        pass
    await callback.answer("Игра отменена.")


@router.callback_query(F.data.startswith("casino_select_outcome:"))
async def casino_select_outcome(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    if len(parts) != 4:
        return

    _, emoji, outcome, creator_id_raw = parts
    creator_id = int(creator_id_raw)

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия! Запустите /casino", show_alert=True)
        return

    game_info = GAMES_INFO.get(emoji, {})
    outcome_info = game_info.get("outcomes", {}).get(outcome, {})
    mult = outcome_info.get("mult", 1.0)
    outcome_desc = outcome_info.get("desc", "")

    async with db.session_factory() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.message.chat.id)
        balance = user.balance

    text = (
        f"{emoji} <b>СТАВКА В ИГРЕ {game_info.get('name', '').upper()}</b>\n"
        f"──────────────────────────────\n"
        f"🎯 <b>Выбранный исход:</b> {outcome}\n"
        f"📈 <b>Коэффициент:</b> <code>x{mult}</code>\n"
        f"💡 <i>{outcome_desc}</i>\n\n"
        f"💰 <b>Ваш баланс:</b> <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите быструю ставку на кнопках или введите сумму сообщением:</i>"
    )

    await state.update_data(
        game=emoji,
        outcome=outcome,
        mult=mult,
        creator_id=creator_id,
        menu_message_id=callback.message.message_id,
    )
    await state.set_state(CasinoStates.waiting_for_bet)

    try:
        await callback.message.edit_text(text, reply_markup=get_bet_keyboard(creator_id, balance))
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("casino_quick_bet:"))
async def casino_quick_bet(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    if len(parts) != 3:
        return

    amount = int(parts[1])
    creator_id = int(parts[2])

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия!", show_alert=True)
        return

    await process_casino_bet(
        message=callback.message,
        user_id=callback.from_user.id,
        chat_id=callback.message.chat.id,
        amount=amount,
        state=state,
        is_callback=True,
        callback=callback,
    )


@router.message(CasinoStates.waiting_for_bet)
async def casino_message_bet(message: Message, state: FSMContext):
    if message.from_user is None:
        return

    user_text = (message.text or "").strip()
    user_id = message.from_user.id
    chat_id = message.chat.id

    data = await state.get_data()
    creator_id = data.get("creator_id")

    if creator_id and user_id != creator_id:
        return

    try:
        amount = int(user_text)
    except ValueError:
        err = await message.answer("⚠️ Сумма ставки должна быть целым числом.")
        await asyncio.sleep(2.5)
        try:
            await err.delete()
            await message.delete()
        except Exception:
            pass
        return

    if amount <= 0:
        err = await message.answer("⚠️ Сумма ставки должна быть больше 0.")
        await asyncio.sleep(2.5)
        try:
            await err.delete()
            await message.delete()
        except Exception:
            pass
        return

    await process_casino_bet(
        message=message,
        user_id=user_id,
        chat_id=chat_id,
        amount=amount,
        state=state,
        is_callback=False,
    )


async def process_casino_bet(
    message: Message,
    user_id: int,
    chat_id: int,
    amount: int,
    state: FSMContext,
    is_callback: bool = False,
    callback: Optional[CallbackQuery] = None,
):
    data = await state.get_data()
    emoji = data.get("game")
    outcome = data.get("outcome")
    mult = data.get("mult", 1.0)
    menu_message_id = data.get("menu_message_id")

    if not emoji or not outcome:
        if callback:
            await callback.answer("Сессия устарела. Запустите /casino заново.", show_alert=True)
        else:
            await message.answer("⚠️ Сессия игры сброшена. Запустите /casino снова.")
        await state.clear()
        return

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)

        if user.balance < amount:
            err_text = f"❌ Недостаточно монет!\nВаш баланс: {user.balance:,} 💰"
            if callback:
                await callback.answer(err_text, show_alert=True)
            else:
                err = await message.answer(err_text)
                await asyncio.sleep(2.5)
                try:
                    await err.delete()
                    await message.delete()
                except Exception:
                    pass
            return

        user.balance -= amount
        await session.commit()

    if is_callback and callback:
        await callback.answer("Ставка принята! Крутим...")
        try:
            await callback.message.delete()
        except Exception:
            pass
    else:
        try:
            await message.delete()
        except Exception:
            pass
        if menu_message_id:
            try:
                await message.bot.delete_message(chat_id=chat_id, message_id=menu_message_id)
            except Exception:
                pass

    await state.clear()

    bot = message.bot
    dice_msg = await bot.send_dice(chat_id=chat_id, emoji=emoji)
    await asyncio.sleep(3.5)

    value = getattr(dice_msg, "dice", None)
    dice_value = value.value if value is not None else 1

    is_win, multiplier = check_win(emoji, outcome, dice_value)
    payout = int(amount * multiplier) if is_win else 0

    async with db.session_factory() as session:
        await record_game_result(
            session=session,
            user_id=user_id,
            chat_id=chat_id,
            is_win=is_win,
            win_amount=payout - amount if is_win else 0,
        )
        if is_win:
            user = await session.get(User, (user_id, chat_id))
            if user:
                user.balance += payout
                await session.commit()
                new_balance = user.balance
        else:
            user = await session.get(User, (user_id, chat_id))
            new_balance = user.balance if user else 0

    game_info = GAMES_INFO.get(emoji, {})
    game_name = game_info.get("name", emoji)

    if is_win:
        res_header = f"🎉 <b>ПОБЕДА! +{payout - amount:,} 💰</b>"
        res_status = f"✅ Вы выиграли: <code>{payout:,} 💰</code> (Коэф. x{multiplier})"
    else:
        res_header = f"💥 <b>ПРОИГРЫШ -{amount:,} 💰</b>"
        res_status = f"❌ Вы потеряли ставку: <code>{amount:,} 💰</code>"

    res_text = (
        f"{res_header}\n"
        f"──────────────────────────────\n"
        f"🎮 <b>Игра:</b> {game_name} {emoji}\n"
        f"🎯 <b>Ваш исход:</b> {outcome}\n"
        f"🎲 <b>Результат:</b> <code>{dice_value}</code>\n\n"
        f"{res_status}\n"
        f"💰 <b>Текущий баланс:</b> <code>{new_balance:,} 💰</code>"
    )

    replay_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Играть еще", callback_data="eco_casino_menu"),
                InlineKeyboardButton(text="👤 Профиль", callback_data="eco_profile"),
            ]
        ]
    )

    await bot.send_message(chat_id=chat_id, text=res_text, reply_markup=replay_keyboard)
