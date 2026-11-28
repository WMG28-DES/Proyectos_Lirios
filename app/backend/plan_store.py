"""Persiste el programa de siembra en SQLite (planting_plan, planting, flowering_projection).

El dashboard de KPIs (Persona D) y los reportes leen estas tablas. Si algo falla no rompe la programación.
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta

import pandas as pd

from curves import norm


def save_plan(siembras: pd.DataFrame, inputs: dict, db_path, name: str, semana_corte: int | None = None) -> int:
    from planting import PlantingPlanner, _to_date

    planner = PlantingPlanner(inputs)
    con = sqlite3.connect(str(db_path), timeout=30)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        weeks = dict(con.execute("SELECT week_id, start_date FROM calendar_week").fetchall())
        by_start = {v: k for k, v in weeks.items()}
        con.execute("UPDATE planting_plan SET status='Superseded' WHERE status='Active'")
        prev = con.execute("SELECT MAX(planting_plan_id) FROM planting_plan").fetchone()[0]
        cur = con.execute("INSERT INTO planting_plan(name, status, based_on_plan_id) VALUES (?, 'Active', ?)",
                          (name, prev if semana_corte else None))
        plan_id = cur.lastrowid
        # una sola versión vigente: las filas de planes anteriores se retiran
        con.execute("DELETE FROM planting WHERE planting_plan_id <> ?", (plan_id,))
        for _, s in siembras.iterrows():
            pid = con.execute(
                "INSERT INTO planting(planting_plan_id, flower_name, variety_name, supplier_name, size_label, crop_year,"
                " farm_name, planting_date, planting_week_id, planned_bulbs, planned_beds, status)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (plan_id, s["LIRIO"], s["VARIEDAD"], s["PROVEEDOR"], s["CALIBRES"], int(s["Crops"]), s["Finca"],
                 str(s["Fecha Siembra"])[:10], int(s["Semana Siembra"]), int(round(float(s["Asignacion Bulbos"]))),
                 int(-(-float(s["Camas"]) // 1)), "Frozen" if s.get("Congelada") else "Planned")).lastrowid
            plant = _to_date(pd.Timestamp(s["Fecha Siembra"]))
            curve = planner.curves.resolve(s["Finca"], norm(s["LIRIO"]), s["VARIEDAD"], int(s["Semana Siembra"]))
            acc: dict[str, float] = defaultdict(float)
            for w, t in planner._projection(plant, curve).items():
                if w in weeks:
                    acc[weeks[w]] += t * float(s["Asignacion Bulbos"])
            con.executemany(
                "INSERT INTO flowering_projection(planting_id, harvest_date, harvest_week_id, projected_quantity)"
                " VALUES (?,?,?,?)",
                [(pid, d, by_start[d], v) for d, v in acc.items()])
        con.commit()
        return plan_id
    finally:
        con.close()
