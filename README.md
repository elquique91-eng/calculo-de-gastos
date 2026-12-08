# calculo-de-gastos

Aplicación de escritorio en **Python + Tkinter** para calcular, registrar y administrar gastos e ingresos personales, con soporte para múltiples perfiles en una misma computadora, planeación de gastos futuros (como viajes o salidas), calendario mensual y comparativas entre periodos.

## Funcionalidades principales

- **Múltiples perfiles en la misma laptop:** Crea perfiles independientes (por ejemplo, para distintos miembros de la familia) con símbolo de moneda propio y **PIN opcional**. Cada perfil mantiene aislados sus movimientos y presupuestos.
- **Registro flexible por fecha o plazo:**
  - **Hoy:** Registro rápido del día actual.
  - **Día / Futuro:** Registra ingresos o gastos en cualquier fecha; si la fecha es posterior a hoy, el sistema lo clasifica automáticamente como **Apartado futuro** para no confundirlo con tu dinero disponible hoy.
  - **Plazo:** Registra movimientos que abarcan un rango de fechas (inicio – fin).
- **Cálculo automático del periodo:** Muestra tarjetas resumen con **Ingresos / Ganancias**, **Gastos realizados**, **Apartado futuro**, **Saldo disponible real** (y en caja sin apartados) y **Presupuesto diario sugerido** para los días restantes del periodo.
- **Calendario mensual interactivo:** Visualiza ingresos, gastos y compromisos futuros por día, consulta el detalle diario y agrega movimientos directamente en la fecha seleccionada.
- **Comparativa y agenda futura:** Compara dos meses lado a lado con gráfica de barras y desglose por categoría, además de una lista cronológica de todos tus gastos o ingresos programados a futuro.
- **Presupuestos por categoría y exportación:** Configura límites mensuales por categoría con barras de progreso visuales y exporta tu historial a formato `.csv`.

## Requisitos

- **Python 3.10 o superior** (la aplicación usa únicamente la biblioteca estándar de Python: `tkinter`, `sqlite3`, `calendar`, `csv`, `hashlib`, `datetime`). No requiere instalar paquetes externos con `pip`.

## Cómo ejecutar

1. Clona el repositorio:
   ```bash
   git clone https://github.com/elquique91-eng/calculo-de-gastos.git
   cd calculo-de-gastos
   ```

2. Inicia la aplicación:
   ```bash
   python main.py
   ```
   > Al iniciar por primera vez se creará automáticamente la base de datos local en `data/gastos.db` con un perfil `Principal`.

3. *(Opcional)* Ejecuta las pruebas automatizadas:
   ```bash
   python -m unittest discover -s tests -v
   ```

## Estructura del proyecto

```text
calculo-de-gastos/
├── main.py                     # Punto de entrada de la aplicación
├── README.md                   # Documentación del proyecto
├── app/
│   ├── __init__.py
│   ├── storage.py              # Persistencia SQLite multiusuario y presupuestos
│   ├── calculator.py           # Cálculos de saldo, apartado futuro y comparativas
│   └── ui/
│       ├── __init__.py
│       ├── theme.py            # Paleta de colores y estilos ttk
│       ├── calendar_widget.py  # Calendario mensual y selector de fechas
│       ├── profile_dialog.py   # Gestión de perfiles de usuario y PIN
│       └── app_window.py       # Ventana principal y pestañas
└── tests/
    ├── __init__.py
    └── test_app.py             # Pruebas unitarias y de humo para Tkinter
```
