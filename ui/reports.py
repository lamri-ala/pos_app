"""Reports screen: sales, purchases, profit and inventory with export.

شاشة التقارير: تقارير المبيعات والمشتريات والأرباح والمخزون، مع فلاتر التواريخ
وإمكانية التصدير إلى PDF أو Excel.
"""

from __future__ import annotations

from decimal import Decimal
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import DataTable, show_error, show_info
from utils import excel_exporter, pdf_generator
from utils.dates import custom_range, preset_range
from utils.money import format_money


class ReportsScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self._start, self._end = preset_range("month")
        self._chart_canvas = None
        # Holds the latest computed data for export
        self._export_payload: dict = {}
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text=t("reports.title"), font=theme.heading_font(24)).grid(
            row=0, column=0, sticky="w", padx=16, pady=(12, 4)
        )

        # Filter bar
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=12, pady=4)
        ctk.CTkLabel(bar, text=t("reports.range")).pack(side="left", padx=(0, 6))
        # Map translated preset labels back to canonical range keys.
        self._preset_map = {
            t("reports.preset_today"): "today",
            t("reports.preset_week"): "week",
            t("reports.preset_month"): "month",
            t("reports.preset_year"): "year",
        }
        self._preset_custom = t("reports.preset_custom")
        self.preset = ctk.CTkOptionMenu(
            bar,
            values=list(self._preset_map.keys()) + [self._preset_custom],
            command=self._on_preset,
        )
        self.preset.set(t("reports.preset_month"))
        self.preset.pack(side="left")
        self.from_entry = ctk.CTkEntry(bar, placeholder_text="YYYY-MM-DD", width=110)
        self.to_entry = ctk.CTkEntry(bar, placeholder_text="YYYY-MM-DD", width=110)
        self.from_entry.pack(side="left", padx=(10, 4))
        self.to_entry.pack(side="left", padx=4)
        ctk.CTkButton(bar, text=t("common.apply"), width=70, command=self._apply_custom).pack(side="left", padx=6)
        ctk.CTkButton(bar, text=t("reports.export_pdf"), width=100, command=self._export_pdf).pack(side="right", padx=4)
        ctk.CTkButton(bar, text=t("reports.export_excel"), width=110, command=self._export_excel).pack(side="right", padx=4)

        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=2, column=0, sticky="nsew", padx=10, pady=8)
        # Map translated tab names back to canonical keys for export.
        self._tab_keys = {
            t("reports.tab_sales"): "sales",
            t("reports.tab_purchases"): "purchases",
            t("reports.tab_profit"): "profit",
            t("reports.tab_inventory"): "inventory",
        }
        self.tab_sales = self.tabs.add(t("reports.tab_sales"))
        self.tab_purchases = self.tabs.add(t("reports.tab_purchases"))
        self.tab_profit = self.tabs.add(t("reports.tab_profit"))
        self.tab_inventory = self.tabs.add(t("reports.tab_inventory"))

    def _on_preset(self, choice: str) -> None:
        if choice in self._preset_map:
            self._start, self._end = preset_range(self._preset_map[choice])
            self.refresh()

    def _apply_custom(self) -> None:
        try:
            self._start, self._end = custom_range(
                self.from_entry.get().strip(), self.to_entry.get().strip()
            )
        except ValueError as exc:
            show_error(t("reports.date_range_title"), t("reports.invalid_range", err=exc))
            return
        self.preset.set(self._preset_custom)
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        self._render_sales()
        self._render_purchases()
        self._render_profit()
        self._render_inventory()

    # ------------------------------------------------------------------
    @staticmethod
    def _clear(frame) -> None:
        for w in frame.winfo_children():
            w.destroy()

    def _metric(self, parent, label: str, value: str) -> None:
        card = ctk.CTkFrame(parent)
        card.pack(side="left", padx=6, pady=6)
        ctk.CTkLabel(card, text=label, text_color=theme.MUTED).pack(padx=14, pady=(8, 0))
        ctk.CTkLabel(card, text=value, font=theme.heading_font(20)).pack(padx=14, pady=(0, 8))

    # ----- Sales tab --------------------------------------------------
    def _render_sales(self) -> None:
        self._clear(self.tab_sales)
        tab = self.tab_sales
        cur = self.state.currency
        summary = models.sales_summary(self.state.conn, self.state.store_id, self._start, self._end)
        metrics = ctk.CTkFrame(tab, fg_color="transparent")
        metrics.pack(fill="x")
        self._metric(metrics, t("reports.revenue"), format_money(int(summary["revenue"]), cur))
        self._metric(metrics, t("reports.sales"), str(summary["num_sales"]))
        self._metric(metrics, t("reports.avg_sale"), format_money(int(summary["avg_sale"]), cur))

        best = models.best_selling_products(self.state.conn, self.state.store_id, self._start, self._end)
        body = ctk.CTkFrame(tab, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        table = DataTable(
            body,
            columns=[
                ("name", t("reports.best_sellers"), 200),
                ("qty", t("reports.qty"), 80),
                ("rev", t("reports.revenue"), 120),
            ],
        )
        table.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        best_rows = [
            {
                "name": r["name"],
                "qty": f"{r['qty']:g}",
                "rev": format_money(int(r["revenue"]), cur),
            }
            for r in best
        ]
        table.set_rows(best_rows)

        breakdown = models.payment_method_breakdown(
            self.state.conn, self.state.store_id, self._start, self._end
        )
        self._pie_chart(
            body,
            labels=[b["payment_method"] for b in breakdown],
            sizes=[int(b["total"]) for b in breakdown],
            title=t("reports.payment_methods"),
            column=1,
        )
        self._export_payload["sales"] = {
            "headers": [t("reports.best_sellers"), t("reports.qty"), t("reports.revenue")],
            "rows": [[r["name"], r["qty"], r["rev"]] for r in best_rows],
            "summary": {
                t("reports.revenue"): format_money(int(summary["revenue"]), cur),
                t("reports.sales"): summary["num_sales"],
                t("reports.avg_sale"): format_money(int(summary["avg_sale"]), cur),
            },
        }

    # ----- Purchases tab ---------------------------------------------
    def _render_purchases(self) -> None:
        self._clear(self.tab_purchases)
        tab = self.tab_purchases
        cur = self.state.currency
        summary = models.purchases_summary(self.state.conn, self.state.store_id, self._start, self._end)
        metrics = ctk.CTkFrame(tab, fg_color="transparent")
        metrics.pack(fill="x")
        self._metric(metrics, t("reports.total_spent"), format_money(int(summary["spent"]), cur))
        self._metric(metrics, t("reports.purchases"), str(summary["num_purchases"]))

        suppliers = models.supplier_breakdown(self.state.conn, self.state.store_id, self._start, self._end)
        most = models.most_purchased_products(self.state.conn, self.state.store_id, self._start, self._end)
        body = ctk.CTkFrame(tab, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure((0, 1), weight=1)
        body.grid_rowconfigure(0, weight=1)

        sup_table = DataTable(
            body,
            columns=[
                ("name", t("reports.supplier"), 180),
                ("num", t("reports.orders"), 80),
                ("total", t("reports.total"), 120),
            ],
        )
        sup_table.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        sup_table.set_rows(
            [
                {"name": s["name"], "num": s["num"], "total": format_money(int(s["total"] or 0), cur)}
                for s in suppliers
            ]
        )
        prod_table = DataTable(body, columns=[("name", t("reports.most_purchased"), 200), ("qty", t("reports.qty"), 90)])
        prod_table.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        prod_table.set_rows([{"name": m["name"], "qty": f"{m['qty']:g}"} for m in most])

        self._export_payload["purchases"] = {
            "headers": [t("reports.supplier"), t("reports.orders"), t("reports.total")],
            "rows": [[s["name"], s["num"], format_money(int(s["total"] or 0), cur)] for s in suppliers],
            "summary": {
                t("reports.total_spent"): format_money(int(summary["spent"]), cur),
                t("reports.purchases"): summary["num_purchases"],
            },
        }

    # ----- Profit tab -------------------------------------------------
    def _render_profit(self) -> None:
        self._clear(self.tab_profit)
        tab = self.tab_profit
        cur = self.state.currency
        row = models.profit_report(self.state.conn, self.state.store_id, self._start, self._end)
        revenue = int(row["revenue"])
        cost = int(row["cost"])
        profit = revenue - cost
        margin = (Decimal(profit) / Decimal(revenue) * 100) if revenue else Decimal(0)

        metrics = ctk.CTkFrame(tab, fg_color="transparent")
        metrics.pack(fill="x")
        self._metric(metrics, t("reports.revenue"), format_money(revenue, cur))
        self._metric(metrics, t("reports.cost_cogs"), format_money(cost, cur))
        self._metric(metrics, t("reports.gross_profit"), format_money(profit, cur))
        self._metric(metrics, t("reports.margin"), f"{margin:.1f}%")

        self._pie_chart(
            tab,
            labels=[t("reports.cost"), t("reports.profit")] if profit >= 0
            else [t("reports.cost"), t("reports.loss")],
            sizes=[cost, abs(profit)],
            title=t("reports.cost_vs_profit"),
            pack=True,
        )
        self._export_payload["profit"] = {
            "headers": [t("reports.metric"), t("reports.value")],
            "rows": [
                [t("reports.revenue"), format_money(revenue, cur)],
                [t("reports.cost_cogs"), format_money(cost, cur)],
                [t("reports.gross_profit"), format_money(profit, cur)],
                [t("reports.margin"), f"{margin:.1f}%"],
            ],
        }

    # ----- Inventory tab ---------------------------------------------
    def _render_inventory(self) -> None:
        self._clear(self.tab_inventory)
        tab = self.tab_inventory
        cur = self.state.currency
        val = models.inventory_value(self.state.conn, self.state.store_id)
        low = models.low_stock_products(self.state.conn, self.state.store_id)
        zero = models.zero_stock_products(self.state.conn, self.state.store_id)

        metrics = ctk.CTkFrame(tab, fg_color="transparent")
        metrics.pack(fill="x")
        self._metric(metrics, t("reports.stock_value_cost"), format_money(int(val["cost_value"]), cur))
        self._metric(metrics, t("reports.stock_value_retail"), format_money(int(val["retail_value"]), cur))
        self._metric(metrics, t("reports.low_stock"), str(len(low)))
        self._metric(metrics, t("reports.out_of_stock"), str(len(zero)))

        table = DataTable(
            tab,
            columns=[
                ("name", t("reports.low_zero_item"), 240),
                ("stock", t("reports.stock"), 90),
                ("thr", t("reports.threshold"), 100),
            ],
        )
        table.pack(fill="both", expand=True, padx=4, pady=6)
        rows = []
        for p in low:
            tag = "out" if p["stock_quantity"] <= 0 else "low"
            rows.append(
                {
                    "name": p["name"],
                    "stock": f"{p['stock_quantity']:g}",
                    "thr": f"{p['low_stock_threshold']:g}",
                    "_tags": (tag,),
                }
            )
        table.set_rows(rows)
        self._export_payload["inventory"] = {
            "headers": [t("reports.low_zero_item"), t("reports.stock"), t("reports.threshold")],
            "rows": [[r["name"], r["stock"], r["thr"]] for r in rows],
            "summary": {
                t("reports.stock_value_cost"): format_money(int(val["cost_value"]), cur),
                t("reports.stock_value_retail"): format_money(int(val["retail_value"]), cur),
                t("reports.out_of_stock"): len(zero),
            },
        }

    # ------------------------------------------------------------------
    def _pie_chart(self, parent, labels, sizes, title, column=None, pack=False) -> None:
        dark = ctk.get_appearance_mode() == "Dark"
        face = "#1f2937" if dark else "#ffffff"
        text_color = "#f9fafb" if dark else "#111827"
        fig = Figure(figsize=(4, 3), dpi=100, facecolor=face)
        ax = fig.add_subplot(111)
        ax.set_facecolor(face)
        filtered = [(lbl, s) for lbl, s in zip(labels, sizes) if s and s > 0]
        if filtered:
            labels2, sizes2 = zip(*filtered)
            ax.pie(sizes2, labels=labels2, autopct="%1.0f%%", textprops={"color": text_color})
        else:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", color=text_color)
        ax.set_title(title, color=text_color)
        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        widget = canvas.get_tk_widget()
        if pack:
            widget.pack(fill="both", expand=True, padx=4, pady=4)
        else:
            widget.grid(row=0, column=column, sticky="nsew", padx=4, pady=4)

    # ----- Export -----------------------------------------------------
    def _current_tab_key(self) -> str:
        name = self.tabs.get()
        return self._tab_keys.get(name, "sales")

    def _export_pdf(self) -> None:
        if not pdf_generator.is_pdf_available():
            show_error(t("reports.export_title"), t("reports.pdf_unavailable"))
            return
        key = self._current_tab_key()
        payload = self._export_payload.get(key, {})
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")], initialfile=f"{key}_report.pdf"
        )
        if not path:
            return
        sections = []
        if payload.get("summary"):
            sections.append(
                {
                    "heading": "Summary",
                    "headers": ["Metric", "Value"],
                    "rows": [[k, v] for k, v in payload["summary"].items()],
                }
            )
        sections.append(
            {"heading": "Details", "headers": payload.get("headers", []), "rows": payload.get("rows", [])}
        )
        try:
            pdf_generator.generate_report(
                path, title=f"{key.title()} Report ({self._start[:10]} → {self._end[:10]})", sections=sections
            )
        except Exception as exc:
            show_error(t("reports.export_title"), t("reports.pdf_failed", err=exc))
            return
        show_info(t("reports.export_title"), t("reports.pdf_saved", path=path))

    def _export_excel(self) -> None:
        if not excel_exporter.is_excel_available():
            show_error(t("reports.export_title"), t("reports.excel_unavailable"))
            return
        key = self._current_tab_key()
        payload = self._export_payload.get(key, {})
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")], initialfile=f"{key}_report.xlsx"
        )
        if not path:
            return
        sheets = []
        if payload.get("summary"):
            sheets.append(
                {
                    "title": "Summary",
                    "headers": ["Metric", "Value"],
                    "rows": [[k, v] for k, v in payload["summary"].items()],
                }
            )
        sheets.append(
            {"title": key.title(), "headers": payload.get("headers", []), "rows": payload.get("rows", [])}
        )
        try:
            excel_exporter.export_sheets(path, sheets)
        except Exception as exc:
            show_error(t("reports.export_title"), t("reports.excel_failed", err=exc))
            return
        show_info(t("reports.export_title"), t("reports.excel_saved", path=path))
