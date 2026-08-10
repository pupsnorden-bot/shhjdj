from aiogram.fsm.state import State, StatesGroup


class DuelStates(StatesGroup):
    waiting_for_game = State()
    waiting_for_creator_outcome = State()
    waiting_for_bet = State()
    waiting_for_opponent_outcome = State()
