#!/usr/bin/env python3
"""Normalize the supplied Excel workbooks into CSVs and a SQLite database.

Excel extraction is performed by extract_excel.ps1 (Windows + desktop Excel).
This loader uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path


def norm_text(value):
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value).strip())
    return text or None


def as_int(value):
    if value is None or str(value).strip() == "":
        return None
    number = float(value)
    if not number.is_integer():
        raise ValueError(f"Expected integer, got {value!r}")
    return int(number)


def as_float(value):
    if value is None or str(value).strip() == "":
        return None
    return float(value)


def excel_date(value):
    if isinstance(value, (int, float)):
        return (datetime(1899, 12, 30) + timedelta(days=float(value))).date().isoformat()
    return date.fromisoformat(str(value)[:10]).isoformat()


def read_source(folder, basename):
    path = folder / f"{basename}.json"
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    headers = [norm_text(h) or "" for h in payload["headers"]]
    return [
        {headers[i]: value for i, value in enumerate(row) if headers[i]}
        for row in payload["rows"]
    ]


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--staging", type=Path, default=Path(__file__).parent / "staging")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "output")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    clean_dir = args.output / "normalized_csv"
    issues = []
    stats = []

    sources = {}
    source_names = {
        "allocation": "Asignacion bulbos",
        "bulbs_bed": "Bulbos x cama",
        "calendar": "Calendario",
        "curves": "Curvas",
        "availability": "Disponibilidad Fincas",
        "priority": "Orden de fincas",
        "basket": "Parametro de canastillas",
        "demand": "Requerimiento",
        "curve_type": "Tipo de curva x sem Siembra",
    }
    for key, name in source_names.items():
        sources[key] = read_source(args.staging, name)

    # Trim text fields and remove only fully empty source records.
    for key, rows in sources.items():
        sources[key] = [
            {column: (norm_text(value) if isinstance(value, str) else value)
             for column, value in row.items()}
            for row in rows
        ]
        stats.append({"source": source_names[key], "source_rows": len(rows)})

    # Master data and canonical tables. Natural keys are retained as readable PKs.
    flowers = set()
    farms = set()
    suppliers = set()
    varieties = {}
    sizes = set()
    canonical = defaultdict(list)

    for r in sources["allocation"]:
        flower, variety = norm_text(r.get("LIRIO")), norm_text(r.get("VARIEDAD"))
        supplier, size = norm_text(r.get("PROVEEDOR")), norm_text(r.get("CALIBRES"))
        crop, qty = as_int(r.get("Crops")), as_int(r.get("Asignacion Bulbos"))
        if not all((flower, variety, supplier, size)) or crop is None or qty is None:
            issues.append(f"Asignacion bulbos: fila incompleta {r}")
            continue
        flowers.add(flower); suppliers.add(supplier); sizes.add(size)
        varieties[variety] = (flower, norm_text(r.get("Grupo Color")) or "")
        canonical["bulb_allocation"].append({
            "flower_name": flower, "color_group": norm_text(r.get("Grupo Color")) or "",
            "variety_name": variety, "supplier_name": supplier, "size_label": size,
            "crop_year": crop, "assigned_bulbs": qty,
        })

    for r in sources["demand"]:
        flower, color = norm_text(r.get("Flor")), norm_text(r.get("Color"))
        week, qty = as_int(r.get("Day Week")), as_float(r.get("Requerimiento"))
        if not flower or not color or week is None or qty is None:
            issues.append(f"Requerimiento: fila incompleta {r}")
            continue
        flowers.add(flower)
        canonical["demand"].append({
            "flower_name": flower, "week_id": week, "color": color,
            "required_quantity": qty,
        })

    weeks = {}
    for r in sources["calendar"]:
        day = excel_date(r.get("Fecha"))
        week = as_int(r.get("semana"))
        if week is None:
            issues.append(f"Calendario: semana vacía para {day}")
            continue
        d = date.fromisoformat(day)
        week_number = week % 100
        year = week // 100
        if not 1 <= week_number <= 53:
            issues.append(f"Calendario: semana ISO inválida {week}")
        weeks.setdefault(week, {"week_id": week, "year": year,
                                "week_number": week_number,
                                "start_date": None, "end_date": None})
        item = weeks[week]
        item["start_date"] = min(filter(None, [item["start_date"], day]), default=day)
        item["end_date"] = max(filter(None, [item["end_date"], day]), default=day)
        canonical["calendar_day"].append({
            "calendar_date": day, "week_id": week,
            "is_business_day": int(d.weekday() < 5),
        })

    for r in sources["availability"]:
        flower, farm = norm_text(r.get("Flor")), norm_text(r.get("Finca"))
        week, beds = as_int(r.get("Semana Siembra")), as_int(r.get("Camas"))
        if not flower or not farm or week is None or beds is None:
            issues.append(f"Disponibilidad Fincas: fila incompleta {r}")
            continue
        flowers.add(flower); farms.add(farm)
        canonical["bed_availability"].append({
            "flower_name": flower, "week_id": week, "farm_name": farm,
            "beds_available": beds,
        })

    for r in sources["priority"]:
        flower, farm = norm_text(r.get("Flor")), norm_text(r.get("Finca"))
        priority = as_int(r.get("Orden"))
        if not flower or not farm or priority is None:
            issues.append(f"Orden de fincas: fila incompleta {r}")
            continue
        flowers.add(flower); farms.add(farm)
        canonical["farm_priority"].append({
            "flower_name": flower, "farm_name": farm, "priority": priority,
        })

    for r in sources["bulbs_bed"]:
        flower, amount = norm_text(r.get("Flor")), as_int(r.get("Bulbos x cama"))
        if not flower or amount is None:
            issues.append(f"Bulbos x cama: fila incompleta {r}")
            continue
        flowers.add(flower)
        canonical["bulbs_per_bed"].append({
            "flower_name": flower, "bulbs_per_bed": amount,
        })

    for r in sources["basket"]:
        size, amount = norm_text(r.get("CALIBRES")), as_int(r.get("Bulbos x Canastilla"))
        if not size or amount is None:
            issues.append(f"Parametro de canastillas: fila incompleta {r}")
            continue
        sizes.add(size)
        canonical["basket_capacity"].append({
            "size_label": size, "bulbs_per_basket": amount,
        })

    for r in sources["curve_type"]:
        flower = norm_text(r.get("Flor"))
        week, crop = as_int(r.get("Semana Siembra")), as_int(r.get("Crops"))
        curve_type = norm_text(r.get("Tipo"))
        if not flower or week is None or crop is None or not curve_type:
            issues.append(f"Tipo de curva x sem Siembra: fila incompleta {r}")
            continue
        flowers.add(flower)
        canonical["curve_type_by_week"].append({
            "flower_name": flower, "week_id": week, "crop_year": crop,
            "curve_type": curve_type.casefold().capitalize(),
        })

    curve_keys = {}
    for r in sources["curves"]:
        farm = norm_text(r.get("Finca"))
        flower = norm_text(r.get("Producto"))
        variety = norm_text(r.get("Variedad"))
        curve_type = norm_text(r.get("Periodo"))
        if not all((farm, flower, variety, curve_type)):
            issues.append(f"Curvas: falta clave descriptiva {r}")
            continue
        flowers.add(flower)
        if farm.casefold() != "general":
            farms.add(farm)
        else:
            farm = None
        curve_type = curve_type.casefold().capitalize()
        key = (farm, flower, variety, curve_type)
        if key not in curve_keys:
            curve_id = len(curve_keys) + 1
            curve_keys[key] = curve_id
            canonical["harvest_curve"].append({
                "curve_id": curve_id, "farm_name": farm,
                "flower_name": flower, "variety_name": variety,
                "curve_type": curve_type,
                "start_day": as_int(r.get("D. INIC.")),
                "end_day": as_int(r.get("D. FIN")),
                "span_days": as_int(r.get("SPAN")),
                "yield_factor": as_float(r.get("% APROV")),
            })
        curve_id = curve_keys[key]
        for day_number in range(1, 31):
            share = as_float(r.get(str(day_number)))
            if share is not None:
                canonical["harvest_curve_day"].append({
                    "curve_id": curve_id, "day_number": day_number,
                    "production_share": share,
                })

    # Report duplicate natural keys; do not silently remove source information.
    key_fields = {
        "bulb_allocation": ("variety_name", "supplier_name", "size_label", "crop_year"),
        "demand": ("flower_name", "week_id", "color"),
        "bed_availability": ("flower_name", "week_id", "farm_name"),
        "farm_priority": ("flower_name", "farm_name"),
        "bulbs_per_bed": ("flower_name",),
        "basket_capacity": ("size_label",),
        "curve_type_by_week": ("flower_name", "week_id", "crop_year"),
        "harvest_curve": ("farm_name", "flower_name", "variety_name", "curve_type"),
    }
    for table, rows in canonical.items():
        keys = key_fields.get(table)
        if keys:
            seen = set()
            for row in rows:
                key = tuple(row[k] for k in keys)
                if key in seen:
                    issues.append(f"Duplicado por clave de negocio en {table}: {key}")
                seen.add(key)

    # Curve shares are preserved as supplied; flag, never auto-rescale.
    shares_by_curve = defaultdict(float)
    days_by_curve = defaultdict(int)
    for row in canonical["harvest_curve_day"]:
        shares_by_curve[row["curve_id"]] += row["production_share"]
        days_by_curve[row["curve_id"]] += 1
    curve_by_id = {r["curve_id"]: r for r in canonical["harvest_curve"]}
    for curve_id, curve in curve_by_id.items():
        total = shares_by_curve[curve_id]
        if abs(total - 1.0) > 0.02:
            issues.append(
                f"Curva {curve_id} ({curve['flower_name']}/{curve['variety_name']}/"
                f"{curve['curve_type']}/{curve['farm_name'] or 'General'}): "
                f"suma de participaciones={total:.6f}; revisar contra regla de negocio."
            )
        if curve["span_days"] and days_by_curve[curve_id] < curve["span_days"]:
            issues.append(
                f"Curva {curve_id}: {days_by_curve[curve_id]} días informados, "
                f"SPAN={curve['span_days']}."
            )

    if len(canonical["farm_priority"]) <= 5:
        issues.append(
            f"Orden de fincas solo contiene {len(canonical['farm_priority'])} filas; "
            "confirmar si la cobertura por flor y finca es completa."
        )
    sized_in_allocation = {row["size_label"] for row in canonical["bulb_allocation"]}
    sized_in_capacity = {row["size_label"] for row in canonical["basket_capacity"]}
    for size in sorted(sized_in_allocation - sized_in_capacity):
        issues.append(
            f"Calibre {size} aparece en la asignación de bulbos, "
            "pero no tiene parámetro de bulbos por canastilla."
        )

    # Write canonical CSVs.
    csv_columns = {
        "flower": ["flower_name"], "farm": ["farm_name"],
        "supplier": ["supplier_name"], "bulb_size": ["size_label", "size_order"],
        "calendar_week": ["week_id", "year", "week_number", "start_date", "end_date"],
        "calendar_day": ["calendar_date", "week_id", "is_business_day"],
        "basket_capacity": ["size_label", "bulbs_per_basket"],
        "bulbs_per_bed": ["flower_name", "bulbs_per_bed"],
        "bed_availability": ["flower_name", "week_id", "farm_name", "beds_available"],
        "farm_priority": ["flower_name", "farm_name", "priority"],
        "curve_type_by_week": ["flower_name", "week_id", "crop_year", "curve_type"],
        "harvest_curve": ["curve_id", "farm_name", "flower_name", "variety_name",
                          "curve_type", "start_day", "end_day", "span_days", "yield_factor"],
        "harvest_curve_day": ["curve_id", "day_number", "production_share"],
        "bulb_allocation": ["flower_name", "color_group", "variety_name", "supplier_name",
                            "size_label", "crop_year", "assigned_bulbs"],
        "demand": ["flower_name", "week_id", "color", "required_quantity"],
    }
    tables = {
        "flower": [{"flower_name": x} for x in sorted(flowers)],
        "farm": [{"farm_name": x} for x in sorted(farms)],
        "supplier": [{"supplier_name": x} for x in sorted(suppliers)],
        "bulb_size": [
            {"size_label": label, "size_order": order}
            for order, label in enumerate(
                sorted(sizes, key=lambda s: [int(x) for x in re.findall(r"\d+", s)]), 1)
        ],
        "calendar_week": sorted(weeks.values(), key=lambda x: x["week_id"]),
        **canonical,
    }
    for table, columns in csv_columns.items():
        rows = tables.get(table, [])
        write_csv(clean_dir / f"{table}.csv", columns, rows)

    # Build SQLite database from schema and canonical rows.
    db_path = args.output / "hackathon.db"
    if db_path.exists():
        db_path.unlink()
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
        inserts = {
            "flower": ("flower", ["flower_name"]),
            "farm": ("farm", ["farm_name"]),
            "supplier": ("supplier", ["supplier_name"]),
            "bulb_size": ("bulb_size", ["size_label", "size_order"]),
            "calendar_week": ("calendar_week", ["week_id", "year", "week_number", "start_date", "end_date"]),
            "calendar_day": ("calendar_day", ["calendar_date", "week_id", "is_business_day"]),
        }
        for table, rows in tables.items():
            if table in inserts:
                dbtable, cols = inserts[table]
                connection.executemany(
                    f"INSERT INTO {dbtable} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
                    [tuple(row.get(c) for c in cols) for row in rows],
                )
        insert_columns = {
            "basket_capacity": ["size_label", "bulbs_per_basket"],
            "bulbs_per_bed": ["flower_name", "bulbs_per_bed"],
            "bed_availability": ["flower_name", "week_id", "farm_name", "beds_available"],
            "farm_priority": ["flower_name", "farm_name", "priority"],
            "curve_type_by_week": ["flower_name", "week_id", "crop_year", "curve_type"],
            "harvest_curve": csv_columns["harvest_curve"],
            "harvest_curve_day": csv_columns["harvest_curve_day"],
            "bulb_allocation": csv_columns["bulb_allocation"],
            "demand": csv_columns["demand"],
        }
        for table, cols in insert_columns.items():
            rows = tables.get(table, [])
            placeholders = ",".join("?" for _ in cols)
            connection.executemany(
                f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({placeholders})",
                [tuple(row.get(c) for c in cols) for row in rows],
            )
            inserted = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            stats.append({"table": table, "normalized_rows": len(rows), "loaded_rows": inserted})
        connection.commit()
        fk_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            issues.append(f"Errores de claves foráneas SQLite: {len(fk_errors)}")
    finally:
        connection.close()

    write_csv(args.output / "validation_issues.csv", ["issue"],
              [{"issue": issue} for issue in issues])
    (args.output / "schema.sql").write_text(
        (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    report = [
        "# Reporte de limpieza y normalización",
        "",
        "Se generaron CSV normalizados y `hackathon.db`. Los Excel fuente no se modificaron.",
        "Los textos se recortaron y compactaron; semanas, cantidades y fechas se tiparon;",
        "los periodos de curva se normalizaron en capitalización. Las participaciones",
        "vacías de curva permanecen ausentes (no se convierten automáticamente a cero).",
        "",
        "## Registros de entrada",
        "",
        "| Fuente | Filas |",
        "|---|---:|",
    ]
    for row in stats:
        if "source" in row:
            report.append(f"| {row['source']} | {row['source_rows']} |")
    report += ["", "## Validaciones", ""]
    if issues:
        report += [f"- {issue}" for issue in issues]
    else:
        report.append("- Sin incidencias detectadas por las validaciones ejecutadas.")
    report += [
        "",
        "## Observaciones",
        "",
        f"- `Orden de fincas.xlsx` aporta {len(canonical['farm_priority'])} prioridades; "
        "confirmar que la cobertura es intencional antes de usarla para distribuir.",
        "- Los duplicados por clave natural y las curvas cuya suma no se aproxime a 1 "
        "quedan reportados en `validation_issues.csv`; no se corrigen silenciosamente.",
        "- Las dos plantillas de salida no se cargan como transacciones; se generan "
        "desde las tablas operativas al implementar los procesos.",
        "",
        "## Contenido",
        "",
        "- `schema.sql`: modelo relacional, restricciones y vistas de indicadores.",
        "- `hackathon.db`: SQLite con fuentes normalizadas y tablas operativas vacías.",
        "- `normalized_csv/`: exportación canónica de dimensiones y hechos cargados.",
        "- `validation_issues.csv`: advertencias que requieren decisión o corrección.",
        "- `load_data.py` y `extract_excel.ps1`: proceso reproducible de carga.",
    ]
    (args.output / "README.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"SQLite: {db_path}")
    print(f"Tablas CSV: {clean_dir}")
    print(f"Incidencias: {len(issues)}")


if __name__ == "__main__":
    main()
