from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .db import DB_PATH, ROOT
from .validators import EXPECTED_HEADERS, validate_workbook

SOURCE_FILES = tuple(EXPECTED_HEADERS)


def _json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return (value - datetime(1899, 12, 30)).total_seconds() / 86400
    if isinstance(value, date):
        return (datetime(value.year, value.month, value.day) - datetime(1899, 12, 30)).total_seconds() / 86400
    return value


def _extract_workbook(path: Path, output: Path) -> None:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    values = list(sheet.iter_rows(values_only=True))
    workbook.close()
    if not values:
        headers, records = [], []
    else:
        headers = [str(value).strip() if value is not None else "" for value in values[0]]
        records = []
        for row in values[1:]:
            material = [_json_value(item) for item in row]
            if any(item is not None and str(item).strip() for item in material):
                records.append(material)
    output.write_text(
        json.dumps({"headers": headers, "rows": records}, ensure_ascii=False),
        encoding="utf-8",
    )


def rebuild_database(replacements: dict[str, Path] | None = None) -> dict[str, Any]:
    replacements = replacements or {}
    source_dir = ROOT / "Insumos"
    import sqlite3
    previous_changes: list[tuple[str, str, str]] = []
    previous_aliases = None  # None = la BD anterior no tenia la tabla de equivalencias
    if DB_PATH.exists():
        old_connection = sqlite3.connect(DB_PATH)
        try:
            has_log = old_connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='app_change_log'"
            ).fetchone()
            if has_log:
                previous_changes = old_connection.execute(
                    "SELECT changed_at, category, description FROM app_change_log ORDER BY change_id"
                ).fetchall()
            has_alias = old_connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='variety_curve_alias'"
            ).fetchone()
            if has_alias:
                previous_aliases = old_connection.execute(
                    "SELECT flower_name, variety_name, curve_variety_name FROM variety_curve_alias"
                ).fetchall()
        finally:
            old_connection.close()
    missing = [name for name in SOURCE_FILES if name not in replacements and not (source_dir / name).exists()]
    if missing:
        raise ValueError(f"Faltan archivos fuente requeridos: {', '.join(missing)}")

    with tempfile.TemporaryDirectory(prefix="hackathon-load-") as temp_name:
        temp = Path(temp_name)
        staging = temp / "staging"
        build = temp / "output"
        staging.mkdir()
        build.mkdir()
        upload_dir = ROOT / "backend" / "uploads"
        for name in SOURCE_FILES:
            path = replacements.get(name)
            if path is None:
                uploaded = upload_dir / name
                path = uploaded if uploaded.exists() else source_dir / name
            validation = validate_workbook(path, name)
            if not validation["valid"]:
                raise ValueError(f"{name}: {'; '.join(validation['errors'])}")
            _extract_workbook(path, staging / f"{Path(name).stem}.json")

        loader = ROOT / "database" / "load_data.py"
        completed = subprocess.run(
            [sys.executable, str(loader), "--staging", str(staging), "--output", str(build)],
            cwd=ROOT, capture_output=True, text=True,
        )
        if completed.returncode:
            raise RuntimeError(completed.stderr or completed.stdout or "Falló la normalización.")

        new_db = build / "hackathon.db"
        connection = sqlite3.connect(new_db)
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS app_change_log (
                    change_id INTEGER PRIMARY KEY,
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL
                )"""
            )
            connection.executemany(
                "INSERT INTO app_change_log(changed_at, category, description) VALUES (?, ?, ?)",
                previous_changes,
            )
            if previous_aliases is not None:  # conservar lo que el usuario edito en Maestros
                connection.execute("DELETE FROM variety_curve_alias")
                connection.executemany(
                    "INSERT INTO variety_curve_alias(flower_name, variety_name, curve_variety_name) VALUES (?, ?, ?)",
                    previous_aliases,
                )
            connection.commit()
        finally:
            connection.close()
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        replacement_db = DB_PATH.with_suffix(".new.db")
        shutil.copy2(new_db, replacement_db)
        replacement_db.replace(DB_PATH)
        issue_file = build / "validation_issues.csv"
        issues = []
        if issue_file.exists():
            import csv
            with issue_file.open(encoding="utf-8-sig", newline="") as stream:
                issues = [row["issue"] for row in csv.DictReader(stream)]
        return {"database": str(DB_PATH), "issues": issues, "message": completed.stdout.strip()}
