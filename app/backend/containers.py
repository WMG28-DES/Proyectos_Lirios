"""Motor de programación y seguimiento de contenedores (Persona C).

Reglas aplicadas aquí:
- R1: calibres más pequeños llegan primero (orden por número inicial del calibre).
- R2: El Recuerdo / Los Papiros → finca_llegada El Recuerdo; Malajin → Malajin.
- R3: máximo 1.050 canastillas por contenedor.
- R4: cada proveedor dentro de un contenedor ≥ 250 canastillas (ideal > 300).
- R5: 0 ≤ (semana_siembra − semana_llegada) ≤ 7 usando el Calendario AAAASS.

Persistencia local (JSON) mientras Persona A no entrega db.py — F4/F10.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import pandas as pd

from planting import calibre_key

MAX_CANASTILLAS = 1050
MIN_PROVEEDOR = 250
IDEAL_PROVEEDOR = 300
MAX_VIDA_SEMANAS = 7

# Calibres presentes en Asignación pero no en Parámetro de canastillas
DEFAULT_BULBOS_X_CANASTILLA = {
    "17-19": 175,
    "19-21": 150,
}

DATA_DIR = Path(__file__).resolve().parent / "data"
REALES_PATH = DATA_DIR / "contenedores_reales.json"
PLAN_PATH = DATA_DIR / "contenedores_plan.json"

LINEA_COLS = [
    "LIRIO", "Semana Siembra", "Grupo Color", "VARIEDAD", "PROVEEDOR", "CALIBRES",
    "Crops", "Asignacion Bulbos", "Numero de contenedor", "Semana Llegada",
    "Finca llegada", "Canastillas",
]


# --------------------------------------------------------------------------- utilidades
def _norm_finca(finca: str) -> str:
    return " ".join(str(finca or "").strip().upper().split())


def finca_llegada(finca: str) -> str:
    """R2: destino de llegada del contenedor según finca de siembra."""
    n = _norm_finca(finca)
    if n in ("EL RECUERDO", "LOS PAPIROS"):
        return "El Recuerdo"
    if n == "MALAJIN":
        return "Malajin"
    return str(finca).strip()


def _week_index(calendario: pd.DataFrame) -> tuple[list[int], dict[int, int]]:
    weeks = sorted(int(w) for w in calendario["semana"].dropna().astype(int).unique())
    return weeks, {w: i for i, w in enumerate(weeks)}


def _week_diff(semana_siembra: int, semana_llegada: int, w2i: dict[int, int]) -> int | None:
    if semana_siembra not in w2i or semana_llegada not in w2i:
        # fallback aritmético AAAASS (válido dentro del mismo año)
        return int(semana_siembra) - int(semana_llegada)
    return w2i[int(semana_siembra)] - w2i[int(semana_llegada)]


def _bulbos_x_canastilla(calibre: str, param: dict[str, float]) -> float:
    cal = str(calibre).strip()
    if cal in param and param[cal] > 0:
        return float(param[cal])
    if cal in DEFAULT_BULBOS_X_CANASTILLA:
        return float(DEFAULT_BULBOS_X_CANASTILLA[cal])
    # aproximación por calibre cercano
    key = calibre_key(cal)[0]
    best, best_d = 200.0, 999
    for c, v in param.items():
        d = abs(calibre_key(c)[0] - key)
        if d < best_d:
            best, best_d = float(v), d
    return best


def _ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _save_json(path: Path, payload) -> None:
    _ensure_data_dir()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _records(df: pd.DataFrame | None) -> list[dict]:
    if df is None or not len(df):
        return []
    out = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    for r in out:
        for k, v in list(r.items()):
            if hasattr(v, "item"):
                v = v.item()
            if isinstance(v, float) and math.isnan(v):
                v = None
            r[k] = v
    return out


# --------------------------------------------------------------------------- programación
def _build_demand(siembras: pd.DataFrame, canastillas_df: pd.DataFrame) -> list[dict]:
    param = {
        str(r["CALIBRES"]).strip(): float(r["Bulbos x Canastilla"])
        for _, r in canastillas_df.iterrows()
        if pd.notna(r.get("CALIBRES")) and pd.notna(r.get("Bulbos x Canastilla"))
    }
    rows: list[dict] = []
    for _, s in siembras.iterrows():
        bulbos = int(pd.to_numeric(s["Asignacion Bulbos"], errors="coerce") or 0)
        if bulbos <= 0:
            continue
        cal = str(s["CALIBRES"]).strip()
        bx = _bulbos_x_canastilla(cal, param)
        cans = int(math.ceil(bulbos / bx))
        rows.append({
            "LIRIO": str(s["LIRIO"]).strip(),
            "Semana Siembra": int(s["Semana Siembra"]),
            "Grupo Color": str(s["Grupo Color"]).strip(),
            "VARIEDAD": str(s["VARIEDAD"]).strip(),
            "PROVEEDOR": str(s["PROVEEDOR"]).strip(),
            "CALIBRES": cal,
            "Crops": int(pd.to_numeric(s.get("Crops", 2026), errors="coerce") or 2026),
            "Asignacion Bulbos": bulbos,
            "Canastillas": cans,
            "Finca siembra": str(s["Finca"]).strip(),
            "Finca llegada": finca_llegada(s["Finca"]),
            "_calibre_key": calibre_key(cal),
            "_bx": bx,
        })
    return rows


def _plant_index(plant: int, weeks: list[int], w2i: dict[int, int]) -> int:
    if plant in w2i:
        return w2i[plant]
    nearest = min(weeks, key=lambda w: abs(w - plant))
    return w2i[nearest]


def _split_row(row: dict, take_cans: int) -> tuple[dict, dict | None]:
    """Parte una línea en (tomado, resto) por canastillas, prorrateando bulbos."""
    total = int(row["Canastillas"])
    if take_cans >= total:
        return dict(row), None
    ratio = take_cans / total
    take = dict(row)
    take["Canastillas"] = take_cans
    take["Asignacion Bulbos"] = max(1, int(round(row["Asignacion Bulbos"] * ratio)))
    left = dict(row)
    left["Canastillas"] = total - take_cans
    left["Asignacion Bulbos"] = max(0, row["Asignacion Bulbos"] - take["Asignacion Bulbos"])
    return take, left


def _window_for_rows(rows: list[dict], weeks: list[int], w2i: dict[int, int]) -> tuple[int, int]:
    lo, hi = 0, 10**9
    for r in rows:
        pi = _plant_index(int(r["Semana Siembra"]), weeks, w2i)
        lo = max(lo, max(0, pi - MAX_VIDA_SEMANAS))
        hi = min(hi, pi)
    return lo, hi


def _assign_and_pack(demand: list[dict], weeks: list[int], w2i: dict[int, int]) -> list[dict]:
    """Asigna llegada (R1/R5) y empaca contenedores (R3/R4).

    1. Por (destino, proveedor) acumula lotes con intersección R5 válida y ≥250 canastillas.
    2. Los restos <250 se fusionan al lote previo del mismo proveedor si la ventana lo permite.
    3. Trocea a ≤1.050 y combina proveedores en el mismo slot.
    4. Reasigna Semana Llegada globalmente por destino para cumplir R1 (menor calibre primero).
    """
    by_dest_prov: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in demand:
        by_dest_prov[(r["Finca llegada"], r["PROVEEDOR"])].append(r)

    lotes: list[dict] = []

    for (dest, prov), items in sorted(by_dest_prov.items()):
        items.sort(key=lambda r: (r["Semana Siembra"], r["_calibre_key"], r["VARIEDAD"]))
        prov_lotes: list[dict] = []
        n = len(items)
        used = [False] * n

        def make_lote(rows: list[dict]) -> dict | None:
            if not rows:
                return None
            lo, hi = _window_for_rows(rows, weeks, w2i)
            if lo > hi:
                hi = lo
            return {
                "dest": dest, "prov": prov, "rows": rows,
                "cans": sum(x["Canastillas"] for x in rows),
                "lo": lo, "hi": hi,
                "calibre_min": min(x["_calibre_key"] for x in rows),
            }

        def best_group(start: int) -> tuple[int, int] | None:
            """Devuelve (end_exclusive, cans) del mejor grupo ≥250 con ventana R5 válida."""
            best = None
            for s in range(start, n):
                if used[s]:
                    continue
                rows: list[dict] = []
                for e in range(s, n):
                    if used[e]:
                        if rows:
                            break
                        continue
                    trial = rows + [items[e]]
                    lo, hi = _window_for_rows(trial, weeks, w2i)
                    if lo > hi:
                        break
                    rows = trial
                    cans = sum(x["Canastillas"] for x in rows)
                    if cans >= MIN_PROVEEDOR:
                        # maximizar tamaño hasta MAX_CANASTILLAS (un lote puede trocearse luego)
                        score = min(cans, MAX_CANASTILLAS * 5)
                        if best is None or score > best[0] or (score == best[0] and s < best[1]):
                            best = (score, s, e + 1, cans)
                        if cans >= MAX_CANASTILLAS:
                            break
                if best and best[1] == s and best[0] >= MIN_PROVEEDOR:
                    break  # el primer arranque viable suele ser el más temprano
            if not best:
                return None
            return best[1], best[2]

        cursor = 0
        while cursor < n:
            while cursor < n and used[cursor]:
                cursor += 1
            if cursor >= n:
                break
            span = best_group(cursor)
            if span is None:
                # no hay forma de armar ≥250: emitir el resto viable por ventana
                rows = []
                for e in range(cursor, n):
                    if used[e]:
                        continue
                    trial = rows + [items[e]]
                    lo, hi = _window_for_rows(trial, weeks, w2i)
                    if rows and lo > hi:
                        break
                    if lo > hi and not rows:
                        rows = [items[e]]
                        used[e] = True
                        break
                    rows = trial
                    used[e] = True
                lote = make_lote(rows)
                if lote:
                    prov_lotes.append(lote)
                cursor += 1
                continue
            s, e = span
            # emitir ítems previos no usados como resto (si los hay)
            prev_rows = [items[i] for i in range(cursor, s) if not used[i]]
            if prev_rows:
                # intentar pegarlos al grupo si la ventana aguanta
                group_rows = [items[i] for i in range(s, e)]
                trial = prev_rows + group_rows
                lo, hi = _window_for_rows(trial, weeks, w2i)
                if lo <= hi:
                    for i in range(cursor, e):
                        used[i] = True
                    lote = make_lote(trial)
                    if lote:
                        prov_lotes.append(lote)
                    cursor = e
                    continue
                lote = make_lote(prev_rows)
                if lote:
                    prov_lotes.append(lote)
                for i in range(cursor, s):
                    used[i] = True
            group_rows = [items[i] for i in range(s, e)]
            for i in range(s, e):
                used[i] = True
            # extender grupo mientras quepa en ventana y no dispare demasiado
            cans = sum(x["Canastillas"] for x in group_rows)
            ext = e
            while ext < n and cans < MAX_CANASTILLAS * 2:
                if used[ext]:
                    ext += 1
                    continue
                trial = group_rows + [items[ext]]
                lo, hi = _window_for_rows(trial, weeks, w2i)
                if lo > hi:
                    break
                group_rows = trial
                used[ext] = True
                cans = sum(x["Canastillas"] for x in group_rows)
                ext += 1
            lote = make_lote(group_rows)
            if lote:
                prov_lotes.append(lote)
            cursor = max(ext, e)

        # Absorber lotes pequeños línea a línea en lotes ≥250 del mismo proveedor
        big = [L for L in prov_lotes if L["cans"] >= MIN_PROVEEDOR]
        small = [L for L in prov_lotes if L["cans"] < MIN_PROVEEDOR]
        leftover_small: list[dict] = []
        for sm in small:
            pending = list(sm["rows"])
            still: list[dict] = []
            for row in pending:
                placed = False
                r_lo = max(0, _plant_index(int(row["Semana Siembra"]), weeks, w2i) - MAX_VIDA_SEMANAS)
                r_hi = _plant_index(int(row["Semana Siembra"]), weeks, w2i)
                for bg in big:
                    # ¿existe intersección con el lote grande?
                    lo, hi = max(bg["lo"], r_lo), min(bg["hi"], r_hi)
                    if lo > hi:
                        continue
                    if bg["cans"] + row["Canastillas"] > MAX_CANASTILLAS * 3:
                        continue
                    bg["rows"].append(row)
                    bg["cans"] += row["Canastillas"]
                    bg["lo"], bg["hi"] = _window_for_rows(bg["rows"], weeks, w2i)
                    if bg["lo"] > bg["hi"]:
                        bg["hi"] = bg["lo"]
                    bg["calibre_min"] = min(bg["calibre_min"], row["_calibre_key"])
                    placed = True
                    break
                if not placed:
                    still.append(row)
            if still:
                lote = make_lote(still)
                if lote:
                    leftover_small.append(lote)
        prov_lotes = big + leftover_small
        lotes.extend(prov_lotes)

    # Trocear a chunks ≤1050; rebalancear restos para no dejar <250 si el lote alcanza
    chunks: list[dict] = []
    for lote in lotes:
        remaining_rows = [dict(x) for x in lote["rows"]]
        local: list[dict] = []
        while remaining_rows:
            take_rows: list[dict] = []
            take_cans = 0
            while remaining_rows and take_cans < MAX_CANASTILLAS:
                row = remaining_rows[0]
                room = MAX_CANASTILLAS - take_cans
                if row["Canastillas"] <= room:
                    take_rows.append(remaining_rows.pop(0))
                    take_cans += row["Canastillas"]
                else:
                    taken, left = _split_row(row, room)
                    take_rows.append(taken)
                    take_cans += taken["Canastillas"]
                    remaining_rows[0] = left
            lo, hi = _window_for_rows(take_rows, weeks, w2i)
            if lo > hi:
                hi = lo
            local.append({
                "dest": lote["dest"], "prov": lote["prov"], "rows": take_rows,
                "cans": take_cans, "lo": lo, "hi": hi,
                "calibre_min": min(x["_calibre_key"] for x in take_rows),
            })
        # Si el último trozo queda bajo el mínimo y el anterior puede ceder, rebalancear
        if len(local) >= 2 and local[-1]["cans"] < MIN_PROVEEDOR:
            need = MIN_PROVEEDOR - local[-1]["cans"]
            prev = local[-2]
            if prev["cans"] - need >= MIN_PROVEEDOR:
                moved_rows: list[dict] = []
                moved_cans = 0
                while prev["rows"] and moved_cans < need:
                    row = prev["rows"][-1]
                    room = need - moved_cans
                    if row["Canastillas"] <= room:
                        moved = prev["rows"].pop()
                        moved_rows.insert(0, moved)
                        moved_cans += moved["Canastillas"]
                    else:
                        take_part, left_part = _split_row(row, room)
                        prev["rows"][-1] = left_part  # type: ignore[assignment]
                        moved_rows.insert(0, take_part)
                        moved_cans += room
                        break
                local[-1]["rows"] = moved_rows + local[-1]["rows"]
                local[-1]["cans"] += moved_cans
                prev["cans"] -= moved_cans
                for block in (prev, local[-1]):
                    block["lo"], block["hi"] = _window_for_rows(block["rows"], weeks, w2i)
                    if block["lo"] > block["hi"]:
                        block["hi"] = block["lo"]
                    block["calibre_min"] = min(x["_calibre_key"] for x in block["rows"])
            else:
                # fusionar último en el anterior aunque se acerque al tope
                if prev["cans"] + local[-1]["cans"] <= MAX_CANASTILLAS:
                    prev["rows"] += local[-1]["rows"]
                    prev["cans"] += local[-1]["cans"]
                    prev["lo"], prev["hi"] = _window_for_rows(prev["rows"], weeks, w2i)
                    if prev["lo"] > prev["hi"]:
                        prev["hi"] = prev["lo"]
                    prev["calibre_min"] = min(x["_calibre_key"] for x in prev["rows"])
                    local.pop()
        chunks.extend(local)

    # Fusionar restos <250 del mismo destino+proveedor (R4) si la ventana R5 lo permite
    merged_chunks: list[dict] = []
    chunks.sort(key=lambda c: (c["dest"], c["prov"], c["lo"], c["cans"]))
    for ch in chunks:
        if merged_chunks and ch["cans"] < MIN_PROVEEDOR:
            prev = merged_chunks[-1]
            if (
                prev["dest"] == ch["dest"] and prev["prov"] == ch["prov"]
                and prev["cans"] + ch["cans"] <= MAX_CANASTILLAS
            ):
                lo, hi = max(prev["lo"], ch["lo"]), min(prev["hi"], ch["hi"])
                if lo <= hi:
                    prev["rows"] = prev["rows"] + ch["rows"]
                    prev["cans"] += ch["cans"]
                    prev["lo"], prev["hi"] = lo, hi
                    prev["calibre_min"] = min(prev["calibre_min"], ch["calibre_min"])
                    continue
            # buscar cualquier chunk hermano con cupo
            placed = False
            for prev in reversed(merged_chunks):
                if prev["dest"] != ch["dest"] or prev["prov"] != ch["prov"]:
                    continue
                if prev["cans"] + ch["cans"] > MAX_CANASTILLAS:
                    continue
                lo, hi = max(prev["lo"], ch["lo"]), min(prev["hi"], ch["hi"])
                if lo > hi:
                    continue
                prev["rows"] = prev["rows"] + ch["rows"]
                prev["cans"] += ch["cans"]
                prev["lo"], prev["hi"] = lo, hi
                prev["calibre_min"] = min(prev["calibre_min"], ch["calibre_min"])
                placed = True
                break
            if placed:
                continue
        merged_chunks.append(ch)
    chunks = merged_chunks

    # Reasignar llegada cumpliendo R1 a nivel destino (menor calibre → llegada ≤ mayores)
    by_dest: dict[str, list[dict]] = defaultdict(list)
    for ch in chunks:
        by_dest[ch["dest"]].append(ch)

    for dest, chs in by_dest.items():
        for ch in chs:
            ch["arr_i"] = ch["hi"]  # mínima vida en bodega

        # Ajuste R1 por calibre (primera llegada no decreciente)
        by_cal: dict[tuple, list[dict]] = defaultdict(list)
        for ch in chs:
            by_cal[ch["calibre_min"]].append(ch)
        cal_order = sorted(by_cal.keys())
        first_arr: dict[tuple, int] = {}
        for cal in cal_order:
            first_arr[cal] = min(c["arr_i"] for c in by_cal[cal])

        for a, b in zip(cal_order, cal_order[1:]):
            if first_arr[a] <= first_arr[b]:
                continue
            target = first_arr[b]
            # adelantar algún chunk del calibre menor hasta target si su ventana lo permite
            moved = False
            for ch in sorted(by_cal[a], key=lambda c: c["lo"]):
                if ch["lo"] <= target <= ch["hi"]:
                    ch["arr_i"] = target
                    moved = True
                    break
            if moved:
                first_arr[a] = min(c["arr_i"] for c in by_cal[a])
            else:
                # atrasar el calibre mayor
                for ch in by_cal[b]:
                    if ch["arr_i"] < first_arr[a] <= ch["hi"]:
                        ch["arr_i"] = first_arr[a]
                first_arr[b] = min(c["arr_i"] for c in by_cal[b])

        # Persistir semana (sin forzar monotonía chunk-a-chunk: rompería R1
        # cuando un calibre chico tiene siembra tardía y uno grande temprana).
        for ch in chs:
            ch["arr_i"] = min(max(ch["arr_i"], ch["lo"]), ch["hi"])
            ch["semana"] = weeks[ch["arr_i"]]

    # Bin-pack por (dest, semana)
    lineas: list[dict] = []
    next_num = 1
    by_slot: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for ch in chunks:
        by_slot[(ch["dest"], ch["semana"])].append(ch)

    for (dest, semana), slot_chunks in sorted(by_slot.items(), key=lambda x: (x[0][0], x[0][1])):
        bins: list[dict] = []

        def new_bin():
            nonlocal next_num
            b = {"num": next_num, "cans": 0, "prov_cans": defaultdict(int), "rows": []}
            next_num += 1
            bins.append(b)
            return b

        # Preferir trozos ≥250 primero; los pequeños intentan pegarse a su mismo proveedor
        for ch in sorted(slot_chunks, key=lambda c: (0 if c["cans"] >= MIN_PROVEEDOR else 1, -c["cans"])):
            placed = False
            # 1) mismo proveedor en un bin existente
            for b in bins:
                if b["prov_cans"][ch["prov"]] > 0 and b["cans"] + ch["cans"] <= MAX_CANASTILLAS:
                    b["cans"] += ch["cans"]
                    b["prov_cans"][ch["prov"]] += ch["cans"]
                    b["rows"].extend(ch["rows"])
                    placed = True
                    break
            if placed:
                continue
            # 2) bin con cupo donde el trozo ya cumple mínimo (o bin vacío)
            for b in bins:
                if b["cans"] + ch["cans"] > MAX_CANASTILLAS:
                    continue
                if ch["cans"] < MIN_PROVEEDOR and b["prov_cans"]:
                    continue
                b["cans"] += ch["cans"]
                b["prov_cans"][ch["prov"]] += ch["cans"]
                b["rows"].extend(ch["rows"])
                placed = True
                break
            if not placed:
                b = new_bin()
                b["cans"] += ch["cans"]
                b["prov_cans"][ch["prov"]] += ch["cans"]
                b["rows"].extend(ch["rows"])

        for b in bins:
            for r in b["rows"]:
                lineas.append({
                    "LIRIO": r["LIRIO"],
                    "Semana Siembra": r["Semana Siembra"],
                    "Grupo Color": r["Grupo Color"],
                    "VARIEDAD": r["VARIEDAD"],
                    "PROVEEDOR": r["PROVEEDOR"],
                    "CALIBRES": r["CALIBRES"],
                    "Crops": r["Crops"],
                    "Asignacion Bulbos": r["Asignacion Bulbos"],
                    "Numero de contenedor": b["num"],
                    "Semana Llegada": semana,
                    "Finca llegada": dest,
                    "Canastillas": r["Canastillas"],
                })

    lineas = _repair_r1_containers(lineas, weeks, w2i)
    return _repair_r4_lineas(lineas, weeks, w2i)


def _repair_r1_containers(lineas: list[dict], weeks: list[int], w2i: dict[int, int]) -> list[dict]:
    """Ajusta Semana Llegada de contenedores enteros para respetar R1 sin romper R5."""
    if not lineas:
        return lineas
    groups: dict[int, list[dict]] = defaultdict(list)
    for r in lineas:
        groups[int(r["Numero de contenedor"])].append(r)

    by_dest: dict[str, list[int]] = defaultdict(list)
    for num, rows in groups.items():
        by_dest[rows[0]["Finca llegada"]].append(num)

    for _dest, nums in by_dest.items():
        # primera llegada por calibre
        def first_by_cal():
            acc: dict[str, int] = {}
            for n in nums:
                for r in groups[n]:
                    cal = str(r["CALIBRES"])
                    sem = int(r["Semana Llegada"])
                    if cal not in acc or sem < acc[cal]:
                        acc[cal] = sem
            return acc

        for _ in range(3):
            first = first_by_cal()
            cals = sorted(first.keys(), key=calibre_key)
            moved = False
            for a, b in zip(cals, cals[1:]):
                if first[a] <= first[b]:
                    continue
                target = first[b]
                if target not in w2i:
                    continue
                t_i = w2i[target]
                # contenedores que traen el calibre a en su primera llegada
                for n in list(nums):
                    rows = groups[n]
                    if not any(str(r["CALIBRES"]) == a and int(r["Semana Llegada"]) == first[a] for r in rows):
                        continue
                    lo, hi = _window_for_rows(
                        [{**r, "_calibre_key": calibre_key(r["CALIBRES"])} for r in rows],
                        weeks, w2i,
                    )
                    if lo <= t_i <= hi:
                        for r in rows:
                            r["Semana Llegada"] = target
                        moved = True
            if not moved:
                break

    out: list[dict] = []
    for n in sorted(groups):
        out.extend(groups[n])
    return out


def _repair_r4_lineas(lineas: list[dict], weeks: list[int], w2i: dict[int, int]) -> list[dict]:
    """Mueve aportes de proveedor <250 hacia otro contenedor viable del mismo destino."""
    if not lineas:
        return lineas

    def rebuild(groups: dict[int, list[dict]]) -> list[dict]:
        out: list[dict] = []
        for num in sorted(groups):
            for r in groups[num]:
                r = dict(r)
                r["Numero de contenedor"] = num
                out.append(r)
        return out

    groups: dict[int, list[dict]] = defaultdict(list)
    for r in lineas:
        groups[int(r["Numero de contenedor"])].append(dict(r))

    for _ in range(5):  # pocas pasadas bastan
        # totales por contenedor y por proveedor
        cont_cans = {n: sum(x["Canastillas"] for x in rows) for n, rows in groups.items()}
        prov_cans = {}
        for n, rows in groups.items():
            pc: dict[str, int] = defaultdict(int)
            for x in rows:
                pc[x["PROVEEDOR"]] += x["Canastillas"]
            prov_cans[n] = pc

        viol = [
            (n, p, c) for n, pc in prov_cans.items() for p, c in pc.items() if c < MIN_PROVEEDOR
        ]
        if not viol:
            break

        moved_any = False
        for n, prov, cans in sorted(viol, key=lambda t: t[2]):
            if n not in groups:
                continue
            rows_move = [r for r in groups[n] if r["PROVEEDOR"] == prov]
            if not rows_move:
                continue
            dest = rows_move[0]["Finca llegada"]
            lo, hi = _window_for_rows(rows_move, weeks, w2i)

            # candidatos: mismo destino, cupo, y al sumar el proveedor quede ≥250 o ya exista
            best = None
            for n2, rows2 in groups.items():
                if n2 == n:
                    continue
                if not rows2 or rows2[0]["Finca llegada"] != dest:
                    continue
                if cont_cans[n2] + cans > MAX_CANASTILLAS:
                    continue
                # ventana conjunta de líneas movidas + líneas del mismo proveedor en n2
                other_same = [r for r in rows2 if r["PROVEEDOR"] == prov] or rows2
                union = rows_move + other_same
                ulo, uhi = _window_for_rows(union, weeks, w2i)
                if ulo > uhi:
                    continue
                # elegir semana tardía común; si el contenedor n2 tiene otros proveedores,
                # respetar su semana actual si cae en la ventana
                sem2 = int(rows2[0]["Semana Llegada"])
                if sem2 in w2i and ulo <= w2i[sem2] <= uhi and len({r["PROVEEDOR"] for r in rows2}) > 1:
                    new_sem = sem2
                else:
                    new_sem = weeks[uhi]
                    # si cambiamos semana, el contenedor n2 no debe tener otros proveedores
                    # con ventana incompatible
                    other_prov_rows = [r for r in rows2 if r["PROVEEDOR"] != prov]
                    if other_prov_rows:
                        olo, ohi = _window_for_rows(other_prov_rows, weeks, w2i)
                        if not (olo <= w2i[new_sem] <= ohi):
                            continue
                        # también actualizar semana de los otros si es necesario (misma new_sem)
                new_prov = prov_cans[n2].get(prov, 0) + cans
                score = (2 if prov_cans[n2].get(prov, 0) > 0 else 0) + (1 if new_prov >= MIN_PROVEEDOR else 0)
                score = score * 1000 + (1 if new_prov >= IDEAL_PROVEEDOR else 0) * 100 + cont_cans[n2]
                if best is None or score > best[0]:
                    best = (score, n2, new_sem)

            if best is None:
                continue
            _, n2, new_sem = best
            groups[n] = [r for r in groups[n] if r["PROVEEDOR"] != prov]
            for r in groups[n2]:
                r["Semana Llegada"] = new_sem
            for r in rows_move:
                r["Semana Llegada"] = new_sem
                r["Numero de contenedor"] = n2
                groups[n2].append(r)
            if not groups[n]:
                del groups[n]
            moved_any = True
            break
        if not moved_any:
            break

    # Renumerar contenedores contiguos
    remapped: dict[int, list[dict]] = {}
    for i, n in enumerate(sorted(groups), start=1):
        remapped[i] = groups[n]
        for r in remapped[i]:
            r["Numero de contenedor"] = i
    return rebuild(remapped)


def programar_contenedores(
    siembras: pd.DataFrame,
    canastillas: pd.DataFrame,
    calendario: pd.DataFrame,
    persist: bool = True,
) -> pd.DataFrame:
    """Genera la solicitud de contenedores a partir del programa de siembras (F1)."""
    if siembras is None or not len(siembras):
        empty = pd.DataFrame(columns=LINEA_COLS)
        if persist:
            _save_plan(empty)
        return empty

    weeks, w2i = _week_index(calendario)
    demand = _build_demand(siembras, canastillas)
    lineas = _assign_and_pack(demand, weeks, w2i)
    df = pd.DataFrame(lineas, columns=LINEA_COLS)
    if len(df):
        df = df.sort_values(
            ["Semana Llegada", "Numero de contenedor", "PROVEEDOR", "CALIBRES"]
        ).reset_index(drop=True)
    if persist:
        _save_plan(df)
    return df


def run_containers(siembras_df: pd.DataFrame, inputs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Punto de empalme con Persona B (`routers/siembras.py`)."""
    return programar_contenedores(
        siembras_df,
        inputs["canastillas"],
        inputs["calendario"],
        persist=True,
    )


