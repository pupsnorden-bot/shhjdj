import asyncio
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database.db import db
from database.models import Duel, User
from database.user_service import get_or_create_user, record_game_result
from states.duel import DuelStates
from utils.casino_logic import GAMES_INFO, check_win

router = Router()


def _username(user_id: int, username: Optional[str], full_name: Optional[str] = None) -> str:
    if username:
        return f"@{username}"
    if full_name:
        return full_name
    return f"Игрок {user_id}"


def get_duel_games_keyboard(user_id: int) -> InlineKeyboardMarkup:
    games = [
        ("🎲 Кости", "🎲"),
        ("🎯 Дартс", "🎯"),
        ("🏀 Баскетбол", "🏀"),
        ("⚽ Футбол", "⚽"),
        ("🎳 Боулинг", "🎳"),
    ]
    keyboard = []
    for i in range(0, len(games), 2):
        row = []
        for name, emoji in games[i : i + 2]:
            row.append(
                InlineKeyboardButton(text=name, callback_data=f"duel_select_game:{emoji}:{user_id}")
            )
        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton(text="👤 Профиль", callback_data="eco_profile"),
        InlineKeyboardButton(text="❌ Отмена", callback_data=f"duel_cancel_creation:{user_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_creator_outcomes_keyboard(game_type: str, user_id: int) -> InlineKeyboardMarkup:
    game_info = GAMES_INFO.get(game_type, {})
    outcomes = game_info.get("outcomes", {})

    buttons = []
    for outcome, data in outcomes.items():
        mult = data["mult"]
        btn_text = f"{outcome} (x{mult})"
        buttons.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=f"duel_select_creator_outcome:{game_type}:{outcome}:{user_id}",
            )
        )

    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([
        InlineKeyboardButton(text="⬅️ Другая игра", callback_data=f"duel_back_to_games:{user_id}"),
        InlineKeyboardButton(text="❌ Отмена", callback_data=f"duel_cancel_creation:{user_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_opponent_outcomes_keyboard(game_type: str, duel_id: int) -> InlineKeyboardMarkup:
    game_info = GAMES_INFO.get(game_type, {})
    outcomes = game_info.get("outcomes", {})

    buttons = []
    for outcome, data in outcomes.items():
        btn_text = f"{outcome} (x{data['mult']})"
        buttons.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=f"duel_select_opponent_outcome:{duel_id}:{outcome}",
            )
        )

    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_duel_bet_keyboard(user_id: int, balance: int) -> InlineKeyboardMarkup:
    half_bal = max(1, balance // 2)
    all_in = max(1, balance)

    keyboard = [
        [
            InlineKeyboardButton(text="100 💰", callback_data=f"duel_quick_bet:100:{user_id}"),
            InlineKeyboardButton(text="500 💰", callback_data=f"duel_quick_bet:500:{user_id}"),
            InlineKeyboardButton(text="1,000 💰", callback_data=f"duel_quick_bet:1000:{user_id}"),
        ],
        [
            InlineKeyboardButton(text="5,000 💰", callback_data=f"duel_quick_bet:5000:{user_id}"),
            InlineKeyboardButton(text=f"50% ({half_bal:,})", callback_data=f"duel_quick_bet:{half_bal}:{user_id}"),
            InlineKeyboardButton(text=f"ALL-IN 🔥 ({all_in:,})", callback_data=f"duel_quick_bet:{all_in}:{user_id}"),
        ],
        [
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"duel_cancel_creation:{user_id}"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@router.message(Command("duel"))
async def duel_start(message: Message, state: FSMContext):
    if message.from_user is None:
        return

    await state.clear()
    user_id = message.from_user.id
    chat_id = message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        balance = user.balance

    args = (message.text or "").split()[1:]
    initial_bet = None
    if args and args[0].isdigit():
        parsed = int(args[0])
        if parsed > 0:
            initial_bet = parsed

    text = (
        f"⚔️ <b>СОЗДАНИЕ PVP ДУЭЛИ</b>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите дисциплину для дуэли:</i>"
    )

    msg = await message.answer(text, reply_markup=get_duel_games_keyboard(user_id))
    await state.set_state(DuelStates.waiting_for_game)
    await state.update_data(
        creator_id=user_id,
        initial_bet=initial_bet,
        menu_message_id=msg.message_id,
    )


@router.callback_query(F.data == "eco_duel_menu")
async def duel_menu_callback(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    await state.clear()
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        user = await get_or_create_user(session, user_id, chat_id)
        balance = user.balance

    text = (
        f"⚔️ <b>СОЗДАНИЕ PVP ДУЭЛИ</b>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите дисциплину для дуэли:</i>"
    )

    try:
        await callback.message.edit_text(text, reply_markup=get_duel_games_keyboard(user_id))
    except Exception:
        pass

    await state.set_state(DuelStates.waiting_for_game)
    await state.update_data(creator_id=user_id, menu_message_id=callback.message.message_id)
    await callback.answer()


@router.callback_query(F.data.startswith("duel_select_game:"))
async def duel_select_game(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    emoji = parts[1]
    creator_id = int(parts[2])

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия! Запустите /duel", show_alert=True)
        return

    game_info = GAMES_INFO.get(emoji, {})

    async with db.session_factory() as session:
        user = await get_or_create_user(session, creator_id, callback.message.chat.id)
        balance = user.balance

    text = (
        f"⚔️ <b>ДУЭЛЬ: {game_info.get('name', '').upper()} {emoji}</b>\n"
        f"──────────────────────────────\n"
        f"💰 Ваш баланс: <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите ваш прогноз для дуэли:</i>"
    )

    await state.update_data(game_type=emoji, creator_id=creator_id)
    await state.set_state(DuelStates.waiting_for_creator_outcome)

    try:
        await callback.message.edit_text(text, reply_markup=get_creator_outcomes_keyboard(emoji, creator_id))
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("duel_back_to_games:"))
async def duel_back_to_games(callback: CallbackQuery, state: FSMContext):
    return await duel_menu_callback(callback, state)


@router.callback_query(F.data.startswith("duel_cancel_creation:"))
async def duel_cancel_creation(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    creator_id = int(callback.data.split(":")[-1])
    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия!", show_alert=True)
        return

    await state.clear()
    try:
        await callback.message.edit_text("❌ Создание дуэли отменено.", reply_markup=None)
    except Exception:
        pass
    await callback.answer("Отменено.")


@router.callback_query(F.data.startswith("duel_select_creator_outcome:"))
async def duel_select_creator_outcome(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    if len(parts) != 4:
        return

    _, game_type, outcome, creator_id_raw = parts
    creator_id = int(creator_id_raw)

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия! Запустите /duel", show_alert=True)
        return

    data = await state.get_data()
    initial_bet = data.get("initial_bet")

    async with db.session_factory() as session:
        user = await get_or_create_user(session, creator_id, callback.message.chat.id)
        balance = user.balance

    await state.update_data(game_type=game_type, creator_outcome=outcome, creator_id=creator_id)

    if initial_bet and initial_bet <= balance:
        await create_and_publish_duel(
            message=callback.message,
            creator_id=creator_id,
            chat_id=callback.message.chat.id,
            game_type=game_type,
            creator_outcome=outcome,
            bet=initial_bet,
            username=callback.from_user.username,
            full_name=callback.from_user.full_name,
            state=state,
            is_callback=True,
            callback=callback,
        )
        return

    text = (
        f"⚔️ <b>СТАВКА В ДУЭЛИ ({GAMES_INFO.get(game_type, {}).get('name', '')})</b>\n"
        f"──────────────────────────────\n"
        f"🎯 <b>Ваш прогноз:</b> {outcome}\n"
        f"💰 <b>Ваш баланс:</b> <code>{balance:,} 💰</code>\n\n"
        f"👇 <i>Выберите ставку на дуэль или введите её числом в чат:</i>"
    )

    await state.set_state(DuelStates.waiting_for_bet)

    try:
        await callback.message.edit_text(text, reply_markup=get_duel_bet_keyboard(creator_id, balance))
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("duel_quick_bet:"))
async def duel_quick_bet(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    if len(parts) != 3:
        return

    bet = int(parts[1])
    creator_id = int(parts[2])

    if callback.from_user.id != creator_id:
        await callback.answer("⛔ Это не ваша сессия!", show_alert=True)
        return

    data = await state.get_data()
    game_type = data.get("game_type")
    creator_outcome = data.get("creator_outcome")

    if not game_type or not creator_outcome:
        await callback.answer("Сессия устарела. Создайте дуэль заново через /duel", show_alert=True)
        await state.clear()
        return

    await create_and_publish_duel(
        message=callback.message,
        creator_id=creator_id,
        chat_id=callback.message.chat.id,
        game_type=game_type,
        creator_outcome=creator_outcome,
        bet=bet,
        username=callback.from_user.username,
        full_name=callback.from_user.full_name,
        state=state,
        is_callback=True,
        callback=callback,
    )


@router.message(DuelStates.waiting_for_bet)
async def duel_message_bet(message: Message, state: FSMContext):
    if message.from_user is None:
        return

    user_text = (message.text or "").strip()
    user_id = message.from_user.id
    chat_id = message.chat.id

    data = await state.get_data()
    creator_id = data.get("creator_id")
    game_type = data.get("game_type")
    creator_outcome = data.get("creator_outcome")

    if creator_id and user_id != creator_id:
        return

    try:
        bet = int(user_text)
    except ValueError:
        err = await message.answer("⚠️ Сумма ставки должна быть целым числом.")
        await asyncio.sleep(2.5)
        try:
            await err.delete()
            await message.delete()
        except Exception:
            pass
        return

    if bet <= 0:
        err = await message.answer("⚠️ Сумма ставки должна быть больше 0.")
        await asyncio.sleep(2.5)
        try:
            await err.delete()
            await message.delete()
        except Exception:
            pass
        return

    if not game_type or not creator_outcome:
        await message.answer("⚠️ Сессия устарела. Запустите /duel снова.")
        await state.clear()
        return

    await create_and_publish_duel(
        message=message,
        creator_id=user_id,
        chat_id=chat_id,
        game_type=game_type,
        creator_outcome=creator_outcome,
        bet=bet,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        state=state,
        is_callback=False,
    )


async def create_and_publish_duel(
    message: Message,
    creator_id: int,
    chat_id: int,
    game_type: str,
    creator_outcome: str,
    bet: int,
    username: Optional[str],
    full_name: Optional[str],
    state: FSMContext,
    is_callback: bool = False,
    callback: Optional[CallbackQuery] = None,
):
    async with db.session_factory() as session:
        creator = await get_or_create_user(session, creator_id, chat_id)

        if creator.balance < bet:
            err_msg = f"❌ Недостаточно монет для создания дуэли!\nВаш баланс: {creator.balance:,} 💰"
            if callback:
                await callback.answer(err_msg, show_alert=True)
            else:
                err = await message.answer(err_msg)
                await asyncio.sleep(2.5)
                try:
                    await err.delete()
                    await message.delete()
                except Exception:
                    pass
            return

        creator.balance -= bet
        duel = Duel(
            chat_id=chat_id,
            creator_id=creator_id,
            creator_username=username,
            creator_outcome=creator_outcome,
            bet=bet,
            game_type=game_type,
            status="WAITING",
        )
        session.add(duel)
        await session.commit()
        await session.refresh(duel)
        duel_id = duel.id

    if is_callback and callback:
        try:
            await callback.message.delete()
        except Exception:
            pass
    else:
        try:
            await message.delete()
        except Exception:
            pass

    await state.clear()

    creator_tag = _username(creator_id, username, full_name)
    game_name = GAMES_INFO.get(game_type, {}).get("name", game_type)

    card_text = (
        f"⚔️ <b>ВЫЗОВ НА ДУЭЛЬ #{duel_id}</b>\n"
        f"──────────────────────────────\n"
        f"👑 <b>Создатель:</b> {creator_tag}\n"
        f"🎮 <b>Игра:</b> {game_name} {game_type}\n"
        f"🎯 <b>Прогноз создателя:</b> {creator_outcome}\n"
        f"💰 <b>Ставка:</b> <code>{bet:,} 💰</code>\n\n"
        f"⏳ <i>Ожидание второго игрока...</i>"
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"⚔️ Принять вызов ({bet:,} 💰)",
                    callback_data=f"duel_accept:{duel_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить дуэль",
                    callback_data=f"duel_cancel_by_creator:{duel_id}",
                )
            ],
        ]
    )

    bot = message.bot
    await bot.send_message(chat_id=chat_id, text=card_text, reply_markup=keyboard)


@router.callback_query(F.data.startswith("duel_cancel_by_creator:"))
async def duel_cancel_by_creator(callback: CallbackQuery):
    if callback.message is None or callback.from_user is None:
        return

    duel_id = int(callback.data.split(":")[-1])

    async with db.session_factory() as session:
        duel = await session.get(Duel, duel_id)
        if duel is None:
            await callback.answer("Дуэль не найдена.", show_alert=True)
            return

        if duel.creator_id != callback.from_user.id:
            await callback.answer("⛔ Отменить дуэль может только её создатель!", show_alert=True)
            return

        if duel.status != "WAITING":
            await callback.answer("Дуэль уже принята или завершена.", show_alert=True)
            return

        creator = await session.get(User, (duel.creator_id, duel.chat_id))
        if creator:
            creator.balance += duel.bet

        duel.status = "CANCELLED"
        await session.commit()

    try:
        await callback.message.edit_text(
            f"❌ <b>ДУЭЛЬ #{duel_id} ОТМЕНЕНА</b>\n"
            f"──────────────────────────────\n"
            f"Ставка <code>{duel.bet:,} 💰</code> возвращена создателю.",
            reply_markup=None,
        )
    except Exception:
        pass

    await callback.answer("Дуэль отменена, ставка возвращена!")


@router.callback_query(F.data.startswith("duel_accept:"))
async def duel_accept(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    duel_id = int(callback.data.split(":")[-1])
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        duel = await session.get(Duel, duel_id)
        if duel is None or duel.status != "WAITING":
            await callback.answer("⛔ Эта дуэль больше не доступна.", show_alert=True)
            return

        if user_id == duel.creator_id:
            await callback.answer("⛔ Нельзя принять собственный вызов!", show_alert=True)
            return

        opponent = await get_or_create_user(session, user_id, chat_id)
        if opponent.balance < duel.bet:
            await callback.answer(
                f"❌ У вас недостаточно монет!\nВаш баланс: {opponent.balance:,} 💰 (Нужно: {duel.bet:,} 💰)",
                show_alert=True,
            )
            return

        game_type = duel.game_type

    text = (
        f"⚔️ <b>ПРИНЯТИЕ ДУЭЛИ #{duel_id}</b>\n"
        f"──────────────────────────────\n"
        f"🎮 Игра: {game_type}\n"
        f"💰 Ставка: <code>{duel.bet:,} 💰</code>\n\n"
        f"👇 <i>Выберите ваш прогноз:</i>"
    )

    await state.update_data(duel_id=duel_id, opponent_id=user_id)
    await state.set_state(DuelStates.waiting_for_opponent_outcome)

    try:
        await callback.message.edit_text(text, reply_markup=get_opponent_outcomes_keyboard(game_type, duel_id))
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("duel_select_opponent_outcome:"))
async def duel_select_opponent_outcome(callback: CallbackQuery, state: FSMContext):
    if callback.message is None or callback.from_user is None:
        return

    parts = callback.data.split(":")
    if len(parts) != 3:
        return

    duel_id = int(parts[1])
    opponent_outcome = parts[2]
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    async with db.session_factory() as session:
        duel = await session.get(Duel, duel_id)
        if duel is None or duel.status != "WAITING":
            await callback.answer("⛔ Дуэль уже не активна.", show_alert=True)
            await state.clear()
            return

        if user_id == duel.creator_id:
            await callback.answer("⛔ Вы создатель этой дуэли!", show_alert=True)
            return

        opponent = await get_or_create_user(session, user_id, chat_id)
        if opponent.balance < duel.bet:
            await callback.answer("❌ У вас недостаточно монет.", show_alert=True)
            return

        # Deduct opponent's bet and set status ACTIVE
        opponent.balance -= duel.bet
        duel.opponent_id = user_id
        duel.opponent_username = callback.from_user.username
        duel.opponent_outcome = opponent_outcome
        duel.status = "ACTIVE"
        await session.commit()

        creator_id = duel.creator_id
        creator_username = duel.creator_username
        creator_outcome = duel.creator_outcome
        bet = duel.bet
        game_type = duel.game_type

    await state.clear()
    await callback.answer("Вызов принят! Игра начинается...")

    try:
        await callback.message.delete()
    except Exception:
        pass

    bot = callback.message.bot
    dice_msg = await bot.send_dice(chat_id=chat_id, emoji=game_type)
    await asyncio.sleep(3.5)

    value = getattr(dice_msg, "dice", None)
    dice_value = value.value if value is not None else 1

    creator_win, _ = check_win(game_type, creator_outcome, dice_value)
    opponent_win, _ = check_win(game_type, opponent_outcome, dice_value)

    async with db.session_factory() as session:
        creator = await get_or_create_user(session, creator_id, chat_id)
        opponent = await get_or_create_user(session, user_id, chat_id)
        duel_record = await session.get(Duel, duel_id)

        pot = bet * 2

        if creator_outcome == opponent_outcome:
            if creator_win and opponent_win:
                # Both won -> refund bets
                creator.balance += bet
                opponent.balance += bet
                outcome_summary = "🤝 <b>НИЧЬЯ!</b> Оба угадали исход. Ставки возвращены в полном объёме!"
            else:
                # Both lost -> 50% refund
                refund = int(bet * 0.5)
                creator.balance += refund
                opponent.balance += refund
                outcome_summary = f"🤝 <b>НИЧЬЯ!</b> Никто не угадал. Возвращено 50% ставки (<code>+{refund:,} 💰</code>)."
        else:
            if creator_win and not opponent_win:
                creator.balance += pot
                await record_game_result(session, creator_id, chat_id, is_win=True, win_amount=bet)
                await record_game_result(session, user_id, chat_id, is_win=False, win_amount=0)
                creator_tag = _username(creator_id, creator_username)
                outcome_summary = f"👑 <b>ПОБЕДИТЕЛЬ: {creator_tag}!</b> Выигрыш: <code>+{pot:,} 💰</code>"
            elif opponent_win and not creator_win:
                opponent.balance += pot
                await record_game_result(session, user_id, chat_id, is_win=True, win_amount=bet)
                await record_game_result(session, creator_id, chat_id, is_win=False, win_amount=0)
                opponent_tag = _username(user_id, callback.from_user.username, callback.from_user.full_name)
                outcome_summary = f"👑 <b>ПОБЕДИТЕЛЬ: {opponent_tag}!</b> Выигрыш: <code>+{pot:,} 💰</code>"
            else:
                outcome_summary = "💀 <b>НИКТО НЕ УГАДАЛ!</b> Банк остаётся у казино."
                await record_game_result(session, creator_id, chat_id, is_win=False, win_amount=0)
                await record_game_result(session, user_id, chat_id, is_win=False, win_amount=0)

        if duel_record:
            duel_record.status = "FINISHED"
        await session.commit()

    creator_tag = _username(creator_id, creator_username)
    opponent_tag = _username(user_id, callback.from_user.username, callback.from_user.full_name)
    game_name = GAMES_INFO.get(game_type, {}).get("name", game_type)

    final_text = (
        f"⚔️ <b>ИТОГ ДУЭЛИ #{duel_id}</b>\n"
        f"──────────────────────────────\n"
        f"👑 <b>Создатель:</b> {creator_tag} (Прогноз: <i>{creator_outcome}</i>)\n"
        f"⚔️ <b>Соперник:</b> {opponent_tag} (Прогноз: <i>{opponent_outcome}</i>)\n"
        f"🎮 <b>Дисциплина:</b> {game_name} {game_type}\n"
        f"🎲 <b>Результат броска:</b> <code>{dice_value}</code>\n"
        f"💰 <b>Общий банк:</b> <code>{pot:,} 💰</code>\n\n"
        f"{outcome_summary}"
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⚔️ Создать новую дуэль", callback_data="eco_duel_menu"),
                InlineKeyboardButton(text="👤 Профиль", callback_data="eco_profile"),
            ]
        ]
    )

    await bot.send_message(chat_id=chat_id, text=final_text, reply_markup=keyboard)
