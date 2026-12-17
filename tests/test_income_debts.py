"""Kirim, jamg'arma va qarzlar.

1. Kirim (➕) ilgari umuman saqlanmasdi — endi `kind='income'` bilan yoziladi.
2. 🐷 Jamg'arma jami xarajatga qo'shilmaydi, alohida ko'rsatiladi.
3. 🔁 O'z kartamdan — kirim ham emas, umuman hisobga olinmaydi.
4. Qarz yozuvlariga ism biriktiriladi va odam kesimida hisob-kitob qilinadi.
"""
from datetime import datetime, timedelta
from decimal import Decimal

from app.categories import (
    EXPENSE,
    INCOME,
    clean_counterparty,
    counterparty_key,
    is_debt,
    is_valid_category,
)
from app.keyboards.categories import get_pending_category_keyboard
from app.keyboards.debt import get_counterparty_keyboard, name_callback
from app.keyboards.manage import get_expense_actions_keyboard
from app.services import expense as svc
from app.services import stats as stats_svc
from app.services.pdf import generate_expenses_pdf
from app.services.settings import is_source_enabled
from tests.conftest import OWNER_ID

T = datetime(2026, 12, 10, 12, 0)
START = datetime(2026, 12, 1)
END = datetime(2027, 1, 1)


async def _add(session, amount, kind=EXPENSE, category=None, **kw):
    kw.setdefault("user_id", OWNER_ID)
    kw.setdefault("transaction_time", T)
    return await svc.create_expense(
        session, amount=Decimal(str(amount)), kind=kind, category=category, **kw
    )


def _callbacks(kb) -> list[str]:
    return [b.callback_data for row in kb.inline_keyboard for b in row]


# ---- kategoriyalar ----

def test_category_must_match_kind():
    assert is_valid_category(EXPENSE, "Jamg'arma")
    assert is_valid_category(EXPENSE, "Biznes")
    assert is_valid_category(INCOME, "Oylik")
    assert is_valid_category(INCOME, "Biznes")
    # Xarajatga "Oylik", kirimga "Jamg'arma" yozilib qolmasin
    assert not is_valid_category(EXPENSE, "Oylik")
    assert not is_valid_category(INCOME, "Jamg'arma")
    assert not is_valid_category(INCOME, None)


def test_debt_categories_per_kind():
    assert is_debt(EXPENSE, "Qarz berish")
    assert is_debt(INCOME, "Qarz")
    assert not is_debt(INCOME, "Qarz berish")
    assert not is_debt(EXPENSE, "Qarz")
    assert not is_debt(EXPENSE, None)


def test_counterparty_cleaning():
    assert clean_counterparty("  Alisher   aka ") == "Alisher aka"
    assert clean_counterparty("   ") is None
    assert clean_counterparty(None) is None
    assert len(clean_counterparty("x" * 500)) == 100
    assert counterparty_key("ALISHER ") == counterparty_key(" alisher")


def test_pending_keyboard_follows_kind():
    expense_cb = _callbacks(get_pending_category_keyboard(7, EXPENSE))
    income_cb = _callbacks(get_pending_category_keyboard(7, INCOME))

    assert "pcat:7:Jamg'arma" in expense_cb and "pcat:7:Biznes" in expense_cb
    assert "pcat:7:Oylik" in income_cb and "pcat:7:O'z kartamdan" in income_cb
    assert "pcat:7:Oylik" not in expense_cb
    # Kirimni "bo'lishib" bo'lmaydi
    assert "sh:p:7" in expense_cb and "sh:p:7" not in income_cb
    assert "sh:m:7" not in _callbacks(get_expense_actions_keyboard(7, INCOME))
    # Telegram chegarasi: callback_data <= 64 bayt
    assert all(len(cb.encode()) <= 64 for cb in expense_cb + income_cb)


def test_name_buttons_respect_callback_limit():
    assert name_callback("p", 12, "Alisher") == "dnm:p:12:Alisher"
    assert name_callback("p", 12, "Ж" * 40) is None  # 80+ bayt
    kb = get_counterparty_keyboard("p", 12, ["Alisher", "Ж" * 40])
    cbs = _callbacks(kb)
    assert "dnm:p:12:Alisher" in cbs
    assert "dskip:p:12" in cbs
    assert all(len(cb.encode()) <= 64 for cb in cbs)


# ---- statistika ----

async def test_savings_not_counted_as_expense(session):
    await _add(session, 300_000, category="Oziq-ovqat")
    await _add(session, 2_000_000, category="Jamg'arma")
    await _add(session, 50_000)  # kategoriyalanmagan — ko'rinishi shart

    rows = dict(await stats_svc.get_category_stats(session, OWNER_ID, start=START, end=END))
    assert "Jamg'arma" not in rows
    assert rows["Oziq-ovqat"] == Decimal("300000")
    assert rows[None] == Decimal("50000")

    s = await stats_svc.get_summary(session, OWNER_ID, start=START, end=END)
    assert s.expense == Decimal("350000")
    assert s.savings == Decimal("2000000")
    assert s.income == 0


