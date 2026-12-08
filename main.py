"""Punto de entrada de la aplicación Gestor de Gastos Personales."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path

from app.storage import StorageManager
from app.ui.app_window import ExpenseAppWindow


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    db_path = base_dir / "data" / "gastos.db"
    storage = StorageManager(db_path)

    root = tk.Tk()
    ExpenseAppWindow(root, storage)
    root.mainloop()


if __name__ == "__main__":
    main()
