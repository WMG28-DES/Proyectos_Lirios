"""Equivalencias de curva (Persona B).

La tabla `variety_curve_alias` vive en la base SQLite de la Persona A (se edita en Maestros > Equivalencias de curva).
Aquí solo se lee, de forma tolerante: si la base o la tabla no existen se usan las equivalencias por defecto.
"""
from __future__ import annotations

import difflib
import sqlite3
from pathlib import Path

from curves import norm

DB_PATH = Path(__file__).resolve().parents[2] / "database" / "output" / "hackathon.db"

# Mismas semillas que database/schema.sql: errores de escritura y variedades cuya curva está en otra flor.
DEFAULT_ALIASES: dict[tuple[str, str], str] = {
    ("LILY/LILIUM ORIENTAL", "KING SOLOMON"): "KING SALOMON",
    ("LILY/LILIUM ORIENTAL DB", "YOUNIGUE"): "YOUNIQUE",
    ("LILY/LILIUM ORIENTAL DB", "ROSELILY CECILIA"): "ROSELILIE CECILIA",
    ("LILY/LILIUM ORIENTAL", "LUCKY ANGEL"): "LUCKY ANGEL",
    ("LILY/LILIUM ORIENTAL", "LUCKY ONE"): "LUCKY ONE",
}


def load_aliases(db_path: Path | str | None = None) -> dict[tuple[str, str], str]:
    """{(flor, variedad): variedad cuya curva se usa}. La tabla, si existe, es la fuente de verdad (aunque esté vacía)."""
    path = Path(db_path) if db_path else DB_PATH
    if not path.exists():
        return dict(DEFAULT_ALIASES)
    try:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            has = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='variety_curve_alias'").fetchone()
            if not has:
                return dict(DEFAULT_ALIASES)
            rows = con.execute("SELECT flower_name, variety_name, curve_variety_name FROM variety_curve_alias").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return dict(DEFAULT_ALIASES)
    return {(norm(f), norm(v)): norm(c) for f, v, c in rows}


def suggest(variedad: str, conocidas, corte: float = 0.86) -> tuple[str, float] | None:
    """Variedad con curva más parecida por nombre (None si ninguna supera el umbral).

    El umbral separa erratas reales (KING SOLOMON/SALOMON 0.92, YOUNIGUE/YOUNIQUE 0.88) de variedades distintas con
    nombre parecido (ROSELILY ANGELA/MIKAELA 0.84): sugerir estas últimas llevaría a aprobar una equivalencia errónea.
    """
    v = norm(variedad)
    mejor: tuple[str, float] | None = None
    for c in conocidas:
        r = 1.0 if c == v else difflib.SequenceMatcher(None, v, c).ratio()
        if r >= corte and (mejor is None or r > mejor[1]):
            mejor = (c, r)
    return mejor
