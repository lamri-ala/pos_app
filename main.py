"""POS & Inventory Management — application entry point.

نقطة الدخول للتطبيق: إدارة التنقل بين الشاشات (إدارة المتاجر، تسجيل الدخول،
النافذة الرئيسية مع الشريط الجانبي).
"""

from __future__ import annotations

import customtkinter as ctk

import i18n
from database import models
from database.db_manager import DBManager
from i18n import t
from ui import theme
from ui.dashboard import DashboardScreen
from ui.login import LoginScreen
from ui.products import ProductsScreen
from ui.purchases import PurchasesScreen
from ui.reports import ReportsScreen
from ui.sales import SalesScreen
from ui.settings import SettingsScreen
from ui.state import AppState
from ui.store_manager import StoreManagerScreen
from ui.suppliers import SuppliersScreen


class POSApp(ctk.CTk):
    def __init__(self, db: DBManager | None = None) -> None:
        super().__init__()
        i18n.init()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.title(t("app.title"))
        self.geometry("1366x768")
        self.minsize(1100, 650)

        self.state_data = AppState(db=db or DBManager())
        self._container = ctk.CTkFrame(self, fg_color="transparent")
        self._container.pack(fill="both", expand=True)
        self._main_window = None

        self._show_store_manager()

    # ------------------------------------------------------------------
    # Top-level navigation between phases
    # ------------------------------------------------------------------
    def _clear_container(self) -> None:
        for w in self._container.winfo_children():
            w.destroy()

    def _show_store_manager(self) -> None:
        self.state_data.store_id = None
        self.state_data.store = None
        self.state_data.clear_session()
        self._clear_container()
        StoreManagerScreen(
            self._container, self.state_data, on_store_selected=self._on_store_selected
        ).pack(fill="both", expand=True)

    def _on_store_selected(self, store_id: int) -> None:
        self.state_data.store_id = store_id
        self.state_data.store = models.get_store(self.state_data.conn, store_id)
        self._show_login()

    def _show_login(self) -> None:
        self._clear_container()
        LoginScreen(
            self._container,
            self.state_data,
            on_login_success=self._show_main,
            on_back=self._show_store_manager,
        ).pack(fill="both", expand=True)

    def _show_main(self) -> None:
        self._clear_container()
        self._main_window = MainWindow(
            self._container,
            self.state_data,
            on_logout=self._show_login,
            on_switch_store=self._show_store_manager,
        )
        self._main_window.pack(fill="both", expand=True)

    def reload_main(self) -> None:
        """Rebuild the main window in place (e.g. after a language change)."""
        if self._main_window is not None:
            self._show_main()


