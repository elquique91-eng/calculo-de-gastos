"""Pruebas unitarias y de humo para almacenamiento, cálculos e interfaz Tkinter."""

from __future__ import annotations

import tempfile
import tkinter as tk
import unittest
from datetime import date
from pathlib import Path

from app.calculator import (
    calculate_period_summary,
    compare_periods,
    filter_transactions,
    month_bounds,
    summarize_future_commitments,
)
from app.storage import StorageManager
from app.ui.app_window import ExpenseAppWindow


class StorageAndCalculatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_gastos.db"
        self.storage = StorageManager(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_multi_user_isolation_and_pin(self) -> None:
        users = self.storage.list_users()
        self.assertEqual(len(users), 1)
        principal = users[0]

        mama = self.storage.create_user("Mamá", pin="1234", currency="MXN$")
        self.assertTrue(mama.has_pin)
        self.assertTrue(self.storage.verify_user_pin(mama.id, "1234"))
        self.assertFalse(self.storage.verify_user_pin(mama.id, "9999"))

        self.storage.add_transaction(
            principal.id, "ingreso", 5000, "Salario / Quincena", "Quincena", "2026-12-01"
        )
        self.storage.add_transaction(
            mama.id, "gasto", 320, "Comida", "Despensa", "2026-12-05"
        )
        self.storage.set_category_budget(mama.id, "Comida", 2000)

        self.assertEqual(len(self.storage.list_transactions(principal.id)), 1)
        self.assertEqual(len(self.storage.list_transactions(mama.id)), 1)
        self.assertEqual(self.storage.get_category_budgets(principal.id), {})
        self.assertEqual(self.storage.get_category_budgets(mama.id), {"Comida": 2000.0})

        self.storage.delete_user(mama.id)
        self.assertEqual(len(self.storage.list_users()), 1)
        with self.assertRaises(ValueError):
            self.storage.delete_user(principal.id)

    def test_period_summary_with_spent_future_and_daily_budget(self) -> None:
        user = self.storage.list_users()[0]
        self.storage.add_transaction(
            user.id, "ingreso", 10000, "Salario / Quincena", "Sueldo diciembre", "2026-12-01"
        )
        self.storage.add_transaction(
            user.id, "gasto", 2000, "Hogar y Servicios", "Renta", "2026-12-02"
        )
        self.storage.add_transaction(
            user.id, "gasto", 500, "Comida", "Comida de hoy", "2026-12-06"
        )
        # Gasto futuro dentro del mismo mes (apartado para salida de viaje)
        self.storage.add_transaction(
            user.id,
            "gasto",
            3000,
            "Viajes y Salidas",
            "Viaje fin de año",
            "2026-12-20",
            end_date="2026-12-22",
            period_mode="plazo",
        )

        txs = self.storage.list_transactions(user.id)
        s_start, s_end = month_bounds(2026, 12)
        summary = calculate_period_summary(txs, s_start, s_end, reference_date=date(2026, 12, 6))

        self.assertEqual(summary.total_income, 10000.0)
        self.assertEqual(summary.spent_expenses, 2500.0)
        self.assertEqual(summary.future_expenses, 3000.0)
        self.assertEqual(summary.total_expenses, 5500.0)
        self.assertEqual(summary.available_balance, 4500.0)
        self.assertEqual(summary.cash_balance, 7500.0)
        # Del 6 al 31 de diciembre inclusive son 26 días
        self.assertEqual(summary.remaining_days, 26)
        self.assertAlmostEqual(summary.daily_budget, round(4500.0 / 26, 2))

    def test_comparison_and_future_commitments(self) -> None:
        user = self.storage.list_users()[0]
        self.storage.add_transaction(user.id, "gasto", 1000, "Comida", "Nov", "2026-11-10")
        self.storage.add_transaction(user.id, "gasto", 1500, "Comida", "Dic", "2026-12-04")
        self.storage.add_transaction(user.id, "gasto", 2500, "Viajes y Salidas", "Viaje enero", "2027-01-15")

        txs = self.storage.list_transactions(user.id)
        comp = compare_periods(
            txs,
            month_bounds(2026, 11),
            month_bounds(2026, 12),
            "Noviembre 2026",
            "Diciembre 2026",
            reference_date=date(2026, 12, 6),
        )
        self.assertEqual(comp.summary_a.total_expenses, 1000.0)
        self.assertEqual(comp.summary_b.total_expenses, 1500.0)
        self.assertEqual(len(comp.category_rows), 1)
        self.assertEqual(comp.category_rows[0].difference, 500.0)
        self.assertEqual(comp.category_rows[0].pct_change, 50.0)

        future_items, fut_exp, fut_inc = summarize_future_commitments(txs, date(2026, 12, 6))
        self.assertEqual(len(future_items), 1)
        self.assertEqual(fut_exp, 2500.0)
        self.assertEqual(fut_inc, 0.0)

        only_future = filter_transactions(txs, only_future_from=date(2026, 12, 6))
        self.assertEqual(len(only_future), 1)


class TkinterSmokeTests(unittest.TestCase):
    def test_window_instantiation_and_add_transaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            storage = StorageManager(Path(tmp_dir) / "ui_test.db")
            root = tk.Tk()
            root.withdraw()
            try:
                app = ExpenseAppWindow(root, storage)
                app._var_tx_type.set("ingreso")
                app._on_tx_type_change()
                app._var_amount.set("4500")
                app._var_description.set("Pago prueba")
                app._save_transaction()
                root.update_idletasks()

                txs = storage.list_transactions(app.active_user.id)
                self.assertEqual(len(txs), 1)
                self.assertEqual(txs[0].amount, 4500.0)
                self.assertEqual(len(app._tx_tree.get_children()), 1)

                # Agregar gasto futuro y activar todas las pestañas para verificar renderizado
                app._var_tx_type.set("gasto")
                app._on_tx_type_change()
                app._var_time_mode.set("plazo")
                app._on_time_mode_change()
                app._var_tx_date.set("2099-01-10")
                app._var_tx_end_date.set("2099-01-12")
                app._var_amount.set("1200")
                app._var_description.set("Viaje futuro")
                app._save_transaction()

                app._var_budget_cat.set("Viajes y Salidas")
                app._var_budget_limit.set("2000")
                app._save_category_budget()

                for tab in (
                    app._tab_movements,
                    app._tab_calendar,
                    app._tab_compare,
                    app._tab_budgets,
                ):
                    app._notebook.select(tab)
                    root.update()

                self.assertEqual(len(app._future_tree.get_children()), 1)
            finally:
                root.destroy()


if __name__ == "__main__":
    unittest.main()
