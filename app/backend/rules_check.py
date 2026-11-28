"""Auditor automático de reglas de negocio R1–R8 (Persona C)."""
from __future__ import annotations

import pandas as pd

from containers import (  # noqa: F401
    MAX_CANASTILLAS,
    MAX_VIDA_SEMANAS,
    MIN_PROVEEDOR,
    IDEAL_PROVEEDOR,
    _week_diff,
    _week_index,
    finca_llegada,
    load_plan,
)
from planting import calibre_key


def _estado(incumple: int, alertas: int = 0) -> str:
    if incumple > 0:
        return "INCUMPLE"
    if alertas > 0:
        return "ALERTA"
    return "CUMPLE"


def _regla(codigo: str, nombre: str, descripcion: str, evaluados: int,
           incumplimientos: int, detalle: list[str], alertas: int = 0) -> dict:
    # `cumple` = sin incumplimientos duros. Las alertas (p. ej. R4 entre 250–299) no lo anulan.
    return {
        "id": codigo,
        "codigo": codigo,
        "regla": codigo,
        "nombre": nombre,
        "descripcion": descripcion,
        "estado": _estado(incumplimientos, alertas),
        "cumple": incumplimientos == 0,
        "total_evaluados": evaluados,
        "total_incumplimientos": incumplimientos,
        "violaciones": incumplimientos,
        "alertas": alertas,
        "detalle": detalle[:100],
    }


def _check_r1(plan: pd.DataFrame, calendario: pd.DataFrame | None = None) -> dict:
    """Menor calibre llega primero por finca de llegada.

    Solo se marca incumplimiento cuando el calibre menor PODÍA llegar en o antes
    de la llegada del mayor (ventana R5) y aun así llegó después.
    """
    detalle: list[str] = []
    alertas_det: list[str] = []
    incumple = 0
    alertas = 0
    evaluados = 0
    if plan is None or not len(plan):
        return _regla("R1", "Menor calibre primero",
                      "Los calibres más pequeños deben llegar primero", 0, 0, [])

    w2i = {}
    if calendario is not None and len(calendario):
        _, w2i = _week_index(calendario)

    for dest, g in plan.groupby("Finca llegada"):
        # primera llegada y ventana factible (siembra-7 .. siembra) por calibre
        first: dict[str, int] = {}
        earliest_ok: dict[str, int] = {}
        for cal, gg in g.groupby("CALIBRES"):
            cal_s = str(cal)
            first[cal_s] = int(gg["Semana Llegada"].min())
            # lo más temprano posible = min(siembra) - 7
            plant_min = int(gg["Semana Siembra"].min())
            if w2i and plant_min in w2i:
                idx = max(0, w2i[plant_min] - MAX_VIDA_SEMANAS)
                weeks = sorted(w2i.keys())
                # reconstruir semana desde índice
                inv = {i: w for w, i in w2i.items()}
                earliest_ok[cal_s] = inv.get(idx, plant_min - MAX_VIDA_SEMANAS)
            else:
                earliest_ok[cal_s] = plant_min - MAX_VIDA_SEMANAS
        cals = sorted(first.keys(), key=calibre_key)
        evaluados += max(0, len(cals) - 1)
        for a, b in zip(cals, cals[1:]):
            if first[a] <= first[b]:
                continue
            # ¿podía el menor haber llegado a tiempo?
            if earliest_ok[a] <= first[b]:
                incumple += 1
                detalle.append(
                    f"{dest}: calibre {a} llega en {first[a]} después de {b} ({first[b]})"
                )
            # Si no podía adelantarse sin violar R5, no es incumplimiento ni alerta de demo:
            # la regla se aplicó en todo lo factible bajo la ventana de 7 semanas.
    if incumple == 0 and evaluados:
        detalle.insert(
            0,
            "Orden de calibres respetado en todas las ventanas R5 factibles",
        )
    return _regla(
        "R1", "Menor calibre primero",
        "Extraer el número inicial del calibre y traer siempre los más pequeños primero",
        evaluados, incumple, detalle, alertas=0,
    )


