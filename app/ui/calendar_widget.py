"""Widgets de calendario mensual y selector modal de fechas en Tkinter."""

from __future__ import annotations

import calendar
import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Callable, Optional

from app.calculator import transaction_on_day
from app.storage import Transaction
from app.ui.theme import PALETTE, WEEKDAYS_SHORT_ES, format_money, month_label_es


class DatePickerDialog(tk.Toplevel):
    """Ventana emergente compacta para elegir una fecha en el calendario."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_date: Optional[date] = None,
        title: str = "Seleccionar fecha",
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.configure(bg=PALETTE["bg_card"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.result: Optional[date] = None
        base = initial_date or date.today()
        self._year = base.year
        self._month = base.month
        self._selected = base

        self._build_ui()
        self._render_days()
        self.update_idletasks()
        self._center_on_parent(parent)
        self.wait_window(self)

    def _center_on_parent(self, parent: tk.Misc) -> None:
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_width()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _build_ui(self) -> None:
        wrapper = tk.Frame(self, bg=PALETTE["bg_card"], padx=14, pady=12)
        wrapper.pack(fill="both", expand=True)

        nav = tk.Frame(wrapper, bg=PALETTE["bg_card"])
        nav.pack(fill="x", pady=(0, 8))

        ttk.Button(nav, text="◀", width=3, command=self._prev_month).pack(side="left")
        self._lbl_month = tk.Label(
            nav,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        )
        self._lbl_month.pack(side="left", expand=True)
        ttk.Button(nav, text="▶", width=3, command=self._next_month).pack(side="right")

        header_row = tk.Frame(wrapper, bg=PALETTE["bg_card"])
        header_row.pack(fill="x")
        for col, name in enumerate(WEEKDAYS_SHORT_ES):
            tk.Label(
                header_row,
                text=name,
                width=4,
                font=("Segoe UI", 9, "bold"),
                bg=PALETTE["bg_card"],
                fg=PALETTE["text_muted"],
            ).grid(row=0, column=col, padx=2, pady=2)

        self._grid_frame = tk.Frame(wrapper, bg=PALETTE["bg_card"])
        self._grid_frame.pack(pady=(2, 10))

        footer = tk.Frame(wrapper, bg=PALETTE["bg_card"])
        footer.pack(fill="x")
        ttk.Button(footer, text="Hoy", command=self._pick_today).pack(side="left")
        ttk.Button(footer, text="Cancelar", command=self.destroy).pack(side="right")

    def _prev_month(self) -> None:
        if self._month == 1:
            self._month = 12
            self._year -= 1
        else:
            self._month -= 1
        self._render_days()

    def _next_month(self) -> None:
        if self._month == 12:
            self._month = 1
            self._year += 1
        else:
            self._month += 1
        self._render_days()

    def _pick_today(self) -> None:
        self.result = date.today()
        self.destroy()

    def _select_day(self, day_num: int) -> None:
        self.result = date(self._year, self._month, day_num)
        self.destroy()

    def _render_days(self) -> None:
        for child in self._grid_frame.winfo_children():
            child.destroy()

        self._lbl_month.config(text=month_label_es(self._year, self._month))
        today = date.today()
        cal = calendar.Calendar(firstweekday=0)

        for row_idx, week in enumerate(cal.monthdayscalendar(self._year, self._month)):
            for col_idx, day_num in enumerate(week):
                if day_num == 0:
                    tk.Label(self._grid_frame, text="", width=4, bg=PALETTE["bg_card"]).grid(
                        row=row_idx, column=col_idx, padx=2, pady=2
                    )
                    continue
                current = date(self._year, self._month, day_num)
                is_selected = current == self._selected
                is_today = current == today
                bg = PALETTE["accent"] if is_selected else (PALETTE["accent_soft"] if is_today else PALETTE["bg_subtle"])
                fg = "#FFFFFF" if is_selected else (PALETTE["accent"] if is_today else PALETTE["text"])
                btn = tk.Button(
                    self._grid_frame,
                    text=str(day_num),
                    width=4,
                    relief="flat",
                    cursor="hand2",
                    font=("Segoe UI", 9, "bold" if (is_selected or is_today) else "normal"),
                    bg=bg,
                    fg=fg,
                    activebackground=PALETTE["accent_soft"],
                    command=lambda d=day_num: self._select_day(d),
                )
                btn.grid(row=row_idx, column=col_idx, padx=2, pady=2)


class MonthlyCalendarPanel(ttk.Frame):
    """Calendario mensual completo con resumen diario y detalle de movimientos."""

    def __init__(
        self,
        parent: tk.Misc,
        on_add_for_date: Callable[[date], None],
    ) -> None:
        super().__init__(parent)
        self._on_add_for_date = on_add_for_date
        today = date.today()
        self._year = today.year
        self._month = today.month
        self._selected_day = today
        self._transactions: list[Transaction] = []
        self._currency = "$"

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        # Panel izquierdo: cuadrícula del mes
        left_card = tk.Frame(
            self,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_card.rowconfigure(2, weight=1)
        left_card.columnconfigure(0, weight=1)

        nav = tk.Frame(left_card, bg=PALETTE["bg_card"])
        nav.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        ttk.Button(nav, text="◀ Mes anterior", command=self._prev_month).pack(side="left")
        self._lbl_title = tk.Label(
            nav,
            text="",
            font=("Segoe UI", 12, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        )
        self._lbl_title.pack(side="left", expand=True)
        ttk.Button(nav, text="Hoy", command=self._go_today).pack(side="right", padx=(6, 0))
        ttk.Button(nav, text="Mes siguiente ▶", command=self._next_month).pack(side="right")

        weekdays_frame = tk.Frame(left_card, bg=PALETTE["bg_card"])
        weekdays_frame.grid(row=1, column=0, sticky="ew")
        for col, name in enumerate(WEEKDAYS_SHORT_ES):
            weekdays_frame.columnconfigure(col, weight=1, uniform="calcol")
            tk.Label(
                weekdays_frame,
                text=name,
                font=("Segoe UI", 9, "bold"),
                bg=PALETTE["bg_subtle"],
                fg=PALETTE["text_muted"],
                pady=5,
            ).grid(row=0, column=col, sticky="ew", padx=2)

        self._days_grid = tk.Frame(left_card, bg=PALETTE["bg_card"])
        self._days_grid.grid(row=2, column=0, sticky="nsew", pady=(4, 0))
        for col in range(7):
            self._days_grid.columnconfigure(col, weight=1, uniform="calcol")

        # Leyenda compacta
        legend = tk.Frame(left_card, bg=PALETTE["bg_card"])
        legend.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        for color, label in [
            (PALETTE["income"], "● Ingresos"),
            (PALETTE["expense"], "● Gastos"),
            (PALETTE["future"], "● Planeado futuro"),
        ]:
            tk.Label(
                legend,
                text=label,
                font=("Segoe UI", 8, "bold"),
                bg=PALETTE["bg_card"],
                fg=color,
            ).pack(side="left", padx=(0, 14))

        # Panel derecho: detalle del día seleccionado
        right_card = tk.Frame(
            self,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        right_card.grid(row=0, column=1, sticky="nsew")
        right_card.rowconfigure(3, weight=1)
        right_card.columnconfigure(0, weight=1)

        self._lbl_selected_day = tk.Label(
            right_card,
            text="",
            font=("Segoe UI", 11, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
            anchor="w",
        )
        self._lbl_selected_day.grid(row=0, column=0, sticky="ew")

        self._lbl_day_badge = tk.Label(
            right_card,
            text="",
            font=("Segoe UI", 9),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            anchor="w",
        )
        self._lbl_day_badge.grid(row=1, column=0, sticky="ew", pady=(2, 8))

        self._day_stats = tk.Label(
            right_card,
            text="",
            font=("Segoe UI", 9, "bold"),
            bg=PALETTE["bg_subtle"],
            fg=PALETTE["text"],
            anchor="w",
            justify="left",
            padx=10,
            pady=8,
        )
        self._day_stats.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        tree_frame = tk.Frame(right_card, bg=PALETTE["bg_card"])
        tree_frame.grid(row=3, column=0, sticky="nsew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

        self._day_tree = ttk.Treeview(
            tree_frame,
            columns=("tipo", "categoria", "monto", "desc"),
            show="headings",
            selectmode="browse",
        )
        self._day_tree.heading("tipo", text="Tipo")
        self._day_tree.heading("categoria", text="Categoría")
        self._day_tree.heading("monto", text="Monto")
        self._day_tree.heading("desc", text="Nota")
        self._day_tree.column("tipo", width=65, anchor="center")
        self._day_tree.column("categoria", width=110)
        self._day_tree.column("monto", width=85, anchor="e")
        self._day_tree.column("desc", width=130)
        self._day_tree.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._day_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self._day_tree.configure(yscrollcommand=sb.set)

        self._day_tree.tag_configure("ingreso", foreground=PALETTE["income"])
        self._day_tree.tag_configure("gasto", foreground=PALETTE["expense"])
        self._day_tree.tag_configure("futuro", foreground=PALETTE["future"])

        ttk.Button(
            right_card,
            text="+ Agregar movimiento en esta fecha",
            style="Primary.TButton",
            command=lambda: self._on_add_for_date(self._selected_day),
        ).grid(row=4, column=0, sticky="ew", pady=(10, 0))

    def set_data(self, transactions: list[Transaction], currency: str) -> None:
        self._transactions = transactions
        self._currency = currency
        self._render_calendar()
        self._render_day_details()

    def _prev_month(self) -> None:
        if self._month == 1:
            self._month = 12
            self._year -= 1
        else:
            self._month -= 1
        self._render_calendar()

    def _next_month(self) -> None:
        if self._month == 12:
            self._month = 1
            self._year += 1
        else:
            self._month += 1
        self._render_calendar()

    def _go_today(self) -> None:
        today = date.today()
        self._year = today.year
        self._month = today.month
        self._selected_day = today
        self._render_calendar()
        self._render_day_details()

    def _select_day(self, chosen: date) -> None:
        self._selected_day = chosen
        self._render_calendar()
        self._render_day_details()

    def _render_calendar(self) -> None:
        for child in self._days_grid.winfo_children():
            child.destroy()

        self._lbl_title.config(text=month_label_es(self._year, self._month))
        today = date.today()
        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdayscalendar(self._year, self._month)

        for row_idx in range(len(weeks)):
            self._days_grid.rowconfigure(row_idx, weight=1, uniform="calrow")

        for row_idx, week in enumerate(weeks):
            for col_idx, day_num in enumerate(week):
                if day_num == 0:
                    filler = tk.Frame(self._days_grid, bg=PALETTE["bg_app"])
                    filler.grid(row=row_idx, column=col_idx, sticky="nsew", padx=2, pady=2)
                    continue

                current = date(self._year, self._month, day_num)
                day_txs = [tx for tx in self._transactions if transaction_on_day(tx, current)]
                income_sum = sum(t.amount for t in day_txs if t.tx_type == "ingreso")
                expense_sum = sum(t.amount for t in day_txs if t.tx_type == "gasto")

                is_selected = current == self._selected_day
                is_today = current == today
                is_future = current > today

                bg = "#FFFFFF"
                border_col = PALETTE["border"]
                border_w = 1
                if is_today:
                    bg = PALETTE["accent_soft"]
                    border_col = PALETTE["accent"]
                if is_selected:
                    bg = "#DBEAFE"
                    border_col = PALETTE["accent"]
                    border_w = 2

                cell = tk.Frame(
                    self._days_grid,
                    bg=bg,
                    highlightthickness=border_w,
                    highlightbackground=border_col,
                    padx=5,
                    pady=4,
                    cursor="hand2",
                )
                cell.grid(row=row_idx, column=col_idx, sticky="nsew", padx=2, pady=2)

                day_color = PALETTE["accent"] if is_today else (PALETTE["text_muted"] if is_future else PALETTE["text"])
                lbl_num = tk.Label(
                    cell,
                    text=str(day_num),
                    font=("Segoe UI", 9, "bold"),
                    bg=bg,
                    fg=day_color,
                    anchor="w",
                )
                lbl_num.pack(fill="x")

                widgets = [cell, lbl_num]
                if income_sum > 0:
                    lbl_inc = tk.Label(
                        cell,
                        text=f"+{format_money(income_sum, self._currency)}",
                        font=("Segoe UI", 8),
                        bg=bg,
                        fg=PALETTE["income"],
                        anchor="w",
                    )
                    lbl_inc.pack(fill="x")
                    widgets.append(lbl_inc)

                if expense_sum > 0:
                    exp_col = PALETTE["future"] if is_future else PALETTE["expense"]
                    lbl_exp = tk.Label(
                        cell,
                        text=f"-{format_money(expense_sum, self._currency)}",
                        font=("Segoe UI", 8),
                        bg=bg,
                        fg=exp_col,
                        anchor="w",
                    )
                    lbl_exp.pack(fill="x")
                    widgets.append(lbl_exp)

                for w in widgets:
                    w.bind("<Button-1>", lambda _e, d=current: self._select_day(d))

    def _render_day_details(self) -> None:
        d = self._selected_day
        today = date.today()
        self._lbl_selected_day.config(text=f"{d.day:02d} de {month_label_es(d.year, d.month)}")

        if d == today:
            self._lbl_day_badge.config(text="Día de hoy", fg=PALETTE["accent"])
        elif d > today:
            diff = (d - today).days
            self._lbl_day_badge.config(
                text=f"Fecha futura (en {diff} día{'s' if diff != 1 else ''}) — gastos cuentan como apartado",
                fg=PALETTE["future"],
            )
        else:
            self._lbl_day_badge.config(text="Fecha registrada", fg=PALETTE["text_muted"])

        day_txs = [tx for tx in self._transactions if transaction_on_day(tx, d)]
        inc = sum(t.amount for t in day_txs if t.tx_type == "ingreso")
        exp = sum(t.amount for t in day_txs if t.tx_type == "gasto")
        net = inc - exp
        self._day_stats.config(
            text=(
                f"Ingresos: {format_money(inc, self._currency)}   |   "
                f"Gastos: {format_money(exp, self._currency)}\n"
                f"Balance del día: {format_money(net, self._currency)}   "
                f"({len(day_txs)} movimiento{'s' if len(day_txs) != 1 else ''})"
            )
        )

        for item in self._day_tree.get_children():
            self._day_tree.delete(item)

        for tx in day_txs:
            is_fut = date.fromisoformat(tx.tx_date) > today
            tag = "ingreso" if tx.tx_type == "ingreso" else ("futuro" if is_fut else "gasto")
            tipo_txt = "Ingreso" if tx.tx_type == "ingreso" else ("Futuro" if is_fut else "Gasto")
            note = tx.description or ("Plazo" if tx.end_date else "—")
            self._day_tree.insert(
                "",
                "end",
                values=(
                    tipo_txt,
                    tx.category,
                    format_money(tx.amount, self._currency),
                    note,
                ),
                tags=(tag,),
            )