class MainWindow(ctk.CTkFrame):
    """Main application shell with sidebar navigation and content area."""

    def __init__(self, master, state: AppState, on_logout, on_switch_store) -> None:
        super().__init__(master)
        self.state = state
        self.on_logout = on_logout
        self.on_switch_store = on_switch_store
        self.screens: dict[str, ctk.CTkFrame] = {}
        self.current: str | None = None
        self._build()
        self._bind_shortcuts()
        self.navigate("dashboard")

    def _build(self) -> None:
        # Mirror the layout for right-to-left languages (Arabic): sidebar on
        # the right, content on the left.
        rtl = i18n.is_rtl()
        self._sidebar_col = 1 if rtl else 0
        self._content_col = 0 if rtl else 1
        self.grid_columnconfigure(self._content_col, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar — dark slate background
        sidebar = ctk.CTkFrame(self, width=210, corner_radius=0, fg_color=theme.SECONDARY)
        sidebar.grid(row=0, column=self._sidebar_col, sticky="ns" + ("e" if rtl else "w"))
        sidebar.grid_propagate(False)

        anchor = "e" if i18n.is_rtl() else "w"
        ctk.CTkLabel(
            sidebar, text=self.state.store["name"], font=theme.heading_font(18),
            text_color="#f1f5f9",
        ).pack(pady=(20, 2), padx=10)
        ctk.CTkLabel(
            sidebar,
            text=f"{self.state.username} ({self.state.role})",
            text_color="#94a3b8",
        ).pack(pady=(0, 14))

        # Cashiers only get the Sales screen + (limited) reports per spec.
        nav_items = [
            ("dashboard", f"🏠 {t('nav.dashboard')}", True),
            ("sales", f"🛒 {t('nav.sales')}", True),
            ("purchases", f"📦 {t('nav.purchases')}", self.state.is_admin),
            ("products", f"🏷 {t('nav.products')}", self.state.is_admin),
            ("suppliers", f"🚚 {t('nav.suppliers')}", self.state.is_admin),
            ("reports", f"📊 {t('nav.reports')}", self.state.is_admin),
            ("settings", f"⚙ {t('nav.settings')}", True),
        ]
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        for key, label, visible in nav_items:
            if not visible:
                continue
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                anchor=anchor,
                fg_color="transparent",
                text_color="#e2e8f0",
                hover_color=theme.PRIMARY_HOVER,
                command=lambda k=key: self.navigate(k),
            )
            btn.pack(fill="x", padx=10, pady=3)
            self._nav_buttons[key] = btn

        # Bottom actions
        ctk.CTkButton(
            sidebar, text=t("nav.switch_store"), fg_color=theme.MUTED, command=self.on_switch_store
        ).pack(side="bottom", fill="x", padx=10, pady=(4, 10))
        ctk.CTkButton(
            sidebar, text=t("nav.logout"), fg_color=theme.DANGER, command=self._logout
        ).pack(side="bottom", fill="x", padx=10, pady=4)

        # Content area
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=self._content_col, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

    def _bind_shortcuts(self) -> None:
        top = self.winfo_toplevel()
        top.bind("<F2>", lambda _e: self.navigate("sales"))
        top.bind("<F5>", lambda _e: self._refresh_current())

    def _refresh_current(self) -> None:
        screen = self.screens.get(self.current) if self.current else None
        if screen and hasattr(screen, "refresh"):
            screen.refresh()

    def _create_screen(self, key: str) -> ctk.CTkFrame:
        if key == "dashboard":
            return DashboardScreen(self.content, self.state, self.navigate)
        if key == "sales":
            return SalesScreen(self.content, self.state, self.navigate)
        if key == "purchases":
            return PurchasesScreen(self.content, self.state, self.navigate)
        if key == "products":
            return ProductsScreen(self.content, self.state, self.navigate)
        if key == "suppliers":
            return SuppliersScreen(self.content, self.state, self.navigate)
        if key == "reports":
            return ReportsScreen(self.content, self.state, self.navigate)
        if key == "settings":
            return SettingsScreen(
                self.content,
                self.state,
                self.navigate,
                on_theme_change=self._change_theme,
                on_store_updated=self._on_store_updated,
                on_language_change=self._change_language,
            )
        raise ValueError(f"Unknown screen: {key}")

    def navigate(self, key: str) -> None:
        # Guard: cashiers cannot reach admin-only screens.
        if key not in self._nav_buttons and key != "dashboard":
            key = "dashboard"
        if self.current and self.current in self.screens:
            self.screens[self.current].grid_forget()
        if key not in self.screens:
            self.screens[key] = self._create_screen(key)
        screen = self.screens[key]
        screen.grid(row=0, column=0, sticky="nsew")
        self.current = key
        # Highlight active nav button
        for k, btn in self._nav_buttons.items():
            btn.configure(fg_color=theme.PRIMARY if k == key else "transparent")
        if hasattr(screen, "on_show"):
            screen.on_show()
        elif hasattr(screen, "refresh"):
            screen.refresh()

    def _change_theme(self, mode: str) -> None:
        theme.set_appearance(mode)
        # Rebuild screens so ttk tables pick up new colours.
        for screen in self.screens.values():
            screen.destroy()
        self.screens.clear()
        current = self.current or "dashboard"
        self.current = None
        self.navigate(current)

    def _change_language(self, lang: str) -> None:
        i18n.set_language(lang)
        # Re-show the whole main window so every label picks up the new language.
        top = self.winfo_toplevel()
        if isinstance(top, POSApp):
            top.title(t("app.title"))
            top.reload_main()

    def _on_store_updated(self) -> None:
        # Recreate dashboard/sales so currency/tax labels refresh.
        for key in ("dashboard", "sales"):
            if key in self.screens:
                self.screens[key].destroy()
                del self.screens[key]

    def _logout(self) -> None:
        self.state.clear_session()
        self.on_logout()


def main() -> None:
    app = POSApp()
    app.mainloop()


if __name__ == "__main__":
    main()
