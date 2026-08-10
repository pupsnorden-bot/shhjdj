from datetime import datetime, timedelta
import random
from typing import Optional, List, Tuple
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User


async def get_or_create_user(session: AsyncSession, user_id: int, chat_id: int) -> User:
    user = await session.get(User, (user_id, chat_id))
    if user is None:
        user = User(
            user_id=user_id,
            chat_id=chat_id,
            balance=500,
            daily_words=0,
            wins=0,
            losses=0,
            total_earned=0,
            registered_at=datetime.utcnow(),
        )
        session.add(user)
        await session.flush()
    return user


async def claim_daily_bonus(session: AsyncSession, user_id: int, chat_id: int) -> Tuple[bool, int, str]:
    user = await get_or_create_user(session, user_id, chat_id)
    now = datetime.utcnow()

    if user.last_bonus_claim is not None:
        time_since_claim = now - user.last_bonus_claim
        if time_since_claim < timedelta(hours=24):
            remaining = timedelta(hours=24) - time_since_claim
            hours, remainder = divmod(int(remaining.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            time_str = f"{hours}ч {minutes}м {seconds}с"
            return False, 0, f"⏳ Вы уже забирали бонус! Следующий будет доступен через: <b>{time_str}</b>"

    bonus_amount = random.randint(250, 750)
    user.balance += bonus_amount
    user.last_bonus_claim = now
    await session.commit()

    return True, bonus_amount, f"🎉 Вы получили ежедневный бонус: <b>+{bonus_amount} 💰</b>!"


async def record_game_result(
    session: AsyncSession, user_id: int, chat_id: int, is_win: bool, win_amount: int
) -> None:
    user = await get_or_create_user(session, user_id, chat_id)
    if is_win:
        user.wins += 1
        user.total_earned += win_amount
    else:
        user.losses += 1
    await session.commit()


async def get_top_users(session: AsyncSession, chat_id: Optional[int] = None, limit: int = 10) -> List[User]:
    stmt = select(User)
    if chat_id is not None:
        stmt = stmt.where(User.chat_id == chat_id)
    stmt = stmt.order_by(desc(User.balance)).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())
