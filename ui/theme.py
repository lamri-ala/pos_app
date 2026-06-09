"""Theme constants and small reusable UI helpers.

ثوابت الألوان والمكونات المعاد استخدامها في الواجهة.
"""

from __future__ import annotations

import customtkinter as ctk

# Brand palette
PRIMARY = "#2563eb"
PRIMARY_HOVER = "#1d4ed8"
SUCCESS = "#16a34a"
WARNING = "#d97706"
DANGER = "#dc2626"
MUTED = "#6b7280"

# Stock-level indicator colours
STOCK_OK = "#16a34a"      # green
STOCK_LOW = "#d97706"     # orange
STOCK_OUT = "#dc2626"     # red

FONT_FAMILY = "Arial"


def heading_font(size: int = 22) -> ctk.CTkFont:
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight="bold")


def body_font(size: int = 13) -> ctk.CTkFont:
    return ctk.CTkFont(family=FONT_FAMILY, size=size)


def stock_color(quantity: float, threshold: float) -> str:
    """Return a colour code for a stock level (green/orange/red)."""
    if quantity <= 0:
        return STOCK_OUT
    if quantity <= threshold:
        return STOCK_LOW
    return STOCK_OK


def set_appearance(mode: str) -> None:
    """Set light/dark mode globally ('light' or 'dark')."""
    ctk.set_appearance_mode(mode)