# --------------------------------------------------------------------------- persistencia del plan
def _save_plan(df: pd.DataFrame) -> None:
    _save_json(PLAN_PATH, _records(df))


def load_plan() -> pd.DataFrame:
    rows = _load_json(PLAN_PATH, [])
    if not rows:
        return pd.DataFrame(columns=LINEA_COLS)
    return pd.DataFrame(rows)


def save_plan(df: pd.DataFrame) -> None:
    _save_plan(df)


# --------------------------------------------------------------------------- seguimiento real (F4/F10)
def _load_reales() -> dict[str, dict]:
    raw = _load_json(REALES_PATH, {})
    return {str(k): v for k, v in raw.items()}


def _save_reales(data: dict[str, dict]) -> None:
    _save_json(REALES_PATH, data)


def registrar_contenedor_real(
    numero: int,
    semana_llegada_real: int | None = None,
    canastillas_reales: int | None = None,
    bulbos_reales: int | None = None,
    estado: str | None = None,
    observaciones: str = "",
) -> dict:
    """Registra o actualiza la llegada real de un contenedor y lo persiste."""
    plan = load_plan()
    if not len(plan) or int(numero) not in set(plan["Numero de contenedor"].astype(int)):
        raise KeyError(f"Contenedor {numero} no existe en el plan programado")

    subset = plan[plan["Numero de contenedor"].astype(int) == int(numero)]
    prog_sem = int(subset["Semana Llegada"].iloc[0])
    prog_cans = int(subset["Canastillas"].sum())
    prog_bulbs = int(subset["Asignacion Bulbos"].sum())
    dest = str(subset["Finca llegada"].iloc[0])
    proveedores = ", ".join(sorted(subset["PROVEEDOR"].astype(str).unique()))

    reales = _load_reales()
    prev = reales.get(str(numero), {})
    entry = {
        "Numero de contenedor": int(numero),
        "Semana Llegada Real": int(semana_llegada_real) if semana_llegada_real is not None
        else prev.get("Semana Llegada Real"),
        "Canastillas Reales": int(canastillas_reales) if canastillas_reales is not None
        else prev.get("Canastillas Reales"),
        "Bulbos Reales": int(bulbos_reales) if bulbos_reales is not None
        else prev.get("Bulbos Reales"),
        "Estado": estado or prev.get("Estado") or "Llegó",
        "Observaciones": observaciones if observaciones != "" else prev.get("Observaciones", ""),
    }
    reales[str(numero)] = entry
    _save_reales(reales)

    dif_sem = None
    if entry["Semana Llegada Real"] is not None:
        dif_sem = int(entry["Semana Llegada Real"]) - prog_sem
    dif_cans = None
    if entry["Canastillas Reales"] is not None:
        dif_cans = int(entry["Canastillas Reales"]) - prog_cans
    dif_bulbs = None
    if entry["Bulbos Reales"] is not None:
        dif_bulbs = int(entry["Bulbos Reales"]) - prog_bulbs

    return {
        "Numero de contenedor": int(numero),
        "Semana Llegada": prog_sem,
        "Finca llegada": dest,
        "Canastillas": prog_cans,
        "Bulbos": prog_bulbs,
        "Proveedores": proveedores,
        "Semana Llegada Real": entry["Semana Llegada Real"],
        "Canastillas Reales": entry["Canastillas Reales"],
        "Bulbos Reales": entry["Bulbos Reales"],
        "Estado": entry["Estado"],
        "Diferencia Semanas": dif_sem,
        "Diferencia Canastillas": dif_cans,
        "Diferencia Bulbos": dif_bulbs,
        "Observaciones": entry["Observaciones"],
    }


