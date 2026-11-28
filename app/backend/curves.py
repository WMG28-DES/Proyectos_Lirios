"""Resolución de curvas de cosecha con respaldos (Persona B).

Reglas aplicadas:
- R6: si no hay curva de la variedad para el periodo (tipo) de la semana de siembra -> curva ESTANDAR.
- R8: si la finca no tiene curva -> curva de la finca «General».
- Supuesto: si la variedad no tiene ninguna curva -> curva promedio ESTANDAR de la flor en «General».

Entradas (DataFrames con las columnas originales de los Excel de Insumos):
- curvas:     Finca, Producto, Variedad, Periodo, D. INIC., D. FIN, SPAN, % APROV, 1..30
- tipo_curva: Flor, Semana Siembra, Tipo, Crops
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

GENERAL = "GENERAL"
ESTANDAR = "ESTANDAR"
DAY_COLS = [str(i) for i in range(1, 31)]


def norm(text) -> str:
    """Mayúsculas, sin tildes ni espacios sobrantes."""
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return ""
    s = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(s.upper().split())


def norm_color(text) -> str:
    """Normaliza colores: 'Bicolor Pink - White' -> 'BICOLOR PINK-WHITE'."""
    s = norm(text)
    return "-".join(part.strip() for part in s.split("-"))


@dataclass
class Curve:
    d_inic: int
    pcts: np.ndarray          # 30 valores, fracción diaria (suma ~1)
    aprov: float              # tallos por bulbo
    label: str                # finca/variedad/periodo usada
    reglas: list[str] = field(default_factory=list)  # respaldos aplicados (R6, R8, SIN_CURVA)

    @property
    def lead_days(self) -> int:
        """Días desde la siembra hasta el primer día de cosecha (día 1 de la curva)."""
        return int(self.d_inic)


def family_key(variedad: str) -> str:
    """Prefijo que agrupa variedades hermanas: primeras 6 letras de la primera palabra."""
    first = norm(variedad).split(" ")[0] if norm(variedad) else ""
    return first[:6]


def _average_curve(g: pd.DataFrame, label: str) -> "Curve":
    pcts = g[DAY_COLS].mean().to_numpy(dtype=float)
    pcts = pcts / pcts.sum() if pcts.sum() > 0 else pcts
    return Curve(d_inic=int(round(g["D. INIC."].mean())), pcts=pcts, aprov=float(g["% APROV"].mean()), label=label)


class CurveBook:
    def __init__(self, curvas: pd.DataFrame, tipo_curva: pd.DataFrame | None, crop: int = 2026,
                 aliases: dict[tuple[str, str], str] | None = None):
        df = curvas.copy()
        df.columns = [str(c).strip() for c in df.columns]
        df["_finca"] = df["Finca"].map(norm)
        df["_flor"] = df["Producto"].map(norm)
        df["_var"] = df["Variedad"].map(norm)
        df["_per"] = df["Periodo"].map(norm)
        for c in DAY_COLS:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        df["D. INIC."] = pd.to_numeric(df["D. INIC."], errors="coerce")
        df["% APROV"] = pd.to_numeric(df["% APROV"], errors="coerce")

        self._by_key: dict[tuple[str, str, str], Curve] = {}
        for _, r in df.iterrows():
            key = (r["_finca"], r["_var"], r["_per"])
            if key in self._by_key or pd.isna(r["D. INIC."]):
                continue
            pcts = r[DAY_COLS].to_numpy(dtype=float)
            total = pcts.sum()
            if total > 0:
                pcts = pcts / total
            self._by_key[key] = Curve(
                d_inic=int(r["D. INIC."]),
                pcts=pcts,
                aprov=float(r["% APROV"]) if not pd.isna(r["% APROV"]) else 1.0,
                label=f'{r["Finca"]}/{r["Variedad"]}/{r["_per"]}',
            )
        self.fincas = set(df["_finca"])
        self.variedades = set(df["_var"])
        self._flor_var = set(zip(df["_flor"], df["_var"]))  # (flor, variedad) que tienen curva propia

        # Familias de variedades por prefijo del nombre (ROSELILY / ROSELILIE -> "ROSELI", LUCKY -> "LUCKY")
        est_all = df[df["_per"] == ESTANDAR].copy()
        est_all["_fam"] = est_all["_var"].map(family_key)
        self._fam_flor: dict[tuple[str, str], Curve] = {}
        self._fam_any: dict[str, Curve] = {}
        for (flor, fam), g in est_all.groupby(["_flor", "_fam"]):
            if g["_var"].nunique() >= 2:
                self._fam_flor[(flor, fam)] = _average_curve(g, f"FAMILIA {fam}* ({flor})")
        for fam, g in est_all.groupby("_fam"):
            if g["_var"].nunique() >= 2:
                self._fam_any[fam] = _average_curve(g, f"FAMILIA {fam}*")

        # Equivalencias explícitas (flor, variedad) -> variedad cuya curva se usa; se ignoran las que apuntan a una
        # variedad sin curva (el maestro ya lo valida, esto es solo una red de seguridad).
        self.aliases: dict[tuple[str, str], str] = {}
        self.aliases_ignoradas: list[tuple[str, str, str]] = []
        for (fl, va), target in (aliases or {}).items():
            fl, va, target = norm(fl), norm(va), norm(target)
            if target in self.variedades:
                self.aliases[(fl, va)] = target
            else:
                self.aliases_ignoradas.append((fl, va, target))

        # Curva promedio por flor (respaldo cuando la variedad no tiene curva)
        self._flor_avg: dict[str, Curve] = {}
        est = df[df["_per"] == ESTANDAR]
        gen = est[est["_finca"] == GENERAL]
        # General si existe para la flor; si no (Oriental no tiene General), todas las fincas
        base = pd.concat([gen, est[~est["_flor"].isin(set(gen["_flor"]))]])
        # misma variedad en cualquier finca (respaldo cuando la finca sí existe pero no tiene esa variedad)
        self._by_var: dict[tuple[str, str], Curve] = {}
        for key, c in self._by_key.items():
            self._by_var.setdefault((key[1], key[2]), c)
        for flor, g in base.groupby("_flor"):
            pcts = g[DAY_COLS].mean().to_numpy(dtype=float)
            pcts = pcts / pcts.sum() if pcts.sum() > 0 else pcts
            self._flor_avg[flor] = Curve(
                d_inic=int(round(g["D. INIC."].mean())),
                pcts=pcts,
                aprov=float(g["% APROV"].mean()),
                label=f"PROMEDIO {flor}/ESTANDAR",
            )

        # Tipo de curva por (flor, semana, crop)
        self._tipo: dict[tuple[str, int], str] = {}
        self.tipo_disponible = tipo_curva is not None and len(tipo_curva) > 0
        if self.tipo_disponible:
            t = tipo_curva.copy()
            t.columns = [str(c).strip() for c in t.columns]
            if "Crops" in t.columns:
                t = t[pd.to_numeric(t["Crops"], errors="coerce") == crop]
            for _, r in t.iterrows():
                try:
                    self._tipo[(norm(r["Flor"]), int(r["Semana Siembra"]))] = norm(r["Tipo"])
                except (TypeError, ValueError):
                    continue

    # ------------------------------------------------------------------
    def tipo_curva(self, flor: str, semana_siembra: int) -> tuple[str, bool]:
        """Devuelve (tipo, encontrado). Si no existe en la tabla -> ESTANDAR."""
        tipo = self._tipo.get((norm(flor), int(semana_siembra)))
        return (tipo, True) if tipo else (ESTANDAR, False)

    def _chain(self, f: str, v: str, tipo: str, tipo_ok: bool):
        """Cadena de búsqueda para una variedad con curva: finca (R6) -> General (R8) -> otra finca. Devuelve (curva, reglas)."""
        candidatos = []
        if f in self.fincas:
            candidatos += [((f, v, tipo), []), ((f, v, ESTANDAR), ["R6"])]
        # R8: finca sin curvas (o sin curva para la variedad) -> General
        candidatos += [((GENERAL, v, tipo), ["R8"]), ((GENERAL, v, ESTANDAR), ["R8", "R6"])]
        for key, extra in candidatos:
            c = self._by_key.get(key)
            if c is not None:
                if tipo == ESTANDAR and "R6" not in extra and not tipo_ok:
                    extra = extra + ["R6"]
                return c, extra
        # Supuesto: la variedad existe en otra finca (ej. KAVERI solo en Malajin)
        for per, extra in ((tipo, ["OTRA_FINCA"]), (ESTANDAR, ["OTRA_FINCA", "R6"])):
            c = self._by_var.get((v, per))
            if c is not None:
                return c, extra
        return None, []

    def alias_de(self, flor: str, variedad: str) -> str | None:
        """Variedad cuya curva se usa en lugar de la propia, solo si la variedad no tiene curva en esa flor."""
        fl, v = norm(flor), norm(variedad)
        if (fl, v) in self._flor_var:
            return None
        return self.aliases.get((fl, v))

    def resolve(self, finca: str, flor: str, variedad: str, semana_siembra: int) -> Curve:
        """Orden: curva propia -> equivalencia explícita -> misma variedad en otra flor/finca -> familia -> promedio de la flor."""
        tipo, tipo_ok = self.tipo_curva(flor, semana_siembra)
        f, v, fl = norm(finca), norm(variedad), norm(flor)
        reglas: list[str] = [] if tipo_ok else ["TIPO_NO_DEFINIDO"]

        target = self.alias_de(flor, variedad)
        if target:
            c, extra = self._chain(f, target, tipo, tipo_ok)
            if c is not None:
                return Curve(c.d_inic, c.pcts, c.aprov, c.label, reglas + extra + ["ALIAS"])

        c, extra = self._chain(f, v, tipo, tipo_ok)
        if c is not None:
            return Curve(c.d_inic, c.pcts, c.aprov, c.label, reglas + extra)

        fam = family_key(v)
        c = self._fam_flor.get((fl, fam)) or self._fam_any.get(fam)
        if c is not None:
            return Curve(c.d_inic, c.pcts, c.aprov, c.label, reglas + ["FAMILIA", "R6"])

        avg = self._flor_avg.get(fl)
        if avg is None:
            raise KeyError(f"No hay curva para {flor} / {variedad}")
        return Curve(avg.d_inic, avg.pcts, avg.aprov, avg.label, reglas + ["SIN_CURVA", "R6", "R8"])

    def variedad_tiene_curva(self, variedad: str) -> bool:
        return norm(variedad) in self.variedades

    def cobertura(self, flor: str, variedad: str) -> str:
        """Cómo se resuelve la curva de un par (flor, variedad): EXACTA, ALIAS, OTRA_FLOR, FAMILIA o PROMEDIO."""
        fl, v = norm(flor), norm(variedad)
        if (fl, v) in self._flor_var:
            return "EXACTA"
        if (fl, v) in self.aliases:
            return "ALIAS"
        if v in self.variedades:
            return "OTRA_FLOR"
        fam = family_key(v)
        if (fl, fam) in self._fam_flor or fam in self._fam_any:
            return "FAMILIA"
        return "PROMEDIO"
