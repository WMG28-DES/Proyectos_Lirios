"""Lector TEMPORAL de insumos para desarrollo del motor de siembras (Persona B).

Será reemplazado por loader.py (Persona A). Detecta cada insumo por sus columnas, no por el nombre
del archivo, y devuelve un dict con las claves del CONTRATO y las columnas originales de los Excel.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

INSUMOS_DIR = Path(__file__).resolve().parents[2] / "Insumos"
# Archivos cargados desde la pantalla «Carga de insumos» (Persona A): tienen prioridad sobre Insumos/
UPLOADS_DIR = Path(__file__).resolve().parents[2] / "backend" / "uploads"

# insumo -> columnas que lo identifican
FIRMAS = {
    "asignacion": {"VARIEDAD", "PROVEEDOR", "CALIBRES", "Asignacion Bulbos", "Grupo Color"},
    "canastillas": {"CALIBRES", "Bulbos x Canastilla"},
    "requerimiento": {"Flor", "Day Week", "Color", "Requerimiento"},
    "curvas": {"Finca", "Variedad", "Periodo", "D. INIC."},
    "tipo_curva": {"Flor", "Semana Siembra", "Tipo"},
    "disponibilidad": {"Flor", "Semana Siembra", "Finca", "Camas"},
    "orden_fincas": {"Flor", "Finca", "Orden"},
    "bulbos_cama": {"Flor", "Bulbos x cama"},
    "calendario": {"Fecha", "semana"},
}
SALIDAS = {"Fecha Siembra", "Numero de contenedor"}  # plantillas vacías

BULBOS_CAMA_DEFECTO = pd.DataFrame(
    {"Flor": ["LILY/LILIUM L.A.", "LILY/LILIUM ORIENTAL", "LILY/LILIUM ORIENTAL DB"],
     "Bulbos x cama": [3600, 2200, 2200]}
)


def load_inputs(folder: Path = INSUMOS_DIR) -> tuple[dict[str, pd.DataFrame], list[dict]]:
    data: dict[str, pd.DataFrame] = {}
    alerts: list[dict] = []
    for path in sorted(folder.glob("*.xlsx")):
        if path.name.startswith("~$"):
            continue
        uploaded = UPLOADS_DIR / path.name
        df = pd.read_excel(uploaded if uploaded.exists() else path).dropna(how="all")
        df.columns = [str(c).strip() for c in df.columns]
        cols = set(df.columns)
        if cols & SALIDAS:
            continue
        match = [k for k, firma in FIRMAS.items() if firma <= cols]
        # disponibilidad también contiene la firma de tipo_curva parcialmente; priorizar la más específica
        match.sort(key=lambda k: -len(FIRMAS[k]))
        if not match:
            alerts.append({"nivel": "alerta", "insumo": path.stem,
                           "mensaje": "Archivo no reconocido", "detalle": ", ".join(df.columns)})
            continue
        key = match[0]
        if key not in data:
            data[key] = df
    if "bulbos_cama" not in data:
        data["bulbos_cama"] = BULBOS_CAMA_DEFECTO.copy()
        alerts.append({"nivel": "alerta", "insumo": "bulbos_cama",
                       "mensaje": "Falta el parámetro Bulbos x cama",
                       "detalle": "Se usan los valores de la guía: L.A. 3,600; Oriental y Oriental DB 2,200."})
    from aliases import load_aliases  # equivalencias de curva (Maestros)

    data["variety_alias"] = load_aliases()
    return data, alerts


if __name__ == "__main__":
    d, a = load_inputs()
    for k, v in d.items():
        print(k, v.shape, list(v.columns)[:6])
    for x in a:
        print(x)
