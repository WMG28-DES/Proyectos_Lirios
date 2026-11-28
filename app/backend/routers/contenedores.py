"""Rutas de contenedores y reglas (Persona C). Ver CONTRATO.md + endpoints de demo.

Endpoints CONTRATO:
  GET  /api/plan/contenedores
  GET  /api/contenedores/resumen
  PUT  /api/contenedores/{numero}/real
  GET  /api/saldo
  GET  /api/rules

Endpoints adicionales (Porción C / frontend):
  POST /api/contenedores/programar
  GET  /api/contenedores/solicitud
  GET  /api/contenedores/seguimiento
  POST /api/contenedores/real
  GET  /api/contenedores/saldo-bulbos
  GET  /api/reglas/cumplimiento
  GET  /api/contenedores/exportar
"""
from __future__ import annotations

import io
import math
from typing import Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from containers import (
    calcular_saldo_bulbos,
    filtrar_solicitud,
    load_plan,
    obtener_seguimiento,
    programar_contenedores,
    registrar_contenedor_real,
    resumen_contenedores,
    run_containers,
)
from rules_check import verificar_reglas

router = APIRouter(prefix="/api", tags=["contenedores"])


# ----------------------------------------------------------------------------- modelos
class RealBody(BaseModel):
    numero: Optional[int] = Field(None, description="Obligatorio en POST /contenedores/real")
    semana_llegada_real: Optional[int] = None
    canastillas_reales: Optional[int] = None
    bulbos_reales: Optional[int] = None
    estado: Optional[str] = "Llegó"
    observaciones: str = ""


class ProgramarBody(BaseModel):
    forzar: bool = True


# ----------------------------------------------------------------------------- integración
def _load_inputs():
    try:
        from loader import load_inputs  # Persona A
    except ImportError:
        from dev_inputs import load_inputs
    return load_inputs()


def _siembras_df() -> pd.DataFrame | None:
    try:
        from routers import siembras as sib
        df = sib._get("siembras")
        if df is not None and len(df):
            return df
    except Exception:
        pass
    # intentar plan persistido por B vía STATE vacío → regenerar
    return None


def _ensure_siembras() -> tuple[pd.DataFrame, dict]:
    inputs, _alerts = _load_inputs()
    df = _siembras_df()
    if df is None or not len(df):
        from planting import run_plan
        result = run_plan(inputs)
        df = result.siembras
        try:
            from routers import siembras as sib
            sib._save("siembras", df)
            sib._save("floracion", result.floracion)
        except Exception:
            pass
    return df, inputs


def _records(df: pd.DataFrame | None) -> list[dict]:
    if df is None or not len(df):
        return []
    out = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    for r in out:
        for k, v in r.items():
            if hasattr(v, "item"):
                v = v.item()
            if isinstance(v, float) and math.isnan(v):
                v = None
            r[k] = v
    return out


def _get_plan(auto: bool = True) -> pd.DataFrame:
    plan = load_plan()
    if (plan is None or not len(plan)) and auto:
        siembras, inputs = _ensure_siembras()
        plan = run_containers(siembras, inputs)
    return plan if plan is not None else pd.DataFrame()


# ----------------------------------------------------------------------------- CONTRATO
@router.get("/plan/contenedores")
def plan_contenedores():
    return _records(_get_plan())


@router.get("/contenedores/resumen")
def contenedores_resumen():
    return resumen_contenedores(_get_plan())


@router.put("/contenedores/{numero}/real")
def contenedores_real_put(numero: int, body: RealBody):
    try:
        return registrar_contenedor_real(
            numero=numero,
            semana_llegada_real=body.semana_llegada_real,
            canastillas_reales=body.canastillas_reales,
            bulbos_reales=body.bulbos_reales,
            estado=body.estado,
            observaciones=body.observaciones,
        )
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.get("/saldo")
def saldo(modo: str = Query("real", pattern="^(programado|real)$")):
    siembras, inputs = _ensure_siembras()
    plan = _get_plan()
    rows = calcular_saldo_bulbos(inputs["asignacion"], plan)
    if modo == "programado":
        for r in rows:
            r["Real"] = r["Programado"]
            r["Saldo"] = r["Asignacion Inicial"] - r["Programado"]
    return rows


@router.get("/rules")
def rules():
    siembras, inputs = _ensure_siembras()
    plan = _get_plan()
    return verificar_reglas(siembras, plan, inputs["calendario"])


# ----------------------------------------------------------------------------- Porción C / frontend
@router.post("/contenedores/programar")
def programar(body: ProgramarBody = ProgramarBody()):
    siembras, inputs = _ensure_siembras()
    plan = programar_contenedores(
        siembras, inputs["canastillas"], inputs["calendario"], persist=True
    )
    seguimiento = obtener_seguimiento(plan)
    reglas = verificar_reglas(siembras, plan, inputs["calendario"])
    return {
        "total_lineas": int(len(plan)),
        "total_contenedores": int(plan["Numero de contenedor"].nunique()) if len(plan) else 0,
        "total_canastillas": int(plan["Canastillas"].sum()) if len(plan) else 0,
        "total_bulbos": int(plan["Asignacion Bulbos"].sum()) if len(plan) else 0,
        "reglas_ok": sum(1 for r in reglas if r["estado"] == "CUMPLE"),
        "reglas_alerta": sum(1 for r in reglas if r["estado"] == "ALERTA"),
        "reglas_incumple": sum(1 for r in reglas if r["estado"] == "INCUMPLE"),
        "seguimiento_count": len(seguimiento),
        "forzar": body.forzar,
    }


@router.get("/contenedores/solicitud")
def solicitud(
    finca: Optional[str] = None,
    proveedor: Optional[str] = None,
    semana: Optional[int] = None,
    calibre: Optional[str] = None,
):
    plan = _get_plan()
    return filtrar_solicitud(plan, finca=finca, proveedor=proveedor, semana=semana, calibre=calibre)


@router.get("/contenedores/seguimiento")
def seguimiento():
    return obtener_seguimiento(_get_plan())


@router.post("/contenedores/real")
def contenedores_real_post(body: RealBody):
    if body.numero is None:
        raise HTTPException(422, "Campo 'numero' es obligatorio")
    try:
        return registrar_contenedor_real(
            numero=body.numero,
            semana_llegada_real=body.semana_llegada_real,
            canastillas_reales=body.canastillas_reales,
            bulbos_reales=body.bulbos_reales,
            estado=body.estado,
            observaciones=body.observaciones,
        )
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.get("/contenedores/saldo-bulbos")
def saldo_bulbos(
    variedad: Optional[str] = None,
    proveedor: Optional[str] = None,
    calibre: Optional[str] = None,
):
    _siembras, inputs = _ensure_siembras()
    plan = _get_plan()
    return calcular_saldo_bulbos(
        inputs["asignacion"], plan,
        variedad=variedad, proveedor=proveedor, calibre=calibre,
    )


@router.get("/reglas/cumplimiento")
def reglas_cumplimiento():
    siembras, inputs = _ensure_siembras()
    plan = _get_plan()
    return verificar_reglas(siembras, plan, inputs["calendario"])


@router.get("/contenedores/exportar")
def exportar_solicitud():
    plan = _get_plan()
    buf = io.BytesIO()
    plan.to_excel(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=solicitud_contenedores.xlsx"},
    )
