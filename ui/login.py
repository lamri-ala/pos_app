"""Login screen for a selected store.

شاشة تسجيل الدخول لمتجر محدد. تتحقق من اسم المستخدم وكلمة المرور.
"""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from database import models
from i18n import t
from ui import theme
from ui.state import AppState
from ui.widgets import show_error


class LoginScreen(ctk.CTkFrame):
    def __init__(
        self,
        master,
        state: AppState,
        on_login_success: Callable[[], None],
        on_back: Callable[[], None],
    ) -> None:
        super().__init__(master)
        self.state = state
        self.on_login_success = on_login_success
        self.on_back = on_back
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(self, width=360)
        card.grid(row=0, column=0)

        store_name = self.state.store["name"] if self.state.store else ""
        ctk.CTkLabel(card, text=t("login.title"), font=theme.heading_font(26)).pack(
            pady=(26, 2), padx=40
        )
        ctk.CTkLabel(card, text=store_name, text_color=theme.MUTED).pack(pady=(0, 16))

        self.username = ctk.CTkEntry(card, placeholder_text=t("login.username"), width=280)
        self.username.pack(pady=8, padx=40)
        self.password = ctk.CTkEntry(
            card, placeholder_text=t("login.password"), show="*", width=280
        )
        self.password.pack(pady=8, padx=40)
        self.password.bind("<Return>", lambda _e: self._attempt_login())

        ctk.CTkButton(
            card, text=t("login.login"), command=self._attempt_login, width=280, height=40
        ).pack(pady=(16, 6), padx=40)
        ctk.CTkButton(
            card,
            text=t("login.back"),
            command=self.on_back,
            width=280,
            fg_color="transparent",
            text_color=theme.MUTED,
            hover_color="#374151",
        ).pack(pady=(0, 24), padx=40)

        self.username.focus_set()

    def _attempt_login(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        if not username or not password:
            show_error(t("login.dialog_title"), t("login.empty_fields"))
            return
        user = models.authenticate(
            self.state.conn, self.state.store_id, username, password
        )
        if not user:
            show_error(t("login.dialog_title"), t("login.invalid"))
            self.password.delete(0, "end")
            return
        self.state.user_id = user["id"]
        self.state.username = user["username"]
        self.state.role = user["role"]
        self.on_login_success()
