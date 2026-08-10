from aiogram.fsm.state import State, StatesGroup


class CasinoStates(StatesGroup):
    waiting_for_game = State()
    waiting_for_outcome = State()
    waiting_for_bet = State()
