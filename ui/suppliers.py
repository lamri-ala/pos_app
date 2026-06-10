"""Suppliers management screen with CRUD and purchase history.

شاشة إدارة المورّدين: إضافة/تعديل/حذف وعرض سجل المشتريات لكل مورّد.
"""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import DataTable, ask_yesno, show_error
from utils.money import format_money


class SuppliersScreen(ctk.CTkFrame):
    def __init__(self, master, state: AppState, navigate: Callable[[str], None]) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=8)
        ctk.CTkLabel(toolbar, text=t("suppliers.title"), font=theme.heading_font(22)).pack(side="left")
        ctk.CTkButton(toolbar, text=t("common.add_plus"), width=80, command=self._add).pack(side="right", padx=3)
        ctk.CTkButton(toolbar, text=t("common.edit"), width=70, command=self._edit).pack(side="right", padx=3)
        ctk.CTkButton(
            toolbar, text=t("common.delete"), width=80, fg_color=theme.DANGER, command=self._delete
        ).pack(side="right", padx=3)

        self.table = DataTable(
            self,
            columns=[
                ("name", t("suppliers.col_name"), 180),
                ("phone", t("suppliers.col_phone"), 120),
                ("email", t("suppliers.col_email"), 160),
            ],
            on_select=self._on_select,
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=(10, 6), pady=(0, 10))

        self.history = ctk.CTkScrollableFrame(self, label_text=t("suppliers.purchase_history"))
        self.history.grid(row=1, column=1, sticky="nsew", padx=(6, 10), pady=(0, 10))

    def refresh(self) -> None:
        suppliers = models.list_suppliers(self.state.conn, self.state.store_id)
        self.table.set_rows(
            [
                {
                    "_iid": str(s["id"]),
                    "name": s["name"],
                    "phone": s["phone"] or "",
                    "email": s["email"] or "",
                }
                for s in suppliers
            ]
        )

    def _selected_id(self) -> Optional[int]:
        row = self.table.selected_row()
        return int(row["_iid"]) if row else None

    def _on_select(self, row: dict) -> None:
        for w in self.history.winfo_children():
            w.destroy()
        purchases = models.supplier_purchase_history(self.state.conn, int(row["_iid"]))
        if not purchases:
            ctk.CTkLabel(self.history, text=t("suppliers.no_purchases"), text_color=theme.MUTED).pack(pady=10)
            return
        for p in purchases:
            line = ctk.CTkFrame(self.history)
            line.pack(fill="x", pady=3, padx=2)
            ctk.CTkLabel(line, text=f"#{p['id']}  {p['date'][:16]}", anchor="w").pack(
                side="left", padx=8, pady=4
            )
            ctk.CTkLabel(
                line,
                text=format_money(int(p["total_amount"]), self.state.currency),
                anchor="e",
            ).pack(side="right", padx=8)

    def _add(self) -> None:
        SupplierForm(self, self.state, on_saved=self.refresh)

    def _edit(self) -> None:
        sid = self._selected_id()
        if sid is None:
            show_error(t("common.edit"), t("suppliers.select_first_edit"))
            return
        suppliers = {s["id"]: s for s in models.list_suppliers(self.state.conn, self.state.store_id)}
        SupplierForm(self, self.state, on_saved=self.refresh, supplier=suppliers[sid])

    def _delete(self) -> None:
        sid = self._selected_id()
        if sid is None:
            show_error(t("common.delete"), t("suppliers.select_first_delete"))
            return
        if ask_yesno(t("common.delete"), t("suppliers.delete_confirm")):
            models.delete_supplier(self.state.conn, sid)
            self.refresh()


class SupplierForm(ctk.CTkToplevel):
    def __init__(self, master, state: AppState, on_saved: Callable[[], None], supplier=None) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.supplier = supplier
        self.title(t("suppliers.form_edit") if supplier else t("suppliers.form_add"))
        self.geometry("360x380")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._build()

    def _field(self, label: str, default: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(self, text=label, anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        entry = ctk.CTkEntry(self)
        entry.pack(fill="x", padx=20)
        if default:
            entry.insert(0, default)
        return entry

    def _build(self) -> None:
        s = self.supplier
        ctk.CTkLabel(self, text=self.title(), font=theme.heading_font(18)).pack(pady=12)
        self.name = self._field(t("suppliers.f_name"), s["name"] if s else "")
        self.phone = self._field(t("suppliers.f_phone"), s["phone"] if s else "")
        self.email = self._field(t("suppliers.f_email"), s["email"] if s else "")
        self.address = self._field(t("suppliers.f_address"), s["address"] if s else "")
        ctk.CTkButton(self, text=t("common.save"), height=40, command=self._save).pack(
            fill="x", padx=20, pady=16
        )

    def _save(self) -> None:
        name = self.name.get().strip()
        if not name:
            show_error(t("settings.validation_title"), t("suppliers.name_required"))
            return
        if self.supplier:
            models.update_supplier(
                self.state.conn,
                self.supplier["id"],
                name,
                self.phone.get().strip(),
                self.email.get().strip(),
                self.address.get().strip(),
            )
        else:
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
