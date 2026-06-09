"""Point of Sale — Sales screen.

شاشة نقطة البيع: إدخال الباركود، البحث عن المنتجات، سلة المشتريات، الخصم،
الضريبة، وإتمام البيع مع طباعة إيصال PDF اختياري.
"""

from __future__ import annotations

import os
from typing import Callable, Optional

import customtkinter as ctk

from database import models
from ui import theme
from ui.state import AppState
from ui.widgets import DataTable, ask_yesno, show_error, show_info
from utils import pdf_generator
from utils.dates import preset_range  # noqa: F401  (kept for parity / future use)
from utils.money import apply_percentage, format_money, to_cents


class SalesScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        # cart: list of dicts {product_id, name, quantity, unit_price (cents)}
        self.cart: list[dict] = []
        self._build()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(self, text="Point of Sale", font=theme.heading_font(24)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 6)
        )

        # Barcode / search bar
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=14, pady=4)
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text="Scan / Search:").grid(row=0, column=0, padx=(0, 6))
        self.search_entry = ctk.CTkEntry(
            bar, placeholder_text="Scan barcode or type product name, then Enter"
        )
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_entry.bind("<Return>", self._on_scan)
        ctk.CTkButton(bar, text="Add", width=80, command=self._on_scan).grid(
            row=0, column=2, padx=6
        )
        self.search_entry.focus_set()

        # Cart table
        self.cart_table = DataTable(
            self,
            columns=[
                ("name", "Product", 220),
                ("qty", "Qty", 70),
                ("price", "Unit Price", 110),
                ("total", "Line Total", 120),
            ],
        )
        self.cart_table.grid(row=2, column=0, sticky="nsew", padx=(14, 6), pady=6)

        # Cart action buttons
        cart_actions = ctk.CTkFrame(self, fg_color="transparent")
        cart_actions.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 8))
        ctk.CTkButton(cart_actions, text="Edit Qty", command=self._edit_qty).pack(
            side="left", padx=4
        )
        ctk.CTkButton(
            cart_actions, text="Remove", fg_color=theme.DANGER, command=self._remove_selected
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            cart_actions, text="Clear Cart", fg_color=theme.MUTED, command=self._clear_cart
        ).pack(side="left", padx=4)

        # Totals panel
        self._build_totals_panel()

    def _build_totals_panel(self) -> None:
        panel = ctk.CTkFrame(self)
        panel.grid(row=2, column=1, rowspan=2, sticky="nsew", padx=(6, 14), pady=6)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(panel, text="Order Summary", font=theme.heading_font(18)).pack(
            pady=(12, 8)
        )

        # Discount controls
        disc = ctk.CTkFrame(panel, fg_color="transparent")
        disc.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(disc, text="Discount").pack(side="left")
        self.discount_value = ctk.CTkEntry(disc, width=80)
        self.discount_value.insert(0, "0")
        self.discount_value.pack(side="right")
        self.discount_type = ctk.CTkOptionMenu(
            disc, values=["%", "fixed"], width=80, command=lambda _v: self._recompute()
        )
        self.discount_type.pack(side="right", padx=6)
        self.discount_value.bind("<KeyRelease>", lambda _e: self._recompute())

        self.lbl_subtotal = self._summary_row(panel, "Subtotal")
        self.lbl_discount = self._summary_row(panel, "Discount")
        self.lbl_tax = self._summary_row(panel, f"Tax ({self.state.tax_rate}%)")
        self.lbl_total = self._summary_row(panel, "TOTAL", big=True)

        ctk.CTkLabel(panel, text="Payment Method").pack(anchor="w", padx=14, pady=(10, 0))
        self.payment = ctk.CTkOptionMenu(panel, values=["cash", "card", "other"])
        self.payment.pack(fill="x", padx=14, pady=4)

        ctk.CTkButton(
            panel,
            text="Complete Sale",
            fg_color=theme.SUCCESS,
            height=44,
            command=self._complete_sale,
        ).pack(fill="x", padx=14, pady=(14, 4))
        ctk.CTkButton(
            panel,
            text="Cancel Sale",
            fg_color=theme.DANGER,
            command=self._clear_cart,
        ).pack(fill="x", padx=14, pady=4)

        self._recompute()

    def _summary_row(self, parent, label: str, big: bool = False) -> ctk.CTkLabel:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(6 if big else 2))
        font = theme.heading_font(18) if big else theme.body_font(13)
        ctk.CTkLabel(row, text=label, font=font).pack(side="left")
        value = ctk.CTkLabel(row, text="—", font=font)
        value.pack(side="right")
        return value

    # ------------------------------------------------------------------
    # Cart operations
    # ------------------------------------------------------------------
    def on_show(self) -> None:
        """Called whenever the screen becomes visible."""
        self.lbl_tax.master.master  # no-op to keep references
        self.search_entry.focus_set()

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
                self._open_picker(matches)
                self.search_entry.delete(0, "end")
                return
        if product is None:
            show_error("Not found", f"No product matches '{term}'.")
            self.search_entry.delete(0, "end")
            return
        self._add_to_cart(product)
        self.search_entry.delete(0, "end")

    def _open_picker(self, matches) -> None:
        ProductPicker(self, matches, on_pick=self._add_to_cart, currency=self.state.currency)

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
                    "unit_price": int(product["sell_price"]),
                }
            )
        self._render_cart()

    def _render_cart(self) -> None:
        rows = []
        for i, line in enumerate(self.cart):
            line_total = int(round(line["unit_price"] * line["quantity"]))
            rows.append(
                {
                    "_iid": str(line["product_id"]),
                    "name": line["name"],
                    "qty": f"{line['quantity']:g}",
                    "price": format_money(line["unit_price"], self.state.currency),
                    "total": format_money(line_total, self.state.currency),
                }
            )
        self.cart_table.set_rows(rows)
        self._recompute()

    def _selected_line(self) -> Optional[dict]:
        row = self.cart_table.selected_row()
        if not row:
            return None
        pid = int(row["_iid"])
        return next((ln for ln in self.cart if ln["product_id"] == pid), None)

    def _edit_qty(self) -> None:
        line = self._selected_line()
        if not line:
            show_error("Edit", "Select a cart item first.")
            return
        QuantityDialog(self, line["quantity"], on_set=lambda q: self._set_qty(line, q))

    def _set_qty(self, line: dict, qty: float) -> None:
        if qty <= 0:
            self.cart.remove(line)
        else:
            line["quantity"] = qty
        self._render_cart()

    def _remove_selected(self) -> None:
        line = self._selected_line()
        if line:
            self.cart.remove(line)
            self._render_cart()

    def _clear_cart(self) -> None:
        if self.cart and not ask_yesno("Clear Cart", "Remove all items from the cart?"):
            return
        self.cart.clear()
        self._render_cart()

    # ------------------------------------------------------------------
    # Totals + completion
    # ------------------------------------------------------------------
    def _compute_totals(self) -> dict:
        subtotal = int(round(sum(ln["unit_price"] * ln["quantity"] for ln in self.cart)))
        discount = self._discount_cents(subtotal)
        taxable = max(subtotal - discount, 0)
        tax = apply_percentage(taxable, self.state.tax_rate)
        total = taxable + tax
        return {"subtotal": subtotal, "discount": discount, "tax": tax, "total": total}

    def _discount_cents(self, subtotal: int) -> int:
        raw = self.discount_value.get().strip() or "0"
        try:
            val = float(raw)
        except ValueError:
            return 0
        if val < 0:
            return 0
        if self.discount_type.get() == "%":
            return apply_percentage(subtotal, min(val, 100))
        return min(to_cents(val), subtotal)

    def _recompute(self) -> None:
        t = self._compute_totals()
        cur = self.state.currency
        self.lbl_subtotal.configure(text=format_money(t["subtotal"], cur))
        self.lbl_discount.configure(text=format_money(t["discount"], cur))
        self.lbl_tax.configure(text=format_money(t["tax"], cur))
        self.lbl_total.configure(text=format_money(t["total"], cur))

    def _complete_sale(self) -> None:
        if not self.cart:
            show_error("Complete Sale", "The cart is empty.")
            return
        # Stock validation
        for line in self.cart:
            product = models.get_product(self.state.conn, line["product_id"])
            if product is None:
                show_error("Complete Sale", f"Product '{line['name']}' no longer exists.")
                return
            if product["stock_quantity"] < line["quantity"]:
                if not ask_yesno(
                    "Low Stock",
                    f"Only {product['stock_quantity']:g} of '{line['name']}' in stock. "
                    "Sell anyway (stock will go negative)?",
                ):
                    return
        t = self._compute_totals()
        try:
            sale_id = models.record_sale(
                self.state.conn,
                self.state.store_id,
                [
                    {
                        "product_id": ln["product_id"],
                        "quantity": ln["quantity"],
                        "unit_price": ln["unit_price"],
                    }
                    for ln in self.cart
                ],
                discount=t["discount"],
                tax_amount=t["tax"],
                payment_method=self.payment.get(),
                user_id=self.state.user_id,
            )
        except Exception as exc:  # surface a friendly message, not a raw trace
            show_error("Complete Sale", f"Could not save the sale:\n{exc}")
            return

        self._offer_receipt(sale_id, t)
        self.cart.clear()
        self.discount_value.delete(0, "end")
        self.discount_value.insert(0, "0")
        self._render_cart()
        self.search_entry.focus_set()

    def _offer_receipt(self, sale_id: int, totals: dict) -> None:
        if not pdf_generator.is_pdf_available():
            show_info("Sale Complete", f"Sale #{sale_id} saved successfully.")
            return
        if not ask_yesno("Sale Complete", f"Sale #{sale_id} saved. Print PDF receipt?"):
            return
        from database.db_manager import default_data_dir

        receipts_dir = os.path.join(default_data_dir(), "receipts")
        os.makedirs(receipts_dir, exist_ok=True)
        path = os.path.join(receipts_dir, f"receipt_{sale_id}.pdf")
        sale = models.get_sale(self.state.conn, sale_id)
        items = models.get_sale_items(self.state.conn, sale_id)
        try:
            pdf_generator.generate_receipt(
                path,
                store=dict(self.state.store),
                sale=dict(sale),
                items=[dict(i) for i in items],
            )
            show_info("Receipt", f"Receipt saved to:\n{path}")
        except Exception as exc:
            show_error("Receipt", f"Could not create receipt:\n{exc}")


