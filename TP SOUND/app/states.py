from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    waiting_broadcast = State()
    confirm_broadcast = State()
    waiting_channel = State()
    waiting_user_query = State()
    waiting_direct_message = State()


class ProfileStates(StatesGroup):
    birth_date = State()
    gender = State()
    phone = State()

