"""Theme constants and small reusable UI helpers.

ثوابت الألوان والمكونات المعاد استخدامها في الواجهة.
"""

from __future__ import annotations

import customtkinter as ctk

# Brand palette — professional teal/slate
PRIMARY = "#0d9488"          # teal-600
PRIMARY_HOVER = "#0f766e"    # teal-700
SECONDARY = "#1e293b"       # slate-800 (sidebar, header)
SUCCESS = "#10b981"          # emerald-500
WARNING = "#f59e0b"          # amber-500
DANGER = "#ef4444"           # red-500
MUTED = "#64748b"            # slate-500
ACCENT = "#14b8a6"           # teal-400 (highlights)

# Stock-level indicator colours
STOCK_OK = "#10b981"      # emerald
STOCK_LOW = "#f59e0b"     # amber
STOCK_OUT = "#ef4444"     # red

FONT_FAMILY = "Segoe UI"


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
