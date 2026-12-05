"""Descarga a Excel: saldos por cuenta y movimientos."""

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from .serializers import person_name

MONEY = '"$"#,##0;-"$"#,##0'


def _sheet(sheet, headers, rows, money_columns, widths):
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # un texto que empiece por «=» nunca se ejecuta como fórmula
            if cell.column in money_columns:
                cell.number_format = MONEY
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"


def build_workbook(movements, accounts, balances):
    book = Workbook()
    book.active.title = "Saldos"
    _sheet(
        book.active,
        ["Quién lo tiene", "Entidad", "Referencia", "Activa", "Saldo inicial", "Saldo actual"],
        [[a.holder_name, a.entity, a.reference, "Sí" if a.is_active else "No", a.opening_balance, balances[a.id]] for a in accounts],
        {5, 6},
        [28, 20, 22, 8, 16, 16],
    )
    _sheet(
        book.create_sheet("Movimientos"),
        ["Fecha", "Tipo", "Concepto", "Categoría", "De quién / a quién", "Cuenta", "Cuenta destino", "Evento", "Entrada", "Salida", "Traslado", "Estado", "Registró"],
        [
            [
                m.date, m.get_kind_display(), m.concept, m.category, m.counterparty, str(m.account),
                str(m.to_account) if m.to_account else "", m.event.name if m.event else "",
                m.amount if m.kind == "income" and not m.voided_at else None,
                m.amount if m.kind == "expense" and not m.voided_at else None,
                m.amount if m.kind == "transfer" and not m.voided_at else None,
                f"Anulado (${m.amount:,}): {m.void_reason}" if m.voided_at else "Vigente",
                person_name(m.created_by) or "",
            ]
            for m in movements
        ],
        {9, 10, 11},
        [12, 10, 44, 22, 24, 30, 30, 24, 14, 14, 14, 24, 22],
    )
    for cell in book["Movimientos"]["A"][1:]:
        cell.number_format = "yyyy-mm-dd"
    return book
