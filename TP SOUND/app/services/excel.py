from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = (
    "Telegram ID",
    "FIO",
    "Foydalanuvchi nomi",
    "Tug'ilgan sana",
    "Jins",
    "Telefon raqami",
    "Botga qo'shilgan vaqti",
    "Holat",
)
WIDTHS = (15, 30, 24, 17, 12, 20, 24, 26)


def _fmt_time(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%d.%m.%Y %H:%M")


def build_users_excel(rows: list[Any]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Foydalanuvchilar"

    updated = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M:%S")
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(HEADERS))
    title = sheet.cell(row=1, column=1)
    title.value = (
        "TP SOUND — foydalanuvchilar jadvali | "
        f"Jadval oxirgi yangilangan: {updated} (UTC)"
    )
    title.font = Font(bold=True, size=12, color="FFFFFF")
    title.fill = PatternFill("solid", fgColor="2F4F6F")
    title.alignment = Alignment(horizontal="left", vertical="center")
    sheet.row_dimensions[1].height = 26

    header_fill = PatternFill("solid", fgColor="D9E8F5")
    for column, header in enumerate(HEADERS, start=1):
        cell = sheet.cell(row=2, column=column, value=header)
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        sheet.column_dimensions[get_column_letter(column)].width = WIDTHS[column - 1]
    sheet.row_dimensions[2].height = 22

    now = int(datetime.now(timezone.utc).timestamp())
    for offset, user in enumerate(rows, start=3):
        is_blocked = bool(user["is_blocked"])
        online = now - int(user["last_active"]) <= 300
        status = "Bloklangan" if is_blocked else "Bloklanmagan"
        status += " • 🟢 onlayn" if online else " • ⚪ oflayn"
        values = (
            int(user["tg_id"]),
            user["full_name"] or "",
            f"@{user['username']}" if user["username"] else "",
            user["birth_date"] or "",
            user["gender"] or "",
            user["phone"] or "",
            _fmt_time(int(user["joined_at"])),
            status,
        )
        for column, value in enumerate(values, start=1):
            sheet.cell(row=offset, column=column, value=value)

    sheet.freeze_panes = "A3"
    if rows:
        sheet.auto_filter.ref = f"A2:{get_column_letter(len(HEADERS))}{len(rows) + 2}"

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

