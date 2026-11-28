from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .db import connect

EXPECTED_HEADERS: dict[str, tuple[str, ...]] = {
    "Asignacion bulbos.xlsx": (
        "LIRIO", "Grupo Color", "VARIEDAD", "PROVEEDOR", "CALIBRES",
        "Crops", "Asignacion Bulbos",
    ),
    "Bulbos x cama.xlsx": ("Flor", "Bulbos x cama"),
    "Calendario.xlsx": ("Fecha", "semana"),
    "Curvas.xlsx": (
        "Finca", "Producto", "Variedad", "Periodo", "D. INIC.", "D. FIN",
        "SPAN", "% APROV", *(str(day) for day in range(1, 31)),
    ),
    "Disponibilidad Fincas.xlsx": ("Flor", "Semana Siembra", "Finca", "Camas"),
    "Orden de fincas.xlsx": ("Flor", "Finca", "Orden"),
    "Parametro de canastillas.xlsx": ("CALIBRES", "Bulbos x Canastilla"),
    "Requerimiento.xlsx": ("Flor", "Day Week", "Color", "Requerimiento"),
    "Tipo de curva x sem Siembra.xlsx": ("Flor", "Semana Siembra", "Tipo", "Crops"),
}

MASTER_CONFIG: dict[str, dict[str, Any]] = {
    "flowers": {"table": "flower", "key": "flower_name", "columns": ("flower_name",)},
    "farms": {"table": "farm", "key": "farm_name", "columns": ("farm_name",)},
    "suppliers": {"table": "supplier", "key": "supplier_name", "columns": ("supplier_name",)},
    "basket-capacity": {
        "table": "basket_capacity", "key": "size_label",
        "columns": ("size_label", "bulbs_per_basket"),
        "numeric": ("bulbs_per_basket",),
    },
    "bulbs-per-bed": {
        "table": "bulbs_per_bed", "key": "flower_name",
        "columns": ("flower_name", "bulbs_per_bed"), "numeric": ("bulbs_per_bed",),
    },
    "variety-curve-alias": {
        "table": "variety_curve_alias", "key": "variety_name",
        "key_fields": ("flower_name", "variety_name"),
        "columns": ("flower_name", "variety_name", "curve_variety_name"),
    },
    "farm-priorities": {
        "table": "farm_priority", "key": "flower_name",
        "key_fields": ("flower_name", "farm_name"),
        "columns": ("flower_name", "farm_name", "priority"), "numeric": ("priority",),
    },
}


def validate_workbook(path: Path, expected_name: str) -> dict[str, Any]:
    expected = EXPECTED_HEADERS.get(expected_name)
    if expected is None:
        return {"valid": False, "errors": ["Nombre de insumo no reconocido."]}
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        actual = tuple(
            str(value).strip() if value is not None else ""
            for value in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
        )
        workbook.close()
    except Exception as exc:
        return {"valid": False, "errors": [f"No se pudo leer el Excel: {exc}"]}
    actual_nonempty = tuple(value for value in actual if value)
    expected_nonempty = tuple(value for value in expected if value)
    errors = []
    if actual_nonempty != expected_nonempty:
        errors.append(
            "Encabezados incompatibles. Esperados: "
            + " | ".join(expected_nonempty)
            + ". Recibidos: "
            + " | ".join(actual_nonempty)
        )
    return {"valid": not errors, "errors": errors, "headers": list(actual_nonempty)}


