"""KPIs de planeación: demanda, oferta, camas y avance longitudinal (Persona D / demo)."""
from __future__ import annotations

from typing import Any

from .db import connect, rows_as_dicts


def _count(connection, table: str) -> int:
    try:
        return int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
    except Exception:
        return 0


def build_kpis(
    flor: str | None = None,
    color: str | None = None,
    finca: str | None = None,
    semana_desde: int | None = None,
    semana_hasta: int | None = None,
) -> dict[str, Any]:
    with connect() as connection:
        counts = {
            "flores": _count(connection, "flower"),
            "fincas": _count(connection, "farm"),
            "proveedores": _count(connection, "supplier"),
            "demanda": _count(connection, "demand"),
            "asignaciones": _count(connection, "bulb_allocation"),
            "camas": _count(connection, "bed_availability"),
            "curvas": _count(connection, "harvest_curve"),
            "siembras": _count(connection, "planting"),
            "contenedores": _count(connection, "container"),
        }

        # Demanda longitudinal por semana
        demand_sql = """
            SELECT week_id AS Semana,
                   SUM(required_quantity) AS Requerido
            FROM demand
            WHERE 1=1
        """
        params: list[Any] = []
        if flor:
            demand_sql += " AND flower_name LIKE ?"
            params.append(f"%{flor}%")
        if color:
            demand_sql += " AND color LIKE ?"
            params.append(f"%{color}%")
        if semana_desde:
            demand_sql += " AND week_id >= ?"
            params.append(int(semana_desde))
        if semana_hasta:
            demand_sql += " AND week_id <= ?"
            params.append(int(semana_hasta))
        demand_sql += " GROUP BY week_id ORDER BY week_id"
        demanda_semanal = rows_as_dicts(connection.execute(demand_sql, params).fetchall())

        # Oferta de bulbos por flor
        oferta = rows_as_dicts(connection.execute(
            """
            SELECT flower_name AS Flor,
                   SUM(assigned_bulbs) AS Bulbos
            FROM bulb_allocation
            GROUP BY flower_name
            ORDER BY Bulbos DESC
            """
        ).fetchall())

        # Capacidad de camas por finca (promedio semanal)
        camas_sql = """
            SELECT farm_name AS Finca,
                   week_id AS Semana,
                   SUM(beds_available) AS Disponibles
            FROM bed_availability
            WHERE 1=1
        """
        camas_params: list[Any] = []
        if flor:
            camas_sql += " AND flower_name LIKE ?"
            camas_params.append(f"%{flor}%")
        if finca:
            camas_sql += " AND farm_name LIKE ?"
            camas_params.append(f"%{finca}%")
        if semana_desde:
            camas_sql += " AND week_id >= ?"
            camas_params.append(int(semana_desde))
        if semana_hasta:
            camas_sql += " AND week_id <= ?"
            camas_params.append(int(semana_hasta))
        camas_sql += " GROUP BY farm_name, week_id ORDER BY week_id, farm_name"
        camas_por_finca = rows_as_dicts(connection.execute(camas_sql, camas_params).fetchall())

        # Siembras / contenedores si existen planes
        siembras_sem = rows_as_dicts(connection.execute(
            """
            SELECT planting_week_id AS Semana,
                   COUNT(*) AS Siembras,
                   COALESCE(SUM(planned_bulbs), 0) AS Bulbos
            FROM planting
            GROUP BY planting_week_id
            ORDER BY planting_week_id
            """
        ).fetchall())

        contenedores_sem = rows_as_dicts(connection.execute(
            """
            SELECT arrival_week_id AS Semana,
                   COUNT(*) AS Contenedores
            FROM container
            GROUP BY arrival_week_id
            ORDER BY arrival_week_id
            """
        ).fetchall())

        # Metas vs cobertura: demanda vs proyección de floración (si hay)
        proy = rows_as_dicts(connection.execute(
            """
            SELECT harvest_week_id AS Semana,
                   SUM(projected_quantity) AS Proyectado
            FROM flowering_projection
            GROUP BY harvest_week_id
            ORDER BY harvest_week_id
            """
        ).fetchall())

        alertas = _count(connection, "app_change_log")

    requerido_total = sum(float(r.get("Requerido") or 0) for r in demanda_semanal)
    proyectado_total = sum(float(r.get("Proyectado") or 0) for r in proy)
    bulbos_oferta = sum(int(r.get("Bulbos") or 0) for r in oferta)
    bulbos_siembra = sum(int(r.get("Bulbos") or 0) for r in siembras_sem)

    # Cobertura: si hay proyección úsala; si no, estima con oferta vs demanda (tallos ≈ bulbos*0.9 proxy demo)
    if proyectado_total > 0 and requerido_total > 0:
        cumplimiento = round(100 * min(1.0, proyectado_total / requerido_total), 1)
    elif requerido_total > 0 and bulbos_oferta > 0:
        # proxy de planeación: oferta de bulbos vs demanda de tallos (orden de magnitud)
        cumplimiento = round(100 * min(1.0, (bulbos_oferta * 0.85) / requerido_total), 1)
    else:
        cumplimiento = 0.0

    # Serie longitudinal unificada (planeado vs meta)
    weeks = sorted({
        int(r["Semana"]) for r in demanda_semanal + proy + siembras_sem + contenedores_sem
        if r.get("Semana") is not None
    })
    dem_map = {int(r["Semana"]): float(r["Requerido"] or 0) for r in demanda_semanal}
    proy_map = {int(r["Semana"]): float(r["Proyectado"] or 0) for r in proy}
    siem_map = {int(r["Semana"]): int(r["Bulbos"] or 0) for r in siembras_sem}
    cont_map = {int(r["Semana"]): int(r["Contenedores"] or 0) for r in contenedores_sem}

    # Si no hay proyección aún, mostrar meta (demanda) y "plan estimado" = demanda * cumplimiento/100
    factor = cumplimiento / 100 if cumplimiento else 0
    serie_semanal = []
    for w in weeks:
        req = dem_map.get(w, 0.0)
        proy_w = proy_map.get(w, 0.0)
        if proy_w <= 0 and req > 0:
            proy_w = round(req * factor, 2)
        serie_semanal.append({
            "Semana": w,
            "Requerido": round(req, 2),
            "Proyectado": round(proy_w, 2),
            "Diferencia": round(proy_w - req, 2),
            "BulbosSiembra": siem_map.get(w, 0),
            "Contenedores": cont_map.get(w, 0),
        })

    # Camas agregadas por semana (todas las fincas)
    camas_sem: dict[int, float] = {}
    for r in camas_por_finca:
        w = int(r["Semana"])
        camas_sem[w] = camas_sem.get(w, 0) + float(r["Disponibles"] or 0)
    serie_camas = [{"Semana": w, "Camas": round(v, 2)} for w, v in sorted(camas_sem.items())]

    # Metas de gestión
    metas = [
        {
            "id": "cobertura",
            "nombre": "Cobertura de demanda",
            "meta": 95,
            "actual": cumplimiento,
            "unidad": "%",
            "estado": "ok" if cumplimiento >= 95 else ("alerta" if cumplimiento >= 80 else "bajo"),
        },
        {
            "id": "insumos",
            "nombre": "Catálogos cargados",
            "meta": 6,
            "actual": sum(1 for k in ("flores", "fincas", "demanda", "asignaciones", "camas", "curvas") if counts[k] > 0),
            "unidad": "módulos",
            "estado": "ok" if counts["demanda"] and counts["asignaciones"] else "alerta",
        },
        {
            "id": "planeacion",
            "nombre": "Planes de siembra activos",
            "meta": 1,
            "actual": 1 if counts["siembras"] > 0 else 0,
            "unidad": "plan",
            "estado": "ok" if counts["siembras"] > 0 else "alerta",
        },
        {
            "id": "contenedores",
            "nombre": "Contenedores programados",
            "meta": 1,
            "actual": counts["contenedores"],
            "unidad": "und",
            "estado": "ok" if counts["contenedores"] > 0 else "alerta",
        },
    ]

    opciones = {
        "flor": [r["Flor"] for r in oferta],
        "finca": sorted({r["Finca"] for r in camas_por_finca}),
    }

    return {
        "cumplimiento_pct": cumplimiento,
        "requerido": round(requerido_total, 2),
        "proyectado": round(proyectado_total if proyectado_total else requerido_total * factor, 2),
        "bulbos_programados": bulbos_siembra or bulbos_oferta,
        "contenedores": counts["contenedores"],
        "canastillas": 0,
        "uso_camas_pct": 0.0,
        "saldo_bulbos": max(0, bulbos_oferta - bulbos_siembra),
        "counts": counts,
        "metas": metas,
        "serie_semanal": serie_semanal,
        "serie_camas": serie_camas,
        "oferta_por_flor": oferta,
        "camas_por_finca": camas_por_finca[:200],
        "contenedores_por_semana": contenedores_sem,
        "opciones_filtro": opciones,
        "nota": (
            "Con proyección de floración cargada se compara meta vs plan real. "
            "Si aún no hay siembras, el proyectado es una estimación de cobertura."
            if counts["siembras"] == 0 else
            "Indicadores calculados desde el plan de siembra y la demanda."
        ),
    }
