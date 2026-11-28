from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .db import DB_PATH, connect, initialize, record_change, rows_as_dicts
from .export import EXPORT_TABLES, export_table
from .kpis import build_kpis
from .loader import rebuild_database
from .validators import EXPECTED_HEADERS, MASTER_CONFIG, get_alerts, validate_workbook

app = FastAPI(title="Hackathon IDEA · API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    initialize()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "database": str(DB_PATH)}


@app.get("/api/summary")
def summary() -> dict[str, Any]:
    tables = ("flower", "farm", "demand", "bulb_allocation", "bed_availability", "harvest_curve")
    with connect() as connection:
        counts = {
            table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }
        latest = connection.execute(
            "SELECT changed_at, category, description FROM app_change_log ORDER BY change_id DESC LIMIT 5"
        ).fetchall()
    return {"counts": counts, "latest_changes": rows_as_dicts(latest)}


@app.get("/api/changes/latest")
def latest_changes() -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT changed_at, category, description FROM app_change_log ORDER BY change_id DESC LIMIT 10"
        ).fetchall()
    return rows_as_dicts(rows)


@app.get("/api/insumos")
def list_inputs() -> list[dict[str, Any]]:
    source_dir = Path(__file__).resolve().parents[2] / "Insumos"
    result = []
    upload_dir = Path(__file__).resolve().parents[1] / "uploads"
    for name in EXPECTED_HEADERS:
        path = source_dir / name
        uploaded = upload_dir / name
        if uploaded.exists():
            path = uploaded
        result.append({
            "name": name, "present": path.exists(),
            "size": path.stat().st_size if path.exists() else 0,
        })
    return result


@app.post("/api/insumos/{filename}/validar")
def validate_input(filename: str, file: UploadFile = File(...)) -> dict[str, Any]:
    safe_name = Path(filename).name
    if safe_name not in EXPECTED_HEADERS:
        raise HTTPException(status_code=404, detail="Insumo no reconocido.")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".xlsx":
        raise HTTPException(status_code=400, detail="Solo se admiten archivos .xlsx.")
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as temporary:
        temp_path = Path(temporary.name)
        shutil.copyfileobj(file.file, temporary)
    try:
        return validate_workbook(temp_path, safe_name)
    finally:
        temp_path.unlink(missing_ok=True)


@app.post("/api/insumos/{filename}")
def upload_input(filename: str, file: UploadFile = File(...)) -> dict[str, Any]:
    from .validators import EXPECTED_HEADERS
    safe_name = Path(filename).name
    if safe_name not in EXPECTED_HEADERS:
        raise HTTPException(status_code=404, detail="Insumo no reconocido.")
    if Path(file.filename or "").suffix.lower() != ".xlsx":
        raise HTTPException(status_code=400, detail="Solo se admiten archivos .xlsx.")
    upload_dir = Path(__file__).resolve().parents[1] / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as temporary:
        temp_path = Path(temporary.name)
        shutil.copyfileobj(file.file, temporary)
    try:
        validation = validate_workbook(temp_path, safe_name)
        if not validation["valid"]:
            raise HTTPException(status_code=422, detail=validation["errors"])
        rebuild = rebuild_database({safe_name: temp_path})
        destination = upload_dir / safe_name
        shutil.copy2(temp_path, destination)
        record_change("Insumos", f"Cargado y normalizado {safe_name}")
        return {"filename": safe_name, "valid": True, "issues": rebuild["issues"]}
    except HTTPException:
        raise
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)


@app.get("/api/alerts")
def alerts() -> list[dict[str, Any]]:
    return get_alerts()


@app.get("/api/kpis")
def kpis(
    flor: str | None = None,
    color: str | None = None,
    finca: str | None = None,
    semana_desde: int | None = None,
    semana_hasta: int | None = None,
) -> dict[str, Any]:
    """Tablero de KPIs: cobertura, metas y series longitudinales de planeación."""
    try:
        return build_kpis(
            flor=flor or None,
            color=color or None,
            finca=finca or None,
            semana_desde=semana_desde,
            semana_hasta=semana_hasta,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"No se pudieron calcular los KPIs: {exc}") from exc


@app.get("/api/masters")
def list_master_types() -> list[dict[str, Any]]:
    return [{"id": key, "table": value["table"]} for key, value in MASTER_CONFIG.items()]


def _check_alias_target(entity: str, payload: dict[str, Any]) -> None:
    """Equivalencias de curva: la variedad destino debe tener una curva configurada."""
    if entity != "variety-curve-alias":
        return
    target = str(payload.get("curve_variety_name", "")).strip().upper()
    with connect() as connection:
        found = connection.execute(
            "SELECT 1 FROM harvest_curve WHERE UPPER(TRIM(variety_name)) = ? LIMIT 1", (target,)
        ).fetchone()
    if not found:
        raise HTTPException(
            status_code=422,
            detail=f"La variedad «{payload.get('curve_variety_name')}» no tiene curva configurada.",
        )


@app.get("/api/masters/{entity}")
def list_master(entity: str, q: str = "") -> list[dict[str, Any]]:
    config = MASTER_CONFIG.get(entity)
    if not config:
        raise HTTPException(status_code=404, detail="Maestro no encontrado.")
    table, columns = config["table"], config["columns"]
    with connect() as connection:
        if q:
            where = " OR ".join(f'CAST("{column}" AS TEXT) LIKE ?' for column in columns)
            params = [f"%{q}%"] * len(columns)
            rows = connection.execute(
                f'SELECT * FROM "{table}" WHERE {where} ORDER BY 1 LIMIT 500', params
            ).fetchall()
        else:
            rows = connection.execute(f'SELECT * FROM "{table}" ORDER BY 1 LIMIT 500').fetchall()
    return rows_as_dicts(rows)


