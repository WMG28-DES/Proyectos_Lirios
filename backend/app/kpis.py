"""KPIs de gestión: demanda vs plan de siembra, bulbos y contenedores.

Origen de los datos: demanda y asignación en SQLite (insumos cargados), plan de siembra y floración
persistidos por la programación (planting / flowering_projection) y contenedores del módulo de la Persona C.
No se estima nada: si aún no hay plan, el proyectado es 0.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from .db import connect, rows_as_dicts

CAPACIDAD_CONTENEDOR = 1050  # R3
META_COBERTURA = 95

FUENTES = {
    "cobertura": ("Requerimiento (demand) y plan de siembra (planting + flowering_projection)",
                  "Σ semanal de min(proyectado, requerido) ÷ Σ requerido"),
    "semanas_deficit": ("Requerimiento (demand) y plan de siembra (planting + flowering_projection)",
                        "Semanas con proyectado < 95 % del requerido, sobre semanas con requerimiento"),
    "faltante": ("Requerimiento (demand) y plan de siembra (planting + flowering_projection)",
                 "Σ semanal de max(0, requerido − proyectado)"),
    "exceso": ("Requerimiento (demand) y plan de siembra (planting + flowering_projection)",
               "Σ semanal de max(0, proyectado − requerido)"),
    "uso_bulbos": ("Siembras del plan (planting) y Asignación de bulbos (bulb_allocation)",
                   "Σ bulbos sembrados ÷ Σ bulbos asignados"),
    "llenado": ("Plan de contenedores (Persona C, contenedores_plan.json)",
                "Canastillas totales ÷ (contenedores × 1,050)"),
    "espera": ("Plan de contenedores (Persona C, contenedores_plan.json)",
               "Promedio de (semana de siembra − semana de llegada) por línea"),
    "plazo": ("Plan de contenedores (Persona C, contenedores_plan.json)",
              "% de líneas con espera ≤ 7 semanas (regla R5)"),
    "llegadas": ("Seguimiento de contenedores (Persona C, contenedores_reales.json)",
                 "Contenedores en estado «Llegó» sobre el total programado"),
}


def _estado(valor: float, ok: float, alerta: float) -> str:
    return "ok" if valor >= ok else "alerta" if valor >= alerta else "bajo"


def _contenedores() -> tuple[list[dict], list[dict]]:
    """(líneas del plan, seguimiento) desde el módulo de contenedores; vacío si no está disponible."""
    backend = str(Path(__file__).resolve().parents[2] / "app" / "backend")
    if backend not in sys.path:
        sys.path.insert(0, backend)
    try:
        import containers
        plan = containers.load_plan()
        lineas = plan.to_dict("records") if plan is not None and len(plan) else []
        seg = containers.obtener_seguimiento(plan) if lineas else []
        return lineas, seg
    except Exception:
        return [], []


def _semanas_entre(a: int, b: int) -> int:
    """Semanas aproximadas entre dos semanas AAAASS."""
    return (b // 100 - a // 100) * 52 + (b % 100 - a % 100)


def build_kpis(
    flor: str | None = None,
    color: str | None = None,
    finca: str | None = None,
    semana_desde: int | None = None,
    semana_hasta: int | None = None,
) -> dict[str, Any]:
    def rango(col: str) -> tuple[str, list[Any]]:
        sql, par = "", []
        if semana_desde:
            sql += f" AND {col} >= ?"
            par.append(int(semana_desde))
        if semana_hasta:
            sql += f" AND {col} <= ?"
            par.append(int(semana_hasta))
        return sql, par

    with connect() as con:
        # demanda por flor y semana
        sql = "SELECT flower_name AS Flor, week_id AS Semana, SUM(required_quantity) AS Requerido FROM demand WHERE 1=1"
        par: list[Any] = []
        if flor:
            sql += " AND flower_name LIKE ?"
            par.append(f"%{flor}%")
        if color:
            sql += " AND color LIKE ?"
            par.append(f"%{color}%")
        r_sql, r_par = rango("week_id")
        dem = rows_as_dicts(con.execute(sql + r_sql + " GROUP BY flower_name, week_id", par + r_par).fetchall())

        # floración proyectada por flor y semana (plan de siembra persistido)
        sql = ("SELECT p.flower_name AS Flor, f.harvest_week_id AS Semana, SUM(f.projected_quantity) AS Proyectado "
               "FROM flowering_projection f JOIN planting p ON p.planting_id = f.planting_id WHERE 1=1")
        par = []
        if flor:
            sql += " AND p.flower_name LIKE ?"
            par.append(f"%{flor}%")
        if finca:
            sql += " AND p.farm_name LIKE ?"
            par.append(f"%{finca}%")
        r_sql, r_par = rango("f.harvest_week_id")
        proy = rows_as_dicts(con.execute(sql + r_sql + " GROUP BY p.flower_name, f.harvest_week_id", par + r_par).fetchall())

        oferta = rows_as_dicts(con.execute(
            "SELECT flower_name AS Flor, SUM(assigned_bulbs) AS Bulbos FROM bulb_allocation "
            "GROUP BY flower_name ORDER BY Bulbos DESC").fetchall())
        bulbos_sembrados = int(con.execute("SELECT COALESCE(SUM(planned_bulbs),0) FROM planting").fetchone()[0])
        n_siembras = int(con.execute("SELECT COUNT(*) FROM planting").fetchone()[0])
        counts = {k: int(con.execute(f"SELECT COUNT(*) FROM {tb}").fetchone()[0]) for k, tb in (
            ("flores", "flower"), ("fincas", "farm"), ("proveedores", "supplier"), ("demanda", "demand"),
            ("asignaciones", "bulb_allocation"), ("siembras", "planting"))}
        fincas = [r[0] for r in con.execute("SELECT farm_name FROM farm ORDER BY farm_name").fetchall()]

    # series longitudinales
    semanas = sorted({int(r["Semana"]) for r in dem + proy})
    flores = sorted({r["Flor"] for r in dem + proy})
    req_map = {(r["Flor"], int(r["Semana"])): float(r["Requerido"] or 0) for r in dem}
    pro_map = {(r["Flor"], int(r["Semana"])): float(r["Proyectado"] or 0) for r in proy}
    serie_semanal, req_sem, pro_sem = [], {}, {}
    for w in semanas:
        req = sum(req_map.get((f, w), 0) for f in flores)
        pro = sum(pro_map.get((f, w), 0) for f in flores)
        req_sem[w], pro_sem[w] = req, pro
        serie_semanal.append({"Semana": w, "Requerido": round(req, 2), "Proyectado": round(pro, 2),
                              "Diferencia": round(pro - req, 2)})
    serie_flor = {
        "semanas": semanas,
        "requerido": [round(req_sem[w], 2) for w in semanas],
        "flores": [{"flor": f, "proyectado": [round(pro_map.get((f, w), 0), 2) for w in semanas]} for f in flores],
    }

    requerido = sum(req_sem.values())
    proyectado = sum(pro_sem.values())
    # cobertura sin sobreproducción: lo proyectado por encima de la demanda de la semana no cuenta
    cubierto = sum(min(pro_sem[w], req_sem[w]) for w in semanas)
    cobertura = round(100 * cubierto / requerido, 1) if requerido else 0.0
    sem_req = [w for w in semanas if req_sem[w] > 0]
    en_deficit = [w for w in sem_req if pro_sem[w] < req_sem[w] * META_COBERTURA / 100]
    faltante = sum(max(0.0, req_sem[w] - pro_sem[w]) for w in sem_req)
    exceso = sum(max(0.0, pro_sem[w] - req_sem[w]) for w in sem_req)
    asignados = sum(int(r["Bulbos"] or 0) for r in oferta)

    # contenedores (módulo de la Persona C)
    lineas, seg = _contenedores()
    por_semana: dict[int, set] = {}
    cans_cont: dict[int, int] = {}
    for ln in lineas:
        n = int(ln["Numero de contenedor"])
        por_semana.setdefault(int(ln["Semana Llegada"]), set()).add(n)
        cans_cont[n] = cans_cont.get(n, 0) + int(ln.get("Canastillas") or 0)
    contenedores_semana = [{"Semana": w, "Contenedores": len(s)} for w, s in sorted(por_semana.items())]
    canastillas = sum(cans_cont.values())
    llenado = round(100 * canastillas / (len(cans_cont) * CAPACIDAD_CONTENEDOR), 1) if cans_cont else 0.0
    llegaron = sum(1 for s in seg if s.get("Estado") == "Llegó")
    con_dif = sum(1 for s in seg if any((s.get(k) or 0) != 0 for k in
                  ("Diferencia Semanas", "Diferencia Canastillas", "Diferencia Bulbos")))
    esperas = [_semanas_entre(int(ln["Semana Llegada"]), int(ln["Semana Siembra"])) for ln in lineas]
    espera_prom = round(sum(esperas) / len(esperas), 1) if esperas else 0.0
    en_plazo = round(100 * sum(1 for e in esperas if e <= 7) / len(esperas), 1) if esperas else 0.0

    indicadores = [
        {"id": "cobertura", "nombre": "Cobertura de la demanda", "valor": cobertura, "unidad": "%",
         "detalle": "Tallos proyectados útiles (sin contar el exceso) sobre lo requerido",
         "estado": _estado(cobertura, 95, 85)},
        {"id": "semanas_deficit", "nombre": "Semanas en déficit", "valor": len(en_deficit), "unidad": f"de {len(sem_req)}",
         "detalle": "Semanas con menos del 95 % del requerimiento cubierto",
         "estado": _estado(100 - 100 * len(en_deficit) / len(sem_req), 80, 60) if sem_req else "sin_dato"},
        {"id": "faltante", "nombre": "Tallos faltantes", "valor": round(faltante), "unidad": "tallos",
         "detalle": "Suma del déficit semanal", "estado": "sin_dato"},
        {"id": "exceso", "nombre": "Sobreproducción", "valor": round(exceso), "unidad": "tallos",
         "detalle": "Tallos proyectados por encima del requerimiento semanal", "estado": "sin_dato"},
        {"id": "uso_bulbos", "nombre": "Bulbos sembrados", "valor": round(100 * bulbos_sembrados / asignados, 1) if asignados else 0.0,
         "unidad": "%", "detalle": "Sembrado sobre la asignación total de bulbos", "estado": "sin_dato"},
        {"id": "llenado", "nombre": "Llenado de contenedores", "valor": llenado, "unidad": "%",
         "detalle": f"Canastillas promedio sobre la capacidad de {CAPACIDAD_CONTENEDOR:,}", "estado": _estado(llenado, 85, 70)},
        {"id": "espera", "nombre": "Espera llegada → siembra", "valor": espera_prom, "unidad": "semanas",
         "detalle": "Promedio de semanas que el bulbo espera antes de sembrarse", "estado": "sin_dato"},
        {"id": "plazo", "nombre": "Líneas dentro de 7 semanas", "valor": en_plazo, "unidad": "%",
         "detalle": "Regla R5: el bulbo se siembra a más tardar 7 semanas después de llegar",
         "estado": _estado(en_plazo, 100, 95) if lineas else "sin_dato"},
        {"id": "llegadas", "nombre": "Contenedores recibidos", "valor": llegaron, "unidad": f"de {len(seg)}",
         "detalle": f"{con_dif} con diferencias frente a lo programado", "estado": "sin_dato"},
    ]

    for ind in indicadores:
        ind["fuente"], ind["formula"] = FUENTES[ind["id"]]

    return {
        "cumplimiento_pct": cobertura,
        "requerido": round(requerido, 2),
        "proyectado": round(proyectado, 2),
        "bulbos_programados": bulbos_sembrados,
        "contenedores": len(cans_cont),
        "canastillas": canastillas,
        "saldo_bulbos": max(0, asignados - bulbos_sembrados),
        "siembras": n_siembras,
        "counts": {**counts, "contenedores": len(cans_cont)},
        "indicadores": indicadores,
        "serie_semanal": serie_semanal,
        "serie_flor": serie_flor,
        "oferta_por_flor": oferta,
        "contenedores_por_semana": contenedores_semana,
        "opciones_filtro": {"flor": [r["Flor"] for r in oferta], "finca": fincas},
        "nota": ("Aún no hay plan de siembra: ejecute Procesos › Programación para ver la floración proyectada."
                 if not n_siembras else
                 "Indicadores calculados con la demanda cargada, el plan de siembra y los contenedores programados."),
    }
