"""Products & Inventory management screen (with category sub-tab).

شاشة إدارة المنتجات والمخزون: بحث، فرز، إضافة/تعديل/حذف، استيراد CSV، توليد
باركود، ومؤشر مستوى المخزون بالألوان. تبويب فرعي لإدارة الفئات.
"""

from __future__ import annotations

import csv
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import DataTable, ask_yesno, show_error, show_info
from utils import barcode_utils
from utils.money import format_money, from_cents, to_cents


class ProductsScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.tab_products = self.tabs.add(t("products.tab_products"))
        self.tab_categories = self.tabs.add(t("products.tab_categories"))
        self._build_products_tab()
        self._build_categories_tab()

    # ------------------------------------------------------------------
    # Products tab
    # ------------------------------------------------------------------
    def _build_products_tab(self) -> None:
        tab = self.tab_products
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        toolbar = ctk.CTkFrame(tab, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=6)
        toolbar.grid_columnconfigure(1, weight=1)
        self.search = ctk.CTkEntry(toolbar, placeholder_text=t("products.search_placeholder"))
        self.search.grid(row=0, column=1, sticky="ew", padx=6)
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())
        ctk.CTkButton(toolbar, text=t("common.add_plus"), width=80, command=self._add).grid(row=0, column=2, padx=3)
        ctk.CTkButton(toolbar, text=t("common.edit"), width=70, command=self._edit).grid(row=0, column=3, padx=3)
        ctk.CTkButton(
            toolbar, text=t("common.delete"), width=80, fg_color=theme.DANGER, command=self._delete
        ).grid(row=0, column=4, padx=3)
        ctk.CTkButton(toolbar, text=t("products.import_csv"), width=110, command=self._import_csv).grid(
            row=0, column=5, padx=3
        )

        self.table = DataTable(
            tab,
            columns=[
                ("name", t("products.col_name"), 200),
                ("barcode", t("products.col_barcode"), 130),
                ("category", t("products.col_category"), 120),
                ("cost", t("products.col_cost"), 90),
                ("sell", t("products.col_sell"), 90),
                ("stock", t("products.col_stock"), 90),
            ],
            on_double_click=lambda _r: self._edit(),
        )
        self.table.grid(row=1, column=0, sticky="nsew")

        legend = ctk.CTkFrame(tab, fg_color="transparent")
        legend.grid(row=2, column=0, sticky="w", pady=4)
        for label, color in (
            (t("products.legend_in_stock"), theme.STOCK_OK),
            (t("products.legend_low"), theme.STOCK_LOW),
            (t("products.legend_out"), theme.STOCK_OUT),
        ):
            ctk.CTkLabel(legend, text=f"● {label}", text_color=color).pack(side="left", padx=8)

    def refresh(self) -> None:
        term = self.search.get().strip() if hasattr(self, "search") else ""
        products = models.list_products(self.state.conn, self.state.store_id, search=term)
        rows = []
        for p in products:
            tag = self._stock_tag(p["stock_quantity"], p["low_stock_threshold"])
            rows.append(
                {
                    "_iid": str(p["id"]),
                    "name": p["name"],
                    "barcode": p["barcode"] or "",
                    "category": p["category_name"] or "",
                    "cost": format_money(int(p["cost_price"]), self.state.currency),
                    "sell": format_money(int(p["sell_price"]), self.state.currency),
                    "stock": f"{p['stock_quantity']:g}",
                    "_tags": (tag,),
                }
            )
        self.table.set_rows(rows)

    @staticmethod
    def _stock_tag(qty: float, threshold: float) -> str:
        if qty <= 0:
            return "out"
        if qty <= threshold:
            return "low"
        return "ok"

    def _selected_id(self) -> Optional[int]:
        row = self.table.selected_row()
        return int(row["_iid"]) if row else None

    def _add(self) -> None:
        ProductForm(self, self.state, on_saved=self.refresh)

    def _edit(self) -> None:
        pid = self._selected_id()
        if pid is None:
            show_error(t("common.edit"), t("products.select_first_edit"))
            return
        product = models.get_product(self.state.conn, pid)
        ProductForm(self, self.state, on_saved=self.refresh, product=product)

    def _delete(self) -> None:
        pid = self._selected_id()
        if pid is None:
            show_error(t("common.delete"), t("products.select_first_delete"))
            return
        product = models.get_product(self.state.conn, pid)
        if ask_yesno(t("common.delete"), t("products.delete_confirm", name=product["name"])):
            try:
                models.delete_product(self.state.conn, pid)
            except Exception as exc:
                show_error(t("common.delete"), t("products.delete_failed", err=exc))
                return
            self.refresh()

    def _import_csv(self) -> None:
        path = filedialog.askopenfilename(
            title=t("products.import_title"), filetypes=[("CSV", "*.csv"), ("All", "*.*")]
        )
        if not path:
            return
        try:
            count = self._do_import(path)
        except Exception as exc:
            show_error(t("products.import_title"), t("products.import_failed", err=exc))
            return
        show_info(t("products.import_title"), t("products.imported", count=count))
        self.refresh()

    def _do_import(self, path: str) -> int:
        """Import products from CSV.

        Expected headers: name, barcode, category, cost_price, sell_price,
        stock_quantity, low_stock_threshold, unit, description.
        """
        count = 0
        cat_cache = {c["name"]: c["id"] for c in models.list_categories(self.state.conn, self.state.store_id)}
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or "name" not in [f.strip() for f in reader.fieldnames]:
                raise ValueError("CSV must contain at least a 'name' column.")
            for raw in reader:
                row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
                name = row.get("name", "")
                if not name:
                    continue
                cat_name = row.get("category", "")
                category_id = None
                if cat_name:
                    if cat_name not in cat_cache:
                        cat_cache[cat_name] = models.create_category(
                            self.state.conn, self.state.store_id, cat_name
                        )
                    category_id = cat_cache[cat_name]
                models.create_product(
                    self.state.conn,
                    self.state.store_id,
                    name,
                    category_id=category_id,
                    description=row.get("description", ""),
                    barcode=row.get("barcode") or None,
                    unit=row.get("unit", "pcs") or "pcs",
                    cost_price=to_cents(row.get("cost_price", "0") or "0"),
                    sell_price=to_cents(row.get("sell_price", "0") or "0"),
                    stock_quantity=float(row.get("stock_quantity", "0") or "0"),
                    low_stock_threshold=float(row.get("low_stock_threshold", "0") or "0"),
                )
                count += 1
        return count

    # ------------------------------------------------------------------
    # Categories tab
    # ------------------------------------------------------------------
    def _build_categories_tab(self) -> None:
        tab = self.tab_categories
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(tab, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=6)
        bar.grid_columnconfigure(0, weight=1)
        self.cat_entry = ctk.CTkEntry(bar, placeholder_text=t("products.new_category_placeholder"))
        self.cat_entry.grid(row=0, column=0, sticky="ew", padx=6)
        ctk.CTkButton(bar, text=t("common.add"), width=70, command=self._add_category).grid(row=0, column=1, padx=3)
        ctk.CTkButton(
            bar, text=t("common.delete"), width=80, fg_color=theme.DANGER, command=self._delete_category
        ).grid(row=0, column=2, padx=3)

        self.cat_table = DataTable(tab, columns=[("name", t("products.col_category"), 300)])
        self.cat_table.grid(row=1, column=0, sticky="nsew")
        self.refresh_categories()

    def refresh_categories(self) -> None:
        cats = models.list_categories(self.state.conn, self.state.store_id)
        self.cat_table.set_rows([{"_iid": str(c["id"]), "name": c["name"]} for c in cats])

    def _add_category(self) -> None:
        name = self.cat_entry.get().strip()
        if not name:
            show_error(t("products.category_title"), t("products.cat_enter_name"))
            return
        try:
            models.create_category(self.state.conn, self.state.store_id, name)
        except Exception as exc:
            show_error(t("products.category_title"), t("products.cat_dup", err=exc))
            return
        self.cat_entry.delete(0, "end")
        self.refresh_categories()

    def _delete_category(self) -> None:
        row = self.cat_table.selected_row()
        if not row:
            show_error(t("products.category_title"), t("products.cat_select_first"))
            return
        if ask_yesno(t("common.delete"), t("products.cat_delete_confirm", name=row["name"])):
            models.delete_category(self.state.conn, int(row["_iid"]))
            self.refresh_categories()
            self.refresh()


