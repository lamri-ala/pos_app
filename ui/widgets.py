"""Reusable UI widgets and dialog helpers.

مكونات واجهة قابلة لإعادة الاستخدام: جدول بيانات ورسائل تنبيه.
"""

from __future__ import annotations

from tkinter import messagebox, ttk
from typing import Callable, Optional, Sequence

import customtkinter as ctk

from ui import theme


def show_error(title: str, message: str) -> None:
    messagebox.showerror(title, message)


def show_info(title: str, message: str) -> None:
    messagebox.showinfo(title, message)


def ask_yesno(title: str, message: str) -> bool:
    return bool(messagebox.askyesno(title, message))


class DataTable(ctk.CTkFrame):
    """A sortable table built on ttk.Treeview with consistent styling.

    جدول بيانات قابل للفرز مبني على ttk.Treeview.
    """

    def __init__(
        self,
        master,
        columns: Sequence[tuple[str, str, int]],
        on_select: Optional[Callable[[dict], None]] = None,
        on_double_click: Optional[Callable[[dict], None]] = None,
        **kwargs,
    ) -> None:
        super().__init__(master, **kwargs)
        self._column_ids = [c[0] for c in columns]
        self._on_select = on_select
        self._on_double_click = on_double_click
        self._sort_state: dict[str, bool] = {}
        self._rows_by_iid: dict[str, dict] = {}

        self._style_tree()
        self.tree = ttk.Treeview(
            self, columns=self._column_ids, show="headings", selectmode="browse"
        )
        for col_id, heading, width in columns:
            self.tree.heading(
                col_id, text=heading, command=lambda c=col_id: self._sort_by(c)
            )
            self.tree.column(col_id, width=width, anchor="w")

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.bind("<<TreeviewSelect>>", self._handle_select)
        self.tree.bind("<Double-1>", self._handle_double)

    def _style_tree(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        dark = ctk.get_appearance_mode() == "Dark"
        bg = "#1f2937" if dark else "#ffffff"
        fg = "#f9fafb" if dark else "#111827"
        sel = theme.PRIMARY
        style.configure(
            "Treeview",
            background=bg,
            fieldbackground=bg,
            foreground=fg,
            rowheight=28,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background=theme.PRIMARY,
            foreground="#ffffff",
            font=(theme.FONT_FAMILY, 11, "bold"),
        )
        style.map("Treeview", background=[("selected", sel)], foreground=[("selected", "#ffffff")])

    def set_rows(self, rows: Sequence[dict]) -> None:
        """Replace all rows. Each dict must contain the configured column ids
        plus an optional ``_meta`` payload and ``_tags`` for colouring."""
        self.tree.delete(*self.tree.get_children())
        self._rows_by_iid.clear()
        for idx, row in enumerate(rows):
            values = [row.get(cid, "") for cid in self._column_ids]
            tags = tuple(row.get("_tags", ()))
            iid = str(row.get("_iid", idx))
            self.tree.insert("", "end", iid=iid, values=values, tags=tags)
            self._rows_by_iid[iid] = row
        # Configure colour tags if present
        self.tree.tag_configure("low", foreground=theme.STOCK_LOW)
        self.tree.tag_configure("out", foreground=theme.STOCK_OUT)
        self.tree.tag_configure("ok", foreground=theme.STOCK_OK)

    def selected_row(self) -> Optional[dict]:
        sel = self.tree.selection()
        if not sel:
            return None
        return self._rows_by_iid.get(sel[0])

    def _handle_select(self, _event=None) -> None:
        if self._on_select:
            row = self.selected_row()
            if row is not None:
                self._on_select(row)

    def _handle_double(self, _event=None) -> None:
        if self._on_double_click:
            row = self.selected_row()
            if row is not None:
                self._on_double_click(row)

    def _sort_by(self, col_id: str) -> None:
        ascending = not self._sort_state.get(col_id, False)
        self._sort_state[col_id] = ascending
        rows = list(self._rows_by_iid.values())

        def key(r: dict):
            val = r.get(col_id, "")
            try:
                return (0, float(str(val).replace(",", "").lstrip("$")))
            except (ValueError, TypeError):
                return (1, str(val).lower())

        rows.sort(key=key, reverse=not ascending)
        self.set_rows(rows)
