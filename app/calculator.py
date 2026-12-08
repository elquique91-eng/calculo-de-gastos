"""Lógica pura de cálculo financiero, filtros por plazo y comparativas."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Optional

from app.storage import Transaction


@dataclass(frozen=True)
class PeriodSummary:
    start_date: date
    end_date: date
    total_income: float
    spent_expenses: float
    future_expenses: float
    total_expenses: float
    available_balance: float
    cash_balance: float
    daily_budget: float
    remaining_days: int
    expense_by_category: dict[str, float]
    income_by_category: dict[str, float]


@dataclass(frozen=True)
class PeriodComparisonRow:
    category: str
    amount_a: float
    amount_b: float
    difference: float
    pct_change: Optional[float]


@dataclass(frozen=True)
class PeriodComparison:
    label_a: str
    label_b: str
    summary_a: PeriodSummary
    summary_b: PeriodSummary
    category_rows: list[PeriodComparisonRow]


def month_bounds(year: int, month: int) -> tuple[date, date]:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def transaction_in_range(tx: Transaction, start_date: date, end_date: date) -> bool:
    """Devuelve True si el movimiento cae o traslapa con [start_date, end_date]."""
    tx_start = date.fromisoformat(tx.tx_date)
    tx_end = date.fromisoformat(tx.end_date) if tx.end_date else tx_start
    return tx_start <= end_date and tx_end >= start_date


def transaction_on_day(tx: Transaction, target_day: date) -> bool:
    """Devuelve True si el movimiento corresponde al día indicado."""
    return transaction_in_range(tx, target_day, target_day)


def filter_transactions(
    transactions: Iterable[Transaction],
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    tx_type: Optional[str] = None,
    category: Optional[str] = None,
    only_future_from: Optional[date] = None,
    search_text: str = "",
) -> list[Transaction]:
    query = search_text.strip().lower()
    result: list[Transaction] = []
    for tx in transactions:
        if tx_type and tx.tx_type != tx_type:
            continue
        if category and category != "Todas" and tx.category != category:
            continue
        if start_date and end_date and not transaction_in_range(tx, start_date, end_date):
            continue
        if only_future_from is not None and date.fromisoformat(tx.tx_date) <= only_future_from:
            continue
        if query:
            haystack = f"{tx.category} {tx.description} {tx.tx_date}".lower()
            if query not in haystack:
                continue
        result.append(tx)
    return result


def calculate_period_summary(
    transactions: Iterable[Transaction],
    start_date: date,
    end_date: date,
    reference_date: Optional[date] = None,
) -> PeriodSummary:
    """Calcula ingresos, gastos realizados, apartados futuros y disponible diario."""
    ref = reference_date or date.today()
    total_income = 0.0
    spent_expenses = 0.0
    future_expenses = 0.0
    expense_by_category: dict[str, float] = {}
    income_by_category: dict[str, float] = {}

    for tx in transactions:
        if not transaction_in_range(tx, start_date, end_date):
            continue
        tx_d = date.fromisoformat(tx.tx_date)
        if tx.tx_type == "ingreso":
            total_income += tx.amount
            income_by_category[tx.category] = round(
                income_by_category.get(tx.category, 0.0) + tx.amount, 2
            )
        else:
            if tx_d > ref:
                future_expenses += tx.amount
            else:
                spent_expenses += tx.amount
            expense_by_category[tx.category] = round(
                expense_by_category.get(tx.category, 0.0) + tx.amount, 2
            )

    total_income = round(total_income, 2)
    spent_expenses = round(spent_expenses, 2)
    future_expenses = round(future_expenses, 2)
    total_expenses = round(spent_expenses + future_expenses, 2)
    available_balance = round(total_income - total_expenses, 2)
    cash_balance = round(total_income - spent_expenses, 2)

    if ref <= end_date:
        effective_start = max(ref, start_date)
        remaining_days = (end_date - effective_start).days + 1
    else:
        remaining_days = 0

    daily_budget = (
        round(available_balance / remaining_days, 2)
        if remaining_days > 0 and available_balance > 0
        else 0.0
    )

    return PeriodSummary(
        start_date=start_date,
        end_date=end_date,
        total_income=total_income,
        spent_expenses=spent_expenses,
        future_expenses=future_expenses,
        total_expenses=total_expenses,
        available_balance=available_balance,
        cash_balance=cash_balance,
        daily_budget=daily_budget,
        remaining_days=remaining_days,
        expense_by_category=dict(
            sorted(expense_by_category.items(), key=lambda item: item[1], reverse=True)
        ),
        income_by_category=dict(
            sorted(income_by_category.items(), key=lambda item: item[1], reverse=True)
        ),
    )


def compare_periods(
    transactions: Iterable[Transaction],
    range_a: tuple[date, date],
    range_b: tuple[date, date],
    label_a: str,
    label_b: str,
    reference_date: Optional[date] = None,
) -> PeriodComparison:
    tx_list = list(transactions)
    summary_a = calculate_period_summary(tx_list, range_a[0], range_a[1], reference_date)
    summary_b = calculate_period_summary(tx_list, range_b[0], range_b[1], reference_date)

    all_cats = sorted(
        set(summary_a.expense_by_category.keys()) | set(summary_b.expense_by_category.keys())
    )
    rows: list[PeriodComparisonRow] = []
    for cat in all_cats:
        val_a = summary_a.expense_by_category.get(cat, 0.0)
        val_b = summary_b.expense_by_category.get(cat, 0.0)
        diff = round(val_b - val_a, 2)
        pct = round((diff / val_a) * 100.0, 1) if val_a > 0 else None
        rows.append(
            PeriodComparisonRow(
                category=cat,
                amount_a=val_a,
                amount_b=val_b,
                difference=diff,
                pct_change=pct,
            )
        )

    return PeriodComparison(
        label_a=label_a,
        label_b=label_b,
        summary_a=summary_a,
        summary_b=summary_b,
        category_rows=rows,
    )


def summarize_future_commitments(
    transactions: Iterable[Transaction],
    reference_date: Optional[date] = None,
) -> tuple[list[Transaction], float, float]:
    """Devuelve movimientos con fecha futura (> hoy), total gastos futuros e ingresos futuros."""
    ref = reference_date or date.today()
    future_items = [
        tx for tx in transactions if date.fromisoformat(tx.tx_date) > ref
    ]
    future_items.sort(key=lambda t: (t.tx_date, t.id))
    future_expenses = round(
        sum(t.amount for t in future_items if t.tx_type == "gasto"), 2
    )
    future_incomes = round(
        sum(t.amount for t in future_items if t.tx_type == "ingreso"), 2
    )
    return future_items, future_expenses, future_incomes


def list_available_months(
    transactions: Iterable[Transaction],
    reference_date: Optional[date] = None,
) -> list[tuple[int, int]]:
    """Lista ordenada de (año, mes) presentes en los movimientos más el mes actual y anterior."""
    ref = reference_date or date.today()
    months: set[tuple[int, int]] = {(ref.year, ref.month)}
    prev_month = ref.month - 1 or 12
    prev_year = ref.year if ref.month > 1 else ref.year - 1
    months.add((prev_year, prev_month))

    for tx in transactions:
        d = date.fromisoformat(tx.tx_date)
        months.add((d.year, d.month))
        if tx.end_date:
            d_end = date.fromisoformat(tx.end_date)
            months.add((d_end.year, d_end.month))

    return sorted(months, reverse=True)
