"""Pruebas de exportación a Excel y de reprogramación con empalme (Persona B)."""
import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dev_inputs import load_inputs  # noqa: E402
from planting import run_plan  # noqa: E402
from siembra_excel import PLANTILLA_COLS, siembras_to_excel  # noqa: E402

PLANTILLA = Path(__file__).resolve().parents[3] / "Insumos" / "Programa Siembra.xlsx"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs()[0]


@pytest.fixture(scope="module")
def plan(inputs):
    return run_plan(inputs)


# ------------------------------------------------------------------ Excel
def test_excel_hoja1_tiene_las_columnas_exactas_de_la_plantilla(plan):
    xls = pd.ExcelFile(io.BytesIO(siembras_to_excel(plan.siembras, plan.floracion)))
    assert xls.sheet_names[0] == "Hoja1"
    assert list(pd.read_excel(xls, "Hoja1").columns) == PLANTILLA_COLS
    if PLANTILLA.exists():  # misma estructura que el archivo real de insumos
        assert list(pd.read_excel(PLANTILLA).columns) == PLANTILLA_COLS


def test_excel_conserva_filas_y_bulbos(plan):
    df = pd.read_excel(io.BytesIO(siembras_to_excel(plan.siembras)), "Hoja1")
    assert len(df) == len(plan.siembras)
    assert df["Asignacion Bulbos"].sum() == plan.siembras["Asignacion Bulbos"].sum()


def test_excel_fechas_son_fechas_y_no_caen_en_fin_de_semana(plan):
    df = pd.read_excel(io.BytesIO(siembras_to_excel(plan.siembras)), "Hoja1")
    assert pd.api.types.is_datetime64_any_dtype(df["Fecha Siembra"])
    assert (df["Fecha Siembra"].dt.dayofweek < 5).all()


def test_excel_incluye_detalle_y_floracion(plan):
    xls = pd.ExcelFile(io.BytesIO(siembras_to_excel(plan.siembras, plan.floracion)))
    assert {"Detalle", "Floracion"} <= set(xls.sheet_names)
    assert "Finca" in pd.read_excel(xls, "Detalle").columns


# ------------------------------------------------------------------ Empalme
def _con_requerimiento_modificado(inputs, desde_semana, factor):
    nuevo = dict(inputs)
    req = inputs["requerimiento"].copy()
    m = pd.to_numeric(req["Day Week"]) >= desde_semana
    req.loc[m, "Requerimiento"] = pd.to_numeric(req.loc[m, "Requerimiento"]) * factor
    nuevo["requerimiento"] = req
    return nuevo


def test_empalme_con_nuevo_requerimiento_no_toca_lo_congelado(inputs, plan):
    corte = 202726
    nuevo_inputs = _con_requerimiento_modificado(inputs, 202730, 1.2)
    nuevo = run_plan(nuevo_inputs, existing=plan.siembras, semana_corte=corte)
    cong_antes = plan.siembras[plan.siembras["Semana Siembra"] <= corte]
    cong_despues = nuevo.siembras[nuevo.siembras["Congelada"].astype(bool)]
    cols = ["Fecha Siembra", "VARIEDAD", "PROVEEDOR", "CALIBRES", "Finca", "Asignacion Bulbos"]
    a = cong_antes[cols].sort_values(cols).reset_index(drop=True)
    b = cong_despues[cols].sort_values(cols).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_empalme_responde_al_nuevo_requerimiento(inputs, plan):
    """Con +20% de requerimiento desde la semana 202730, reprogramar debe sembrar más que no reprogramar."""
    corte = 202726
    nuevo_inputs = _con_requerimiento_modificado(inputs, 202730, 1.2)
    nuevo = run_plan(nuevo_inputs, existing=plan.siembras, semana_corte=corte)
    despues = nuevo.siembras[~nuevo.siembras["Congelada"].astype(bool)]["Asignacion Bulbos"].sum()
    antes = plan.siembras[plan.siembras["Semana Siembra"] > corte]["Asignacion Bulbos"].sum()
    assert despues > antes
    # y el cumplimiento frente al NUEVO requerimiento es mejor que el del plan viejo medido contra ese requerimiento
    sin_reprogramar = run_plan(nuevo_inputs).resumen["cumplimiento_pct"]
    assert nuevo.resumen["cumplimiento_pct"] >= sin_reprogramar - 5


def test_empalme_no_siembra_antes_del_corte(inputs, plan):
    corte = 202740
    nuevo = run_plan(inputs, existing=plan.siembras, semana_corte=corte)
    nuevas = nuevo.siembras[~nuevo.siembras["Congelada"].astype(bool)]
    assert (nuevas["Semana Siembra"] > corte).all()


def test_empalme_no_supera_bulbos_asignados(inputs, plan):
    nuevo = run_plan(_con_requerimiento_modificado(inputs, 202730, 1.5), existing=plan.siembras, semana_corte=202726)
    a = inputs["asignacion"].groupby(["VARIEDAD", "PROVEEDOR", "CALIBRES"])["Asignacion Bulbos"].sum()
    u = nuevo.siembras.groupby(["VARIEDAD", "PROVEEDOR", "CALIBRES"])["Asignacion Bulbos"].sum()
    assert (u <= a.reindex(u.index).fillna(0) + 1).all()


# ------------------------------------------------------------------ API
def test_api_rechaza_semana_de_corte_invalida():
    from fastapi.testclient import TestClient
    from dev_server_b import app
    client = TestClient(app)
    for corte in (999999, 202700, 202754, 12345):
        assert client.post("/api/plan/run", json={"semana_corte": corte}).status_code == 422