class ProductForm(ctk.CTkToplevel):
    def __init__(self, master, state: AppState, on_saved: Callable[[], None], product=None) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.product = product
        self.title(t("products.form_edit") if product else t("products.form_add"))
        self.geometry("440x640")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._categories = models.list_categories(state.conn, state.store_id)
        self._build()

    def _field(self, label: str, default: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(self.scroll, text=label, anchor="w").pack(fill="x", padx=16, pady=(6, 0))
        entry = ctk.CTkEntry(self.scroll)
        entry.pack(fill="x", padx=16)
        if default:
            entry.insert(0, default)
        return entry

    def _build(self) -> None:
        self.scroll = ctk.CTkScrollableFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=4, pady=4)
        p = self.product
        self.name = self._field(t("products.f_name"), p["name"] if p else "")
        self.description = self._field(t("products.f_description"), p["description"] if p else "")

        # Barcode with generate button
        ctk.CTkLabel(self.scroll, text=t("products.f_barcode"), anchor="w").pack(fill="x", padx=16, pady=(6, 0))
        brow = ctk.CTkFrame(self.scroll, fg_color="transparent")
        brow.pack(fill="x", padx=16)
        brow.grid_columnconfigure(0, weight=1)
        self.barcode = ctk.CTkEntry(brow)
        self.barcode.grid(row=0, column=0, sticky="ew")
        if p and p["barcode"]:
            self.barcode.insert(0, p["barcode"])
        ctk.CTkButton(brow, text=t("products.generate"), width=90, command=self._generate_barcode).grid(
            row=0, column=1, padx=(6, 0)
        )

        # Category dropdown
        ctk.CTkLabel(self.scroll, text=t("products.f_category"), anchor="w").pack(fill="x", padx=16, pady=(6, 0))
        cat_names = [t("common.none")] + [c["name"] for c in self._categories]
        self.category = ctk.CTkOptionMenu(self.scroll, values=cat_names)
        self.category.pack(fill="x", padx=16)
        if p and p["category_id"]:
            for c in self._categories:
                if c["id"] == p["category_id"]:
                    self.category.set(c["name"])

        self.unit = self._field(t("products.f_unit"), p["unit"] if p else "pcs")
        self.cost = self._field(t("products.f_cost"), str(from_cents(p["cost_price"])) if p else "0")
        self.sell = self._field(t("products.f_sell"), str(from_cents(p["sell_price"])) if p else "0")
        self.stock = self._field(t("products.f_stock"), f"{p['stock_quantity']:g}" if p else "0")
        self.threshold = self._field(
            t("products.f_threshold"), f"{p['low_stock_threshold']:g}" if p else "0"
        )

        ctk.CTkButton(self, text=t("common.save"), height=40, command=self._save).pack(
            fill="x", padx=16, pady=10
        )

    def _generate_barcode(self) -> None:
        self.barcode.delete(0, "end")
        self.barcode.insert(0, barcode_utils.generate_ean13_number())

    def _category_id(self) -> Optional[int]:
        name = self.category.get()
        for c in self._categories:
            if c["name"] == name:
                return c["id"]
        return None

    def _save(self) -> None:
        name = self.name.get().strip()
        if not name:
            show_error(t("settings.validation_title"), t("products.name_required"))
            return
        try:
            cost = to_cents(self.cost.get().strip() or "0")
            sell = to_cents(self.sell.get().strip() or "0")
            stock = float(self.stock.get().strip() or "0")
            threshold = float(self.threshold.get().strip() or "0")
            if cost < 0 or sell < 0 or stock < 0 or threshold < 0:
                raise ValueError
        except ValueError:
            show_error(t("settings.validation_title"), t("products.numbers_invalid"))
            return
        barcode = self.barcode.get().strip() or None
        try:
            if self.product:
                models.update_product(
                    self.state.conn,
                    self.product["id"],
                    name=name,
                    category_id=self._category_id(),
                    description=self.description.get().strip(),
                    barcode=barcode,
                    unit=self.unit.get().strip() or "pcs",
                    cost_price=cost,
                    sell_price=sell,
                    stock_quantity=stock,
                    low_stock_threshold=threshold,
                )
            else:
                models.create_product(
                    self.state.conn,
                    self.state.store_id,
                    name,
                    category_id=self._category_id(),
                    description=self.description.get().strip(),
                    barcode=barcode,
                    unit=self.unit.get().strip() or "pcs",
                    cost_price=cost,
                    sell_price=sell,
                    stock_quantity=stock,
                    low_stock_threshold=threshold,
                )
        except Exception as exc:
            show_error(t("common.save"), t("products.save_failed", err=exc))
            return
        self.on_saved()
        self.destroy()
