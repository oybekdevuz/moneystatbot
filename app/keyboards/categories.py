from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.categories import EXPENSE, INCOME, categories_for, normalize_kind

# Emoji nom bo'yicha: "Biznes" va "Boshqa" xarajatda ham, kirimda ham bir xil
# ko'rinadi.
CATEGORY_EMOJI = {
    "Oziq-ovqat": "🍽",
    "Transport": "🚗",
    "Kommunal": "🏠",
    "Kiyim": "👕",
    "Sog'liqni saqlash": "💊",
    "Ta'lim": "📚",
    "Ko'ngilochar": "🎮",
    "Uy-ro'zg'or": "🛒",
    "Telefon": "📱",
    "Qarz berish": "🤝",
    "Naqdlashtirish": "💵",
    "Biznes": "💼",
    "Jamg'arma": "🐷",
    "Boshqa": "📦",
    # Kirim
    "Oylik": "💰",
    "Qarz": "🤝",
    "O'z kartamdan": "🔁",
}

# Kategoriyalanmagan xarajatlar statistikada shu nom bilan ko'rinadi.
# Ilgari ular `None` bo'lib chiqardi va ekranda "🏷 None: 250 000 UZS" deb
# yozilardi (Mini App'da esa `null`).
UNCATEGORIZED_LABEL = "Kategoriyalanmagan"
UNCATEGORIZED_EMOJI = "❓"

KIND_LABEL = {EXPENSE: "➖ Xarajat", INCOME: "➕ Kirim"}


def get_category_label(cat: str) -> str:
    emoji = CATEGORY_EMOJI.get(cat, "")
    return f"{emoji} {cat}"


def category_rows(kind: str | None, callback_prefix: str) -> list[list[InlineKeyboardButton]]:
    """Kategoriya tugmalari, ikkitadan qatorda. callback: `<prefix><kategoriya>`."""
    buttons = []
    row = []
    for cat in categories_for(kind):
        row.append(
            InlineKeyboardButton(
                text=get_category_label(cat), callback_data=f"{callback_prefix}{cat}"
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return buttons


def get_pending_category_keyboard(expense_id: int, kind: str | None = EXPENSE) -> InlineKeyboardMarkup:
    """Pending yozuvni kategoriyalash uchun (callback: pcat:<id>:<cat>).

    Kategoriyalar ostida qo'shimcha amallar: ulush ajratish (faqat xarajat)
    va o'chirish.
    """
    buttons = category_rows(kind, f"pcat:{expense_id}:")
    extra = []
    if normalize_kind(kind) == EXPENSE:
        extra.append(InlineKeyboardButton(text="💰 Ulush", callback_data=f"sh:p:{expense_id}"))
    extra.append(InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"pdel:{expense_id}"))
    buttons.append(extra)
    return InlineKeyboardMarkup(inline_keyboard=buttons)
