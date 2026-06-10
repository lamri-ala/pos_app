"""Point of Sale — Purchase screen.

شاشة الشراء: نفس نمط شاشة البيع، مع اختيار المورّد وإضافة مورّد جديد، وتحديث
المخزون بالزيادة عند الإتمام.
"""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from database import models
from i18n import t
from ui import theme
from ui.sales import ProductPicker, QuantityDialog
from ui.state import AppState
from ui.widgets import DataTable, ask_yesno, show_error, show_info
from utils.money import format_money, to_cents


class PurchasesScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self.cart: list[dict] = []  # {product_id, name, quantity, unit_cost}
        self._suppliers: list = []
        self._build()
        self.refresh_suppliers()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(self, text=t("purchases.title"), font=theme.heading_font(24)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 6)
        )

        # Supplier selector
        sup = ctk.CTkFrame(self, fg_color="transparent")
        sup.grid(row=1, column=0, columnspan=2, sticky="ew", padx=14, pady=4)
        ctk.CTkLabel(sup, text=t("purchases.supplier")).pack(side="left", padx=(0, 6))
        self.supplier_menu = ctk.CTkOptionMenu(sup, values=[t("common.none")], width=240)
        self.supplier_menu.pack(side="left")
        ctk.CTkButton(sup, text=t("purchases.new_supplier"), width=130, command=self._add_supplier).pack(
            side="left", padx=8
        )

        # Search bar
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, columnspan=2, sticky="ew", padx=14, pady=4)
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text=t("sales.scan_search")).grid(row=0, column=0, padx=(0, 6))
        self.search_entry = ctk.CTkEntry(bar, placeholder_text=t("purchases.scan_placeholder"))
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_entry.bind("<Return>", self._on_scan)
        ctk.CTkButton(bar, text=t("common.add"), width=80, command=self._on_scan).grid(row=0, column=2, padx=6)

        # Cart table
        self.cart_table = DataTable(
            self,
            columns=[
                ("name", t("sales.col_product"), 220),
                ("qty", t("sales.col_qty"), 70),
                ("cost", t("purchases.col_unit_cost"), 110),
                ("total", t("sales.col_line_total"), 120),
            ],
        )
        self.cart_table.grid(row=3, column=0, sticky="nsew", padx=(14, 6), pady=6)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 8))
        ctk.CTkButton(actions, text=t("sales.edit_qty"), command=self._edit_qty).pack(side="left", padx=4)
        ctk.CTkButton(actions, text=t("purchases.edit_cost"), command=self._edit_cost).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text=t("common.remove"), fg_color=theme.DANGER, command=self._remove_selected
        ).pack(side="left", padx=4)

        self._build_panel()

    def _build_panel(self) -> None:
        panel = ctk.CTkFrame(self)
        panel.grid(row=3, column=1, rowspan=2, sticky="nsew", padx=(6, 14), pady=6)
        ctk.CTkLabel(panel, text=t("purchases.summary"), font=theme.heading_font(18)).pack(pady=(12, 8))
        row = ctk.CTkFrame(panel, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(row, text=t("sales.total"), font=theme.heading_font(18)).pack(side="left")
        self.lbl_total = ctk.CTkLabel(row, text="—", font=theme.heading_font(18))
        self.lbl_total.pack(side="right")

        ctk.CTkButton(
            panel, text=t("purchases.complete"), fg_color=theme.SUCCESS, height=44,
            command=self._complete,
        ).pack(fill="x", padx=14, pady=(14, 4))
        ctk.CTkButton(
            panel, text=t("common.clear"), fg_color=theme.MUTED, command=self._clear
        ).pack(fill="x", padx=14, pady=4)

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self.refresh_suppliers()
        self.search_entry.focus_set()

    def refresh_suppliers(self) -> None:
        self._suppliers = models.list_suppliers(self.state.conn, self.state.store_id)
        names = [t("common.none")] + [s["name"] for s in self._suppliers]
        self.supplier_menu.configure(values=names)
        self.supplier_menu.set(t("common.none"))

    def _selected_supplier_id(self) -> Optional[int]:
        name = self.supplier_menu.get()
        for s in self._suppliers:
            if s["name"] == name:
                return s["id"]
        return None

    def _add_supplier(self) -> None:
        SupplierQuickDialog(self, self.state, on_saved=self.refresh_suppliers)

    def _on_scan(self, _event=None) -> None:
        term = self.search_entry.get().strip()
        if not term:
            return
        product = models.get_product_by_barcode(self.state.conn, self.state.store_id, term)
        if product is None:
            matches = models.list_products(self.state.conn, self.state.store_id, search=term)
            if len(matches) == 1:
                product = matches[0]
            elif len(matches) > 1:
                ProductPicker(self, matches, on_pick=self._add_to_cart, currency=self.state.currency)
                self.search_entry.delete(0, "end")
                return
        if product is None:
            show_error(t("sales.not_found_title"), t("sales.not_found", term=term))
            self.search_entry.delete(0, "end")
            return
        self._add_to_cart(product)
        self.search_entry.delete(0, "end")

    def _add_to_cart(self, product, quantity: float = 1) -> None:
        for line in self.cart:
            if line["product_id"] == product["id"]:
                line["quantity"] += quantity
                break
        else:
            self.cart.append(
                {
                    "product_id": product["id"],
                    "name": product["name"],
                    "quantity": quantity,
                    "unit_cost": int(product["cost_price"]),
                }
            )
        self._render()

    def _render(self) -> None:
        rows = []
        total = 0
        for line in self.cart:
            lt = int(round(line["unit_cost"] * line["quantity"]))
            total += lt
            rows.append(
                {
                    "_iid": str(line["product_id"]),
                    "name": line["name"],
                    "qty": f"{line['quantity']:g}",
                    "cost": format_money(line["unit_cost"], self.state.currency),
                    "total": format_money(lt, self.state.currency),
                }
            )
        self.cart_table.set_rows(rows)
        self.lbl_total.configure(text=format_money(total, self.state.currency))

    def _selected_line(self) -> Optional[dict]:
        row = self.cart_table.selected_row()
        if not row:
            return None
        pid = int(row["_iid"])
        return next((ln for ln in self.cart if ln["product_id"] == pid), None)

    def _edit_qty(self) -> None:
        line = self._selected_line()
        if not line:
            show_error(t("common.edit"), t("purchases.select_item_first"))
            return
        QuantityDialog(self, line["quantity"], on_set=lambda q: self._set_qty(line, q))

    def _set_qty(self, line: dict, qty: float) -> None:
        if qty <= 0:
            self.cart.remove(line)
        else:
            line["quantity"] = qty
        self._render()

    def _edit_cost(self) -> None:
        line = self._selected_line()
        if not line:
            show_error(t("common.edit"), t("purchases.select_item_first"))
            return
        CostDialog(self, line["unit_cost"], on_set=lambda c: self._set_cost(line, c))

    def _set_cost(self, line: dict, cost_cents: int) -> None:
        line["unit_cost"] = cost_cents
        self._render()

    def _remove_selected(self) -> None:
        line = self._selected_line()
        if line:
            self.cart.remove(line)
            self._render()

    def _clear(self) -> None:
        if self.cart and not ask_yesno(t("common.clear"), t("purchases.clear_confirm")):
            return
        self.cart.clear()
        self._render()

    def _complete(self) -> None:
        if not self.cart:
            show_error(t("purchases.dialog_title"), t("purchases.empty_cart"))
            return
        try:
            purchase_id = models.record_purchase(
                self.state.conn,
                self.state.store_id,
                [
                    {
                        "product_id": ln["product_id"],
                        "quantity": ln["quantity"],
                        "unit_cost": ln["unit_cost"],
                    }
                    for ln in self.cart
                ],
                supplier_id=self._selected_supplier_id(),
            )
        except Exception as exc:
            show_error(t("purchases.dialog_title"), t("purchases.could_not_save", err=exc))
            return
        show_info(t("purchases.dialog_title"), t("purchases.saved", id=purchase_id))
        self.cart.clear()
        self._render()
        self.search_entry.focus_set()


class CostDialog(ctk.CTkToplevel):
    def __init__(self, master, current_cents: int, on_set: Callable[[int], None]) -> None:
        super().__init__(master)
        self.title(t("purchases.set_unit_cost_title"))
        self.geometry("280x160")
        self.grab_set()
        self.on_set = on_set
        self.bind("<Escape>", lambda _e: self.destroy())
        ctk.CTkLabel(self, text=t("purchases.unit_cost")).pack(pady=(20, 6))
        self.entry = ctk.CTkEntry(self)
        self.entry.insert(0, f"{from_cents_safe(current_cents)}")
        self.entry.pack(pady=4)
        self.entry.focus_set()
        self.entry.bind("<Return>", lambda _e: self._submit())
        ctk.CTkButton(self, text=t("common.set"), command=self._submit).pack(pady=14)

    def _submit(self) -> None:
        try:
            cents = to_cents(self.entry.get().strip())
            if cents < 0:
                raise ValueError
        except ValueError:
            show_error(t("purchases.cost_title"), t("purchases.cost_invalid"))
            return
        self.on_set(cents)
        self.destroy()


class SupplierQuickDialog(ctk.CTkToplevel):
    def __init__(self, master, state: AppState, on_saved: Callable[[], None]) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.title(t("suppliers.new_supplier_title"))
        self.geometry("360x340")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        ctk.CTkLabel(self, text=t("suppliers.new_supplier_title"), font=theme.heading_font(18)).pack(pady=12)
        self.name = self._field(t("suppliers.f_name"))
        self.phone = self._field(t("suppliers.f_phone"))
        self.email = self._field(t("suppliers.f_email"))
        self.address = self._field(t("suppliers.f_address"))
        ctk.CTkButton(self, text=t("common.save"), command=self._save).pack(pady=16, padx=20, fill="x")

    def _field(self, label: str) -> ctk.CTkEntry:
        ctk.CTkLabel(self, text=label, anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        entry = ctk.CTkEntry(self)
        entry.pack(fill="x", padx=20)
        return entry

    def _save(self) -> None:
        name = self.name.get().strip()
        if not name:
            show_error(t("settings.validation_title"), t("suppliers.name_required"))
            return
        models.create_supplier(
            self.state.conn,
            self.state.store_id,
            name,
            self.phone.get().strip(),
            self.email.get().strip(),
            self.address.get().strip(),
        )
        self.on_saved()
        self.destroy()


def from_cents_safe(cents: int) -> str:
    from utils.money import from_cents

    return f"{from_cents(cents)}"