def obtener_seguimiento(plan: pd.DataFrame | None = None) -> list[dict]:
    """Comparativa programado vs real por contenedor."""
    if plan is None:
        plan = load_plan()
    if plan is None or not len(plan):
        return []

    reales = _load_reales()
    out: list[dict] = []
    for num, g in plan.groupby(plan["Numero de contenedor"].astype(int)):
        prog_sem = int(g["Semana Llegada"].iloc[0])
        prog_cans = int(g["Canastillas"].sum())
        prog_bulbs = int(g["Asignacion Bulbos"].sum())
        dest = str(g["Finca llegada"].iloc[0])
        proveedores = ", ".join(sorted(g["PROVEEDOR"].astype(str).unique()))
        real = reales.get(str(int(num)), {})
        sem_r = real.get("Semana Llegada Real")
        cans_r = real.get("Canastillas Reales")
        bulbs_r = real.get("Bulbos Reales")
        estado = real.get("Estado") or ("Llegó" if sem_r is not None else "Programado")
        out.append({
            "Numero de contenedor": int(num),
            "Semana Llegada": prog_sem,
            "Finca llegada": dest,
            "Canastillas": prog_cans,
            "Bulbos": prog_bulbs,
            "Proveedores": proveedores,
            "Semana Llegada Real": sem_r,
            "Canastillas Reales": cans_r,
            "Bulbos Reales": bulbs_r,
            "Estado": estado,
            "Diferencia Semanas": (int(sem_r) - prog_sem) if sem_r is not None else None,
            "Diferencia Canastillas": (int(cans_r) - prog_cans) if cans_r is not None else None,
            "Diferencia Bulbos": (int(bulbs_r) - prog_bulbs) if bulbs_r is not None else None,
            "Observaciones": real.get("Observaciones", ""),
        })
    out.sort(key=lambda r: r["Numero de contenedor"])
    return out


