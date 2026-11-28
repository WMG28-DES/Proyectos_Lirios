"""Motor de programación de siembras (Persona B).

Flujo (por flor + color, semana a semana del requerimiento):
1. Necesidad = requerido(W) - floración ya proyectada en W por siembras anteriores (o congeladas).
2. Se toma el lote de bulbos (variedad, proveedor, calibre) de MENOR calibre con saldo (R1).
3. Se recorre las fincas por `Orden` y se busca capacidad de camas en la semana de siembra (F3).
4. Fecha de siembra = lunes(W) - D.INIC de la curva, ajustada a día hábil (R7: nunca sábado/domingo).
   La curva depende de finca, variedad y tipo (Fresco/Adulto/Viejo) de la semana de siembra (R6, R8).
5. Bulbos = necesidad / (tallos por bulbo que caen en W); se proyecta la curva completa día a día,
   así lo que cae en semanas siguientes reduce su necesidad -> mínima diferencia vs requerimiento.

Empalme (F5): las siembras existentes con semana <= semana_corte se congelan; se descuentan sus bulbos,
camas y floración proyectada, y solo se planea el faltante con siembras posteriores al corte.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pandas as pd

from curves import CurveBook, norm, norm_color

EXCEL_EPOCH = date(1899, 12, 30)

# Equivalencias de color: "Grupo Color" de Asignacion bulbos (normalizado) -> "Color" de Requerimiento (normalizado).
# Definidas por el negocio; los colores que no están aquí se cruzan por nombre normalizado.
COLOR_ALIAS = {
    "BICOLOR ORANGE": "BICOLOR HOT PINK-ORANGE",
    "BICOLOR WHITE": "BICOLOR WHITE-BURGUNDY",
    "BICOLOR YELLOW": "BICOLOR YELLOW-BURGUNDY",
    "BICOLOR PINK": "BICOLOR PINK-BURGUNDY",
    "BICOLOR WHITE-PINK": "BICOLOR",
}


# ----------------------------------------------------------------------------- calendario
class Calendar:
    def __init__(self, calendario: pd.DataFrame):
        self.date_to_week: dict[date, int] = {}
        self.week_days: dict[int, list[date]] = defaultdict(list)
        for f, s in zip(calendario["Fecha"], calendario["semana"]):
            d = _to_date(f)
            if d is None or pd.isna(s):
                continue
            w = int(s)
            self.date_to_week[d] = w
            self.week_days[w].append(d)
        for w in self.week_days:
            self.week_days[w].sort()

    def week(self, d: date) -> int:
        w = self.date_to_week.get(d)
        if w is None:  # fuera del calendario: aproximación ISO
            y, n, _ = d.isocalendar()
            w = y * 100 + n
        return w

    def monday(self, week: int) -> date:
        days = self.week_days.get(int(week))
        if days:
            return days[0]
        y, n = divmod(int(week), 100)
        return date.fromisocalendar(y, n, 1)

    @staticmethod
    def to_workday(d: date) -> date:
        """R7: si cae sábado o domingo se adelanta al viernes anterior."""
        if d.weekday() == 5:
            return d - timedelta(days=1)
        if d.weekday() == 6:
            return d - timedelta(days=2)
        return d


def _to_date(v) -> date | None:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, pd.Timestamp):
        return v.date()
    try:
        return EXCEL_EPOCH + timedelta(days=int(float(v)))
    except (TypeError, ValueError):
        return None


def _floor2(x: float) -> float:
    """Camas con 2 decimales redondeadas hacia abajo, para que la suma nunca supere el tope disponible."""
    return math.floor(x * 100 + 1e-9) / 100


def calibre_key(cal: str) -> tuple[int, int]:
    """'10-12' -> (10, 12); se usa para ordenar del más pequeño al más grande."""
    try:
        a, b = str(cal).split("-")
        return int(a), int(b)
    except ValueError:
        return (999, 999)


# ----------------------------------------------------------------------------- estructuras
@dataclass
class Lot:
    lirio: str
    grupo_color: str
    variedad: str
    proveedor: str
    calibre: str
    crop: int
    saldo: float

    @property
    def key(self):
        return (norm(self.lirio), norm(self.variedad), norm(self.proveedor), self.calibre)


@dataclass
class PlanResult:
    siembras: pd.DataFrame
    floracion: pd.DataFrame
    alerts: list[dict]
    resumen: dict


SIEMBRA_COLS = ["id", "LIRIO", "Fecha Siembra", "Semana Siembra", "Grupo Color", "VARIEDAD", "PROVEEDOR",
                "CALIBRES", "Crops", "Asignacion Bulbos", "Finca", "Camas", "Tipo Curva", "Curva Usada",
                "Semana Objetivo", "Tallos Proyectados", "Congelada"]


# ----------------------------------------------------------------------------- motor
class PlantingPlanner:
    def __init__(self, inputs: dict[str, pd.DataFrame], crop: int = 2026):
        self.inputs = inputs
        self.alerts: list[dict] = []
        self.cal = Calendar(inputs["calendario"])
        self.curves = CurveBook(inputs["curvas"], inputs.get("tipo_curva"), crop=crop, aliases=inputs.get("variety_alias"))
        if not self.curves.tipo_disponible:
            self._alert("alerta", "tipo_curva", "Falta la tabla Tipo de curva x semana de siembra",
                        "Todas las siembras usan la curva ESTANDAR (R6).")

        # bulbos por cama
        self.bxc = {norm(r["Flor"]): float(r["Bulbos x cama"]) for _, r in inputs["bulbos_cama"].iterrows()}

        # orden de fincas por flor
        of = inputs["orden_fincas"].dropna(subset=["Flor", "Finca"]).copy()
        of["Orden"] = pd.to_numeric(of["Orden"], errors="coerce").fillna(99)
        self.fincas_flor: dict[str, list[str]] = {}
        for flor, g in of.sort_values("Orden").groupby(of["Flor"].map(norm)):
            self.fincas_flor[flor] = list(dict.fromkeys(str(x).strip() for x in g["Finca"]))

        # capacidad de camas (flor, finca, semana)
        self.camas: dict[tuple[str, str, int], float] = defaultdict(float)
        for _, r in inputs["disponibilidad"].iterrows():
            if pd.isna(r["Semana Siembra"]):
                continue
            self.camas[(norm(r["Flor"]), norm(r["Finca"]), int(r["Semana Siembra"]))] += float(r["Camas"] or 0)

        # lotes de bulbos por (flor, color) ordenados de menor a mayor calibre (R1)
        self.lots: dict[tuple[str, str], list[Lot]] = defaultdict(list)
        for _, r in inputs["asignacion"].iterrows():
            bulbos = pd.to_numeric(r["Asignacion Bulbos"], errors="coerce")
            if pd.isna(bulbos) or bulbos <= 0:
                continue
            lot = Lot(str(r["LIRIO"]).strip(), str(r["Grupo Color"]).strip(), str(r["VARIEDAD"]).strip(),
                      str(r["PROVEEDOR"]).strip(), str(r["CALIBRES"]).strip(),
                      int(pd.to_numeric(r.get("Crops", crop), errors="coerce") or crop), float(bulbos))
            color = norm_color(lot.grupo_color)
            self.lots[(norm(lot.lirio), COLOR_ALIAS.get(color, color))].append(lot)
        for lst in self.lots.values():
            lst.sort(key=lambda l: (calibre_key(l.calibre), l.proveedor, l.variedad))

        # requerimiento (flor, color) -> {semana: tallos}
        req = inputs["requerimiento"].copy()
        req["_flor"] = req["Flor"].map(norm)
        req["_color"] = req["Color"].map(norm_color)
        req["_w"] = pd.to_numeric(req["Day Week"], errors="coerce").astype("Int64")
        req["_r"] = pd.to_numeric(req["Requerimiento"], errors="coerce").fillna(0)
        self.demand: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
        self.flor_label: dict[str, str] = {}
        self.color_label: dict[tuple[str, str], str] = {}
        for (f, c, w), g in req.dropna(subset=["_w"]).groupby(["_flor", "_color", "_w"]):
            self.demand[(f, c)][int(w)] = float(g["_r"].sum())
        for _, r in req.iterrows():
            self.flor_label[r["_flor"]] = str(r["Flor"]).strip()
            self.color_label[(r["_flor"], r["_color"])] = str(r["Color"]).strip()

        self._validate()

    # ------------------------------------------------------------------ alertas
    def _alert(self, nivel, insumo, mensaje, detalle=""):
        self.alerts.append({"nivel": nivel, "insumo": insumo, "mensaje": mensaje, "detalle": detalle})

    def _validate(self):
        for flor in {f for f, _ in self.demand}:
            if flor not in self.bxc:
                self._alert("error", "bulbos_cama", f"Falta Bulbos x cama para {flor}")
            if flor not in self.fincas_flor:
                self._alert("error", "orden_fincas", f"Falta Orden de fincas para {flor}")
            for finca in self.fincas_flor.get(flor, []):
                if not any(k[0] == flor and k[1] == norm(finca) for k in self.camas):
                    self._alert("alerta", "disponibilidad", f"Sin camas registradas para {flor} en {finca}")
        sin_oferta = sorted(self.color_label[k] + f" ({k[0]})" for k in self.demand if k not in self.lots)
        if sin_oferta:
            self._alert("alerta", "asignacion", "Colores con requerimiento pero sin bulbos asignados",
                        "; ".join(sin_oferta))
        pares: dict[tuple[str, str], float] = defaultdict(float)
        for lst in self.lots.values():
            for l in lst:
                pares[(l.lirio, l.variedad)] += l.saldo
        por_tipo: dict[str, list[str]] = defaultdict(list)
        for (flor, var), bulbos in pares.items():
            if bulbos > 0:
                por_tipo[self.curves.cobertura(flor, var)].append(var)
        if por_tipo["ALIAS"]:
            self._alert("info", "curvas", f"{len(por_tipo['ALIAS'])} variedades usan la curva de una variedad equivalente",
                        ", ".join(sorted(set(por_tipo["ALIAS"]))))
        sin = sorted(set(por_tipo["FAMILIA"] + por_tipo["PROMEDIO"] + por_tipo["OTRA_FLOR"]))
        if sin:
            self._alert("alerta", "curvas",
                        f"{len(sin)} variedades sin curva ni equivalencia: se usa la curva promedio de su familia o de la flor",
                        ", ".join(sin))
        for fl, va, tg in self.curves.aliases_ignoradas:
            self._alert("alerta", "curvas", f"Equivalencia ignorada: {va} apunta a {tg}, que no tiene curva", fl)

    # ------------------------------------------------------------------ curva + fecha
    def _schedule(self, finca: str, flor: str, variedad: str, target_week: int):
        """Calcula fecha de siembra para que la cosecha empiece el lunes de target_week."""
        monday = self.cal.monday(target_week)
        curve = self.curves.resolve(finca, flor, variedad, target_week)  # estimación inicial
        for _ in range(2):  # el tipo de curva depende de la semana de siembra
            plant = Calendar.to_workday(monday - timedelta(days=curve.lead_days))
            week = self.cal.week(plant)
            curve = self.curves.resolve(finca, flor, variedad, week)
        plant = Calendar.to_workday(monday - timedelta(days=curve.lead_days))
        return plant, self.cal.week(plant), curve

    def _candidates(self, finca: str, flor: str, variedad: str, target_week: int):
        """Fechas hábiles candidatas alrededor de lunes(W) - D.INIC (de -6 a +2 días)."""
        base, _, _ = self._schedule(finca, flor, variedad, target_week)
        out, seen = [], set()
        for off in range(-6, 3):
            d = base + timedelta(days=off)
            if d.weekday() >= 5 or d in seen:  # R7
                continue
            seen.add(d)
            week = self.cal.week(d)
            curve = self.curves.resolve(finca, flor, variedad, week)
            out.append((d, week, curve))
        return out

    def _projection(self, plant: date, curve) -> dict[int, float]:
        """Tallos por bulbo sembrado, repartidos por semana de cosecha."""
        out: dict[int, float] = defaultdict(float)
        start = plant + timedelta(days=curve.lead_days)
        for i, p in enumerate(curve.pcts):
            if p > 0:
                out[self.cal.week(start + timedelta(days=i))] += p * curve.aprov
        return out

    # ------------------------------------------------------------------ plan
    def run(self, existing: pd.DataFrame | None = None, semana_corte: int | None = None) -> PlanResult:
        rows: list[dict] = []
        projected: dict[tuple[str, str], dict[int, float]] = defaultdict(lambda: defaultdict(float))
        deficits: list[str] = []

        # ---- empalme: congelar siembras existentes hasta la semana de corte
        if existing is not None and len(existing) and semana_corte:
            frozen = existing[pd.to_numeric(existing["Semana Siembra"]) <= int(semana_corte)]
            lot_index = {l.key: l for lst in self.lots.values() for l in lst}
            for _, s in frozen.iterrows():
                flor, color = norm(s["LIRIO"]), norm_color(s["Grupo Color"])
                bulbos = float(s["Asignacion Bulbos"])
                key = (flor, norm(s["VARIEDAD"]), norm(s["PROVEEDOR"]), str(s["CALIBRES"]).strip())
                if key in lot_index:
                    lot_index[key].saldo -= bulbos
                self.camas[(flor, norm(s["Finca"]), int(s["Semana Siembra"]))] -= float(s["Camas"])
                plant = _to_date(pd.Timestamp(s["Fecha Siembra"]))
                curve = self.curves.resolve(s["Finca"], flor, s["VARIEDAD"], int(s["Semana Siembra"]))
                for w, t in self._projection(plant, curve).items():
                    projected[(flor, color)][w] += t * bulbos
                row = {c: s.get(c) for c in SIEMBRA_COLS}
                row["Congelada"] = True
                rows.append(row)

        # ---- programación nueva: rellenar, recortar sobrantes y volver a rellenar (3 pasadas)
        keys = [k for k in sorted(self.demand)
                if self.lots.get(k) and self.fincas_flor.get(k[0]) and self.bxc.get(k[0])]
        for _ in range(3):
            deficits = []
            for key in keys:
                deficits += self._fill(key, rows, projected, semana_corte)
            if not any(self._trim(key, rows, projected) for key in keys):
                break
        deficits = []
        for key in keys:
            deficits += self._fill(key, rows, projected, semana_corte)

        if deficits:
            self._alert("alerta", "programacion", f"{len(deficits)} semanas no se pudieron cubrir completas",
                        "; ".join(deficits[:50]) + (" ..." if len(deficits) > 50 else ""))

        siembras = pd.DataFrame(rows, columns=SIEMBRA_COLS)
        siembras = siembras.sort_values(["Fecha Siembra", "LIRIO", "Finca", "CALIBRES"]).reset_index(drop=True)
        siembras["id"] = range(1, len(siembras) + 1)

        floracion = self._floracion(projected)
        req_total = floracion["Requerido"].sum()
        abs_diff = floracion["Diferencia"].abs().sum()
        resumen = {
            "cumplimiento_pct": round(100 * max(0.0, 1 - abs_diff / req_total), 2) if req_total else 0.0,
            "requerido": round(req_total),
            "proyectado": round(floracion["Proyectado"].sum()),
            "total_siembras": int(len(siembras)),
            "bulbos_programados": int(siembras["Asignacion Bulbos"].sum()) if len(siembras) else 0,
            "semana_corte": semana_corte,
        }
        return PlanResult(siembras, floracion, self.alerts, resumen)

    # ------------------------------------------------------------------ relleno de faltantes
    def _fill(self, key, rows, projected, semana_corte) -> list[str]:
        """Siembra en cada semana donde la floración proyectada queda por debajo del requerimiento."""
        flor, color = key
        dem, lots, fincas, bxc = self.demand[key], self.lots[key], self.fincas_flor[flor], self.bxc[flor]
        P = projected[key]
        deficits: list[str] = []
        for W in sorted(dem):
            D = dem[W]
            tol = max(50.0, 0.005 * D)
            guard = 0
            while D - P[W] > tol and guard < 200:
                guard += 1
                lot = next((l for l in lots if l.saldo >= 1), None)
                if lot is None:
                    deficits.append(f"{self.color_label[key]} ({flor}) sem {W}: sin bulbos")
                    break
                placed = False
                for finca in fincas:
                    best = None
                    need = D - P[W]
                    for plant, pweek, curve in self._candidates(finca, flor, lot.variedad, W):
                        if semana_corte and pweek <= int(semana_corte):
                            continue
                        cap_key = (flor, norm(finca), pweek)
                        cap = self.camas.get(cap_key, 0.0)
                        if cap <= 0.01:
                            continue
                        proj = self._projection(plant, curve)
                        per_bulb_W = proj.get(W, 0.0)
                        if per_bulb_W <= 0:
                            continue
                        b = int(math.floor(min(math.ceil(need / per_bulb_W), cap * bxc, lot.saldo)))
                        if b < 1:
                            continue
                        delta = 0.0
                        for w, t in proj.items():
                            gap = dem.get(w, 0.0) - P[w]
                            delta += abs(gap - t * b) - abs(gap)
                        score = delta / (t_total if (t_total := sum(proj.values()) * b) else 1)
                        if best is None or score < best[0]:
                            best = (score, plant, pweek, curve, cap_key, cap, proj, b)
                    if best is None:
                        continue
                    _, plant, pweek, curve, cap_key, cap, proj, bulbos = best
                    camas = bulbos / bxc
                    self.camas[cap_key] = cap - camas
                    lot.saldo -= bulbos
                    tallos = 0.0
                    for w, t in proj.items():
                        P[w] += t * bulbos
                        tallos += t * bulbos
                    reglas = [r for r in curve.reglas if r in ("R6", "R8", "ALIAS", "FAMILIA", "OTRA_FINCA", "SIN_CURVA")]
                    tipo, _ = self.curves.tipo_curva(flor, pweek)
                    rows.append({
                        "LIRIO": lot.lirio, "Fecha Siembra": plant.isoformat(), "Semana Siembra": pweek,
                        "Grupo Color": lot.grupo_color, "VARIEDAD": lot.variedad, "PROVEEDOR": lot.proveedor,
                        "CALIBRES": lot.calibre, "Crops": lot.crop, "Asignacion Bulbos": bulbos,
                        "Finca": finca, "Camas": _floor2(camas), "Tipo Curva": tipo,
                        "Curva Usada": curve.label + (f" ({','.join(reglas)})" if reglas else ""),
                        "Semana Objetivo": W, "Tallos Proyectados": round(tallos), "Congelada": False,
                        "_key": key, "_proj": proj, "_lot": lot, "_cap": cap_key,
                    })
                    placed = True
                    break
                if not placed:
                    deficits.append(f"{self.color_label[key]} ({flor}) sem {W}: sin camas disponibles")
                    break
        return deficits

    def _trim(self, key, rows, projected) -> bool:
        """Quita bulbos de siembras que producen sobrante, liberando bulbos y camas para semanas con faltante."""
        flor = key[0]
        dem, bxc, P = self.demand[key], self.bxc[flor], projected[key]
        changed = False
        for row in rows:
            if row.get("_key") != key or row["Asignacion Bulbos"] < 1:
                continue
            proj, b = row["_proj"], row["Asignacion Bulbos"]
            best_x, best_gain = 0, 1.0  # mejora mínima en tallos de error absoluto
            for frac in (1.0, 0.75, 0.5, 0.25, 0.1):
                x = int(b * frac)
                if x < 1:
                    continue
                gain = sum(abs(P[w] - dem.get(w, 0.0)) - abs(P[w] - t * x - dem.get(w, 0.0)) for w, t in proj.items())
                if gain > best_gain:
                    best_x, best_gain = x, gain
            if best_x:
                for w, t in proj.items():
                    P[w] -= t * best_x
                row["Asignacion Bulbos"] = b - best_x
                row["Camas"] = _floor2((b - best_x) / bxc)
                row["Tallos Proyectados"] = round(sum(proj.values()) * (b - best_x))
                row["_lot"].saldo += best_x
                self.camas[row["_cap"]] += best_x / bxc
                changed = True
        rows[:] = [r for r in rows if r.get("_key") != key or r["Asignacion Bulbos"] >= 1]
        return changed

    def _floracion(self, projected) -> pd.DataFrame:
        out = []
        for (flor, color), dem in self.demand.items():
            P = projected.get((flor, color), {})
            for w, req in sorted(dem.items()):
                proy = float(P.get(w, 0.0))
                out.append({"Flor": self.flor_label.get(flor, flor), "Color": self.color_label[(flor, color)],
                            "Semana": w, "Requerido": round(req, 2), "Proyectado": round(proy, 2),
                            "Diferencia": round(proy - req, 2)})
        return pd.DataFrame(out, columns=["Flor", "Color", "Semana", "Requerido", "Proyectado", "Diferencia"])


def run_plan(inputs: dict[str, pd.DataFrame], existing: pd.DataFrame | None = None,
             semana_corte: int | None = None) -> PlanResult:
    return PlantingPlanner(inputs).run(existing=existing, semana_corte=semana_corte)
