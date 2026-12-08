"""Persistencia SQLite multiusuario para perfiles, movimientos y presupuestos."""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterator, Optional

DEFAULT_CATEGORIES_EXPENSE = [
    "Comida",
    "Transporte",
    "Hogar y Servicios",
    "Salud",
    "Ocio",
    "Viajes y Salidas",
    "Educación",
    "Otros",
]

DEFAULT_CATEGORIES_INCOME = [
    "Salario / Quincena",
    "Ganancias / Ventas",
    "Freelance / Extra",
    "Ahorro previo",
    "Otros ingresos",
]


@dataclass(frozen=True)
class UserProfile:
    id: int
    name: str
    has_pin: bool
    currency: str
    created_at: str


@dataclass(frozen=True)
class Transaction:
    id: int
    user_id: int
    tx_type: str  # 'ingreso' | 'gasto'
    amount: float
    category: str
    description: str
    tx_date: str  # YYYY-MM-DD
    end_date: Optional[str]  # YYYY-MM-DD or None
    period_mode: str  # 'dia' | 'plazo' | 'mensual'
    created_at: str


@dataclass(frozen=True)
class CategoryBudget:
    id: int
    user_id: int
    category: str
    monthly_limit: float


def _hash_pin(pin: str) -> str:
    if not pin:
        return ""
    return hashlib.sha256(f"gestor_gastos::{pin}".encode("utf-8")).hexdigest()


