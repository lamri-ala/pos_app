"""Excel export helpers using openpyxl (optional).

تصدير التقارير إلى ملفات Excel عبر مكتبة openpyxl.
"""

from __future__ import annotations

from typing import Any, Sequence

try:  # openpyxl is optional
    from openpyxl import Workbook  # type: ignore
    from openpyxl.styles import Font, PatternFill  # type: ignore

    _HAS_OPENPYXL = True
except Exception:  # pragma: no cover - depends on optional dependency
    _HAS_OPENPYXL = False


def is_excel_available() -> bool:
    return _HAS_OPENPYXL


def export_sheets(path: str, sheets: Sequence[dict]) -> str:
    """Write multiple sheets to an .xlsx file.

    ``sheets`` is a list of {"title": str, "headers": [..], "rows": [[..], ..]}.
    """
    if not _HAS_OPENPYXL:
        raise RuntimeError("openpyxl is not installed; cannot export to Excel")
    wb = Workbook()
    # Remove the default sheet; we add our own.
    default = wb.active
    wb.remove(default)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2563EB")
    for sheet in sheets:
        ws = wb.create_sheet(title=(sheet.get("title", "Sheet")[:31] or "Sheet"))
        headers: list[Any] = sheet.get("headers", [])
        if headers:
            ws.append(headers)
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill
        for row in sheet.get("rows", []):
            ws.append(list(row))
    if not wb.sheetnames:  # ensure at least one sheet exists
        wb.create_sheet(title="Empty")
    wb.save(path)
    return path
