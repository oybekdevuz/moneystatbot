from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.categories import (
    DEBT_CATEGORIES,
    EXPENSE,
    INCOME,
    OWN_TRANSFER_CATEGORY,
    SAVINGS_CATEGORY,
    counterparty_key,
    normalize_kind,
)
from app.db.models import Expense
from app.services.expense import sort_column
from app.services.periods import DEFAULT_PERIOD, period_start

# Jami summaga qo'shilmaydigan kategoriyalar, tur bo'yicha.
_EXCLUDED_FROM_TOTAL = {EXPENSE: SAVINGS_CATEGORY, INCOME: OWN_TRANSFER_CATEGORY}


def _range_filter(stmt, user_id: int, start: datetime, end: datetime | None):
    stmt = stmt.where(Expense.user_id == user_id, sort_column() >= start)
    if end is not None:
        stmt = stmt.where(sort_column() < end)
    return stmt


def _not_category(category: str):
    # `category != X` NULL qatorlarni ham tashlab yuboradi (SQL'da
    # NULL != X — NULL). Kategoriyalanmaganlar esa ko'rinishi shart.
    return or_(Expense.category.is_(None), Expense.category != category)


async def get_category_stats(
    session: AsyncSession,
    user_id: int,
    period: str | None = None,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    kind: str = EXPENSE,
) -> list[tuple[str | None, Decimal]]:
    """Kategoriyalar kesimida jami summa (bitta tur uchun).

    Kategoriyalanmagan xarajatlar ham qaytariladi (`category` = None) — ularni
    yashirish pulni ko'rinmas qilib qo'yardi. Ekranga chiqarishda
    `UNCATEGORIZED_LABEL` bilan nomlanadi.

    Xarajatda 🐷 Jamg'arma, kirimda 🔁 O'z kartamdan bu ro'yxatga kirmaydi:
    jamg'arma `get_summary()` da alohida ko'rsatiladi, o'z kartalar orasidagi
    o'tkazma esa umuman hisobga olinmaydi.
    """
    kind = normalize_kind(kind)
    if start is None:
        start = period_start(period or DEFAULT_PERIOD)

    stmt = select(Expense.category, func.sum(Expense.amount)).where(
        Expense.kind == kind, _not_category(_EXCLUDED_FROM_TOTAL[kind])
    )
    stmt = _range_filter(stmt, user_id, start, end)
    stmt = stmt.group_by(Expense.category).order_by(func.sum(Expense.amount).desc())
    result = await session.execute(stmt)
    return [(row[0], row[1]) for row in result.all()]


@dataclass
class Summary:
    income: Decimal
    expense: Decimal
    savings: Decimal


async def get_summary(
    session: AsyncSession,
    user_id: int,
    period: str | None = None,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> Summary:
    """Davr bo'yicha: jami kirim, jami xarajat (jamg'armasiz) va jamg'arma."""
    if start is None:
        start = period_start(period or DEFAULT_PERIOD)

    stmt = select(Expense.kind, Expense.category, func.sum(Expense.amount))
    stmt = _range_filter(stmt, user_id, start, end)
    stmt = stmt.group_by(Expense.kind, Expense.category)

    income = expense = savings = Decimal(0)
    for kind, category, amount in (await session.execute(stmt)).all():
        amount = Decimal(amount or 0)
        if kind == INCOME:
            if category != OWN_TRANSFER_CATEGORY:
                income += amount
        elif category == SAVINGS_CATEGORY:
            savings += amount
        else:
            expense += amount
    return Summary(income=income, expense=expense, savings=savings)


@dataclass
class DebtLine:
    name: str
    given: Decimal      # men berdim (➖ Qarz berish)
    received: Decimal   # menga keldi (➕ Qarz)

    @property
    def balance(self) -> Decimal:
        """Musbat — u menga qarzdor, manfiy — men unga qarzdorman."""
        return self.given - self.received


NO_NAME = "Ismsiz"


async def get_debts(session: AsyncSession, user_id: int) -> list[DebtLine]:
    """Butun davr bo'yicha qarzlar, odam kesimida.

    Ismlar katta-kichik harf va bo'shliqlardan qat'i nazar bitta odamga
    yig'iladi; ekranda birinchi yozilgan ko'rinishi chiqadi. Ism kiritilmagan
    yozuvlar "Ismsiz" qatoriga tushadi — ular ham pul, yashirilmaydi.
    """
    conditions = [
        (Expense.kind == kind) & (Expense.category == category)
        for kind, category in DEBT_CATEGORIES.items()
    ]
    stmt = (
        select(Expense.kind, Expense.counterparty, Expense.amount)
        .where(Expense.user_id == user_id, or_(*conditions))
        .order_by(Expense.id)
    )

    lines: dict[str, DebtLine] = {}
    for kind, name, amount in (await session.execute(stmt)).all():
        key = counterparty_key(name)
        line = lines.get(key)
        if line is None:
            display = " ".join((name or "").split()) or NO_NAME
            line = lines[key] = DebtLine(display, Decimal(0), Decimal(0))
        if kind == INCOME:
            line.received += Decimal(amount)
        else:
            line.given += Decimal(amount)

    return sorted(lines.values(), key=lambda d: abs(d.balance), reverse=True)
