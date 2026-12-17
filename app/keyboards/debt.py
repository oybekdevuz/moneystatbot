from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

# Telegram callback_data chegarasi — 64 bayt. Ism tugmaning o'zida yoziladi
# (indeks emas): ro'yxat oradan o'zgarsa ham boshqa odam tanlanib qolmaydi.
_CALLBACK_LIMIT = 64


def name_callback(ctx: str, expense_id: int, name: str) -> str | None:
    data = f"dnm:{ctx}:{expense_id}:{name}"
    return data if len(data.encode("utf-8")) <= _CALLBACK_LIMIT else None


def get_counterparty_keyboard(
    ctx: str, expense_id: int, recent: list[str]
) -> InlineKeyboardMarkup:
    rows = []
    row = []
    for name in recent:
        data = name_callback(ctx, expense_id, name)
        if data is None:
            continue  # juda uzun ism — qo'lda yoziladi
        row.append(InlineKeyboardButton(text=f"👤 {name}", callback_data=data))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(
        [InlineKeyboardButton(text="⏭ O'tkazib yuborish", callback_data=f"dskip:{ctx}:{expense_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
