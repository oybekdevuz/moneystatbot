"""Bot oqimi: kategoriya tanlash → (qarz bo'lsa) ism so'rash → saqlash.

Telegram chaqiruvlari soxta obyektlar bilan almashtiriladi; baza — testning
o'z SQLite sessiyasi.
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from app.handlers import debt as debt_handlers
from app.handlers import manage as manage_handlers
from app.handlers import pending as pending_handlers
from app.services import expense as svc
from app.states import debt as debt_states
from app.states.debt import DebtFlow
from tests.conftest import OWNER_ID


class FakeCallback:
    def __init__(self, data: str):
        self.data = data
        self.answer = AsyncMock()
        self.message = SimpleNamespace(edit_text=AsyncMock(), answer=AsyncMock())


class FakeMessage:
    def __init__(self, text: str):
        self.text = text
        self.answer = AsyncMock()


@pytest.fixture
def wired(session, monkeypatch):
    """Handlerlar testning sessiyasidan foydalansin."""

    class _Ctx:
        async def __aenter__(self):
            return session

        async def __aexit__(self, *exc):
            return False

    for module in (pending_handlers, manage_handlers, debt_handlers, debt_states):
        monkeypatch.setattr(module, "async_session", lambda: _Ctx())
    # `_responder` CallbackQuery'ni isinstance bilan aniqlaydi
    monkeypatch.setattr(pending_handlers, "CallbackQuery", FakeCallback)
    monkeypatch.setattr(manage_handlers, "CallbackQuery", FakeCallback)
    return session


@pytest.fixture
def state():
    return FSMContext(
        storage=MemoryStorage(), key=StorageKey(bot_id=1, chat_id=OWNER_ID, user_id=OWNER_ID)
    )


async def _add(session, kind, category=None, counterparty=None):
    return await svc.create_expense(
        session, user_id=OWNER_ID, amount=Decimal("500000"), kind=kind,
        category=category, counterparty=counterparty,
        transaction_time=datetime(2026, 12, 10, 12, 0),
    )


async def test_income_debt_asks_name_then_saves(wired, state):
    exp = await _add(wired, "income")

    cb = FakeCallback(f"pcat:{exp.id}:Qarz")
    await pending_handlers.handle_pending_category(cb, state)

    assert (await svc.get_expense_by_id(wired, exp.id)).category == "Qarz"
    assert await state.get_state() == DebtFlow.waiting_name.state
    prompt = cb.message.edit_text.call_args.args[0]
    assert "Kimdan" in prompt

    msg = FakeMessage("  Sardor   aka ")
    await debt_handlers.handle_name_input(msg, state)

    await wired.refresh(exp)
    assert exp.counterparty == "Sardor aka"
    assert await state.get_state() is None
    assert "Sardor aka" in msg.answer.call_args_list[0].args[0]


async def test_expense_debt_asks_kimga(wired, state):
    exp = await _add(wired, "expense")
    cb = FakeCallback(f"pcat:{exp.id}:Qarz berish")
    await pending_handlers.handle_pending_category(cb, state)
    assert "Kimga" in cb.message.edit_text.call_args.args[0]


async def test_non_debt_category_does_not_ask_name(wired, state):
    exp = await _add(wired, "income")
    cb = FakeCallback(f"pcat:{exp.id}:Oylik")
    await pending_handlers.handle_pending_category(cb, state)
    assert await state.get_state() is None
    assert (await svc.get_expense_by_id(wired, exp.id)).category == "Oylik"


async def test_category_of_other_kind_rejected(wired, state):
    exp = await _add(wired, "income")
    cb = FakeCallback(f"pcat:{exp.id}:Jamg'arma")
    await pending_handlers.handle_pending_category(cb, state)
    assert (await svc.get_expense_by_id(wired, exp.id)).category is None
    cb.answer.assert_awaited_with("Noto'g'ri kategoriya")


async def test_pick_recent_name_button(wired, state):
    exp = await _add(wired, "expense", category="Qarz berish")
    cb = FakeCallback(f"dnm:p:{exp.id}:Alisher")
    await debt_handlers.handle_name_pick(cb, state)
    await wired.refresh(exp)
    assert exp.counterparty == "Alisher"


async def test_skip_keeps_record_without_name(wired, state):
    exp = await _add(wired, "expense", category="Qarz berish")
    await state.set_state(DebtFlow.waiting_name)
    cb = FakeCallback(f"dskip:p:{exp.id}")
    await debt_handlers.handle_name_skip(cb, state)
    assert await state.get_state() is None
    refreshed = await svc.get_expense_by_id(wired, exp.id)
    assert refreshed.category == "Qarz berish" and refreshed.counterparty is None


async def test_recategorize_away_from_debt_clears_name(wired, state):
    """Ism qarz bo'lmagan yozuvda osilib qolsa, qarzlar hisobotini buzardi."""
    exp = await _add(wired, "expense", category="Qarz berish", counterparty="Alisher")
    cb = FakeCallback(f"set_cat:{exp.id}:Oziq-ovqat")
    await manage_handlers.handle_set_category(cb, state)
    await wired.refresh(exp)
    assert exp.category == "Oziq-ovqat" and exp.counterparty is None


async def test_manage_set_debt_category_asks_name(wired, state):
    exp = await _add(wired, "expense", category="Oziq-ovqat")
    cb = FakeCallback(f"set_cat:{exp.id}:Qarz berish")
    await manage_handlers.handle_set_category(cb, state)
    assert await state.get_state() == DebtFlow.waiting_name.state
    data = await state.get_data()
    assert data["debt_expense_id"] == exp.id and data["debt_ctx"] == "m"
