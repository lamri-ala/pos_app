"""Store Manager screen: create, select and delete stores.

شاشة إدارة المتاجر: إنشاء، اختيار، وحذف المتاجر. تظهر عند بدء التشغيل.
"""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import ask_yesno, show_error


class StoreManagerScreen(ctk.CTkFrame):
    def __init__(
        self,
        master,
        state: AppState,
        on_store_selected: Callable[[int], None],
    ) -> None:
        super().__init__(master)
        self.state = state
        self.on_store_selected = on_store_selected
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkLabel(
            self, text=t("store.manager_title"), font=theme.heading_font(26)
        )
        header.grid(row=0, column=0, pady=(30, 10))

        self.list_frame = ctk.CTkScrollableFrame(self, label_text=t("store.your_stores"))
        self.list_frame.grid(row=1, column=0, padx=40, pady=10, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)

        add_btn = ctk.CTkButton(
            self,
            text=t("store.create_new"),
            command=self._open_create_dialog,
            fg_color=theme.SUCCESS,
            height=40,
        )
        add_btn.grid(row=2, column=0, pady=(10, 30))

    def refresh(self) -> None:
        for w in self.list_frame.winfo_children():
            w.destroy()
        stores = models.list_stores(self.state.conn)
        if not stores:
            ctk.CTkLabel(
                self.list_frame,
                text=t("store.none_yet"),
                text_color=theme.MUTED,
            ).grid(row=0, column=0, pady=20)
            return
        for i, store in enumerate(stores):
            self._store_row(i, store)

    def _store_row(self, index: int, store) -> None:
        row = ctk.CTkFrame(self.list_frame)
        row.grid(row=index, column=0, sticky="ew", pady=6, padx=4)
        row.grid_columnconfigure(0, weight=1)

        info = (
            f"{store['name']}\n"
            f"{store['address'] or '—'}  |  {store['phone'] or '—'}  |  "
            f"{store['currency']}  |  {t('store.tax_short', rate=store['tax_rate'])}"
        )
        ctk.CTkLabel(row, text=info, justify="left", anchor="w").grid(
            row=0, column=0, sticky="w", padx=10, pady=8
        )
        ctk.CTkButton(
            row,
            text=t("common.open"),
            width=80,
            command=lambda sid=store["id"]: self.on_store_selected(sid),
        ).grid(row=0, column=1, padx=4)
        ctk.CTkButton(
            row,
            text=t("common.delete"),
            width=80,
            fg_color=theme.DANGER,
            hover_color="#b91c1c",
            command=lambda s=store: self._delete_store(s),
        ).grid(row=0, column=2, padx=(4, 10))

    def _delete_store(self, store) -> None:
        if ask_yesno(
            t("store.delete_title"),
            t("store.delete_confirm", name=store["name"]),
        ):
            models.delete_store(self.state.conn, store["id"])
            self.refresh()

    def _open_create_dialog(self) -> None:
        StoreFormDialog(self, self.state, on_saved=self.refresh)


class StoreFormDialog(ctk.CTkToplevel):
    """Modal dialog to create a store (with a default admin user)."""

    def __init__(self, master, state: AppState, on_saved: Callable[[], None]) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.title(t("store.create_title"))
        self.geometry("420x520")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._build()

    def _field(self, parent, label: str, default: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", padx=20, pady=(8, 0))
        entry = ctk.CTkEntry(parent)
        entry.pack(fill="x", padx=20)
        if default:
            entry.insert(0, default)
        return entry

    def _build(self) -> None:
        ctk.CTkLabel(self, text=t("store.new_store"), font=theme.heading_font(20)).pack(pady=14)
        self.name = self._field(self, t("store.field_name"))
        self.address = self._field(self, t("store.field_address"))
        self.phone = self._field(self, t("store.field_phone"))
        self.currency = self._field(self, t("store.field_currency"), "$")
        self.tax = self._field(self, t("store.field_tax"), "0")
        ctk.CTkLabel(
            self,
            text=t("store.default_admin_note"),
            text_color=theme.MUTED,
            justify="left",
        ).pack(padx=20, pady=(14, 4), anchor="w")
        ctk.CTkButton(self, text=t("common.create"), command=self._save, height=40).pack(
            pady=16, padx=20, fill="x"
        )

    def _save(self) -> None:
        name = self.name.get().strip()
        if not name:
            show_error(t("settings.validation_title"), t("store.name_required"))
            return
        try:
            tax = float(self.tax.get().strip() or "0")
            if tax < 0:
                raise ValueError
        except ValueError:
            show_error(t("settings.validation_title"), t("settings.tax_invalid"))
            return
        currency = self.currency.get().strip() or "$"
        store_id = models.create_store(
            self.state.conn,
            name=name,
            address=self.address.get().strip(),
            phone=self.phone.get().strip(),
            currency=currency,
            tax_rate=tax,
        )
        # Seed a default admin so the store is immediately usable.
        models.create_user(self.state.conn, store_id, "admin", "admin", "admin")
        self.on_saved()
        self.destroy()
