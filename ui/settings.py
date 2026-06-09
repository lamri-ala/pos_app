"""Settings screen: store profile, users, backup/restore and theme.

شاشة الإعدادات: تعديل بيانات المتجر، إدارة المستخدمين، الضريبة والعملة،
نسخ احتياطي/استعادة قاعدة البيانات، وتبديل السمة (فاتح/داكن).
"""

from __future__ import annotations

import shutil
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from database import models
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
    ) -> None:
        super().__init__(master)
        self.state = state
        self.navigate = navigate
        self.on_theme_change = on_theme_change
        self.on_store_updated = on_store_updated
        self._build()

    def _build(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self._build_store_tab(self.tabs.add("Store Profile"))
        if self.state.is_admin:
            self._build_users_tab(self.tabs.add("Users"))
        self._build_backup_tab(self.tabs.add("Backup & Theme"))

    # ----- Store profile ---------------------------------------------
    def _build_store_tab(self, t) -> None:
        store = self.state.store
        admin = self.state.is_admin

        def field(label: str, default: str) -> ctk.CTkEntry:
            ctk.CTkLabel(t, text=label, anchor="w").pack(fill="x", padx=20, pady=(8, 0))
            e = ctk.CTkEntry(t, width=320)
            e.insert(0, default)
            if not admin:
                e.configure(state="disabled")
            e.pack(anchor="w", padx=20)
            return e

        ctk.CTkLabel(t, text="Store Profile", font=theme.heading_font(20)).pack(
            anchor="w", padx=20, pady=10
        )
        self.s_name = field("Name", store["name"])
        self.s_address = field("Address", store["address"] or "")
        self.s_phone = field("Phone", store["phone"] or "")
        self.s_currency = field("Currency symbol", store["currency"])
        self.s_tax = field("Tax rate (%)", str(store["tax_rate"]))
        if admin:
            ctk.CTkButton(t, text="Save", command=self._save_store, height=40).pack(
                anchor="w", padx=20, pady=16
            )
        else:
            ctk.CTkLabel(
                t, text="Only admins can edit store settings.", text_color=theme.MUTED
            ).pack(anchor="w", padx=20, pady=10)

    def _save_store(self) -> None:
        name = self.s_name.get().strip()
        if not name:
            show_error("Validation", "Store name is required.")
            return
        try:
            tax = float(self.s_tax.get().strip() or "0")
            if tax < 0:
                raise ValueError
        except ValueError:
            show_error("Validation", "Tax rate must be a non-negative number.")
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
        show_info("Settings", "Store profile updated.")

    # ----- Users ------------------------------------------------------
    def _build_users_tab(self, t) -> None:
        t.grid_rowconfigure(1, weight=1)
        t.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(t, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=6)
        ctk.CTkLabel(bar, text="Users", font=theme.heading_font(18)).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="+ Add", width=80, command=self._add_user).pack(side="right", padx=3)
        ctk.CTkButton(bar, text="Edit", width=70, command=self._edit_user).pack(side="right", padx=3)
        ctk.CTkButton(
            bar, text="Delete", width=80, fg_color=theme.DANGER, command=self._delete_user
        ).pack(side="right", padx=3)

        self.users_table = DataTable(
            t, columns=[("username", "Username", 220), ("role", "Role", 120)]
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
            show_error("Edit", "Select a user first.")
            return
        users = {u["id"]: u for u in models.list_users(self.state.conn, self.state.store_id)}
        UserForm(self, self.state, on_saved=self._refresh_users, user=users[uid])

    def _delete_user(self) -> None:
        uid = self._selected_user_id()
        if uid is None:
            show_error("Delete", "Select a user first.")
            return
        if uid == self.state.user_id:
            show_error("Delete", "You cannot delete the currently logged-in user.")
            return
        if models.count_users(self.state.conn, self.state.store_id) <= 1:
            show_error("Delete", "Cannot delete the last remaining user.")
            return
        if ask_yesno("Delete", "Delete this user?"):
            models.delete_user(self.state.conn, uid)
            self._refresh_users()

    # ----- Backup & theme --------------------------------------------
    def _build_backup_tab(self, t) -> None:
        ctk.CTkLabel(t, text="Appearance", font=theme.heading_font(18)).pack(
            anchor="w", padx=20, pady=(14, 4)
        )
        self.theme_switch = ctk.CTkSegmentedButton(
            t, values=["light", "dark"], command=self._toggle_theme
        )
        self.theme_switch.set(ctk.get_appearance_mode().lower())
        self.theme_switch.pack(anchor="w", padx=20, pady=4)

        ctk.CTkLabel(t, text="Database Backup", font=theme.heading_font(18)).pack(
            anchor="w", padx=20, pady=(20, 4)
        )
        ctk.CTkLabel(
            t,
            text="Export creates a copy of the database file. Restore replaces it\n"
            "(a restart is recommended after restoring).",
            justify="left",
            text_color=theme.MUTED,
        ).pack(anchor="w", padx=20)
        btns = ctk.CTkFrame(t, fg_color="transparent")
        btns.pack(anchor="w", padx=20, pady=10)
        ctk.CTkButton(btns, text="Backup (Export .db)", command=self._backup).pack(side="left", padx=4)
        ctk.CTkButton(
            btns, text="Restore (Import .db)", fg_color=theme.WARNING, command=self._restore
        ).pack(side="left", padx=4)

    def _toggle_theme(self, value: str) -> None:
        self.on_theme_change(value)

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
            show_error("Backup", f"Backup failed:\n{exc}")
            return
        show_info("Backup", f"Database backed up to:\n{path}")

    def _restore(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db"), ("All", "*.*")])
        if not path:
            return
        if not ask_yesno(
            "Restore",
            "Restoring will OVERWRITE the current database with the selected file. Continue?",
        ):
            return
        try:
            self.state.conn.commit()
            shutil.copyfile(path, self.state.db.db_path)
        except Exception as exc:
            show_error("Restore", f"Restore failed:\n{exc}")
            return
        show_info(
            "Restore",
            "Database restored. Please restart the application to load the restored data.",
        )


class UserForm(ctk.CTkToplevel):
    def __init__(self, master, state: AppState, on_saved: Callable[[], None], user=None) -> None:
        super().__init__(master)
        self.state = state
        self.on_saved = on_saved
        self.user = user
        self.title("Edit User" if user else "Add User")
        self.geometry("340x360")
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._build()

    def _build(self) -> None:
        u = self.user
        ctk.CTkLabel(self, text=self.title(), font=theme.heading_font(18)).pack(pady=12)
        ctk.CTkLabel(self, text="Username *", anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        self.username = ctk.CTkEntry(self)
        self.username.pack(fill="x", padx=20)
        if u:
            self.username.insert(0, u["username"])
        ctk.CTkLabel(
            self,
            text="Password" + (" (leave blank to keep)" if u else " *"),
            anchor="w",
        ).pack(fill="x", padx=20, pady=(6, 0))
        self.password = ctk.CTkEntry(self, show="*")
        self.password.pack(fill="x", padx=20)
        ctk.CTkLabel(self, text="Role", anchor="w").pack(fill="x", padx=20, pady=(6, 0))
        self.role = ctk.CTkOptionMenu(self, values=["cashier", "admin"])
        self.role.set(u["role"] if u else "cashier")
        self.role.pack(fill="x", padx=20)
        ctk.CTkButton(self, text="Save", height=40, command=self._save).pack(
            fill="x", padx=20, pady=16
        )

    def _save(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        if not username:
            show_error("Validation", "Username is required.")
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
                    show_error("Validation", "Password is required for new users.")
                    return
                models.create_user(
                    self.state.conn, self.state.store_id, username, password, self.role.get()
                )
        except Exception as exc:
            show_error("Save", f"Could not save user (username may exist):\n{exc}")
            return
        self.on_saved()
        self.destroy()