class StorageManager:
    """Administra la base de datos SQLite local para múltiples usuarios."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    pin_hash TEXT NOT NULL DEFAULT '',
                    currency TEXT NOT NULL DEFAULT '$',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    tx_type TEXT NOT NULL CHECK (tx_type IN ('ingreso', 'gasto')),
                    amount REAL NOT NULL CHECK (amount > 0),
                    category TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    tx_date TEXT NOT NULL,
                    end_date TEXT,
                    period_mode TEXT NOT NULL DEFAULT 'dia'
                        CHECK (period_mode IN ('dia', 'plazo', 'mensual')),
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_tx_user_date
                    ON transactions(user_id, tx_date);

                CREATE TABLE IF NOT EXISTS category_budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    monthly_limit REAL NOT NULL CHECK (monthly_limit >= 0),
                    UNIQUE(user_id, category),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                now = datetime.now().isoformat(timespec="seconds")
                conn.execute(
                    "INSERT INTO users (name, pin_hash, currency, created_at) VALUES (?, '', '$', ?)",
                    ("Principal", now),
                )

    # ---- Perfiles de usuario ----

    def list_users(self) -> list[UserProfile]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, name, pin_hash, currency, created_at FROM users ORDER BY id ASC"
            ).fetchall()
        return [
            UserProfile(
                id=row["id"],
                name=row["name"],
                has_pin=bool(row["pin_hash"]),
                currency=row["currency"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_user(self, user_id: int) -> Optional[UserProfile]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, name, pin_hash, currency, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return UserProfile(
            id=row["id"],
            name=row["name"],
            has_pin=bool(row["pin_hash"]),
            currency=row["currency"],
            created_at=row["created_at"],
        )

    def create_user(self, name: str, pin: str = "", currency: str = "$") -> UserProfile:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("El nombre del perfil no puede estar vacío.")
        now = datetime.now().isoformat(timespec="seconds")
        pin_hash = _hash_pin(pin.strip())
        clean_currency = (currency or "$").strip() or "$"
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO users (name, pin_hash, currency, created_at) VALUES (?, ?, ?, ?)",
                    (clean_name, pin_hash, clean_currency, now),
                )
                user_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Ya existe un perfil llamado '{clean_name}'.") from exc
        created = self.get_user(int(user_id))
        assert created is not None
        return created

    def update_user(
        self,
        user_id: int,
        name: str,
        currency: str = "$",
        new_pin: Optional[str] = None,
    ) -> UserProfile:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("El nombre del perfil no puede estar vacío.")
        clean_currency = (currency or "$").strip() or "$"
        try:
            with self._connect() as conn:
                if new_pin is None:
                    conn.execute(
                        "UPDATE users SET name = ?, currency = ? WHERE id = ?",
                        (clean_name, clean_currency, user_id),
                    )
                else:
                    conn.execute(
                        "UPDATE users SET name = ?, currency = ?, pin_hash = ? WHERE id = ?",
                        (clean_name, clean_currency, _hash_pin(new_pin.strip()), user_id),
                    )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Ya existe un perfil llamado '{clean_name}'.") from exc
        updated = self.get_user(user_id)
        if updated is None:
            raise ValueError("Perfil no encontrado.")
        return updated

    def verify_user_pin(self, user_id: int, pin: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT pin_hash FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        if row is None:
            return False
        stored = row["pin_hash"]
        if not stored:
            return True
        return stored == _hash_pin(pin.strip())

    def delete_user(self, user_id: int) -> None:
        users = self.list_users()
        if len(users) <= 1:
            raise ValueError("Debe existir al menos un perfil activo en la aplicación.")
        with self._connect() as conn:
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    # ---- Movimientos (Ingresos / Gastos / Futuros) ----

    def add_transaction(
        self,
        user_id: int,
        tx_type: str,
        amount: float,
        category: str,
        description: str,
        tx_date: str,
        end_date: Optional[str] = None,
        period_mode: str = "dia",
    ) -> Transaction:
        if tx_type not in ("ingreso", "gasto"):
            raise ValueError("El tipo debe ser 'ingreso' o 'gasto'.")
        if amount <= 0:
            raise ValueError("El monto debe ser mayor a cero.")
        if period_mode not in ("dia", "plazo", "mensual"):
            raise ValueError("Modo de periodo inválido.")
        # Validar formato ISO YYYY-MM-DD
        start_d = date.fromisoformat(tx_date)
        clean_end: Optional[str] = None
        if end_date:
            end_d = date.fromisoformat(end_date)
            if end_d < start_d:
                raise ValueError("La fecha final del plazo no puede ser menor a la inicial.")
            clean_end = end_d.isoformat()

        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO transactions
                    (user_id, tx_type, amount, category, description, tx_date, end_date, period_mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    tx_type,
                    round(float(amount), 2),
                    category.strip() or "Otros",
                    description.strip(),
                    start_d.isoformat(),
                    clean_end,
                    period_mode,
                    now,
                ),
            )
            tx_id = int(cursor.lastrowid)
        tx = self.get_transaction(tx_id)
        assert tx is not None
        return tx

    def get_transaction(self, tx_id: int) -> Optional[Transaction]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        return self._row_to_tx(row) if row else None

    def update_transaction(
        self,
        tx_id: int,
        tx_type: str,
        amount: float,
        category: str,
        description: str,
        tx_date: str,
        end_date: Optional[str] = None,
        period_mode: str = "dia",
    ) -> Transaction:
        if tx_type not in ("ingreso", "gasto"):
            raise ValueError("El tipo debe ser 'ingreso' o 'gasto'.")
        if amount <= 0:
            raise ValueError("El monto debe ser mayor a cero.")
        start_d = date.fromisoformat(tx_date)
        clean_end: Optional[str] = None
        if end_date:
            end_d = date.fromisoformat(end_date)
            if end_d < start_d:
                raise ValueError("La fecha final del plazo no puede ser menor a la inicial.")
            clean_end = end_d.isoformat()

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE transactions
                SET tx_type = ?, amount = ?, category = ?, description = ?,
                    tx_date = ?, end_date = ?, period_mode = ?
                WHERE id = ?
                """,
                (
                    tx_type,
                    round(float(amount), 2),
                    category.strip() or "Otros",
                    description.strip(),
                    start_d.isoformat(),
                    clean_end,
                    period_mode,
                    tx_id,
                ),
            )
        updated = self.get_transaction(tx_id)
        if updated is None:
            raise ValueError("Movimiento no encontrado.")
        return updated

    def delete_transaction(self, tx_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))

    def list_transactions(self, user_id: int) -> list[Transaction]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? ORDER BY tx_date DESC, id DESC",
                (user_id,),
            ).fetchall()
        return [self._row_to_tx(r) for r in rows]

    # ---- Presupuestos por categoría ----

    def set_category_budget(self, user_id: int, category: str, monthly_limit: float) -> None:
        if monthly_limit < 0:
            raise ValueError("El límite no puede ser negativo.")
        clean_cat = category.strip()
        if not clean_cat:
            raise ValueError("La categoría no puede estar vacía.")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO category_budgets (user_id, category, monthly_limit)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, category)
                DO UPDATE SET monthly_limit = excluded.monthly_limit
                """,
                (user_id, clean_cat, round(float(monthly_limit), 2)),
            )

    def get_category_budgets(self, user_id: int) -> dict[str, float]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, monthly_limit FROM category_budgets WHERE user_id = ? ORDER BY category",
                (user_id,),
            ).fetchall()
        return {row["category"]: float(row["monthly_limit"]) for row in rows}

    @staticmethod
    def _row_to_tx(row: sqlite3.Row) -> Transaction:
        return Transaction(
            id=row["id"],
            user_id=row["user_id"],
            tx_type=row["tx_type"],
            amount=float(row["amount"]),
            category=row["category"],
            description=row["description"],
            tx_date=row["tx_date"],
            end_date=row["end_date"],
            period_mode=row["period_mode"],
            created_at=row["created_at"],
        )