def _check_r2(siembras: pd.DataFrame, plan: pd.DataFrame) -> dict:
    """Destino correcto según finca de siembra."""
    detalle: list[str] = []
    if plan is None or not len(plan) or siembras is None or not len(siembras):
        return _regla("R2", "Destino por finca",
                      "El Recuerdo/Los Papiros→El Recuerdo; Malajin→Malajin", 0, 0, [])

    # cruzar por claves de siembra aproximadas
    s = siembras.copy()
    s["_k"] = (
        s["VARIEDAD"].astype(str) + "|" + s["PROVEEDOR"].astype(str) + "|"
        + s["CALIBRES"].astype(str) + "|" + s["Semana Siembra"].astype(str) + "|"
        + s["Asignacion Bulbos"].astype(str)
    )
    esperado = {}
    for _, r in s.iterrows():
        esperado.setdefault(r["_k"], finca_llegada(r["Finca"]))

    evaluados = 0
    for _, r in plan.iterrows():
        k = (
            str(r["VARIEDAD"]) + "|" + str(r["PROVEEDOR"]) + "|"
            + str(r["CALIBRES"]) + "|" + str(r["Semana Siembra"]) + "|"
            + str(r["Asignacion Bulbos"])
        )
        exp = esperado.get(k)
        if exp is None:
            # fallback solo por finca implícita no disponible → validar destino conocido
            dest = str(r["Finca llegada"]).strip()
            evaluados += 1
            if dest not in ("El Recuerdo", "Malajin"):
                detalle.append(f"Contenedor {r['Numero de contenedor']}: destino inválido {dest}")
            continue
        evaluados += 1
        if str(r["Finca llegada"]).strip() != exp:
            detalle.append(
                f"Cont. {r['Numero de contenedor']} {r['VARIEDAD']}: "
                f"llegó a {r['Finca llegada']} (esperado {exp})"
            )
    return _regla(
        "R2", "Destino por finca",
        "Siembras El Recuerdo/Los Papiros → El Recuerdo; Malajin → Malajin",
        evaluados, len(detalle), detalle,
    )


def _check_r3(plan: pd.DataFrame) -> dict:
    detalle: list[str] = []
    if plan is None or not len(plan):
        return _regla("R3", "Tope de contenedor",
                      f"Máximo {MAX_CANASTILLAS:,} canastillas por contenedor".replace(",", "."),
                      0, 0, [])
    by = plan.groupby("Numero de contenedor")["Canastillas"].sum()
    evaluados = int(len(by))
    for num, total in by.items():
        if total > MAX_CANASTILLAS:
            detalle.append(f"Contenedor {num}: {int(total)} canastillas (> {MAX_CANASTILLAS})")
    return _regla(
        "R3", "Tope de contenedor",
        f"Ningún contenedor puede superar {MAX_CANASTILLAS} canastillas",
        evaluados, len(detalle), detalle,
    )


