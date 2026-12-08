"""Diálogos para administrar múltiples perfiles de usuario y PIN opcional."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from app.storage import StorageManager, UserProfile
from app.ui.theme import PALETTE


class PinPromptDialog(tk.Toplevel):
    """Solicita el PIN de un perfil antes de cambiar a él."""

    def __init__(self, parent: tk.Misc, user_name: str) -> None:
        super().__init__(parent)
        self.title("Perfil protegido")
        self.resizable(False, False)
        self.configure(bg=PALETTE["bg_card"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.pin_value: Optional[str] = None

        frame = tk.Frame(self, bg=PALETTE["bg_card"], padx=18, pady=16)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame,
            text=f"Ingresa el PIN para '{user_name}':",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(anchor="w", pady=(0, 8))

        self._var_pin = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=self._var_pin, show="•", width=22)
        entry.pack(fill="x", pady=(0, 12))
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self._confirm())

        btns = tk.Frame(frame, bg=PALETTE["bg_card"])
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancelar", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btns, text="Entrar", style="Primary.TButton", command=self._confirm).pack(side="right")

        self.update_idletasks()
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_width()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.wait_window(self)

    def _confirm(self) -> None:
        self.pin_value = self._var_pin.get()
        self.destroy()


class ProfileManagerDialog(tk.Toplevel):
    """Permite crear, editar y eliminar perfiles independientes en la misma laptop."""

    def __init__(
        self,
        parent: tk.Misc,
        storage: StorageManager,
        active_user_id: int,
    ) -> None:
        super().__init__(parent)
        self.title("Perfiles de usuario")
        self.geometry("620x390")
        self.resizable(False, False)
        self.configure(bg=PALETTE["bg_app"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._storage = storage
        self._active_user_id = active_user_id
        self.selected_user_id: int = active_user_id
        self.changed = False

        self._editing_id: Optional[int] = None
        self._var_name = tk.StringVar()
        self._var_currency = tk.StringVar(value="$")
        self._var_pin = tk.StringVar()

        self._build_ui()
        self._reload_list()

        self.update_idletasks()
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_width()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.wait_window(self)

    def _build_ui(self) -> None:
        container = tk.Frame(self, bg=PALETTE["bg_app"], padx=14, pady=14)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(0, weight=1)

        # Lista de perfiles
        left = tk.Frame(
            container,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=12,
            pady=12,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        tk.Label(
            left,
            text="Perfiles en esta computadora",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self._tree = ttk.Treeview(
            left,
            columns=("nombre", "moneda", "pin"),
            show="headings",
            selectmode="browse",
        )
        self._tree.heading("nombre", text="Nombre")
        self._tree.heading("moneda", text="Moneda")
        self._tree.heading("pin", text="PIN")
        self._tree.column("nombre", width=140)
        self._tree.column("moneda", width=60, anchor="center")
        self._tree.column("pin", width=65, anchor="center")
        self._tree.grid(row=1, column=0, sticky="nsew")
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

        left_btns = tk.Frame(left, bg=PALETTE["bg_card"])
        left_btns.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(left_btns, text="Nuevo", command=self._start_new).pack(side="left")
        ttk.Button(left_btns, text="Eliminar", style="Danger.TButton", command=self._delete_selected).pack(side="right")

        # Formulario crear / editar
        right = tk.Frame(
            container,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=14,
            pady=12,
        )
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self._lbl_form = tk.Label(
            right,
            text="Crear nuevo perfil",
            font=("Segoe UI", 10, "bold"),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        )
        self._lbl_form.pack(anchor="w", pady=(0, 10))

        tk.Label(right, text="Nombre (ej. Mamá, Papá, Carlos):", bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        ttk.Entry(right, textvariable=self._var_name).pack(fill="x", pady=(2, 10))

        tk.Label(right, text="Símbolo de moneda:", bg=PALETTE["bg_card"], fg=PALETTE["text"]).pack(anchor="w")
        ttk.Combobox(
            right,
            textvariable=self._var_currency,
            values=["$", "MXN$", "USD$", "€", "S/", "Q"],
            width=12,
        ).pack(anchor="w", pady=(2, 10))

        tk.Label(
            right,
            text="PIN opcional (deja vacío si no quieres clave):",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text"],
        ).pack(anchor="w")
        ttk.Entry(right, textvariable=self._var_pin, show="•").pack(fill="x", pady=(2, 4))
        self._lbl_pin_hint = tk.Label(
            right,
            text="Cada perfil guarda sus propios gastos, ingresos y presupuestos.",
            font=("Segoe UI", 8),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            wraplength=240,
            justify="left",
        )
        self._lbl_pin_hint.pack(anchor="w", pady=(2, 12))

        form_btns = tk.Frame(right, bg=PALETTE["bg_card"])
        form_btns.pack(fill="x", pady=(4, 0))
        ttk.Button(form_btns, text="Guardar perfil", style="Primary.TButton", command=self._save).pack(side="left")

        bottom = tk.Frame(self, bg=PALETTE["bg_app"], padx=14, pady=8)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Usar perfil seleccionado y cerrar", command=self._use_and_close).pack(side="right")

    def _reload_list(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._users: list[UserProfile] = self._storage.list_users()
        for user in self._users:
            pin_txt = "Sí" if user.has_pin else "No"
            self._tree.insert(
                "",
                "end",
                iid=str(user.id),
                values=(user.name, user.currency, pin_txt),
            )
        if self._tree.exists(str(self._active_user_id)):
            self._tree.selection_set(str(self._active_user_id))

    def _on_select(self, _event: object) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        uid = int(sel[0])
        user = next((u for u in self._users if u.id == uid), None)
        if not user:
            return
        self._editing_id = user.id
        self.selected_user_id = user.id
        self._lbl_form.config(text=f"Editar perfil: {user.name}")
        self._var_name.set(user.name)
        self._var_currency.set(user.currency)
        self._var_pin.set("")
        self._lbl_pin_hint.config(
            text="Escribe un nuevo PIN solo si deseas cambiarlo (o déjalo vacío para mantener el actual)."
            if user.has_pin
            else "Este perfil no tiene PIN. Escribe uno si deseas protegerlo."
        )

    def _start_new(self) -> None:
        self._editing_id = None
        self._tree.selection_remove(self._tree.selection())
        self._lbl_form.config(text="Crear nuevo perfil")
        self._var_name.set("")
        self._var_currency.set("$")
        self._var_pin.set("")
        self._lbl_pin_hint.config(
            text="Cada perfil guarda sus propios gastos, ingresos y presupuestos."
        )

    def _save(self) -> None:
        name = self._var_name.get().strip()
        currency = self._var_currency.get().strip() or "$"
        pin = self._var_pin.get().strip()
        try:
            if self._editing_id is None:
                created = self._storage.create_user(name=name, pin=pin, currency=currency)
                self.selected_user_id = created.id
            else:
                new_pin = pin if pin else None
                self._storage.update_user(
                    user_id=self._editing_id,
                    name=name,
                    currency=currency,
                    new_pin=new_pin,
                )
                self.selected_user_id = self._editing_id
        except ValueError as exc:
            messagebox.showwarning("Dato inválido", str(exc), parent=self)
            return

        self.changed = True
        self._reload_list()
        if self._tree.exists(str(self.selected_user_id)):
            self._tree.selection_set(str(self.selected_user_id))
        messagebox.showinfo("Listo", "Perfil guardado correctamente.", parent=self)

    def _delete_selected(self) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        uid = int(sel[0])
        user = next((u for u in self._users if u.id == uid), None)
        if not user:
            return
        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar el perfil '{user.name}' y todos sus movimientos registrados?",
            parent=self,
        ):
            return
        try:
            self._storage.delete_user(uid)
        except ValueError as exc:
            messagebox.showwarning("No permitido", str(exc), parent=self)
            return
        self.changed = True
        remaining = self._storage.list_users()
        self._active_user_id = remaining[0].id
        self.selected_user_id = remaining[0].id
        self._start_new()
        self._reload_list()

    def _use_and_close(self) -> None:
        sel = self._tree.selection()
        if sel:
            uid = int(sel[0])
            user = next((u for u in self._users if u.id == uid), None)
            if user and user.has_pin and user.id != self._active_user_id:
                prompt = PinPromptDialog(self, user.name)
                if prompt.pin_value is None:
                    return
                if not self._storage.verify_user_pin(user.id, prompt.pin_value):
                    messagebox.showerror("PIN incorrecto", "El PIN ingresado no es válido.", parent=self)
                    return
            self.selected_user_id = uid
        self.destroy()
