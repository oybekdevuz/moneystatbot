import os
from io import BytesIO

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.categories import INCOME, OWN_TRANSFER_CATEGORY, SAVINGS_CATEGORY
from app.db.models import Expense
from app.keyboards.categories import UNCATEGORIZED_LABEL
from app.utils.money import format_amount

FONT_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts")

_COL_WIDTHS = [35, 40, 50, 65]
_HEADERS = ["Sana", "Summa (UZS)", "Kategoriya", "Merchant / kim"]


def _table(pdf: FPDF, font_name: str, rows: list[Expense]) -> None:
    pdf.set_font(font_name, "B", 10)
    for w, h in zip(_COL_WIDTHS, _HEADERS):
        pdf.cell(w, 8, h, border=1, align="C")
    pdf.ln()

    pdf.set_font(font_name, "", 9)
    for exp in rows:
        date = exp.transaction_time or exp.created_at
        date_str = date.strftime("%d.%m.%Y %H:%M") if date else "-"
        # `category` NULL bo'lishi mumkin (userbot avtomatik saqlagan, hali
        # kategoriyalanmagan yozuvlar). Ilgari u to'g'ridan-to'g'ri fpdf'ga
        # berilardi va butun PDF yaratish `AttributeError: 'NoneType' object
        # has no attribute 'encode'` bilan yiqilardi — foydalanuvchi esa hech
        # qanday javob ko'rmasdi.
        category = exp.category or UNCATEGORIZED_LABEL
        who = exp.merchant or "-"
        if exp.counterparty:
            who = f"{exp.counterparty} · {who}" if exp.merchant else exp.counterparty

        pdf.cell(_COL_WIDTHS[0], 7, date_str, border=1)
        pdf.cell(_COL_WIDTHS[1], 7, format_amount(exp.amount), border=1, align="R")
        pdf.cell(_COL_WIDTHS[2], 7, category[:24], border=1)
        pdf.cell(_COL_WIDTHS[3], 7, who[:32], border=1)
        pdf.ln()


def _total_line(pdf: FPDF, font_name: str, text: str) -> None:
    pdf.set_font(font_name, "B", 10)
    pdf.cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="R")


def _heading(pdf: FPDF, font_name: str, text: str) -> None:
    pdf.ln(4)
    pdf.set_font(font_name, "B", 12)
    pdf.cell(0, 9, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def generate_expenses_pdf(expenses: list[Expense], period_label: str) -> BytesIO:
    """Davr hisoboti: xarajatlar va kirimlar alohida jadvalda.

    Jami summalar statistika bilan bir xil qoidada: 🐷 Jamg'arma jami
    xarajatga, 🔁 O'z kartamdan esa jami kirimga qo'shilmaydi (qatorlari
    jadvalda ko'rinib turadi).
    """
    pdf = FPDF()
    pdf.add_page()

    font_path = os.path.join(FONT_DIR, "DejaVuSans.ttf")
    if os.path.exists(font_path):
        # `uni=True` fpdf2 2.5.1 dan beri eskirgan (Unicode endi standart)
        pdf.add_font("DejaVu", "", font_path)
        pdf.add_font("DejaVu", "B", font_path.replace("Sans", "Sans-Bold"))
        font_name = "DejaVu"
    else:
        font_name = "Helvetica"

    pdf.set_font(font_name, "B", 16)
    # `ln=True` fpdf2 2.5.2 dan beri eskirgan
    pdf.cell(0, 10, f"Hisobot - {period_label}", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")

    spent = [e for e in expenses if e.kind != INCOME]
    received = [e for e in expenses if e.kind == INCOME]

    if spent:
        _heading(pdf, font_name, "Xarajatlar")
        _table(pdf, font_name, spent)
        savings = sum(float(e.amount) for e in spent if e.category == SAVINGS_CATEGORY)
        total = sum(float(e.amount) for e in spent) - savings
        _total_line(pdf, font_name, f"Jami xarajat: {format_amount(total)} UZS")
        if savings:
            _total_line(pdf, font_name, f"Jamg'arma: {format_amount(savings)} UZS")

    if received:
        _heading(pdf, font_name, "Kirimlar")
        _table(pdf, font_name, received)
        total = sum(
            float(e.amount) for e in received if e.category != OWN_TRANSFER_CATEGORY
        )
        _total_line(pdf, font_name, f"Jami kirim: {format_amount(total)} UZS")

    buffer = BytesIO()
    buffer.write(pdf.output())
    buffer.seek(0)
    return buffer
