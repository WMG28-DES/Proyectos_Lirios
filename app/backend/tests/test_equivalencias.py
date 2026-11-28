"""Pruebas de equivalencias de curva (variedades sin curva) con los insumos reales."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aliases  # noqa: E402
from aliases import DEFAULT_ALIASES, load_aliases, suggest  # noqa: E402
from curves import CurveBook, norm  # noqa: E402
from dev_inputs import load_inputs  # noqa: E402
from planting import run_plan  # noqa: E402

ORIENTAL, ORIENTAL_DB, LA = "LILY/LILIUM ORIENTAL", "LILY/LILIUM ORIENTAL DB", "LILY/LILIUM L.A."


@pytest.fixture(scope="module")
def inputs():
    data = load_inputs()[0]
    data["variety_alias"] = dict(DEFAULT_ALIASES)
    return data


@pytest.fixture(scope="module")
def book(inputs):
    return CurveBook(inputs["curvas"], inputs["tipo_curva"], aliases=inputs["variety_alias"])


# ------------------------------------------------------------------ resolución
def test_alias_usa_la_curva_de_la_variedad_equivalente(book):
    c = book.resolve("Malajin", ORIENTAL, "KING SOLOMON", 202710)
    assert "ALIAS" in c.reglas and "KING SALOMON" in c.label


def test_alias_cubre_variedad_cuya_curva_esta_en_otra_flor(book):
    c = book.resolve("Malajin", ORIENTAL, "LUCKY ANGEL", 202710)
    assert "ALIAS" in c.reglas and "LUCKY ANGEL" in c.label


def test_variedad_con_curva_propia_no_usa_alias(inputs):
    book = CurveBook(inputs["curvas"], inputs["tipo_curva"], aliases={(LA, "ARBATAX"): "SCANSANO"})
    assert book.alias_de(LA, "ARBATAX") is None
    assert "ALIAS" not in book.resolve("Los Papiros", LA, "ARBATAX", 202710).reglas


def test_familia_para_variedad_hermana(book):
    c = book.resolve("Malajin", ORIENTAL_DB, "ROSELILY ANGELA", 202710)
    assert "FAMILIA" in c.reglas and c.label.startswith("FAMILIA ROSELI")


def test_variedad_sin_familia_usa_promedio_de_la_flor(book):
    c = book.resolve("El Recuerdo", LA, "DOROSO", 202710)
    assert "SIN_CURVA" in c.reglas and c.label.startswith("PROMEDIO")


def test_alias_a_variedad_sin_curva_se_ignora(inputs):
    book = CurveBook(inputs["curvas"], inputs["tipo_curva"], aliases={(LA, "DOROSO"): "NO EXISTE"})
    assert book.aliases_ignoradas == [(norm(LA), "DOROSO", "NO EXISTE")]
    assert book.alias_de(LA, "DOROSO") is None


def test_todos_los_pares_de_la_asignacion_resuelven_en_todas_las_fincas(inputs, book):
    pares = inputs["asignacion"][["LIRIO", "VARIEDAD"]].drop_duplicates()
    for flor, var in zip(pares["LIRIO"], pares["VARIEDAD"]):
        for finca in ("El Recuerdo", "Malajin", "Los Papiros"):
            assert book.resolve(finca, flor, var, 202715).pcts.sum() == pytest.approx(1.0, abs=1e-6)


def test_cobertura_de_los_15_pares_sin_curva(inputs, book):
    a = inputs["asignacion"].groupby(["LIRIO", "VARIEDAD"])["Asignacion Bulbos"].sum().reset_index()
    cob = {}
    for flor, var, bulbos in zip(a["LIRIO"], a["VARIEDAD"], a["Asignacion Bulbos"]):
        c = book.cobertura(flor, var)
        if c != "EXACTA":
            cob[var] = (c, bulbos)
    assert len(cob) == 15
    assert {v for v, (c, _) in cob.items() if c == "ALIAS"} == {"KING SOLOMON", "YOUNIGUE", "ROSELILY CECILIA", "LUCKY ANGEL", "LUCKY ONE"}
    assert {v for v, (c, _) in cob.items() if c == "FAMILIA"} == {"ROSELILY ANGELA", "ROSELILY JACINTHA", "LUCKY QUEEN", "LUCKY FLAME"}
    assert {v for v, (c, _) in cob.items() if c == "PROMEDIO" and _ > 0} == {"ADELANTE", "DOROSO", "SUSTAIN", "STOCKHOLM"}
    assert {v for v, (_, b) in cob.items() if b == 0} == {"COMPETITION", "DUCATI"}


# ------------------------------------------------------------------ plan y alertas
def test_el_plan_marca_la_sustitucion_en_curva_usada(inputs):
    s = run_plan(inputs).siembras
    king = s[s["VARIEDAD"] == "KING SOLOMON"]
    assert len(king) and king["Curva Usada"].str.contains("ALIAS").all()
    assert s[s["VARIEDAD"] == "ROSELILY ANGELA"]["Curva Usada"].str.contains("FAMILIA").all()


def test_las_variedades_sin_bulbos_no_generan_alerta(inputs):
    texto = " ".join(a["mensaje"] + " " + a["detalle"] for a in run_plan(inputs).alerts)
    assert "DUCATI" not in texto and "COMPETITION" not in texto


def test_alerta_distingue_equivalentes_de_pendientes(inputs):
    alerts = run_plan(inputs).alerts
    info = [a for a in alerts if a["nivel"] == "info"]
    pend = [a for a in alerts if "sin curva ni equivalencia" in a["mensaje"]]
    assert info and "5 variedades" in info[0]["mensaje"]
    assert pend and "8 variedades" in pend[0]["mensaje"]


# ------------------------------------------------------------------ lectura de la tabla
def test_sin_base_de_datos_se_usan_las_equivalencias_por_defecto(tmp_path):
    assert load_aliases(tmp_path / "no_existe.db") == DEFAULT_ALIASES


def test_base_sin_tabla_usa_las_equivalencias_por_defecto(tmp_path):
    db = tmp_path / "x.db"
    sqlite3.connect(db).close()
    assert load_aliases(db) == DEFAULT_ALIASES


def test_la_tabla_es_la_fuente_de_verdad_aunque_este_vacia(tmp_path):
    db = tmp_path / "x.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE variety_curve_alias(flower_name TEXT, variety_name TEXT, curve_variety_name TEXT)")
    con.commit()
    assert load_aliases(db) == {}
    con.execute("INSERT INTO variety_curve_alias VALUES ('lily/lilium l.a.', 'doroso', 'scansano')")
    con.commit()
    con.close()
    assert load_aliases(db) == {(LA, "DOROSO"): "SCANSANO"}


# ------------------------------------------------------------------ sugerencias y API
def test_sugerencias_por_parecido(book):
    known = sorted(book.variedades)
    assert suggest("KING SOLOMON", known)[0] == "KING SALOMON"
    assert suggest("YOUNIGUE", known)[0] == "YOUNIQUE"
    assert suggest("DOROSO", known) is None
    # variedades distintas con nombre parecido NO son erratas: no se sugieren
    assert suggest("ROSELILY ANGELA", known) is None
    assert suggest("ROSELILY JACINTHA", known) is None


def test_endpoint_de_pendientes(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from dev_server_b import app
    monkeypatch.setattr(aliases, "DB_PATH", tmp_path / "no_existe.db")  # equivalencias por defecto
    rows = TestClient(app).get("/api/plan/curvas/pendientes").json()
    nombres = {r["variedad"] for r in rows}
    assert nombres == {"ADELANTE", "DOROSO", "SUSTAIN", "STOCKHOLM", "LUCKY QUEEN", "LUCKY FLAME",
                       "ROSELILY ANGELA", "ROSELILY JACINTHA"}
    assert rows[0]["variedad"] == "ADELANTE" and rows[0]["bulbos"] == 100000
    assert all(r["sugerencia"] is None for r in rows)  # ninguna pendiente es una errata de otra variedad
    assert all(r["bulbos"] > 0 for r in rows)
