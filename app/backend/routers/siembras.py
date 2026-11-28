"""Rutas de siembras (Persona B). Ver CONTRATO.md.

POST /api/plan/run        {"semana_corte": int|null}  -> PlanRun
GET  /api/plan/siembras                               -> Siembra[]
GET  /api/plan/floracion                              -> Floracion[]

Integración con otros frentes (se usan si existen, sin romper si aún no están):
- loader.load_inputs()                  (Persona A) -> (dict insumos, alerts)
- db.save_table(nombre, df) / db.load_table(nombre) / db.log_change(accion, detalle)   (Persona A)
- containers.run_containers(siembras_df, inputs)                                         (Persona C)
"""
from __future__ import annotations

import math
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from planting import run_plan

router = APIRouter(prefix="/api", tags=["siembras"])

STATE: dict = {"siembras": None, "floracion": None, "alerts": [], "run": None}


class RunRequest(BaseModel):
    semana_corte: int | None = None


# ----------------------------------------------------------------------------- integración
def _load_inputs():
    try:
        from loader import load_inputs  # Persona A
    except ImportError:
        from dev_inputs import load_inputs
    data, alerts = load_inputs()
    from aliases import load_aliases
    data["variety_alias"] = load_aliases()  # equivalencias de curva editadas en Maestros
    return data, alerts


def _db():
    try:
        import db  # Persona A
        return db
    except ImportError:
        return None


def _save(name: str, df: pd.DataFrame):
    STATE[name] = df
    db = _db()
    if db and hasattr(db, "save_table"):
        db.save_table(f"planting_{name}" if name != "siembras" else "planting_plan", df)


def _get(name: str) -> pd.DataFrame | None:
    if STATE.get(name) is not None:
        return STATE[name]
    db = _db()
    if db and hasattr(db, "load_table"):
        try:
            df = db.load_table(f"planting_{name}" if name != "siembras" else "planting_plan")
            if df is not None and len(df):
                STATE[name] = df
                return df
        except Exception:
            return None
    return None


def _log(accion: str, detalle: str):
    db = _db()
    if db and hasattr(db, "log_change"):
        db.log_change(accion, detalle)


def _records(df: pd.DataFrame | None) -> list[dict]:
    if df is None or not len(df):
        return []
    out = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    for r in out:  # tipos numpy -> nativos y NaN -> None
        for k, v in r.items():
            if hasattr(v, "item"):
                v = v.item()
            if isinstance(v, float) and math.isnan(v):
                v = None
            r[k] = v
    return out


# ----------------------------------------------------------------------------- rutas
@router.post("/plan/run")
def plan_run(body: RunRequest):
    corte = body.semana_corte
    if corte is not None and not (200001 <= corte <= 209953 and 1 <= corte % 100 <= 53):
        raise HTTPException(422, "La semana de corte debe tener el formato AAAASS (por ejemplo 202726), con semana entre 01 y 53.")
    inputs, load_alerts = _load_inputs()
    existing = _get("siembras") if body.semana_corte else None
    if body.semana_corte and existing is None:
        raise HTTPException(400, "No existe un programa de siembras previo para empalmar. Ejecute primero la programación.")
    try:
        result = run_plan(inputs, existing=existing, semana_corte=body.semana_corte)
    except KeyError as e:
        raise HTTPException(422, f"Falta un parámetro para programar: {e}")

    _save("siembras", result.siembras)
    _save("floracion", result.floracion)
    STATE["alerts"] = load_alerts + result.alerts
    try:  # persistir en SQLite para que dashboard y reportes lean el plan real
        from plan_store import save_plan
        from aliases import DB_PATH
        save_plan(result.siembras, inputs, DB_PATH,
                  "Reprogramación con empalme" if body.semana_corte else "Programación de siembras", body.semana_corte)
    except Exception as exc:
        STATE["alerts"].append({"nivel": "warning", "insumo": "Base de datos", "mensaje": f"No se pudo guardar el plan en la base: {exc}", "detalle": ""})

    total_contenedores = 0
    try:
        from containers import run_containers  # Persona C
        cont = run_containers(result.siembras, inputs)
        total_contenedores = int(cont["Numero de contenedor"].nunique()) if cont is not None and len(cont) else 0
    except ImportError:
        pass

    run = {
        "id": int(datetime.now().timestamp()),
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "semana_corte": body.semana_corte,
        "cumplimiento_pct": float(result.resumen["cumplimiento_pct"]),
        "requerido": float(result.resumen["requerido"]),
        "proyectado": float(result.resumen["proyectado"]),
        "total_siembras": int(result.resumen["total_siembras"]),
        "bulbos_programados": int(result.resumen["bulbos_programados"]),
        "total_contenedores": total_contenedores,
        "alertas": len(result.alerts),
    }
    STATE["run"] = run
    accion = "Reprogramación con empalme" if body.semana_corte else "Programación de siembras"
    _log(accion, f"{run['total_siembras']} siembras, cumplimiento {run['cumplimiento_pct']}%"
                 + (f", corte {body.semana_corte}" if body.semana_corte else ""))
    return run


@router.get("/plan/siembras")
def get_siembras():
    return _records(_get("siembras"))


@router.get("/plan/floracion")
def get_floracion():
    return _records(_get("floracion"))


@router.get("/plan/siembras/excel")
def get_siembras_excel():
    """Descarga el programa de siembra con la estructura de la plantilla «Programa Siembra.xlsx»."""
    siembras = _get("siembras")
    if siembras is None or not len(siembras):
        raise HTTPException(404, "Aún no hay programa de siembras. Ejecute primero la programación.")
    from siembra_excel import siembras_to_excel
    data = siembras_to_excel(siembras, _get("floracion"))
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Programa Siembra.xlsx"'},
    )


@router.get("/plan/curvas/variedades")
def get_variedades_con_curva():
    """Variedades que tienen curva de cosecha: opciones válidas como destino de una equivalencia."""
    from curves import CurveBook

    inputs, _ = _load_inputs()
    return sorted(CurveBook(inputs["curvas"], inputs.get("tipo_curva")).variedades)


@router.get("/plan/curvas/pendientes")
def get_curvas_pendientes():
    """Variedades con bulbos asignados que no tienen curva propia ni equivalencia, con una sugerencia por parecido de nombre."""
    from aliases import suggest
    from curves import CurveBook

    inputs, _ = _load_inputs()
    book = CurveBook(inputs["curvas"], inputs.get("tipo_curva"), aliases=inputs.get("variety_alias"))
    conocidas = sorted(book.variedades)
    g = inputs["asignacion"].groupby(["LIRIO", "VARIEDAD"])["Asignacion Bulbos"].sum().reset_index()
    out = []
    for flor, variedad, bulbos in zip(g["LIRIO"], g["VARIEDAD"], g["Asignacion Bulbos"]):
        cobertura = book.cobertura(flor, variedad)
        if cobertura in ("EXACTA", "ALIAS") or bulbos <= 0:
            continue
        s = suggest(variedad, conocidas)
        out.append({
            "flor": flor, "variedad": variedad, "bulbos": int(bulbos), "cobertura": cobertura,
            "sugerencia": s[0] if s else None, "similitud": round(s[1], 2) if s else None,
        })
    return sorted(out, key=lambda r: -r["bulbos"])


@router.get("/plan/alertas-siembra")
def get_alertas_siembra():
    return STATE.get("alerts", [])


@router.get("/plan/ultimo")
def get_ultimo():
    return STATE.get("run")
