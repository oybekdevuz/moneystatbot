from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery

from app.categories import debt_question
from app.config import settings
from app.db.base import async_session
from app.keyboards.debt import get_counterparty_keyboard
from app.services import expense as expense_service

# Ism kiritilgandan keyin qayerga qaytiladi
CTX_PENDING = "p"   # 🏷 Kategoriyalash — keyingi pending
CTX_MANAGE = "m"    # ✏️ O'zgartirish — yozuv kartochkasi


class DebtFlow(StatesGroup):
    waiting_name = State()


async def ask_counterparty(
    callback: CallbackQuery, state: FSMContext, expense_id: int, kind: str, ctx: str
) -> None:
    """Qarz kategoriyasi tanlanganda ism so'raydi.

    Ism yozilmasa ham yozuv saqlangan bo'ladi (kategoriya allaqachon
    qo'yilgan) — qarzlar hisobotida "Ismsiz" bo'lib turadi.
    """
    async with async_session() as session:
        recent = await expense_service.get_recent_counterparties(session, settings.OWNER_ID)

    await state.set_state(DebtFlow.waiting_name)
    await state.update_data(debt_expense_id=expense_id, debt_ctx=ctx)
    await callback.message.edit_text(
        debt_question(kind)
        + ("\n\nYoki oldingi ismlardan birini tanlang:" if recent else ""),
        reply_markup=get_counterparty_keyboard(ctx, expense_id, recent),
    )
