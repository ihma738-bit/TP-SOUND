from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    waiting_broadcast = State()
    confirm_broadcast = State()
    waiting_channel = State()
    waiting_gate_input = State()
    waiting_cookies = State()


class ProfileStates(StatesGroup):
    birth_date = State()
    gender = State()
    phone = State()