@app.post("/api/masters/{entity}")
def create_master(entity: str, payload: dict[str, Any]) -> dict[str, Any]:
    config = MASTER_CONFIG.get(entity)
    if not config:
        raise HTTPException(status_code=404, detail="Maestro no encontrado.")
    columns = config["columns"]
    missing = [column for column in columns if payload.get(column) in (None, "")]
    if missing:
        raise HTTPException(status_code=422, detail=f"Campos obligatorios: {', '.join(missing)}")
    _check_alias_target(entity, payload)
    for column in config.get("numeric", ()):
        try:
            payload[column] = int(payload[column])
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"{column} debe ser entero.") from exc
        if payload[column] <= 0:
            raise HTTPException(status_code=422, detail=f"{column} debe ser mayor que cero.")
    values = [payload[column] for column in columns]
    try:
        with connect() as connection:
            if entity == "basket-capacity":
                size = payload["size_label"]
                exists = connection.execute(
                    "SELECT 1 FROM bulb_size WHERE size_label = ?", (size,)
                ).fetchone()
                if not exists:
                    next_order = connection.execute(
                        "SELECT COALESCE(MAX(size_order), 0) + 1 FROM bulb_size"
                    ).fetchone()[0]
                    connection.execute(
                        "INSERT INTO bulb_size(size_label, size_order) VALUES (?, ?)",
                        (size, next_order),
                    )
            connection.execute(
                f'INSERT INTO "{config["table"]}" ({",".join(columns)}) '
                f'VALUES ({",".join("?" for _ in columns)})', values,
            )
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"No se pudo guardar: {exc}") from exc
    record_change("Maestros", f"Creado registro en {config['table']}")
    return payload


@app.put("/api/masters/{entity}")
def update_master(entity: str, payload: dict[str, Any]) -> dict[str, Any]:
    config = MASTER_CONFIG.get(entity)
    if not config:
        raise HTTPException(status_code=404, detail="Maestro no encontrado.")
    key_col = config["key"]
    key_fields = config.get("key_fields", (key_col,))
    key_values = [str(payload.get(field, "")) for field in key_fields]
    if any(not value for value in key_values):
        raise HTTPException(status_code=422, detail=f"Claves obligatorias: {', '.join(key_fields)}")
    _check_alias_target(entity, payload)
    columns = tuple(column for column in config["columns"] if column not in key_fields)
    if not columns:
        raise HTTPException(status_code=400, detail="Este catálogo no admite edición; elimine y cree el registro.")
    for column in columns:
        if payload.get(column) in (None, ""):
            raise HTTPException(status_code=422, detail=f"Campo obligatorio: {column}")
    for column in config.get("numeric", ()):
        try:
            payload[column] = int(payload[column])
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"{column} debe ser entero.") from exc
        if payload[column] <= 0:
            raise HTTPException(status_code=422, detail=f"{column} debe ser mayor que cero.")
    assignments = ", ".join(f'"{column}" = ?' for column in columns)
    where = " AND ".join(f'"{field}" = ?' for field in key_fields)
    with connect() as connection:
        cursor = connection.execute(
            f'UPDATE "{config["table"]}" SET {assignments} WHERE {where}',
            [payload[column] for column in columns] + key_values,
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Registro no encontrado.")
    record_change("Maestros", f"Actualizado registro en {config['table']}")
    return payload


@app.delete("/api/masters/{entity}")
def delete_master(entity: str, key: str) -> dict[str, bool]:
    config = MASTER_CONFIG.get(entity)
    if not config:
        raise HTTPException(status_code=404, detail="Maestro no encontrado.")
    key_fields = config.get("key_fields", (config["key"],))
    key_values = key.split("||") if len(key_fields) > 1 else [key]
    if len(key_values) != len(key_fields):
        raise HTTPException(status_code=400, detail="Clave de registro inválida.")
    where = " AND ".join(f'"{field}" = ?' for field in key_fields)
    with connect() as connection:
        try:
            cursor = connection.execute(
                f'DELETE FROM "{config["table"]}" WHERE {where}', key_values
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail="El registro está relacionado y no puede eliminarse.") from exc
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Registro no encontrado.")
    record_change("Maestros", f"Eliminado registro de {config['table']}")
    return {"deleted": True}


@app.get("/api/export/{entity}")
def export(entity: str, format: str = "xlsx") -> Response:
    if format not in ("xlsx", "csv"):
        raise HTTPException(status_code=400, detail="Formato permitido: xlsx o csv.")
    try:
        content, media_type = export_table(entity, format)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    extension = "xlsx" if format == "xlsx" else "csv"
    return Response(
        content=content, media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{entity}.{extension}"'},
    )


# --- Siembras (Persona B): monta el router de app/backend sin mover archivos -------------------
import sys  # noqa: E402

_SIEMBRAS_DIR = Path(__file__).resolve().parents[2] / "app" / "backend"
if str(_SIEMBRAS_DIR) not in sys.path:
    sys.path.insert(0, str(_SIEMBRAS_DIR))
try:
    from routers.siembras import router as siembras_router  # noqa: E402

    app.include_router(siembras_router)
except Exception as exc:  # noqa: BLE001 - un fallo aquí no debe tumbar el resto de la API
    import logging

    logging.getLogger("uvicorn.error").warning(
        "Módulo de siembras NO disponible (%s). Ejecute: pip install -r backend/requirements.txt", exc)

try:
    from routers.contenedores import router as contenedores_router  # noqa: E402

    app.include_router(contenedores_router)
except Exception as exc:  # noqa: BLE001
    import logging

    logging.getLogger("uvicorn.error").warning("Módulo de contenedores NO disponible (%s).", exc)
