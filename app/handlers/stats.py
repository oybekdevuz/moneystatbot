from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from app.categories import EXPENSE, INCOME
from app.config import settings
from app.db.base import async_session
from app.keyboards.categories import (
    CATEGORY_EMOJI,
    UNCATEGORIZED_EMOJI,
    UNCATEGORIZED_LABEL,
)
from app.keyboards.periods import PERIODS, get_period_keyboard
from app.services import stats as stats_service
from app.utils.money import format_amount

router = Router()


@router.message(F.text == "📊 Statistika")
async def handle_stats_button(message: Message) -> None:
    await message.answer(
        "📊 Qaysi muddat uchun statistikani ko'rmoqchisiz?",
        reply_markup=get_period_keyboard("stats"),
    )


def _breakdown(rows) -> list[str]:
    total = sum(float(amount) for _, amount in rows)
    lines = []
    for category, amount in rows:
        pct = float(amount) / total * 100 if total > 0 else 0
        # Kategoriyalanmaganlar ilgari "🏷 None" bo'lib chiqardi
        icon = UNCATEGORIZED_EMOJI if category is None else CATEGORY_EMOJI.get(category, "🏷")
        name = category or UNCATEGORIZED_LABEL
        lines.append(f"  {icon} {name}: {format_amount(amount)} UZS ({pct:.1f}%)")
    return lines


def format_stats(period_label: str, summary, expense_rows, income_rows) -> str:
    lines = [f"📊 Statistika — {period_label}\n"]
    lines.append(f"➕ Kirim: <b>{format_amount(summary.income)}</b> UZS")
    lines.append(f"➖ Xarajat: <b>{format_amount(summary.expense)}</b> UZS")
    if summary.savings:
        lines.append(f"🐷 Jamg'arildi: <b>{format_amount(summary.savings)}</b> UZS")

    if expense_rows:
        lines.append("\n➖ Xarajatlar:")
        lines += _breakdown(expense_rows)
    if income_rows:
        lines.append("\n➕ Kirimlar:")
        lines += _breakdown(income_rows)
    return "\n".join(lines)


@router.callback_query(F.data.startswith("stats:"))
async def handle_stats_period(callback: CallbackQuery) -> None:
    period = callback.data.split(":", 1)[1]
    period_label = next((l for l, v in PERIODS if v == period), period)

    async with async_session() as session:
        summary = await stats_service.get_summary(session, settings.OWNER_ID, period)
        expense_rows = await stats_service.get_category_stats(
            session, settings.OWNER_ID, period, kind=EXPENSE
        )
        income_rows = await stats_service.get_category_stats(
            session, settings.OWNER_ID, period, kind=INCOME
        )

    if not (expense_rows or income_rows or summary.savings):
        await callback.message.edit_text(
            f"📭 '{period_label}' davomida tranzaksiyalar topilmadi."
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        format_stats(period_label, summary, expense_rows, income_rows)
    )
    await callback.answer()
