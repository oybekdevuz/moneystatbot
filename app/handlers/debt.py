"""🤝 Qarzlar — qarz yozuvlariga ism biriktirish va odam kesimidagi hisobot.

"Qarz berish" (xarajat) yoki "Qarz" (kirim) tanlanganda bot ism so'raydi
(`app.states.debt.ask_counterparty`). Ism yozuvning o'zida (`counterparty`)
saqlanadi, hisobot esa shu ismlar bo'yicha yig'iladi.
"""
import html

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.categories import clean_counterparty
from app.config import settings
from app.db.base import async_session
from app.handlers.manage import show_expense_card
from app.handlers.pending import send_next_pending
from app.handlers.start import MAIN_MENU_TEXTS
from app.services import expense as expense_service
from app.services import stats as stats_service
from app.states.debt import CTX_MANAGE, DebtFlow
from app.utils.money import format_amount

router = Router()


async def _save_name(expense_id: int, name: str | None) -> bool:
    async with async_session() as session:
        expense = await expense_service.get_expense_by_id(session, expense_id)
        if expense is None:
            return False
        await expense_service.update_expense(session, expense_id, counterparty=name)
    return True


async def _continue(target, ctx: str, expense_id: int, edit: bool) -> None:
    if ctx == CTX_MANAGE:
        await show_expense_card(target, expense_id, edit=edit)
    else:
        await send_next_pending(target, edit=edit)


async def _leave_state(state: FSMContext) -> None:
    # `state.clear()` emas: boshqa oqimlarning ma'lumotlari saqlanib qolsin.
    await state.set_state(None)
    await state.update_data(debt_expense_id=None, debt_ctx=None)


@router.message(
    DebtFlow.waiting_name,
    ~F.forward_origin,
    ~F.text.in_(MAIN_MENU_TEXTS),
    ~F.text.regexp(r"^/[a-zA-Z]"),
)
async def handle_name_input(message: Message, state: FSMContext) -> None:
    name = clean_counterparty(message.text)
    if name is None:
        await message.answer("✏️ Ismni matn bilan yozing yoki ⏭ O'tkazib yuborish ni bosing.")
        return

    data = await state.get_data()
    expense_id = data.get("debt_expense_id")
    ctx = data.get("debt_ctx") or ""
    await _leave_state(state)

    if expense_id is None or not await _save_name(expense_id, name):
        await message.answer("❌ Yozuv topilmadi.")
        return

    await message.answer(f"✅ Saqlandi: 👤 {html.escape(name)}")
    await _continue(message, ctx, expense_id, edit=False)


@router.callback_query(F.data.startswith("dnm:"))
async def handle_name_pick(callback: CallbackQuery, state: FSMContext) -> None:
    _, ctx, raw_id, name = callback.data.split(":", 3)
    expense_id = int(raw_id)
    await _leave_state(state)

    if not await _save_name(expense_id, clean_counterparty(name)):
        await callback.answer("❌ Yozuv topilmadi", show_alert=True)
        return

    await callback.answer(f"✅ {name}")
    await _continue(callback, ctx, expense_id, edit=True)


@router.callback_query(F.data.startswith("dskip:"))
async def handle_name_skip(callback: CallbackQuery, state: FSMContext) -> None:
    _, ctx, raw_id = callback.data.split(":", 2)
    await _leave_state(state)
    await callback.answer()
    await _continue(callback, ctx, int(raw_id), edit=True)


# ---- 🤝 Qarzlar hisoboti ----

def format_debts(lines: list[stats_service.DebtLine]) -> str:
    if not lines:
        return (
            "🤝 Qarzlar yo'q.\n\n"
            "Tranzaksiyaga \"🤝 Qarz berish\" (xarajat) yoki \"🤝 Qarz\" (kirim) "
            "kategoriyasini tanlasangiz, shu yerda odam bo'yicha yig'iladi."
        )

    owed_to_me = sum((d.balance for d in lines if d.balance > 0), start=0)
    i_owe = sum((-d.balance for d in lines if d.balance < 0), start=0)

    out = ["🤝 Qarzlar (butun davr)\n"]
    for d in lines:
        name = html.escape(d.name)
        if d.balance > 0:
            status = f"🟢 sizga qarzdor: <b>{format_amount(d.balance)}</b> UZS"
        elif d.balance < 0:
            status = f"🔴 siz qarzdorsiz: <b>{format_amount(-d.balance)}</b> UZS"
        else:
            status = "✅ hisob-kitob yopilgan"
        out.append(
            f"👤 <b>{name}</b>\n"
            f"   ➖ berdim: {format_amount(d.given)} · ➕ keldi: {format_amount(d.received)}\n"
            f"   {status}"
        )
    out.append(
        f"\n🟢 Sizga qaytishi kerak: {format_amount(owed_to_me)} UZS"
        f"\n🔴 Siz qaytarishingiz kerak: {format_amount(i_owe)} UZS"
    )
    return "\n".join(out)


@router.message(F.text == "🤝 Qarzlar")
async def handle_debts_button(message: Message) -> None:
    async with async_session() as session:
        lines = await stats_service.get_debts(session, settings.OWNER_ID)
    await message.answer(format_debts(lines))
