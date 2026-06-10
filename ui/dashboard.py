"""Dashboard / home screen.

لوحة المعلومات: مبيعات اليوم، عدد العمليات، أكثر المنتجات مبيعاً (رسم بياني)،
وتنبيهات نقص المخزون.
"""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from utils.dates import preset_range
from utils.money import format_money


class DashboardScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self._chart_canvas = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_columnconfigure((0, 1, 2), weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(self, text=t("dashboard.title"), font=theme.heading_font(26)).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=20, pady=(16, 8)
        )

        self.card_sales = self._metric_card(1, 0, t("dashboard.todays_sales"), "—")
        self.card_txn = self._metric_card(1, 1, t("dashboard.transactions_today"), "—")
        self.card_low = self._metric_card(1, 2, t("dashboard.low_stock_items"), "—", theme.WARNING)

        # Quick actions
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, columnspan=3, sticky="w", padx=18, pady=6)
        ctk.CTkButton(actions, text=t("dashboard.new_sale"), command=lambda: self.navigate("sales")).pack(
            side="left", padx=6
        )
        ctk.CTkButton(
            actions, text=t("dashboard.add_product"), command=lambda: self.navigate("products")
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            actions, text=t("dashboard.view_reports"), command=lambda: self.navigate("reports")
        ).pack(side="left", padx=6)

        # Chart + low-stock panel
        self.chart_frame = ctk.CTkFrame(self)
        self.chart_frame.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=(20, 10), pady=10)
        self.chart_frame.grid_rowconfigure(0, weight=1)
        self.chart_frame.grid_columnconfigure(0, weight=1)

        self.low_panel = ctk.CTkScrollableFrame(self, label_text=t("dashboard.low_stock_alerts"))
        self.low_panel.grid(row=3, column=2, sticky="nsew", padx=(10, 20), pady=10)

    def _metric_card(self, r: int, c: int, title: str, value: str, color: str = theme.PRIMARY):
        card = ctk.CTkFrame(self)
        card.grid(row=r, column=c, sticky="ew", padx=12, pady=8)
        ctk.CTkLabel(card, text=title, text_color=theme.MUTED).pack(anchor="w", padx=14, pady=(12, 0))
        value_lbl = ctk.CTkLabel(card, text=value, font=theme.heading_font(24), text_color=color)
        value_lbl.pack(anchor="w", padx=14, pady=(0, 12))
        return value_lbl

    def refresh(self) -> None:
        conn, sid = self.state.conn, self.state.store_id
        today = models.today_sales_total(conn, sid)
        self.card_sales.configure(text=format_money(int(today["total"]), self.state.currency))
        self.card_txn.configure(text=str(today["num"]))

        low = models.low_stock_products(conn, sid)
        self.card_low.configure(text=str(len(low)))
        self._render_low_panel(low)
        self._render_chart()

    def _render_low_panel(self, low) -> None:
        for w in self.low_panel.winfo_children():
            w.destroy()
        if not low:
            ctk.CTkLabel(self.low_panel, text=t("dashboard.all_good"), text_color=theme.SUCCESS).pack(
                pady=10
            )
            return
        for p in low:
            color = theme.stock_color(p["stock_quantity"], p["low_stock_threshold"])
            row = ctk.CTkFrame(self.low_panel)
            row.pack(fill="x", pady=3, padx=2)
            ctk.CTkLabel(row, text=p["name"], anchor="w").pack(side="left", padx=8, pady=4)
            ctk.CTkLabel(
                row, text=f"{p['stock_quantity']:g}", text_color=color, anchor="e"
            ).pack(side="right", padx=8)

    def _render_chart(self) -> None:
        if self._chart_canvas is not None:
            self._chart_canvas.get_tk_widget().destroy()
        start, end = preset_range("today")
        # Fall back to month if there are no sales today, so the chart is useful.
        top = models.best_selling_products(self.state.conn, self.state.store_id, start, end, 5)
        title = t("dashboard.top_today")
        if not top:
            start, end = preset_range("month")
            top = models.best_selling_products(self.state.conn, self.state.store_id, start, end, 5)
            title = t("dashboard.top_month")

        dark = ctk.get_appearance_mode() == "Dark"
        face = "#1f2937" if dark else "#ffffff"
        text_color = "#f9fafb" if dark else "#111827"
        fig = Figure(figsize=(5, 3.2), dpi=100, facecolor=face)
        ax = fig.add_subplot(111)
        ax.set_facecolor(face)
        if top:
            names = [r["name"] for r in top][::-1]
            qty = [r["qty"] for r in top][::-1]
            ax.barh(names, qty, color=theme.PRIMARY)
        else:
            ax.text(0.5, 0.5, "No sales data yet", ha="center", va="center", color=text_color)
            ax.set_xticks([])
            ax.set_yticks([])
        ax.set_title(title, color=text_color)
        ax.tick_params(colors=text_color)
        for spine in ax.spines.values():
            spine.set_color(text_color)
        fig.tight_layout()

        self._chart_canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self._chart_canvas.draw()
        self._chart_canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