def resumen_contenedores(plan: pd.DataFrame | None = None) -> list[dict]:
    """Alias CONTRATO: GET /contenedores/resumen."""
    return obtener_seguimiento(plan)


# --------------------------------------------------------------------------- saldo de bulbos (F6)
def calcular_saldo_bulbos(
    asignacion: pd.DataFrame,
    plan: pd.DataFrame | None = None,
    variedad: str | None = None,
    proveedor: str | None = None,
    calibre: str | None = None,
) -> list[dict]:
    """Saldo = Asignación inicial − Contenedores (reales si hay registro; si no, programados)."""
    if plan is None:
        plan = load_plan()
    reales = _load_reales()

    # Comprometido por lote (variedad, proveedor, calibre)
    # Si el contenedor tiene registro real, prorratear bulbos reales por peso programado del lote
    comprometido: dict[tuple[str, str, str, str], float] = defaultdict(float)
    real_usado: dict[tuple[str, str, str, str], float] = defaultdict(float)

    if plan is not None and len(plan):
        for num, g in plan.groupby(plan["Numero de contenedor"].astype(int)):
            real = reales.get(str(int(num)))
            prog_total = float(g["Asignacion Bulbos"].sum()) or 1.0
            for _, row in g.iterrows():
                key = (
                    str(row["LIRIO"]).strip(),
                    str(row["VARIEDAD"]).strip(),
                    str(row["PROVEEDOR"]).strip(),
                    str(row["CALIBRES"]).strip(),
                )
                prog = float(row["Asignacion Bulbos"])
                comprometido[key] += prog
                if real and real.get("Bulbos Reales") is not None:
                    real_usado[key] += prog / prog_total * float(real["Bulbos Reales"])
                elif real and real.get("Canastillas Reales") is not None:
                    # estimar bulbos reales por proporción de canastillas
                    prog_cans = float(g["Canastillas"].sum()) or 1.0
                    ratio = float(real["Canastillas Reales"]) / prog_cans
                    real_usado[key] += prog * ratio
                else:
                    real_usado[key] += prog  # aún no llega → cuenta programado

    ini: dict[tuple[str, str, str, str], float] = defaultdict(float)
    for _, r in asignacion.iterrows():
        bulbos = float(pd.to_numeric(r["Asignacion Bulbos"], errors="coerce") or 0)
        if bulbos <= 0:
            continue
        key = (
            str(r["LIRIO"]).strip(),
            str(r["VARIEDAD"]).strip(),
            str(r["PROVEEDOR"]).strip(),
            str(r["CALIBRES"]).strip(),
        )
        ini[key] += bulbos

    keys = sorted(set(ini) | set(comprometido) | set(real_usado))
    out: list[dict] = []
    for key in keys:
        lirio, var, prov, cal = key
        if variedad and variedad.lower() not in var.lower():
            continue
        if proveedor and proveedor.lower() not in prov.lower():
            continue
        if calibre and calibre.lower() not in cal.lower():
            continue
        asign = int(round(ini.get(key, 0)))
        prog = int(round(comprometido.get(key, 0)))
        real = int(round(real_usado.get(key, 0)))
        # Fórmula: saldo usa real si el lote ya tiene consumo real distinto; en práctica
        # real_usado ya contiene programado cuando no hay llegada.
        saldo = asign - real
        out.append({
            "LIRIO": lirio,
            "VARIEDAD": var,
            "PROVEEDOR": prov,
            "CALIBRES": cal,
            "Asignacion Inicial": asign,
            "Programado": prog,
            "Real": real,
            "Saldo": int(saldo),
        })
    return out


def filtrar_solicitud(
    plan: pd.DataFrame | None = None,
    finca: str | None = None,
    proveedor: str | None = None,
    semana: int | None = None,
    calibre: str | None = None,
) -> list[dict]:
    if plan is None:
        plan = load_plan()
    if plan is None or not len(plan):
        return []
    df = plan.copy()
    if finca:
        df = df[df["Finca llegada"].astype(str).str.contains(finca, case=False, na=False)]
    if proveedor:
        df = df[df["PROVEEDOR"].astype(str).str.contains(proveedor, case=False, na=False)]
    if semana is not None:
        df = df[df["Semana Llegada"].astype(int) == int(semana)]
    if calibre:
        df = df[df["CALIBRES"].astype(str).str.contains(calibre, case=False, na=False)]
    return _records(df)