class ProductPicker(ctk.CTkToplevel):
    def __init__(self, master, products, on_pick: Callable, currency: str) -> None:
        super().__init__(master)
        self.title("Select Product")
        self.geometry("520x420")
        self.grab_set()
        self.on_pick = on_pick
        self.bind("<Escape>", lambda _e: self.destroy())
        table = DataTable(
            self,
            columns=[("name", "Product", 240), ("price", "Price", 120), ("stock", "Stock", 90)],
            on_double_click=self._pick,
        )
        table.pack(fill="both", expand=True, padx=10, pady=10)
        self._by_iid = {}
        rows = []
        for p in products:
            rows.append(
                {
                    "_iid": str(p["id"]),
                    "name": p["name"],
                    "price": format_money(int(p["sell_price"]), currency),
                    "stock": f"{p['stock_quantity']:g}",
                }
            )
            self._by_iid[str(p["id"])] = p
        table.set_rows(rows)
        self.table = table

    def _pick(self, row: dict) -> None:
        product = self._by_iid.get(row["_iid"])
        if product is not None:
            self.on_pick(product)
            self.destroy()


class QuantityDialog(ctk.CTkToplevel):
    def __init__(self, master, current: float, on_set: Callable[[float], None]) -> None:
        super().__init__(master)
        self.title("Set Quantity")
        self.geometry("280x160")
        self.grab_set()
        self.on_set = on_set
        self.bind("<Escape>", lambda _e: self.destroy())
        ctk.CTkLabel(self, text="Quantity").pack(pady=(20, 6))
        self.entry = ctk.CTkEntry(self)
        self.entry.insert(0, f"{current:g}")
        self.entry.pack(pady=4)
        self.entry.focus_set()
        self.entry.bind("<Return>", lambda _e: self._submit())
        ctk.CTkButton(self, text="Set", command=self._submit).pack(pady=14)

    def _submit(self) -> None:
        try:
            qty = float(self.entry.get().strip())
        except ValueError:
            show_error("Quantity", "Enter a valid number.")
            return
        self.on_set(qty)
        self.destroy()