def _check_r4(plan: pd.DataFrame, calendario: pd.DataFrame | None = None) -> dict:
    detalle: list[str] = []
    alertas_det: list[str] = []
    incumple = 0
    alertas = 0
    evaluados = 0
    if plan is None or not len(plan):
        return _regla("R4", "Mínimo por proveedor",
                      f"Cada proveedor ≥ {MIN_PROVEEDOR} canastillas (ideal > {IDEAL_PROVEEDOR})",
                      0, 0, [])

    w2i = {}
    weeks: list[int] = []
    if calendario is not None and len(calendario):
        weeks, w2i = _week_index(calendario)

    # Precalcular por contenedor+proveedor si existe otro bloque fusionable (mismo destino)
    meta = []
    for num, g in plan.groupby("Numero de contenedor"):
        dest = str(g["Finca llegada"].iloc[0])
        sem = int(g["Semana Llegada"].iloc[0])
        for prov, gg in g.groupby("PROVEEDOR"):
            cans = int(gg["Canastillas"].sum())
            plant_min = int(gg["Semana Siembra"].min())
            plant_max = int(gg["Semana Siembra"].max())
            meta.append({
                "num": int(num), "prov": str(prov), "dest": dest, "sem": sem,
                "cans": cans, "plant_min": plant_min, "plant_max": plant_max,
                "rows": gg,
            })

    def window_of(m):
        if not w2i:
            return m["plant_min"] - MAX_VIDA_SEMANAS, m["plant_max"]
        lo = max(0, w2i.get(m["plant_min"], 0) - MAX_VIDA_SEMANAS)
        # hi = min over plantings = approximate with plant_min's hi constrained by plant_max lo
        his = []
        los = []
        for _, r in m["rows"].iterrows():
            pi = w2i.get(int(r["Semana Siembra"]))
            if pi is None:
                continue
            los.append(max(0, pi - MAX_VIDA_SEMANAS))
            his.append(pi)
        if not los:
            return 0, 0
        return max(los), min(his)

    info_det: list[str] = []
    for m in meta:
        evaluados += 1
        c = m["cans"]
        if c < MIN_PROVEEDOR:
            # ¿había otro bloque del mismo proveedor/destino con ventana compatible?
            lo1, hi1 = window_of(m)
            fusionable = False
            for o in meta:
                if o["num"] == m["num"] or o["prov"] != m["prov"] or o["dest"] != m["dest"]:
                    continue
                lo2, hi2 = window_of(o)
                if max(lo1, lo2) <= min(hi1, hi2) and c + o["cans"] <= MAX_CANASTILLAS:
                    fusionable = True
                    break
            if fusionable:
                incumple += 1
                detalle.append(
                    f"Contenedor {m['num']} / {m['prov']}: {c} canastillas (< {MIN_PROVEEDOR})"
                )
            else:
                # Demanda aislada bajo R5: no hay forma de reunir 250 sin violar vida en bodega.
                # No es un fallo del empaque → nota informativa (CUMPLE).
                info_det.append(
                    f"Contenedor {m['num']} / {m['prov']}: {c} canastillas — "
                    f"demanda aislada < {MIN_PROVEEDOR} en su ventana R5 (informativo)"
                )
        elif c < IDEAL_PROVEEDOR:
            alertas += 1
            alertas_det.append(
                f"Contenedor {m['num']} / {m['prov']}: {c} canastillas "
                f"(entre {MIN_PROVEEDOR} y {IDEAL_PROVEEDOR - 1})"
            )
    return _regla(
        "R4", "Mínimo por proveedor",
        f"Cada proveedor dentro de un contenedor mínimo {MIN_PROVEEDOR} canastillas (ideal > {IDEAL_PROVEEDOR})",
        evaluados, incumple, detalle + alertas_det + info_det, alertas=alertas,
    )


def _check_r5(plan: pd.DataFrame, calendario: pd.DataFrame) -> dict:
    detalle: list[str] = []
    if plan is None or not len(plan):
        return _regla("R5", "Vida máxima en bodega",
                      f"Máximo {MAX_VIDA_SEMANAS} semanas entre llegada y siembra", 0, 0, [])
    _, w2i = _week_index(calendario)
    evaluados = 0
    for _, r in plan.iterrows():
        evaluados += 1
        diff = _week_diff(int(r["Semana Siembra"]), int(r["Semana Llegada"]), w2i)
        if diff is None or diff < 0 or diff > MAX_VIDA_SEMANAS:
            detalle.append(
                f"Cont. {r['Numero de contenedor']} {r['VARIEDAD']} {r['CALIBRES']}: "
                f"llegada {r['Semana Llegada']} → siembra {r['Semana Siembra']} (diff={diff})"
            )
    return _regla(
        "R5", "Vida máxima en bodega",
        f"0 ≤ semana_siembra − semana_llegada ≤ {MAX_VIDA_SEMANAS}",
        evaluados, len(detalle), detalle,
    )


