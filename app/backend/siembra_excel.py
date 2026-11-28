"""Exportación a Excel del programa de siembra (Persona B).

El libro respeta la estructura de la plantilla «Programa Siembra.xlsx»:
- Hoja1:      exactamente las 9 columnas de la plantilla (LIRIO ... Asignacion Bulbos).
- Detalle:    todas las columnas del plan (finca, camas, curva usada, congelada...).
- Floracion:  requerido vs proyectado por flor, color y semana.
Estilo según los lineamientos de diseño: encabezado #1CA5B8, filas alternas #E2F6F6, fecha MM/DD/YYYY, miles con coma.
"""
from __future__ import annotations

import io
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PLANTILLA_COLS = ["LIRIO", "Fecha Siembra", "Semana Siembra", "Grupo Color", "VARIEDAD", "PROVEEDOR",
                  "CALIBRES", "Crops", "Asignacion Bulbos"]
DETALLE_COLS = ["id", "LIRIO", "Fecha Siembra", "Semana Siembra", "Grupo Color", "VARIEDAD", "PROVEEDOR",
                "CALIBRES", "Crops", "Asignacion Bulbos", "Finca", "Camas", "Tipo Curva", "Curva Usada",
                "Semana Objetivo", "Tallos Proyectados", "Congelada"]

_HEADER_FILL = PatternFill("solid", fgColor="1CA5B8")
_ALT_FILL = PatternFill("solid", fgColor="E2F6F6")
_FONT = Font(name="Open Sans", size=10)
_HEADER_FONT = Font(name="Open Sans", size=10, bold=True, color="FFFFFF")


def _write_sheet(ws, df: pd.DataFrame, cols: list[str]):
    ws.append(cols)
    for c in ws[1]:
        c.fill, c.font = _HEADER_FILL, _HEADER_FONT
        c.alignment = Alignment(horizontal="center")
    for i, row in enumerate(df[cols].itertuples(index=False), start=2):
        vals = []
        for col, v in zip(cols, row):
            if col == "Fecha Siembra" and v is not None and not pd.isna(v):
                v = date.fromisoformat(str(v)[:10])
            elif isinstance(v, bool):
                v = "Sí" if v else "No"
            elif hasattr(v, "item"):
                v = v.item()
            vals.append(v)
        ws.append(vals)
        for j, col in enumerate(cols, start=1):
            cell = ws.cell(row=i, column=j)
            cell.font = _FONT
            if i % 2 == 1:
                cell.fill = _ALT_FILL
            if col == "Fecha Siembra":
                cell.number_format = "mm/dd/yyyy"
            elif isinstance(cell.value, float):
                cell.number_format = "#,##0.00"
            elif isinstance(cell.value, int) and col not in ("Semana Siembra", "Semana Objetivo", "Crops", "id", "Semana"):
                cell.number_format = "#,##0"
    for j, col in enumerate(cols, start=1):
        width = max(len(str(col)), *(len(str(v)) for v in df[col].head(200))) if len(df) else len(str(col))
        ws.column_dimensions[get_column_letter(j)].width = min(max(width + 3, 12), 45)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def siembras_to_excel(siembras: pd.DataFrame, floracion: pd.DataFrame | None = None) -> bytes:
    """Devuelve el contenido .xlsx del programa de siembra."""
    df = siembras.copy()
    for col in DETALLE_COLS:
        if col not in df.columns:
            df[col] = None
    df = df.sort_values(["Fecha Siembra", "LIRIO", "Finca", "CALIBRES"]).reset_index(drop=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja1"  # igual que la plantilla
    _write_sheet(ws, df, PLANTILLA_COLS)
    _write_sheet(wb.create_sheet("Detalle"), df, DETALLE_COLS)
    if floracion is not None and len(floracion):
        fl = floracion.copy()
        _write_sheet(wb.create_sheet("Floracion"), fl, ["Flor", "Color", "Semana", "Requerido", "Proyectado", "Diferencia"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