def get_alerts() -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    with connect() as connection:
        missing_baskets = connection.execute(
            """SELECT DISTINCT a.size_label
               FROM bulb_allocation a
               LEFT JOIN basket_capacity b USING(size_label)
               WHERE b.size_label IS NULL ORDER BY a.size_label"""
        ).fetchall()
        for row in missing_baskets:
            alerts.append({
                "severity": "error", "code": "MISSING_BASKET_CAPACITY",
                "source": "Parametro de canastillas.xlsx",
                "message": f"El calibre {row['size_label']} está asignado, pero no tiene bulbos por canastilla.",
            })

        priority_count = connection.execute(
            "SELECT COUNT(*) FROM farm_priority"
        ).fetchone()[0]
        if priority_count <= 5:
            alerts.append({
                "severity": "warning", "code": "LOW_FARM_PRIORITY_COVERAGE",
                "source": "Orden de fincas.xlsx",
                "message": f"Solo hay {priority_count} prioridades de finca. Confirma si la cobertura está completa.",
            })

        missing_bed = connection.execute(
            """SELECT flower_name FROM flower f
               LEFT JOIN bulbs_per_bed b USING(flower_name)
               WHERE b.flower_name IS NULL ORDER BY flower_name"""
        ).fetchall()
        for row in missing_bed:
            alerts.append({
                "severity": "error", "code": "MISSING_BULBS_PER_BED",
                "source": "Bulbos x cama.xlsx",
                "message": f"Falta el parámetro de bulbos por cama para {row['flower_name']}.",
            })

        missing_curve = connection.execute(
            """SELECT COUNT(*) FROM bed_availability a
               LEFT JOIN curve_type_by_week t
                 ON t.flower_name = a.flower_name AND t.week_id = a.week_id
               WHERE t.flower_name IS NULL"""
        ).fetchone()[0]
        if missing_curve:
            alerts.append({
                "severity": "warning", "code": "MISSING_CURVE_TYPE",
                "source": "Tipo de curva x sem Siembra.xlsx",
                "message": f"Falta tipo de curva para {missing_curve} combinaciones de flor/semana con disponibilidad de siembra.",
            })

        # Pares (flor, variedad) con bulbos > 0 sin curva propia ni equivalencia configurada.
        # COMPETITION / DUCATI (0 bulbos) no alertan: no hay nada que sembrar.
        pending = connection.execute(
            """SELECT a.flower_name, a.variety_name, SUM(a.assigned_bulbs) AS bulbs
               FROM bulb_allocation a
               WHERE NOT EXISTS (
                       SELECT 1 FROM harvest_curve c
                       WHERE c.flower_name = a.flower_name AND c.variety_name = a.variety_name)
                 AND NOT EXISTS (
                       SELECT 1 FROM variety_curve_alias v
                       WHERE v.flower_name = a.flower_name AND v.variety_name = a.variety_name)
               GROUP BY a.flower_name, a.variety_name
               HAVING SUM(a.assigned_bulbs) > 0
               ORDER BY bulbs DESC"""
        ).fetchall()
        if pending:
            names = ", ".join(row["variety_name"] for row in pending[:12]) + (" ..." if len(pending) > 12 else "")
            total = sum(row["bulbs"] for row in pending)
            alerts.append({
                "severity": "warning", "code": "MISSING_HARVEST_CURVE",
                "source": "Curvas.xlsx",
                "message": (f"{len(pending)} variedades con bulbos asignados no tienen curva ni equivalencia "
                            f"({total:,} bulbos): {names}. Se usa la curva promedio de su familia o de la flor; "
                            "defina una equivalencia en Maestros > Equivalencias de curva."),
            })
        applied = connection.execute(
            """SELECT COUNT(*) FROM variety_curve_alias v
               WHERE EXISTS (SELECT 1 FROM bulb_allocation a
                             WHERE a.flower_name = v.flower_name AND a.variety_name = v.variety_name
                               AND a.assigned_bulbs > 0)
                 AND NOT EXISTS (SELECT 1 FROM harvest_curve c
                                 WHERE c.flower_name = v.flower_name AND c.variety_name = v.variety_name)"""
        ).fetchone()[0]
        if applied:
            alerts.append({
                "severity": "info", "code": "CURVE_ALIAS_APPLIED",
                "source": "Equivalencias de curva",
                "message": f"{applied} variedades usan la curva de una variedad equivalente (ver Maestros > Equivalencias de curva).",
            })
    return alerts