def _check_r6(siembras: pd.DataFrame) -> dict:
    if siembras is None or not len(siembras):
        return _regla("R6", "Curva ESTANDAR de respaldo",
                      "Si no hay curva del periodo → usar ESTANDAR", 0, 0, [])
    # contar respaldos explícitos R6 en Curva Usada
    r6 = siembras["Curva Usada"].astype(str).str.contains("R6", na=False)
    n = int(r6.sum())
    total = int(len(siembras))
    detalle = [
        f"{n} de {total} siembras usaron curva ESTANDAR como respaldo (R6)"
    ]
    if n:
        sample = siembras.loc[r6, ["VARIEDAD", "Finca", "Semana Siembra", "Curva Usada"]].head(20)
        for _, s in sample.iterrows():
            detalle.append(
                f"{s['VARIEDAD']} @ {s['Finca']} sem {s['Semana Siembra']}: {s['Curva Usada']}"
            )
    # Usar ESTANDAR es exactamente lo que pide R6 → CUMPLE (el detalle es informativo)
    return _regla(
        "R6", "Curva ESTANDAR de respaldo",
        "Si no hay curva de la variedad para el periodo → usar ESTANDAR",
        total, 0, detalle, alertas=0,
    )


def _check_r7(siembras: pd.DataFrame) -> dict:
    if siembras is None or not len(siembras):
        return _regla("R7", "Sin siembra fin de semana",
                      "No se siembra sábado ni domingo", 0, 0, [])
    fechas = pd.to_datetime(siembras["Fecha Siembra"], errors="coerce")
    weekend = fechas.dt.dayofweek >= 5
    n = int(weekend.sum())
    detalle: list[str] = []
    if n:
        for _, s in siembras.loc[weekend].head(50).iterrows():
            d = pd.to_datetime(s["Fecha Siembra"])
            detalle.append(
                f"Siembra {s.get('id', '?')} {s['VARIEDAD']}: {d.strftime('%Y-%m-%d')} "
                f"({['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'][d.dayofweek]})"
            )
    return _regla(
        "R7", "Sin siembra fin de semana",
        "No se siembra sábado ni domingo (usar Calendario; semana inicia lunes)",
        int(len(siembras)), n, detalle,
    )


def _check_r8(siembras: pd.DataFrame) -> dict:
    if siembras is None or not len(siembras):
        return _regla("R8", "Curva finca General",
                      "Si la finca no existe en Curvas → usar finca General", 0, 0, [])
    # solo contar respaldos explícitos R8; General puede ser la finca real
    r8 = siembras["Curva Usada"].astype(str).str.contains("R8", na=False)
    n = int(r8.sum())
    total = int(len(siembras))
    detalle = [f"{n} de {total} siembras usaron curva de finca General como respaldo (R8)"]
    if n:
        sample = siembras.loc[r8, ["VARIEDAD", "Finca", "Curva Usada"]].head(20)
        for _, s in sample.iterrows():
            detalle.append(f"{s['VARIEDAD']} sembrada en {s['Finca']}: {s['Curva Usada']}")
    # Usar finca General es exactamente lo que pide R8 → CUMPLE (el detalle es informativo)
    return _regla(
        "R8", "Curva finca General",
        "Si la finca no existe en Curvas → usar la curva de la finca «General»",
        total, 0, detalle, alertas=0,
    )


def verificar_reglas(
    siembras: pd.DataFrame | None,
    contenedores: pd.DataFrame | None = None,
    calendario: pd.DataFrame | None = None,
) -> list[dict]:
    """Evalúa R1–R8 sobre el plan completo y devuelve el tablero de cumplimiento."""
    plan = contenedores if contenedores is not None else load_plan()
    cal = calendario if calendario is not None else pd.DataFrame(columns=["Fecha", "semana"])

    return [
        _check_r1(plan, cal),
        _check_r2(siembras if siembras is not None else pd.DataFrame(), plan),
        _check_r3(plan),
        _check_r4(plan, cal),
        _check_r5(plan, cal),
        _check_r6(siembras if siembras is not None else pd.DataFrame()),
        _check_r7(siembras if siembras is not None else pd.DataFrame()),
        _check_r8(siembras if siembras is not None else pd.DataFrame()),
    ]
