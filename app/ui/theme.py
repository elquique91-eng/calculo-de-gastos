"""Tema visual modesto y utilidades de formato en español."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PALETTE = {
    "bg_app": "#F3F5F8",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_header": "#1E293B",
    "header_text": "#F8FAFC",
    "header_sub": "#94A3B8",
    "border": "#DCE2EA",
    "text": "#0F172A",
    "text_muted": "#64748B",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "accent_soft": "#EFF6FF",
    "income": "#15803D",
    "income_bg": "#ECFDF5",
    "expense": "#B91C1C",
    "expense_bg": "#FEF2F2",
    "future": "#B45309",
    "future_bg": "#FFFBEB",
    "neutral": "#334155",
}

MONTH_NAMES_ES = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]

WEEKDAYS_SHORT_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def format_money(amount: float, currency: str = "$") -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}{currency}{abs(amount):,.2f}"


def month_label_es(year: int, month: int) -> str:
    return f"{MONTH_NAMES_ES[month - 1]} {year}"


def apply_theme(root: tk.Tk | tk.Toplevel) -> ttk.Style:
    style = ttk.Style(root)
    available = style.theme_names()
    if "clam" in available:
        style.theme_use("clam")

    root.configure(bg=PALETTE["bg_app"])

    base_font = ("Segoe UI", 10)
    bold_font = ("Segoe UI", 10, "bold")
    small_font = ("Segoe UI", 9)

    style.configure(".", font=base_font, background=PALETTE["bg_app"], foreground=PALETTE["text"])
    style.configure("TFrame", background=PALETTE["bg_app"])
    style.configure("Card.TFrame", background=PALETTE["bg_card"], relief="flat")
    style.configure("Subtle.TFrame", background=PALETTE["bg_subtle"], relief="flat")

    style.configure("TLabel", background=PALETTE["bg_app"], foreground=PALETTE["text"])
    style.configure("Card.TLabel", background=PALETTE["bg_card"], foreground=PALETTE["text"])
    style.configure("Muted.TLabel", background=PALETTE["bg_app"], foreground=PALETTE["text_muted"], font=small_font)
    style.configure("CardMuted.TLabel", background=PALETTE["bg_card"], foreground=PALETTE["text_muted"], font=small_font)
    style.configure("SectionTitle.TLabel", background=PALETTE["bg_card"], foreground=PALETTE["text"], font=("Segoe UI", 11, "bold"))

    style.configure("TButton", padding=(10, 5), font=base_font, background="#E2E8F0", foreground=PALETTE["text"], borderwidth=0)
    style.map("TButton", background=[("active", "#CBD5E1"), ("disabled", "#F1F5F9")], foreground=[("disabled", "#94A3B8")])

    style.configure("Primary.TButton", padding=(12, 6), font=bold_font, background=PALETTE["accent"], foreground="#FFFFFF", borderwidth=0)
    style.map("Primary.TButton", background=[("active", PALETTE["accent_hover"]), ("disabled", "#93C5FD")])

    style.configure("Danger.TButton", padding=(10, 5), font=base_font, background="#FEE2E2", foreground=PALETTE["expense"], borderwidth=0)
    style.map("Danger.TButton", background=[("active", "#FECACA")])

    style.configure("TEntry", fieldbackground="#FFFFFF", padding=(6, 4), bordercolor=PALETTE["border"])
    style.configure("TCombobox", fieldbackground="#FFFFFF", padding=(5, 4), bordercolor=PALETTE["border"])
    style.configure("TRadiobutton", background=PALETTE["bg_card"], foreground=PALETTE["text"])

    style.configure("TNotebook", background=PALETTE["bg_app"], borderwidth=0, tabmargins=(0, 4, 0, 0))
    style.configure("TNotebook.Tab", padding=(14, 7), font=bold_font, background="#E2E8F0", foreground=PALETTE["text_muted"])
    style.map(
        "TNotebook.Tab",
        background=[("selected", PALETTE["bg_card"]), ("active", "#E8EEF5")],
        foreground=[("selected", PALETTE["accent"])],
    )

    style.configure(
        "Treeview",
        background="#FFFFFF",
        fieldbackground="#FFFFFF",
        foreground=PALETTE["text"],
        rowheight=28,
        bordercolor=PALETTE["border"],
        font=base_font,
    )
    style.configure(
        "Treeview.Heading",
        background="#F1F5F9",
        foreground=PALETTE["text"],
        font=("Segoe UI", 9, "bold"),
        padding=(6, 5),
        bordercolor=PALETTE["border"],
    )
    style.map("Treeview", background=[("selected", PALETTE["accent_soft"])], foreground=[("selected", PALETTE["text"])])

    return style
