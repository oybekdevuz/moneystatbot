"""Kategoriyalar qoidalari — bot, Mini App, statistika va PDF uchun yagona joy.

Kategoriya har doim tranzaksiya turi (`kind`) bilan birga tekshiriladi:
"Biznes" va "Boshqa" ham xarajatda, ham kirimda bor.
"""
from app.db.models import Category, IncomeCategory, Kind

EXPENSE = Kind.EXPENSE.value
INCOME = Kind.INCOME.value
KINDS = (EXPENSE, INCOME)

EXPENSE_CATEGORIES: list[str] = [c.value for c in Category]
INCOME_CATEGORIES: list[str] = [c.value for c in IncomeCategory]

# Jamg'arma — pul sarflanmadi, chetga olib qo'yildi. Jami xarajatga
# qo'shilsa "qancha sarfladim" raqami noto'g'ri chiqadi.
SAVINGS_CATEGORY = Category.JAMGARMA.value

# O'z kartasidan o'z kartasiga o'tkazma — haqiqiy kirim emas, umuman
# hisobga olinmaydi.
OWN_TRANSFER_CATEGORY = IncomeCategory.OZ_KARTAM.value

# Qarz kategoriyalari: tanlanganda ism so'raladi.
DEBT_CATEGORIES: dict[str, str] = {
    EXPENSE: Category.QARZ_BERISH.value,
    INCOME: IncomeCategory.QARZ.value,
}


def normalize_kind(kind: str | None) -> str:
    return INCOME if kind == INCOME else EXPENSE


def categories_for(kind: str | None) -> list[str]:
    return INCOME_CATEGORIES if normalize_kind(kind) == INCOME else EXPENSE_CATEGORIES


def is_valid_category(kind: str | None, category: str | None) -> bool:
    return category in categories_for(kind)


def is_debt(kind: str | None, category: str | None) -> bool:
    return category is not None and DEBT_CATEGORIES.get(normalize_kind(kind)) == category


def debt_question(kind: str | None) -> str:
    """Qarz tanlanganda beriladigan savol."""
    if normalize_kind(kind) == INCOME:
        return "🤝 Kimdan keldi? Ismni yozing:"
    return "🤝 Kimga berdingiz? Ismni yozing:"


COUNTERPARTY_MAX_LEN = 100


def clean_counterparty(raw: str | None) -> str | None:
    """Ismdagi ortiqcha bo'shliqlarni olib tashlaydi. Bo'sh bo'lsa None."""
    name = " ".join((raw or "").split())
    return name[:COUNTERPARTY_MAX_LEN] or None


def counterparty_key(name: str | None) -> str:
    """Qarzlar hisobotida bir odamni bitta qatorga yig'ish uchun kalit.

    "Alisher", "alisher " va "ALISHER" bitta odam.
    """
    return " ".join((name or "").split()).casefold()
