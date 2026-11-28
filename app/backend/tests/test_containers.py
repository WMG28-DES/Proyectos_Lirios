"""Pruebas del motor de contenedores y reglas con insumos reales.

No deben ensuciar app/backend/data/*.json (persist=False + tmp para reales).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import containers as containers_mod  # noqa: E402
from containers import (  # noqa: E402
    MAX_CANASTILLAS,
    MIN_PROVEEDOR,
    calcular_saldo_bulbos,
    obtener_seguimiento,
    programar_contenedores,
    registrar_contenedor_real,
)
from dev_inputs import load_inputs  # noqa: E402
from planting import run_plan  # noqa: E402
from rules_check import verificar_reglas  # noqa: E402


@pytest.fixture(scope="module")
def inputs():
    data, _ = load_inputs()
    return data


@pytest.fixture(scope="module")
def siembras(inputs):
    return run_plan(inputs).siembras


@pytest.fixture(scope="module")
def plan(siembras, inputs):
    # No persistir el plan de prueba en data/
    return programar_contenedores(
        siembras, inputs["canastillas"], inputs["calendario"], persist=False
    )


@pytest.fixture()
def reales_tmp(tmp_path, monkeypatch):
    path = tmp_path / "contenedores_reales.json"
    path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(containers_mod, "REALES_PATH", path)
    monkeypatch.setattr(containers_mod, "PLAN_PATH", tmp_path / "contenedores_plan.json")
    return path


def test_r3_tope_contenedor(plan):
    by = plan.groupby("Numero de contenedor")["Canastillas"].sum()
    assert (by <= MAX_CANASTILLAS).all()


def test_r2_destinos(plan):
    assert set(plan["Finca llegada"].unique()) <= {"El Recuerdo", "Malajin"}


def test_r5_vida_bodega(plan, inputs):
    reglas = verificar_reglas(None, plan, inputs["calendario"])
    r5 = next(r for r in reglas if r["codigo"] == "R5")
    assert r5["estado"] == "CUMPLE"


def test_r6_r8_cumplen_con_respaldo(siembras, plan, inputs):
    reglas = {r["codigo"]: r for r in verificar_reglas(siembras, plan, inputs["calendario"])}
    assert reglas["R6"]["estado"] == "CUMPLE"
    assert reglas["R8"]["estado"] == "CUMPLE"
    assert reglas["R6"]["cumple"] is True
    assert reglas["R8"]["cumple"] is True


def test_sin_incumplimientos_duros(siembras, plan, inputs):
    reglas = verificar_reglas(siembras, plan, inputs["calendario"])
    duros = [r for r in reglas if r["estado"] == "INCUMPLE"]
    assert duros == [], [r["codigo"] for r in duros]


def test_seguimiento_y_real(plan, reales_tmp):
    # guardar plan en tmp para que registrar_contenedor_real lo encuentre
    containers_mod.save_plan(plan)
    seg = obtener_seguimiento(plan)
    assert len(seg) == plan["Numero de contenedor"].nunique()
    n = seg[0]["Numero de contenedor"]
    real = registrar_contenedor_real(
        n,
        semana_llegada_real=seg[0]["Semana Llegada"],
        canastillas_reales=seg[0]["Canastillas"],
        bulbos_reales=seg[0]["Bulbos"],
    )
    assert real["Diferencia Canastillas"] == 0
    assert reales_tmp.exists()


def test_saldo_no_negativo_sin_reales(plan, inputs, reales_tmp):
    saldo = calcular_saldo_bulbos(inputs["asignacion"], plan)
    assert all(r["Saldo"] >= 0 for r in saldo)
