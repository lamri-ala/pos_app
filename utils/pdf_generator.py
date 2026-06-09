"""PDF generation for receipts and reports using reportlab (optional).

توليد ملفات PDF للإيصالات والتقارير. تُرفع استثناءات واضحة في حال غياب مكتبة
reportlab.
"""

from __future__ import annotations

from typing import Any, Sequence

from utils.money import format_money

try:  # reportlab is optional
    from reportlab.lib import colors  # type: ignore
    from reportlab.lib.pagesizes import A4  # type: ignore
    from reportlab.lib.styles import getSampleStyleSheet  # type: ignore
    from reportlab.lib.units import mm  # type: ignore
    from reportlab.platypus import (  # type: ignore
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    _HAS_REPORTLAB = True
except Exception:  # pragma: no cover - depends on optional dependency
    _HAS_REPORTLAB = False


def is_pdf_available() -> bool:
    return _HAS_REPORTLAB


def _require() -> None:
    if not _HAS_REPORTLAB:
        raise RuntimeError("reportlab is not installed; cannot generate PDF")


def generate_receipt(
    path: str,
    *,
    store: dict,
    sale: dict,
    items: Sequence[dict],
) -> str:
    """Write a sale receipt PDF to ``path`` and return it."""
    _require()
    currency = store.get("currency", "$")
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4)
    elements: list[Any] = [
        Paragraph(f"<b>{store.get('name', '')}</b>", styles["Title"]),
        Paragraph(store.get("address", ""), styles["Normal"]),
        Paragraph(f"Tel: {store.get('phone', '')}", styles["Normal"]),
        Spacer(1, 6 * mm),
        Paragraph(f"Receipt #{sale.get('id', '')} — {sale.get('date', '')}", styles["Normal"]),
        Spacer(1, 4 * mm),
    ]
    data = [["Product", "Qty", "Unit", "Total"]]
    for it in items:
        line_total = int(it["unit_price"]) * float(it["quantity"])
        data.append(
            [
                it.get("product_name", ""),
                str(it["quantity"]),
                format_money(int(it["unit_price"]), currency),
                format_money(int(round(line_total)), currency),
            ]
        )
    table = Table(data, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 4 * mm))
    for label, key in (
        ("Subtotal", "subtotal"),
        ("Discount", "discount"),
        ("Tax", "tax_amount"),
        ("TOTAL", "total_amount"),
    ):
        elements.append(
            Paragraph(
                f"{label}: {format_money(int(sale.get(key, 0)), currency)}",
                styles["Normal"],
            )
        )
    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph("Thank you for your purchase!", styles["Italic"]))
    doc.build(elements)
    return path


def generate_report(
    path: str,
    *,
    title: str,
    sections: Sequence[dict],
) -> str:
    """Write a generic report PDF.

    ``sections`` is a list of {"heading": str, "rows": [[..], ..],
    "headers": [..]} dictionaries.
    """
    _require()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4)
    elements: list[Any] = [Paragraph(f"<b>{title}</b>", styles["Title"]), Spacer(1, 6 * mm)]
    for section in sections:
        elements.append(Paragraph(section.get("heading", ""), styles["Heading2"]))
        headers = section.get("headers", [])
        rows = section.get("rows", [])
        if headers or rows:
            data = [headers] + [list(map(str, r)) for r in rows] if headers else [
                list(map(str, r)) for r in rows
            ]
            table = Table(data, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ]
                )
            )
            elements.append(table)
        elements.append(Spacer(1, 6 * mm))
    doc.build(elements)
    return path
