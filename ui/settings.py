"""Settings screen: store profile, users, backup/restore and theme.

شاشة الإعدادات: تعديل بيانات المتجر، إدارة المستخدمين، الضريبة والعملة،
نسخ احتياطي/استعادة قاعدة البيانات، وتبديل السمة (فاتح/داكن).
"""

from __future__ import annotations

import shutil
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

import i18n
from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import DataTable, ask_yesno, show_error, show_info


class SettingsScreen(ctk.CTkFrame):
    def __init__(
        self,
        master,
        state: AppState,
        navigate: Callable[[str], None],
        on_theme_change: Callable[[str], None],
        on_store_updated: Callable[[], None],
        on_language_change: Callable[[str], None],
    ) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self.on_theme_change = on_theme_change
        self.on_store_updated = on_store_updated
        self.on_language_change = on_language_change
        self._build()

    def _build(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self._build_store_tab(self.tabs.add(t("settings.tab_store")))
        if self.state.is_admin:
            self._build_users_tab(self.tabs.add(t("settings.tab_users")))
        self._build_backup_tab(self.tabs.add(t("settings.tab_prefs")))

    # ----- Store profile ---------------------------------------------
    def _build_store_tab(self, tab) -> None:
        store = self.state.store
        admin = self.state.is_admin

        def field(label: str, default: str) -> ctk.CTkEntry:
            ctk.CTkLabel(tab, text=label, anchor="w").pack(fill="x", padx=20, pady=(8, 0))
            e = ctk.CTkEntry(tab, width=320)
            e.insert(0, default)
            if not admin:
                e.configure(state="disabled")
            e.pack(anchor="w", padx=20)
            return e

        ctk.CTkLabel(tab, text=t("settings.store_profile"), font=theme.heading_font(20)).pack(
            anchor="w", padx=20, pady=10
        )
        self.s_name = field(t("settings.f_name"), store["name"])
        self.s_address = field(t("settings.f_address"), store["address"] or "")
        self.s_phone = field(t("settings.f_phone"), store["phone"] or "")
        self.s_currency = field(t("settings.f_currency"), store["currency"])
        self.s_tax = field(t("settings.f_tax"), str(store["tax_rate"]))
        if admin:
            ctk.CTkButton(tab, text=t("common.save"), command=self._save_store, height=40).pack(
                anchor="w", padx=20, pady=16
            )
        else:
            ctk.CTkLabel(
                tab, text=t("settings.only_admin"), text_color=theme.MUTED
            ).pack(anchor="w", padx=20, pady=10)

    def _save_store(self) -> None:
        name = self.s_name.get().strip()
        if not name:
            show_error(t("settings.validation_title"), t("settings.store_name_required"))
            return
        try:
            tax = float(self.s_tax.get().strip() or "0")
            if tax < 0:
                raise ValueError
        except ValueError:
            show_error(t("settings.validation_title"), t("settings.tax_invalid"))
            return
        models.update_store(
            self.state.conn,
            self.state.store_id,
            name,
            self.s_address.get().strip(),
            self.s_phone.get().strip(),
            self.s_currency.get().strip() or "$",
            tax,
        )
        self.state.store = models.get_store(self.state.conn, self.state.store_id)
        self.on_store_updated()
        show_info(t("nav.settings"), t("settings.store_updated"))

    # ----- Users ------------------------------------------------------
    def _build_users_tab(self, tab) -> None:
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(tab, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=6)
        ctk.CTkLabel(bar, text=t("settings.users"), font=theme.heading_font(18)).pack(side="left", padx=6)
        ctk.CTkButton(bar, text=t("common.add_plus"), width=80, command=self._add_user).pack(side="right", padx=3)
        ctk.CTkButton(bar, text=t("common.edit"), width=70, command=self._edit_user).pack(side="right", padx=3)
        ctk.CTkButton(
            bar, text=t("common.delete"), width=80, fg_color=theme.DANGER, command=self._delete_user
        ).pack(side="right", padx=3)

        self.users_table = DataTable(
            tab, columns=[("username", t("settings.col_username"), 220), ("role", t("settings.col_role"), 120)]
        )
        self.users_table.grid(row=1, column=0, sticky="nsew")
        self._refresh_users()

    def _refresh_users(self) -> None:
        users = models.list_users(self.state.conn, self.state.store_id)
        self.users_table.set_rows(
            [{"_iid": str(u["id"]), "username": u["username"], "role": u["role"]} for u in users]
        )

    def _selected_user_id(self) -> Optional[int]:
        row = self.users_table.selected_row()
        return int(row["_iid"]) if row else None

    def _add_user(self) -> None:
        UserForm(self, self.state, on_saved=self._refresh_users)

    def _edit_user(self) -> None:
        uid = self._selected_user_id()
        if uid is None:
            show_error(t("common.edit"), t("settings.select_user_edit"))
            return
        users = {u["id"]: u for u in models.list_users(self.state.conn, self.state.store_id)}
        UserForm(self, self.state, on_saved=self._refresh_users, user=users[uid])

    def _delete_user(self) -> None:
        uid = self._selected_user_id()
        if uid is None:
            show_error(t("common.delete"), t("settings.select_user_delete"))
            return
        if uid == self.state.user_id:
            show_error(t("common.delete"), t("settings.cannot_delete_self"))
            return
        if models.count_users(self.state.conn, self.state.store_id) <= 1:
            show_error(t("common.delete"), t("settings.cannot_delete_last"))
            return
        if ask_yesno(t("common.delete"), t("settings.delete_user_confirm")):
            models.delete_user(self.state.conn, uid)
            self._refresh_users()

    # ----- Backup & theme --------------------------------------------
    def _build_backup_tab(self, tab) -> None:
        ctk.CTkLabel(tab, text=t("settings.appearance"), font=theme.heading_font(18)).pack(
            anchor="w", padx=20, pady=(14, 4)
        )
        self.theme_switch = ctk.CTkSegmentedButton(
            tab, values=["light", "dark"], command=self._toggle_theme
        )
        self.theme_switch.set(ctk.get_appearance_mode().lower())
        self.theme_switch.pack(anchor="w", padx=20, pady=4)

        # Language selector — switches the whole UI between en / fr / ar.
        ctk.CTkLabel(tab, text=t("settings.language"), font=theme.heading_font(18)).pack(
            anchor="w", padx=20, pady=(16, 4)
        )
        self._lang_labels = {code: name for code, name in i18n.available_languages()}
        self._lang_codes = {name: code for code, name in self._lang_labels.items()}
        self.lang_menu = ctk.CTkOptionMenu(
            tab,
            values=list(self._lang_labels.values()),
            command=self._on_language_select,
        )
        self.lang_menu.set(self._lang_labels.get(i18n.get_language(), "English"))
        self.lang_menu.pack(anchor="w", padx=20, pady=4)

        ctk.CTkLabel(tab, text=t("settings.db_backup"), font=theme.heading_font(18)).pack(
            anchor="w", padx=20, pady=(20, 4)
        )
        ctk.CTkLabel(
            tab,
            text=t("settings.backup_note"),
            justify="left",
            text_color=theme.MUTED,
        ).pack(anchor="w", padx=20)
        btns = ctk.CTkFrame(tab, fg_color="transparent")
        btns.pack(anchor="w", padx=20, pady=10)
        ctk.CTkButton(btns, text=t("settings.backup_export"), command=self._backup).pack(side="left", padx=4)
        ctk.CTkButton(
            btns, text=t("settings.restore_import"), fg_color=theme.WARNING, command=self._restore
        ).pack(side="left", padx=4)

    def _toggle_theme(self, value: str) -> None:
        self.on_theme_change(value)

    def _on_language_select(self, label: str) -> None:
        code = self._lang_codes.get(label)
        if code and code != i18n.get_language():
            self.on_language_change(code)

    def _backup(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".db", filetypes=[("SQLite DB", "*.db")], initialfile="pos_backup.db"
        )
        if not path:
            return
        try:
            # Ensure WAL contents are flushed before copying.
            self.state.conn.commit()
            self.state.conn.execute("PRAGMA wal_checkpoint(FULL);")
            shutil.copyfile(self.state.db.db_path, path)
        except Exception as exc:
            show_error(t("settings.backup_title"), t("settings.backup_failed", err=exc))
            return
        show_info(t("settings.backup_title"), t("settings.backup_done", path=path))

    def _restore(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db"), ("All", "*.*")])
        if not path:
            return
        if not ask_yesno(
            t("settings.restore_title"),
            t("settings.restore_confirm"),
        ):
            return
        try:
            self.state.conn.commit()
            shutil.copyfile(path, self.state.db.db_path)
        except Exception as exc:
            show_error(t("settings.restore_title"), t("settings.restore_failed", err=exc))
            return
        show_info(
            t("settings.restore_title"),
            t("settings.restore_done"),
        )


class UserForm(ctk.CTkToplevel):
    def __init__(self, master, state: AppState, on_saved: Callable[[], None], user=None) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.user = user
        self.title(t("settings.user_edit") if user else t("settings.user_add"))
        self.geometry("340x360")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._build()

    def _build(self) -> None:
        u = self.user
        ctk.CTkLabel(self, text=self.title(), font=theme.heading_font(18)).pack(pady=12)
        ctk.CTkLabel(self, text=t("settings.f_username"), anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        self.username = ctk.CTkEntry(self)
        self.username.pack(fill="x", padx=20)
        if u:
            self.username.insert(0, u["username"])
        ctk.CTkLabel(
            self,
            text=t("settings.f_password") + (t("settings.f_password_keep") if u else t("settings.f_password_req")),
            anchor="w",
        ).pack(fill="x", padx=20, pady=(6, 0))
        self.password = ctk.CTkEntry(self, show="*")
        self.password.pack(fill="x", padx=20)
        ctk.CTkLabel(self, text=t("settings.f_role"), anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        self.role = ctk.CTkOptionMenu(self, values=["cashier", "admin"])
        self.role.set(u["role"] if u else "cashier")
        self.role.pack(fill="x", padx=20)
        ctk.CTkButton(self, text=t("common.save"), height=40, command=self._save).pack(
            fill="x", padx=20, pady=16
        )

    def _save(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        if not username:
            show_error(t("settings.validation_title"), t("settings.username_required"))
            return
        try:
            if self.user:
                models.update_user(
                    self.state.conn,
                    self.user["id"],
                    username,
                    self.role.get(),
                    password or None,
                )
            else:
                if not password:
                    show_error(t("settings.validation_title"), t("settings.password_required"))
                    return
                models.create_user(
                    self.state.conn, self.state.store_id, username, password, self.role.get()
                )
        except Exception as exc:
            show_error(t("common.save"), t("settings.save_user_failed", err=exc))
            return
        self.on_saved()
        self.destroy()
