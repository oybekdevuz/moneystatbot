from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.categories import EXPENSE, normalize_kind
from app.keyboards.categories import category_rows


def get_expense_actions_keyboard(expense_id: int, kind: str | None = EXPENSE) -> InlineKeyboardMarkup:
    rows = []
    # Ulush faqat xarajatda ma'noli: kirimni "bo'lishib" bo'lmaydi.
    if normalize_kind(kind) == EXPENSE:
        rows.append(
            [InlineKeyboardButton(text="💰 Ulush ajratish", callback_data=f"sh:m:{expense_id}")]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=rows + [
            [
                InlineKeyboardButton(
                    text="✏️ Tahrirlash", callback_data=f"edit_exp:{expense_id}"
                ),
                InlineKeyboardButton(
                    text="🗑 O'chirish", callback_data=f"del_exp:{expense_id}"
                ),
            ],
        ]
    )


def get_confirm_delete_keyboard(expense_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Ha, o'chirish", callback_data=f"confirm_del:{expense_id}"
                ),
                InlineKeyboardButton(text="Bekor qilish", callback_data="cancel_del"),
            ]
        ]
    )


def get_edit_field_keyboard(expense_id: int, with_name: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="Summa", callback_data=f"edit_amount:{expense_id}"),
            InlineKeyboardButton(text="Kategoriya", callback_data=f"edit_cat:{expense_id}"),
        ]
    ]
    if with_name:
        rows.append(
            [InlineKeyboardButton(text="👤 Ism", callback_data=f"edit_name:{expense_id}")]
        )
    rows.append([InlineKeyboardButton(text="Bekor qilish", callback_data="cancel_edit")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_edit_category_keyboard(expense_id: int, kind: str | None = EXPENSE) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=category_rows(kind, f"set_cat:{expense_id}:"))
