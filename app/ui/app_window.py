"""Ventana principal de la aplicación de escritorio en Tkinter."""

from __future__ import annotations

import csv
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from app.calculator import (
    PeriodComparison,
    PeriodSummary,
    calculate_period_summary,
    compare_periods,
    filter_transactions,
    list_available_months,
    month_bounds,
    summarize_future_commitments,
)
from app.storage import (
    DEFAULT_CATEGORIES_EXPENSE,
    DEFAULT_CATEGORIES_INCOME,
    StorageManager,
    Transaction,
    UserProfile,
)
from app.ui.calendar_widget import DatePickerDialog, MonthlyCalendarPanel
from app.ui.profile_dialog import PinPromptDialog, ProfileManagerDialog
from app.ui.theme import PALETTE, apply_theme, format_money, month_label_es


class ExpenseAppWindow:
    """Controlador principal de la interfaz de gestión de gastos."""

    def __init__(self, root: tk.Tk, storage: StorageManager) -> None:
        self.root = root
        self.storage = storage
        self.root.title("Control de Gastos Personales")
        self.root.geometry("1180x760")
        self.root.minsize(980, 660)
        apply_theme(self.root)

        users = self.storage.list_users()
        self.active_user: UserProfile = users[0]
        self._users_cache: list[UserProfile] = users
        self._transactions_cache: list[Transaction] = []
        self._editing_tx_id: Optional[int] = None

        # Variables de filtro de periodo superior
        today = date.today()
        m_start, m_end = month_bounds(today.year, today.month)
        self._var_period_preset = tk.StringVar(value="Mes actual")
        self._var_period_start = tk.StringVar(value=m_start.isoformat())
        self._var_period_end = tk.StringVar(value=m_end.isoformat())

        # Variables del formulario
        self._var_tx_type = tk.StringVar(value="gasto")
        self._var_time_mode = tk.StringVar(value="hoy")  # 'hoy' | 'fecha' | 'plazo'
        self._var_tx_date = tk.StringVar(value=today.isoformat())
        self._var_tx_end_date = tk.StringVar(value=m_end.isoformat())
        self._var_category = tk.StringVar(value=DEFAULT_CATEGORIES_EXPENSE[0])
        self._var_amount = tk.StringVar()
        self._var_description = tk.StringVar()

        # Variables de filtros de tabla
        self._var_search = tk.StringVar()
        self._var_filter_type = tk.StringVar(value="Todos")
        self._var_filter_cat = tk.StringVar(value="Todas")

        # Variables de comparativa y presupuestos
        self._var_comp_a = tk.StringVar()
        self._var_comp_b = tk.StringVar()
        self._var_budget_cat = tk.StringVar(value=DEFAULT_CATEGORIES_EXPENSE[0])
        self._var_budget_limit = tk.StringVar()

        self._build_layout()
        self._refresh_users_dropdown()
        self._on_time_mode_change()
        self._on_tx_type_change()
        self.reload_all()

    # =========================================================================
    # Construcción de UI
    # =========================================================================

    def _build_layout(self) -> None:
        self._build_header()
        self._build_period_and_cards()

        main_wrap = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=16, pady=8)
        main_wrap.pack(fill="both", expand=True)

        self._notebook = ttk.Notebook(main_wrap)
        self._notebook.pack(fill="both", expand=True)

        self._tab_movements = ttk.Frame(self._notebook, padding=10)
        self._tab_calendar = ttk.Frame(self._notebook, padding=10)
        self._tab_compare = ttk.Frame(self._notebook, padding=10)
        self._tab_budgets = ttk.Frame(self._notebook, padding=10)

        self._notebook.add(self._tab_movements, text="  Movimientos y Registro  ")
        self._notebook.add(self._tab_calendar, text="  Calendario  ")
        self._notebook.add(self._tab_compare, text="  Comparativa y Futuro  ")
        self._notebook.add(self._tab_budgets, text="  Presupuestos por Categoría  ")

        self._build_movements_tab()
        self._build_calendar_tab()
        self._build_compare_tab()
        self._build_budgets_tab()

        # Barra de estado inferior
        self._status_var = tk.StringVar(value="Listo.")
        status_bar = tk.Label(
            self.root,
            textvariable=self._status_var,
            anchor="w",
            bg="#E2E8F0",
            fg=PALETTE["text_muted"],
            font=("Segoe UI", 8),
            padx=16,
            pady=4,
        )
        status_bar.pack(fill="x", side="bottom")

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=PALETTE["bg_header"], padx=18, pady=12)
        header.pack(fill="x")

        left = tk.Frame(header, bg=PALETTE["bg_header"])
        left.pack(side="left")
        tk.Label(
            left,
            text="Control de Gastos Personales",
            font=("Segoe UI", 14, "bold"),
            bg=PALETTE["bg_header"],
            fg=PALETTE["header_text"],
        ).pack(anchor="w")
        tk.Label(
            left,
            text="Registro por día o plazo, planeación futura, calendario y perfiles independientes",
            font=("Segoe UI", 9),
            bg=PALETTE["bg_header"],
            fg=PALETTE["header_sub"],
        ).pack(anchor="w")

        right = tk.Frame(header, bg=PALETTE["bg_header"])
        right.pack(side="right")
        tk.Label(
            right,
            text="Perfil activo:",
            font=("Segoe UI", 9, "bold"),
            bg=PALETTE["bg_header"],
            fg=PALETTE["header_text"],
        ).pack(side="left", padx=(0, 6))

        self._var_profile_combo = tk.StringVar()
        self._combo_profile = ttk.Combobox(
            right,
            textvariable=self._var_profile_combo,
            state="readonly",
            width=18,
        )
        self._combo_profile.pack(side="left", padx=(0, 8))
        self._combo_profile.bind("<<ComboboxSelected>>", self._on_profile_combo_selected)

        ttk.Button(
            right,
            text="Administrar perfiles",
            command=self._open_profile_manager,
        ).pack(side="left")

    def _build_period_and_cards(self) -> None:
        top_section = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=16, pady=10)
        top_section.pack(fill="x")

        # Barra de periodo
        filter_bar = tk.Frame(
            top_section,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=12,
            pady=8,
        )
        filter_bar.pack(fill="x", pady=(0, 10))

        tk.Label(
            filter_bar,
            text="Periodo de análisis:",
            font=("Segoe UI", 9, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(side="left", padx=(0, 8))

        combo_preset = ttk.Combobox(
            filter_bar,
            textvariable=self._var_period_preset,
            values=[
                "Mes actual",
                "Mes anterior",
                "Solo hoy",
                "Próximos 30 días",
                "Rango personalizado",
            ],
            state="readonly",
            width=20,
        )
        combo_preset.pack(side="left", padx=(0, 12))
        combo_preset.bind("<<ComboboxSelected>>", self._on_period_preset_change)

        tk.Label(filter_bar, text="Desde:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        self._entry_p_start = ttk.Entry(filter_bar, textvariable=self._var_period_start, width=11)
        self._entry_p_start.pack(side="left", padx=(4, 2))
        ttk.Button(
            filter_bar,
            text="📅",
            width=3,
            command=lambda: self._pick_date_into(self._var_period_start, self._apply_custom_period),
        ).pack(side="left", padx=(0, 10))

        tk.Label(filter_bar, text="Hasta:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        self._entry_p_end = ttk.Entry(filter_bar, textvariable=self._var_period_end, width=11)
        self._entry_p_end.pack(side="left", padx=(4, 2))
        ttk.Button(
            filter_bar,
            text="📅",
            width=3,
            command=lambda: self._pick_date_into(self._var_period_end, self._apply_custom_period),
        ).pack(side="left", padx=(0, 10))

        ttk.Button(filter_bar, text="Aplicar", command=self._apply_custom_period).pack(side="left")

        self._lbl_period_note = tk.Label(
            filter_bar,
            text="",
            font=("Segoe UI", 9),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
        )
        self._lbl_period_note.pack(side="right")

        # 5 Tarjetas resumen
        cards_row = tk.Frame(top_section, bg=PALETTE["bg_app"])
        cards_row.pack(fill="x")
        for i in range(5):
            cards_row.columnconfigure(i, weight=1, uniform="card")

        self._card_income_val, self._card_income_sub = self._make_summary_card(
            cards_row, 0, "Ingresos / Ganancias", PALETTE["income"]
        )
        self._card_spent_val, self._card_spent_sub = self._make_summary_card(
            cards_row, 1, "Gastos realizados", PALETTE["expense"]
        )
        self._card_future_val, self._card_future_sub = self._make_summary_card(
            cards_row, 2, "Apartado futuro", PALETTE["future"]
        )
        self._card_avail_val, self._card_avail_sub = self._make_summary_card(
            cards_row, 3, "Saldo disponible real", PALETTE["accent"]
        )
        self._card_daily_val, self._card_daily_sub = self._make_summary_card(
            cards_row, 4, "Presupuesto diario", PALETTE["neutral"]
        )

    def _make_summary_card(
        self, parent: tk.Frame, col: int, title: str, accent_color: str
    ) -> tuple[tk.Label, tk.Label]:
        padx = (0, 8) if col < 4 else (0, 0)
        card = tk.Frame(
            parent,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        card.grid(row=0, column=col, sticky="nsew", padx=padx)

        stripe = tk.Frame(card, bg=accent_color, height=4)
        stripe.pack(fill="x")

        body = tk.Frame(card, bg=PALETTE["bg_card"], padx=12, pady=10)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=title,
            font=("Segoe UI", 9, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            anchor="w",
        ).pack(fill="x")

        lbl_val = tk.Label(
            body,
            text="$0.00",
            font=("Segoe UI", 14, "bold"),
            bg=PALETTE["bg_card"],
            fg=accent_color,
            anchor="w",
        )
        lbl_val.pack(fill="x", pady=(3, 1))

        lbl_sub = tk.Label(
            body,
            text="",
            font=("Segoe UI", 8),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            anchor="w",
        )
        lbl_sub.pack(fill="x")
        return lbl_val, lbl_sub

    def _build_movements_tab(self) -> None:
        self._tab_movements.columnconfigure(0, weight=0)
        self._tab_movements.columnconfigure(1, weight=1)
        self._tab_movements.rowconfigure(0, weight=1)

        # Panel izquierdo: Formulario
        form_card = tk.Frame(
            self._tab_movements,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
            width=330,
        )
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        form_card.grid_propagate(False)

        self._lbl_form_title = tk.Label(
            form_card,
            text="Nuevo movimiento",
            font=("Segoe UI", 11, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
            anchor="w",
        )
        self._lbl_form_title.pack(fill="x", pady=(0, 10))

        # Tipo
        tk.Label(form_card, text="Tipo:", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        type_row = tk.Frame(form_card, bg=PALETTE["bg_card"])
        type_row.pack(fill="x", pady=(2, 10))
        ttk.Radiobutton(
            type_row, text="Gasto", variable=self._var_tx_type, value="gasto", command=self._on_tx_type_change
        ).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(
            type_row, text="Ingreso / Salario", variable=self._var_tx_type, value="ingreso", command=self._on_tx_type_change
        ).pack(side="left")

        # Modo de tiempo
        tk.Label(form_card, text="¿Para cuándo es?", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        mode_row = tk.Frame(form_card, bg=PALETTE["bg_card"])
        mode_row.pack(fill="x", pady=(2, 8))
        for val, lbl in [("hoy", "Hoy"), ("fecha", "Día / Futuro"), ("plazo", "Plazo")]:
            ttk.Radiobutton(
                mode_row,
                text=lbl,
                variable=self._var_time_mode,
                value=val,
                command=self._on_time_mode_change,
            ).pack(side="left", padx=(0, 10))

        # Fecha inicial
        self._lbl_tx_date = tk.Label(form_card, text="Fecha (AAAA-MM-DD):", bg=PALETTE["bg_card"], fg=PALETTE["text"])
        self._lbl_tx_date.pack(anchor="w")
        date_row = tk.Frame(form_card, bg=PALETTE["bg_card"])
        date_row.pack(fill="x", pady=(2, 8))
        self._entry_tx_date = ttk.Entry(date_row, textvariable=self._var_tx_date)
        self._entry_tx_date.pack(side="left", fill="x", expand=True)
        self._btn_pick_tx_date = ttk.Button(
            date_row,
            text="📅",
            width=3,
            command=lambda: self._pick_date_into(self._var_tx_date),
        )
        self._btn_pick_tx_date.pack(side="left", padx=(4, 0))

        # Fecha fin (solo cuando Plazo está activo)
        self._end_date_wrap = tk.Frame(form_card, bg=PALETTE["bg_card"])
        tk.Label(self._end_date_wrap, text="Fecha fin del plazo:", bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        end_row = tk.Frame(self._end_date_wrap, bg=PALETTE["bg_card"])
        end_row.pack(fill="x", pady=(2, 8))
        ttk.Entry(end_row, textvariable=self._var_tx_end_date).pack(side="left", fill="x", expand=True)
        ttk.Button(
            end_row,
            text="📅",
            width=3,
            command=lambda: self._pick_date_into(self._var_tx_end_date),
        ).pack(side="left", padx=(4, 0))

        # Categoría
        tk.Label(form_card, text="Categoría:", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        self._combo_category = ttk.Combobox(form_card, textvariable=self._var_category)
        self._combo_category.pack(fill="x", pady=(2, 8))

        # Monto
        tk.Label(form_card, text="Monto:", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        self._entry_amount = ttk.Entry(form_card, textvariable=self._var_amount)
        self._entry_amount.pack(fill="x", pady=(2, 8))
        self._entry_amount.bind("<Return>", lambda _e: self._save_transaction())

        # Descripción
        tk.Label(form_card, text="Descripción / Nota:", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        entry_desc = ttk.Entry(form_card, textvariable=self._var_description)
        entry_desc.pack(fill="x", pady=(2, 12))
        entry_desc.bind("<Return>", lambda _e: self._save_transaction())

        # Botones
        btn_row = tk.Frame(form_card, bg=PALETTE["bg_card"])
        btn_row.pack(fill="x", pady=(2, 10))
        self._btn_save_tx = ttk.Button(
            btn_row, text="Guardar movimiento", style="Primary.TButton", command=self._save_transaction
        )
        self._btn_save_tx.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(btn_row, text="Limpiar", command=self._reset_form).pack(side="right")

        tk.Label(
            form_card,
            text=(
                "Tip: Si eliges una fecha futura (ej. ahorro o gasto para un viaje), "
                "se mostrará como 'Apartado futuro' para que sepas cuánto te queda libre hoy."
            ),
            font=("Segoe UI", 8),
            bg=PALETTE["future_bg"],
            fg=PALETTE["future"],
            wraplength=290,
            justify="left",
            padx=8,
            pady=7,
        ).pack(fill="x", side="bottom")

        # Panel derecho: Tabla de movimientos
        table_card = tk.Frame(
            self._tab_movements,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        table_card.grid(row=0, column=1, sticky="nsew")
        table_card.rowconfigure(1, weight=1)
        table_card.columnconfigure(0, weight=1)

        # Barra de filtros de tabla
        t_filters = tk.Frame(table_card, bg=PALETTE["bg_card"])
        t_filters.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        tk.Label(t_filters, text="Buscar:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        e_search = ttk.Entry(t_filters, textvariable=self._var_search, width=20)
        e_search.pack(side="left", padx=(4, 10))
        e_search.bind("<KeyRelease>", lambda _e: self._render_transactions_table())

        tk.Label(t_filters, text="Tipo:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        c_type = ttk.Combobox(
            t_filters,
            textvariable=self._var_filter_type,
            values=["Todos", "Ingresos", "Gastos", "Solo futuros"],
            state="readonly",
            width=13,
        )
        c_type.pack(side="left", padx=(4, 10))
        c_type.bind("<<ComboboxSelected>>", lambda _e: self._render_transactions_table())

        tk.Label(t_filters, text="Categoría:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        self._combo_filter_cat = ttk.Combobox(
            t_filters,
            textvariable=self._var_filter_cat,
            values=["Todas"],
            state="readonly",
            width=16,
        )
        self._combo_filter_cat.pack(side="left", padx=(4, 0))
        self._combo_filter_cat.bind("<<ComboboxSelected>>", lambda _e: self._render_transactions_table())

        # Treeview
        tv_wrap = tk.Frame(table_card, bg=PALETTE["bg_card"])
        tv_wrap.grid(row=1, column=0, sticky="nsew")
        tv_wrap.rowconfigure(0, weight=1)
        tv_wrap.columnconfigure(0, weight=1)

        cols = ("fecha", "tipo", "estado", "categoria", "descripcion", "monto")
        self._tx_tree = ttk.Treeview(tv_wrap, columns=cols, show="headings", selectmode="browse")
        self._tx_tree.heading("fecha", text="Fecha / Plazo")
        self._tx_tree.heading("tipo", text="Tipo")
        self._tx_tree.heading("estado", text="Estado")
        self._tx_tree.heading("categoria", text="Categoría")
        self._tx_tree.heading("descripcion", text="Descripción")
        self._tx_tree.heading("monto", text="Monto")

        self._tx_tree.column("fecha", width=140, anchor="center")
        self._tx_tree.column("tipo", width=75, anchor="center")
        self._tx_tree.column("estado", width=85, anchor="center")
        self._tx_tree.column("categoria", width=130)
        self._tx_tree.column("descripcion", width=210)
        self._tx_tree.column("monto", width=105, anchor="e")

        self._tx_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(tv_wrap, orient="vertical", command=self._tx_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self._tx_tree.configure(yscrollcommand=sb.set)
        self._tx_tree.bind("<Double-1>", lambda _e: self._edit_selected_tx())

        self._tx_tree.tag_configure("ingreso", foreground=PALETTE["income"])
        self._tx_tree.tag_configure("gasto", foreground=PALETTE["expense"])
        self._tx_tree.tag_configure("futuro", foreground=PALETTE["future"])

        # Botones debajo de la tabla
        t_actions = tk.Frame(table_card, bg=PALETTE["bg_card"])
        t_actions.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(t_actions, text="Editar seleccionado", command=self._edit_selected_tx).pack(side="left", padx=(0, 8))
        ttk.Button(t_actions, text="Eliminar seleccionado", style="Danger.TButton", command=self._delete_selected_tx).pack(side="left")
        ttk.Button(t_actions, text="Exportar CSV", command=self._export_csv).pack(side="right")

    def _build_calendar_tab(self) -> None:
        self._calendar_panel = MonthlyCalendarPanel(
            self._tab_calendar,
            on_add_for_date=self._jump_to_add_for_date,
        )
        self._calendar_panel.pack(fill="both", expand=True)

    def _build_compare_tab(self) -> None:
        self._tab_compare.rowconfigure(0, weight=3)
        self._tab_compare.rowconfigure(1, weight=2)
        self._tab_compare.columnconfigure(0, weight=1)

        # Mitad superior: Comparativa entre meses
        top_card = tk.Frame(
            self._tab_compare,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        top_card.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        top_card.rowconfigure(1, weight=1)
        top_card.columnconfigure(0, weight=1)
        top_card.columnconfigure(1, weight=1)

        ctrl = tk.Frame(top_card, bg=PALETTE["bg_card"])
        ctrl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        tk.Label(
            ctrl,
            text="Comparar periodos:",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(side="left", padx=(0, 10))

        tk.Label(ctrl, text="Periodo A:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        self._combo_comp_a = ttk.Combobox(ctrl, textvariable=self._var_comp_a, state="readonly", width=18)
        self._combo_comp_a.pack(side="left", padx=(4, 12))
        self._combo_comp_a.bind("<<ComboboxSelected>>", lambda _e: self._render_comparison())

        tk.Label(ctrl, text="vs Periodo B:", bg=PALETTE["bg_card"], fg=PALETTE["text_muted"]).pack(side="left")
        self._combo_comp_b = ttk.Combobox(ctrl, textvariable=self._var_comp_b, state="readonly", width=18)
        self._combo_comp_b.pack(side="left", padx=(4, 10))
        self._combo_comp_b.bind("<<ComboboxSelected>>", lambda _e: self._render_comparison())

        self._lbl_comp_summary = tk.Label(
            ctrl, text="", font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_card"], fg=PALETTE["accent"]
        )
        self._lbl_comp_summary.pack(side="right")

        # Gráfico Canvas
        self._comp_canvas = tk.Canvas(
            top_card, bg=PALETTE["bg_subtle"], highlightthickness=1, highlightbackground=PALETTE["border"], height=210
        )
        self._comp_canvas.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self._comp_canvas.bind("<Configure>", lambda _e: self._render_comparison())

        # Tabla por categoría
        comp_tv_wrap = tk.Frame(top_card, bg=PALETTE["bg_card"])
        comp_tv_wrap.grid(row=1, column=1, sticky="nsew")
        comp_tv_wrap.rowconfigure(0, weight=1)
        comp_tv_wrap.columnconfigure(0, weight=1)

        self._comp_tree = ttk.Treeview(
            comp_tv_wrap,
            columns=("cat", "a", "b", "diff", "pct"),
            show="headings",
        )
        self._comp_tree.heading("cat", text="Categoría (Gastos)")
        self._comp_tree.heading("a", text="Periodo A")
        self._comp_tree.heading("b", text="Periodo B")
        self._comp_tree.heading("diff", text="Diferencia")
        self._comp_tree.heading("pct", text="% Cambio")
        self._comp_tree.column("cat", width=130)
        self._comp_tree.column("a", width=90, anchor="e")
        self._comp_tree.column("b", width=90, anchor="e")
        self._comp_tree.column("diff", width=90, anchor="e")
        self._comp_tree.column("pct", width=75, anchor="center")
        self._comp_tree.grid(row=0, column=0, sticky="nsew")

        # Mitad inferior: Planeación futura y metas (ej. viajes)
        fut_card = tk.Frame(
            self._tab_compare,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        fut_card.grid(row=1, column=0, sticky="nsew")
        fut_card.rowconfigure(1, weight=1)
        fut_card.columnconfigure(0, weight=1)

        fut_hdr = tk.Frame(fut_card, bg=PALETTE["bg_card"])
        fut_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            fut_hdr,
            text="Agenda financiera futura (viajes, salidas y gastos o ingresos programados)",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(side="left")
        self._lbl_future_totals = tk.Label(
            fut_hdr,
            text="",
            font=("Segoe UI", 9, "bold"),
            bg=PALETTE["future_bg"],
            fg=PALETTE["future"],
            padx=8,
            pady=3,
        )
        self._lbl_future_totals.pack(side="right")

        self._future_tree = ttk.Treeview(
            fut_card,
            columns=("fecha", "faltan", "tipo", "categoria", "desc", "monto"),
            show="headings",
        )
        self._future_tree.heading("fecha", text="Fecha")
        self._future_tree.heading("faltan", text="Faltan")
        self._future_tree.heading("tipo", text="Tipo")
        self._future_tree.heading("categoria", text="Categoría")
        self._future_tree.heading("desc", text="Descripción")
        self._future_tree.heading("monto", text="Monto")
        self._future_tree.column("fecha", width=110, anchor="center")
        self._future_tree.column("faltan", width=95, anchor="center")
        self._future_tree.column("tipo", width=80, anchor="center")
        self._future_tree.column("categoria", width=140)
        self._future_tree.column("desc", width=260)
        self._future_tree.column("monto", width=110, anchor="e")
        self._future_tree.grid(row=1, column=0, sticky="nsew")
        self._future_tree.tag_configure("ingreso", foreground=PALETTE["income"])
        self._future_tree.tag_configure("gasto", foreground=PALETTE["future"])

    def _build_budgets_tab(self) -> None:
        self._tab_budgets.columnconfigure(0, weight=0)
        self._tab_budgets.columnconfigure(1, weight=1)
        self._tab_budgets.rowconfigure(0, weight=1)

        left = tk.Frame(
            self._tab_budgets,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
            width=310,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.grid_propagate(False)

        tk.Label(
            left,
            text="Definir límite mensual",
            font=("Segoe UI", 11, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(anchor="w", pady=(0, 10))

        tk.Label(left, text="Categoría de gasto:", bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        ttk.Combobox(
            left,
            textvariable=self._var_budget_cat,
            values=DEFAULT_CATEGORIES_EXPENSE,
        ).pack(fill="x", pady=(2, 10))

        tk.Label(left, text="Límite mensual (0 = sin límite):", bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        ttk.Entry(left, textvariable=self._var_budget_limit).pack(fill="x", pady=(2, 12))

        ttk.Button(
            left,
            text="Guardar presupuesto",
            style="Primary.TButton",
            command=self._save_category_budget,
        ).pack(fill="x")

        tk.Label(
            left,
            text="Usa esta sección para controlar topes mensuales por categoría (ej. Comida, Ocio o Viajes) según tu periodo seleccionado arriba.",
            font=("Segoe UI", 8),
            bg=PALETTE["bg_subtle"],
            fg=PALETTE["text_muted"],
            wraplength=275,
            justify="left",
            padx=8,
            pady=8,
        ).pack(fill="x", side="bottom")

        right = tk.Frame(
            self._tab_budgets,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        tk.Label(
            right,
            text="Estado de presupuestos en el periodo seleccionado",
            font=("Segoe UI", 11, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        self._budget_canvas = tk.Canvas(right, bg=PALETTE["bg_card"], highlightthickness=0)
        self._budget_canvas.grid(row=1, column=0, sticky="nsew")
        sb = ttk.Scrollbar(right, orient="vertical", command=self._budget_canvas.yview)
        sb.grid(row=1, column=1, sticky="ns")
        self._budget_canvas.configure(yscrollcommand=sb.set)

        self._budget_inner = tk.Frame(self._budget_canvas, bg=PALETTE["bg_card"])
        self._budget_window_id = self._budget_canvas.create_window(
            (0, 0), window=self._budget_inner, anchor="nw"
        )
        self._budget_inner.bind(
            "<Configure>",
            lambda _e: self._budget_canvas.configure(scrollregion=self._budget_canvas.bbox("all")),
        )
        self._budget_canvas.bind(
            "<Configure>",
            lambda e: self._budget_canvas.itemconfigure(self._budget_window_id, width=e.width),
        )

    # =========================================================================
    # Eventos y actualización de datos
    # =========================================================================

    def reload_all(self) -> None:
        self._transactions_cache = self.storage.list_transactions(self.active_user.id)
        self._refresh_filter_categories()
        summary = self._current_period_summary()
        self._render_summary_cards(summary)
        self._render_transactions_table()
        self._calendar_panel.set_data(self._transactions_cache, self.active_user.currency)
        self._refresh_comparison_choices()
        self._render_comparison()
        self._render_future_table()
        self._render_budgets(summary)
        self._status_var.set(
            f"Perfil: {self.active_user.name}  |  {len(self._transactions_cache)} movimientos guardados"
        )

    def _current_period_bounds(self) -> tuple[date, date]:
        try:
            start_d = date.fromisoformat(self._var_period_start.get().strip())
            end_d = date.fromisoformat(self._var_period_end.get().strip())
            if end_d < start_d:
                return start_d, start_d
            return start_d, end_d
        except ValueError:
            today = date.today()
            return month_bounds(today.year, today.month)

    def _current_period_summary(self) -> PeriodSummary:
        start_d, end_d = self._current_period_bounds()
        return calculate_period_summary(self._transactions_cache, start_d, end_d, date.today())

    def _on_period_preset_change(self, _event: object = None) -> None:
        preset = self._var_period_preset.get()
        today = date.today()
        if preset == "Mes actual":
            s, e = month_bounds(today.year, today.month)
        elif preset == "Mes anterior":
            pm = today.month - 1 or 12
            py = today.year if today.month > 1 else today.year - 1
            s, e = month_bounds(py, pm)
        elif preset == "Solo hoy":
            s, e = today, today
        elif preset == "Próximos 30 días":
            from datetime import timedelta

            s, e = today, today + timedelta(days=30)
        else:
            return
        self._var_period_start.set(s.isoformat())
        self._var_period_end.set(e.isoformat())
        self.reload_all()

    def _apply_custom_period(self) -> None:
        try:
            s = date.fromisoformat(self._var_period_start.get().strip())
            e = date.fromisoformat(self._var_period_end.get().strip())
        except ValueError:
            messagebox.showwarning(
                "Fecha inválida",
                "Usa el formato AAAA-MM-DD (por ejemplo 2026-12-01).",
                parent=self.root,
            )
            return
        if e < s:
            messagebox.showwarning(
                "Rango inválido",
                "La fecha final no puede ser anterior a la inicial.",
                parent=self.root,
            )
            return
        self._var_period_preset.set("Rango personalizado")
        self.reload_all()

    def _render_summary_cards(self, summary: PeriodSummary) -> None:
        cur = self.active_user.currency
        self._lbl_period_note.config(
            text=f"{summary.start_date.isoformat()}  →  {summary.end_date.isoformat()}"
        )
        self._card_income_val.config(text=format_money(summary.total_income, cur))
        self._card_income_sub.config(text=f"{len(summary.income_by_category)} categoría(s)")

        self._card_spent_val.config(text=format_money(summary.spent_expenses, cur))
        self._card_spent_sub.config(text="Gastado hasta hoy en el periodo")

        self._card_future_val.config(text=format_money(summary.future_expenses, cur))
        self._card_future_sub.config(text="Planeado / apartado en el periodo")

        avail_color = PALETTE["accent"] if summary.available_balance >= 0 else PALETTE["expense"]
        self._card_avail_val.config(text=format_money(summary.available_balance, cur), fg=avail_color)
        self._card_avail_sub.config(
            text=f"En caja sin apartados: {format_money(summary.cash_balance, cur)}"
        )

        self._card_daily_val.config(text=format_money(summary.daily_budget, cur))
        if summary.remaining_days > 0:
            self._card_daily_sub.config(
                text=f"Para {summary.remaining_days} día{'s' if summary.remaining_days != 1 else ''} restante{'s' if summary.remaining_days != 1 else ''}"
            )
        else:
            self._card_daily_sub.config(text="Periodo finalizado")

    # ---- Perfiles ----

    def _refresh_users_dropdown(self) -> None:
        self._users_cache = self.storage.list_users()
        names = [u.name for u in self._users_cache]
        self._combo_profile["values"] = names
        self._var_profile_combo.set(self.active_user.name)

    def _on_profile_combo_selected(self, _event: object) -> None:
        chosen_name = self._var_profile_combo.get()
        target = next((u for u in self._users_cache if u.name == chosen_name), None)
        if not target or target.id == self.active_user.id:
            return
        if target.has_pin:
            prompt = PinPromptDialog(self.root, target.name)
            if prompt.pin_value is None or not self.storage.verify_user_pin(target.id, prompt.pin_value):
                if prompt.pin_value is not None:
                    messagebox.showerror("PIN incorrecto", "No se pudo cambiar de perfil.", parent=self.root)
                self._var_profile_combo.set(self.active_user.name)
                return
        self.active_user = target
        self._reset_form()
        self.reload_all()

    def _open_profile_manager(self) -> None:
        dlg = ProfileManagerDialog(self.root, self.storage, self.active_user.id)
        updated = self.storage.get_user(dlg.selected_user_id)
        if updated:
            self.active_user = updated
        else:
            self.active_user = self.storage.list_users()[0]
        self._refresh_users_dropdown()
        self._reset_form()
        self.reload_all()

    # ---- Formulario de movimientos ----

    def _on_tx_type_change(self) -> None:
        cats = (
            DEFAULT_CATEGORIES_INCOME
            if self._var_tx_type.get() == "ingreso"
            else DEFAULT_CATEGORIES_EXPENSE
        )
        self._combo_category["values"] = cats
        if self._var_category.get() not in cats:
            self._var_category.set(cats[0])

    def _on_time_mode_change(self) -> None:
        mode = self._var_time_mode.get()
        if mode == "hoy":
            self._var_tx_date.set(date.today().isoformat())
            self._entry_tx_date.configure(state="disabled")
            self._btn_pick_tx_date.configure(state="disabled")
            self._end_date_wrap.pack_forget()
            self._lbl_tx_date.config(text="Fecha (hoy):")
        elif mode == "fecha":
            self._entry_tx_date.configure(state="normal")
            self._btn_pick_tx_date.configure(state="normal")
            self._end_date_wrap.pack_forget()
            self._lbl_tx_date.config(text="Fecha (AAAA-MM-DD):")
        else:
            self._entry_tx_date.configure(state="normal")
            self._btn_pick_tx_date.configure(state="normal")
            self._lbl_tx_date.config(text="Fecha inicio del plazo:")
            self._end_date_wrap.pack(fill="x", after=self._entry_tx_date.master)

    def _pick_date_into(self, target_var: tk.StringVar, callback=None) -> None:
        try:
            initial = date.fromisoformat(target_var.get().strip())
        except ValueError:
            initial = date.today()
        picker = DatePickerDialog(self.root, initial_date=initial)
        if picker.result is not None:
            target_var.set(picker.result.isoformat())
            if callback:
                callback()

    def _jump_to_add_for_date(self, chosen_date: date) -> None:
        self._reset_form()
        self._var_time_mode.set("fecha")
        self._on_time_mode_change()
        self._var_tx_date.set(chosen_date.isoformat())
        self._notebook.select(self._tab_movements)
        self._entry_amount.focus_set()

    def _save_transaction(self) -> None:
        raw_amount = self._var_amount.get().strip().replace(",", "")
        try:
            amount = float(raw_amount)
        except ValueError:
            messagebox.showwarning("Monto inválido", "Ingresa un monto numérico válido.", parent=self.root)
            return

        mode = self._var_time_mode.get()
        tx_date = date.today().isoformat() if mode == "hoy" else self._var_tx_date.get().strip()
        end_date = self._var_tx_end_date.get().strip() if mode == "plazo" else None
        period_mode = "plazo" if mode == "plazo" else "dia"

        try:
            if self._editing_tx_id is None:
                self.storage.add_transaction(
                    user_id=self.active_user.id,
                    tx_type=self._var_tx_type.get(),
                    amount=amount,
                    category=self._var_category.get(),
                    description=self._var_description.get(),
                    tx_date=tx_date,
                    end_date=end_date,
                    period_mode=period_mode,
                )
            else:
                self.storage.update_transaction(
                    tx_id=self._editing_tx_id,
                    tx_type=self._var_tx_type.get(),
                    amount=amount,
                    category=self._var_category.get(),
                    description=self._var_description.get(),
                    tx_date=tx_date,
                    end_date=end_date,
                    period_mode=period_mode,
                )
        except ValueError as exc:
            messagebox.showwarning("Dato inválido", str(exc), parent=self.root)
            return

        self._reset_form()
        self.reload_all()

    def _reset_form(self) -> None:
        self._editing_tx_id = None
        self._lbl_form_title.config(text="Nuevo movimiento")
        self._btn_save_tx.config(text="Guardar movimiento")
        self._var_amount.set("")
        self._var_description.set("")
        self._var_time_mode.set("hoy")
        self._on_time_mode_change()

    # ---- Tabla de movimientos ----

    def _refresh_filter_categories(self) -> None:
        cats = sorted({t.category for t in self._transactions_cache})
        values = ["Todas"] + cats
        self._combo_filter_cat["values"] = values
        if self._var_filter_cat.get() not in values:
            self._var_filter_cat.set("Todas")

    def _render_transactions_table(self) -> None:
        for item in self._tx_tree.get_children():
            self._tx_tree.delete(item)

        start_d, end_d = self._current_period_bounds()
        f_type = self._var_filter_type.get()
        tx_type_arg: Optional[str] = None
        only_fut: Optional[date] = None
        today = date.today()

        if f_type == "Ingresos":
            tx_type_arg = "ingreso"
        elif f_type == "Gastos":
            tx_type_arg = "gasto"
        elif f_type == "Solo futuros":
            only_fut = today

        filtered = filter_transactions(
            self._transactions_cache,
            start_date=None if only_fut else start_d,
            end_date=None if only_fut else end_d,
            tx_type=tx_type_arg,
            category=self._var_filter_cat.get(),
            only_future_from=only_fut,
            search_text=self._var_search.get(),
        )

        cur = self.active_user.currency
        for tx in filtered:
            is_fut = date.fromisoformat(tx.tx_date) > today
            date_lbl = f"{tx.tx_date} → {tx.end_date}" if tx.end_date else tx.tx_date
            tipo_lbl = "Ingreso" if tx.tx_type == "ingreso" else "Gasto"
            estado_lbl = "Futuro" if is_fut else "Realizado"
            tag = "ingreso" if tx.tx_type == "ingreso" else ("futuro" if is_fut else "gasto")
            sign = "+" if tx.tx_type == "ingreso" else "-"
            self._tx_tree.insert(
                "",
                "end",
                iid=str(tx.id),
                values=(
                    date_lbl,
                    tipo_lbl,
                    estado_lbl,
                    tx.category,
                    tx.description or "—",
                    f"{sign}{format_money(tx.amount, cur)}",
                ),
                tags=(tag,),
            )

    def _edit_selected_tx(self) -> None:
        sel = self._tx_tree.selection()
        if not sel:
            messagebox.showinfo("Selección", "Selecciona un movimiento de la tabla para editarlo.", parent=self.root)
            return
        tx = self.storage.get_transaction(int(sel[0]))
        if not tx:
            return
        self._editing_tx_id = tx.id
        self._lbl_form_title.config(text=f"Editando movimiento #{tx.id}")
        self._btn_save_tx.config(text="Actualizar")
        self._var_tx_type.set(tx.tx_type)
        self._on_tx_type_change()
        self._var_category.set(tx.category)
        self._var_amount.set(f"{tx.amount:.2f}")
        self._var_description.set(tx.description)

        if tx.end_date:
            self._var_time_mode.set("plazo")
            self._var_tx_date.set(tx.tx_date)
            self._var_tx_end_date.set(tx.end_date)
        else:
            self._var_time_mode.set("fecha")
            self._var_tx_date.set(tx.tx_date)
        self._on_time_mode_change()
        self._entry_amount.focus_set()

    def _delete_selected_tx(self) -> None:
        sel = self._tx_tree.selection()
        if not sel:
            messagebox.showinfo("Selección", "Selecciona un movimiento de la tabla para eliminarlo.", parent=self.root)
            return
        if not messagebox.askyesno("Confirmar", "¿Eliminar el movimiento seleccionado?", parent=self.root):
            return
        tx_id = int(sel[0])
        self.storage.delete_transaction(tx_id)
        if self._editing_tx_id == tx_id:
            self._reset_form()
        self.reload_all()

    def _export_csv(self) -> None:
        if not self._transactions_cache:
            messagebox.showinfo("Sin datos", "No hay movimientos para exportar.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Exportar movimientos a CSV",
            defaultextension=".csv",
            initialfile=f"gastos_{self.active_user.name.lower().replace(' ', '_')}.csv",
            filetypes=[("Archivo CSV", "*.csv")],
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.writer(fh)
            writer.writerow(["Fecha", "Fecha Fin", "Tipo", "Categoría", "Descripción", "Monto"])
            for tx in self._transactions_cache:
                writer.writerow([tx.tx_date, tx.end_date or "", tx.tx_type, tx.category, tx.description, tx.amount])
        messagebox.showinfo("Exportado", f"Archivo guardado en:\n{path}", parent=self.root)

    # ---- Comparativa y futuro ----

    def _refresh_comparison_choices(self) -> None:
        months = list_available_months(self._transactions_cache, date.today())
        self._month_map = {month_label_es(y, m): (y, m) for (y, m) in months}
        labels = list(self._month_map.keys())
        self._combo_comp_a["values"] = labels
        self._combo_comp_b["values"] = labels
        if labels:
            if self._var_comp_b.get() not in self._month_map:
                self._var_comp_b.set(labels[0])
            if self._var_comp_a.get() not in self._month_map:
                self._var_comp_a.set(labels[1] if len(labels) > 1 else labels[0])

    def _render_comparison(self) -> None:
        lbl_a = self._var_comp_a.get()
        lbl_b = self._var_comp_b.get()
        if lbl_a not in self._month_map or lbl_b not in self._month_map:
            return
        ym_a = self._month_map[lbl_a]
        ym_b = self._month_map[lbl_b]
        comp = compare_periods(
            self._transactions_cache,
            month_bounds(*ym_a),
            month_bounds(*ym_b),
            lbl_a,
            lbl_b,
            date.today(),
        )
        cur = self.active_user.currency
        diff_exp = comp.summary_b.total_expenses - comp.summary_a.total_expenses
        sign = "+" if diff_exp > 0 else ""
        self._lbl_comp_summary.config(
            text=f"Cambio en gastos ({lbl_a} → {lbl_b}): {sign}{format_money(diff_exp, cur)}"
        )

        for item in self._comp_tree.get_children():
            self._comp_tree.delete(item)
        for row in comp.category_rows:
            d_sign = "+" if row.difference > 0 else ""
            pct_txt = f"{row.pct_change:+.1f}%" if row.pct_change is not None else "Nuevo"
            self._comp_tree.insert(
                "",
                "end",
                values=(
                    row.category,
                    format_money(row.amount_a, cur),
                    format_money(row.amount_b, cur),
                    f"{d_sign}{format_money(row.difference, cur)}",
                    pct_txt,
                ),
            )
        self._draw_comparison_chart(comp)

    def _draw_comparison_chart(self, comp: PeriodComparison) -> None:
        c = self._comp_canvas
        c.delete("all")
        w = max(c.winfo_width(), 380)
        h = max(c.winfo_height(), 200)

        pad_l, pad_r, pad_t, pad_b = 56, 20, 32, 36
        plot_w = max(w - pad_l - pad_r, 100)
        plot_h = max(h - pad_t - pad_b, 80)

        groups = [
            ("Ingresos", comp.summary_a.total_income, comp.summary_b.total_income),
            ("Gastos", comp.summary_a.total_expenses, comp.summary_b.total_expenses),
            ("Saldo", max(0.0, comp.summary_a.available_balance), max(0.0, comp.summary_b.available_balance)),
        ]
        max_val = max([1.0] + [v for _, a, b in groups for v in (a, b)])

        # Leyenda superior
        c.create_rectangle(pad_l, 10, pad_l + 12, 22, fill="#94A3B8", outline="")
        c.create_text(pad_l + 18, 16, text=comp.label_a, anchor="w", font=("Segoe UI", 8, "bold"), fill=PALETTE["text"])
        c.create_rectangle(pad_l + 150, 10, pad_l + 162, 22, fill=PALETTE["accent"], outline="")
        c.create_text(pad_l + 168, 16, text=comp.label_b, anchor="w", font=("Segoe UI", 8, "bold"), fill=PALETTE["text"])

        # Línea base
        base_y = pad_t + plot_h
        c.create_line(pad_l, base_y, pad_l + plot_w, base_y, fill=PALETTE["border"], width=1)

        group_w = plot_w / len(groups)
        bar_w = min(36, group_w * 0.28)
        cur = self.active_user.currency

        for idx, (label, val_a, val_b) in enumerate(groups):
            cx = pad_l + group_w * (idx + 0.5)
            h_a = (val_a / max_val) * (plot_h - 14)
            h_b = (val_b / max_val) * (plot_h - 14)

            c.create_rectangle(cx - bar_w - 3, base_y - h_a, cx - 3, base_y, fill="#94A3B8", outline="")
            c.create_text(cx - bar_w / 2 - 3, base_y - h_a - 8, text=format_money(val_a, cur), font=("Segoe UI", 7), fill=PALETTE["text_muted"])

            c.create_rectangle(cx + 3, base_y - h_b, cx + bar_w + 3, base_y, fill=PALETTE["accent"], outline="")
            c.create_text(cx + bar_w / 2 + 3, base_y - h_b - 8, text=format_money(val_b, cur), font=("Segoe UI", 7, "bold"), fill=PALETTE["text"])

            c.create_text(cx, base_y + 16, text=label, font=("Segoe UI", 9, "bold"), fill=PALETTE["text"])

    def _render_future_table(self) -> None:
        for item in self._future_tree.get_children():
            self._future_tree.delete(item)
        today = date.today()
        items, fut_exp, fut_inc = summarize_future_commitments(self._transactions_cache, today)
        cur = self.active_user.currency
        self._lbl_future_totals.config(
            text=f"Apartado / gastos futuros: {format_money(fut_exp, cur)}   |   Ingresos futuros: {format_money(fut_inc, cur)}"
        )
        for tx in items:
            days_left = (date.fromisoformat(tx.tx_date) - today).days
            tag = "ingreso" if tx.tx_type == "ingreso" else "gasto"
            tipo = "Ingreso" if tx.tx_type == "ingreso" else "Gasto"
            self._future_tree.insert(
                "",
                "end",
                values=(
                    tx.tx_date,
                    f"{days_left} día{'s' if days_left != 1 else ''}",
                    tipo,
                    tx.category,
                    tx.description or "—",
                    format_money(tx.amount, cur),
                ),
                tags=(tag,),
            )

    # ---- Presupuestos por categoría ----

    def _save_category_budget(self) -> None:
        cat = self._var_budget_cat.get().strip()
        raw = self._var_budget_limit.get().strip().replace(",", "")
        try:
            limit = float(raw)
        except ValueError:
            messagebox.showwarning("Dato inválido", "Ingresa un límite numérico válido.", parent=self.root)
            return
        try:
            self.storage.set_category_budget(self.active_user.id, cat, limit)
        except ValueError as exc:
            messagebox.showwarning("Dato inválido", str(exc), parent=self.root)
            return
        self._var_budget_limit.set("")
        self.reload_all()

    def _render_budgets(self, summary: PeriodSummary) -> None:
        for child in self._budget_inner.winfo_children():
            child.destroy()

        budgets = self.storage.get_category_budgets(self.active_user.id)
        all_cats = sorted(set(budgets.keys()) | set(summary.expense_by_category.keys()))
        cur = self.active_user.currency

        if not all_cats:
            tk.Label(
                self._budget_inner,
                text="Aún no hay gastos ni límites configurados en este periodo.",
                bg=PALETTE["bg_card"],
                fg=PALETTE["text_muted"],
                pady=20,
            ).pack(anchor="w")
            return

        for cat in all_cats:
            spent = summary.expense_by_category.get(cat, 0.0)
            limit = budgets.get(cat, 0.0)

            row = tk.Frame(
                self._budget_inner,
                bg=PALETTE["bg_subtle"],
                highlightthickness=1,
                highlightbackground=PALETTE["border"],
                padx=12,
                pady=8,
            )
            row.pack(fill="x", pady=(0, 8))

            top = tk.Frame(row, bg=PALETTE["bg_subtle"])
            top.pack(fill="x")
            tk.Label(top, text=cat, font=("Segoe UI", 10, "bold"), bg=PALETTE["bg_subtle"], fg=PALETTE["text"]).pack(side="left")

            if limit > 0:
                pct = (spent / limit) * 100.0
                bar_col = (
                    PALETTE["expense"]
                    if pct > 100
                    else (PALETTE["future"] if pct >= 80 else PALETTE["income"])
                )
                status_txt = f"{format_money(spent, cur)} / {format_money(limit, cur)} ({pct:.0f}%)"
            else:
                pct = 0.0
                bar_col = PALETTE["accent"]
                status_txt = f"{format_money(spent, cur)} (sin límite)"

            tk.Label(top, text=status_txt, font=("Segoe UI", 9, "bold"), bg=PALETTE["bg_subtle"], fg=bar_col).pack(side="right")

            bar = tk.Canvas(row, height=10, bg="#E2E8F0", highlightthickness=0)
            bar.pack(fill="x", pady=(6, 0))
            ratio = min(1.0, pct / 100.0) if limit > 0 else 0.0
            bar.bind(
                "<Configure>",
                lambda e, canvas=bar, r=ratio, col=bar_col: (
                    canvas.delete("all"),
                    canvas.create_rectangle(0, 0, int(e.width * r), e.height, fill=col, outline=""),
                ),
            )