async def test_income_stats_and_own_transfer(session):
    await _add(session, 8_000_000, INCOME, "Oylik")
    await _add(session, 1_500_000, INCOME, "Biznes")
    await _add(session, 2_000_000, INCOME, "O'z kartamdan")
    await _add(session, 100_000, INCOME)  # kategoriyalanmagan kirim
    await _add(session, 70_000, EXPENSE, "Biznes")

    rows = dict(await stats_svc.get_category_stats(
        session, OWNER_ID, start=START, end=END, kind=INCOME
    ))
    assert rows == {
        "Oylik": Decimal("8000000"),
        "Biznes": Decimal("1500000"),
        None: Decimal("100000"),
    }
    # Xarajatdagi "Biznes" kirimga aralashmaydi va aksincha
    expense_rows = dict(await stats_svc.get_category_stats(
        session, OWNER_ID, start=START, end=END, kind=EXPENSE
    ))
    assert expense_rows == {"Biznes": Decimal("70000")}

    s = await stats_svc.get_summary(session, OWNER_ID, start=START, end=END)
    assert s.income == Decimal("9600000")
    assert s.expense == Decimal("70000")


async def test_expense_list_filters_by_kind(session):
    await _add(session, 10, EXPENSE, "Boshqa")
    await _add(session, 20, INCOME, "Boshqa")
    both = await svc.get_expenses(session, OWNER_ID, start=START, end=END, category="Boshqa")
    only_income = await svc.get_expenses(
        session, OWNER_ID, start=START, end=END, category="Boshqa", kind=INCOME
    )
    assert len(both) == 2
    assert [e.amount for e in only_income] == [Decimal("20")]


async def test_latest_expense_ignores_income(session):
    await _add(session, 10, EXPENSE, "Transport", transaction_time=T)
    await _add(session, 99, INCOME, "Oylik", transaction_time=T + timedelta(hours=1))
    latest = await svc.get_latest_expense(session, OWNER_ID)
    assert latest.amount == Decimal("10")


# ---- dublikat ----

async def test_own_transfer_pair_is_not_duplicate(session):
    """O'z kartasidan o'z kartasiga: ➖ va ➕ bir xil summa, bir xil daqiqa.

    Balans noma'lum bo'lsa ham ikkinchisi "dublikat" deb tashlab yuborilmasin.
    """
    await _add(session, 2_000_000, EXPENSE, None)
    assert not await svc.is_duplicate_by_content(
        session, Decimal("2000000"), T, kind=INCOME
    )
    assert await svc.is_duplicate_by_content(session, Decimal("2000000"), T, kind=EXPENSE)


# ---- qarzlar ----

async def test_debts_grouped_by_person(session):
    await _add(session, 500_000, EXPENSE, "Qarz berish", counterparty="Alisher")
    await _add(session, 200_000, INCOME, "Qarz", counterparty="alisher ")
    await _add(session, 1_000_000, INCOME, "Qarz", counterparty="Bobur")
    await _add(session, 30_000, EXPENSE, "Qarz berish")  # ismsiz
    # Qarz bo'lmagan kategoriyadagi ism hisobotga tushmaydi
    await _add(session, 99_000, EXPENSE, "Oziq-ovqat", counterparty="Alisher")

    lines = {d.name: d for d in await stats_svc.get_debts(session, OWNER_ID)}
    assert set(lines) == {"Alisher", "Bobur", "Ismsiz"}

    assert lines["Alisher"].given == Decimal("500000")
    assert lines["Alisher"].received == Decimal("200000")
    assert lines["Alisher"].balance == Decimal("300000")   # u menga qarzdor
    assert lines["Bobur"].balance == Decimal("-1000000")   # men unga qarzdorman
    assert lines["Ismsiz"].balance == Decimal("30000")

    ordered = [d.name for d in await stats_svc.get_debts(session, OWNER_ID)]
    assert ordered[0] == "Bobur"  # eng katta qoldiq birinchi


async def test_recent_counterparties_unique(session):
    await _add(session, 1, EXPENSE, "Qarz berish", counterparty="Alisher")
    await _add(session, 1, EXPENSE, "Qarz berish", counterparty="Bobur")
    await _add(session, 1, INCOME, "Qarz", counterparty="ALISHER")
    names = await svc.get_recent_counterparties(session, OWNER_ID)
    assert names == ["ALISHER", "Bobur"]


# ---- Humo ----

async def test_humo_enabled_by_default(session):
    """Regressiya: Humo sukut bo'yicha o'chiq edi va xabarlari jimgina yo'qolardi."""
    assert await is_source_enabled(session, "HUMOcardbot")
    assert await is_source_enabled(session, "CardXabarBot")


# ---- PDF ----

async def test_pdf_with_income_and_savings(session):
    rows = [
        await _add(session, 100_000, EXPENSE, "Oziq-ovqat", merchant="KORZINKA"),
        await _add(session, 2_000_000, EXPENSE, "Jamg'arma"),
        await _add(session, 500_000, EXPENSE, "Qarz berish", counterparty="Alisher"),
        await _add(session, 8_000_000, INCOME, "Oylik"),
        await _add(session, 2_000_000, INCOME, "O'z kartamdan"),
        await _add(session, 10_000, INCOME, None),
    ]
    pdf = generate_expenses_pdf(rows, "Shu oy").read()
    assert pdf.startswith(b"%PDF")


# ---- Mini App API ----

def test_api_category_values():
    from app.webapp.routes import _category_values

    values, error = _category_values({"category": "Qarz", "counterparty": "  Ali  "}, INCOME)
    assert error is None and values == {"category": "Qarz", "counterparty": "Ali"}

    # Qarz bo'lmagan kategoriyada ism saqlanmaydi (eskisi ham o'chadi)
    values, error = _category_values({"category": "Oylik", "counterparty": "Ali"}, INCOME)
    assert error is None and values["counterparty"] is None

    # Tur bilan mos kelmagan kategoriya rad etiladi
    _, error = _category_values({"category": "Oylik"}, EXPENSE)
    assert error is not None and error.status == 400
