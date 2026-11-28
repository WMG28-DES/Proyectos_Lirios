"""Pruebas del motor de contenedores y reglas con insumos reales."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from containers import (  # noqa: E402
    MAX_CANASTILLAS,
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
    return programar_contenedores(siembras, inputs["canastillas"], inputs["calendario"])


def test_r3_tope_contenedor(plan):
    by = plan.groupby("Numero de contenedor")["Canastillas"].sum()
    assert (by <= MAX_CANASTILLAS).all()


def test_r2_destinos(plan):
    assert set(plan["Finca llegada"].unique()) <= {"El Recuerdo", "Malajin"}


def test_r5_vida_bodega(plan, inputs):
    reglas = verificar_reglas(None, plan, inputs["calendario"])
    r5 = next(r for r in reglas if r["codigo"] == "R5")
    assert r5["estado"] == "CUMPLE"


def test_sin_incumplimientos_duros(siembras, plan, inputs):
    reglas = verificar_reglas(siembras, plan, inputs["calendario"])
    duros = [r for r in reglas if r["estado"] == "INCUMPLE"]
    assert duros == [], [r["codigo"] for r in duros]


def test_seguimiento_y_real(plan):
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


def test_saldo_no_negativo_sin_reales(plan, inputs):
    saldo = calcular_saldo_bulbos(inputs["asignacion"], plan)
    assert all(r["Saldo"] >= 0 for r in saldo)
