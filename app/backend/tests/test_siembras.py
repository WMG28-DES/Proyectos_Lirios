"""Pruebas del motor de siembras con los insumos reales. Ejecutar desde app/backend: python -m pytest -q"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from curves import CurveBook  # noqa: E402
from dev_inputs import load_inputs  # noqa: E402
from planting import run_plan  # noqa: E402


@pytest.fixture(scope="module")
def inputs():
    data, _ = load_inputs()
    return data


@pytest.fixture(scope="module")
def plan(inputs):
    return run_plan(inputs)


def test_r7_sin_siembras_fin_de_semana(plan):
    dias = pd.to_datetime(plan.siembras["Fecha Siembra"]).dt.dayofweek
    assert (dias < 5).all()


def test_r6_usa_estandar_si_no_hay_periodo(inputs):
    book = CurveBook(inputs["curvas"], inputs["tipo_curva"])
    # semana fuera de la tabla de tipo de curva -> ESTANDAR
    c = book.resolve("Los Papiros", "LILY/LILIUM L.A.", "ARBATAX", 203001)
    assert "ESTANDAR" in c.label and "R6" in c.reglas


def test_r8_usa_general_si_la_finca_no_tiene_curva(inputs):
    book = CurveBook(inputs["curvas"], inputs["tipo_curva"])
    c = book.resolve("Finca Nueva", "LILY/LILIUM L.A.", "ARBATAX", 202710)
    assert c.label.startswith("General/") and "R8" in c.reglas


def test_capacidad_de_camas_respetada(inputs, plan):
    disp = inputs["disponibilidad"].copy()
    disp["k"] = disp["Flor"].str.upper() + "|" + disp["Finca"].str.upper() + "|" + disp["Semana Siembra"].astype(int).astype(str)
    cap = disp.groupby("k")["Camas"].sum()
    s = plan.siembras.copy()
    s["k"] = s["LIRIO"].str.upper() + "|" + s["Finca"].str.upper() + "|" + s["Semana Siembra"].astype(int).astype(str)
    usado = s.groupby("k")["Camas"].sum()
    assert (usado <= cap.reindex(usado.index).fillna(0) + 0.05).all()


def test_no_supera_asignacion_de_bulbos(inputs, plan):
    a = inputs["asignacion"].groupby(["VARIEDAD", "PROVEEDOR", "CALIBRES"])["Asignacion Bulbos"].sum()
    u = plan.siembras.groupby(["VARIEDAD", "PROVEEDOR", "CALIBRES"])["Asignacion Bulbos"].sum()
    assert (u <= a.reindex(u.index).fillna(0) + 1).all()


def test_empalme_conserva_siembras_congeladas(inputs, plan):
    corte = 202720
    nuevo = run_plan(inputs, existing=plan.siembras, semana_corte=corte)
    cong = nuevo.siembras[nuevo.siembras["Congelada"].astype(bool)]
    nuevas = nuevo.siembras[~nuevo.siembras["Congelada"].astype(bool)]
    assert (cong["Semana Siembra"] <= corte).all()
    assert (nuevas["Semana Siembra"] > corte).all()
    assert cong["Asignacion Bulbos"].sum() == plan.siembras.loc[plan.siembras["Semana Siembra"] <= corte, "Asignacion Bulbos"].sum()


def test_cumplimiento_minimo(plan):
    assert plan.resumen["cumplimiento_pct"] >= 85
