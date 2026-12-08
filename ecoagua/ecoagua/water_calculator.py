"""Evaluación de la calidad del agua contra valores de referencia (data/waterStandards.json)."""
import json
from pathlib import Path

import pandas as pd

PARAMS = ["ph", "temperature", "turbidity", "dissolved_oxygen", "conductivity", "tds"]
STATUS_ORDER = ["Normal", "Alerta", "Fuera de valor"]
STATUS_COLORS = {"Normal": "#2e9e5b", "Alerta": "#f0a30a", "Fuera de valor": "#d64545",
                 "Sin referencia": "#8a9aa0", "Sin dato": "#8a9aa0"}
BASE_COLS = ["point_id", "source_name", "source_type", "location", "lat", "lon", "datetime"]
ALL_COLS = BASE_COLS + PARAMS

ALIASES = {
    "point_id": ["punto", "id", "id_punto", "point", "point_id"],
    "source_name": ["fuente", "fuente_hidrica", "fuente hídrica", "nombre", "source", "source_name"],
    "source_type": ["tipo_fuente", "tipo", "source_type"],
    "location": ["ubicacion", "ubicación", "location", "lugar"],
    "lat": ["latitud", "lat", "latitude"],
    "lon": ["longitud", "lon", "lng", "longitude"],
    "datetime": ["fecha_hora", "fecha", "fecha y hora", "datetime", "date"],
    "ph": ["ph"],
    "temperature": ["temperatura", "temperatura_c", "temperature", "temp"],
    "turbidity": ["turbidez", "turbidity", "ntu"],
    "dissolved_oxygen": ["oxigeno_disuelto", "oxígeno disuelto", "od", "do", "dissolved_oxygen"],
    "conductivity": ["conductividad", "conductividad_electrica", "ce", "conductivity"],
    "tds": ["solidos_disueltos", "sólidos disueltos totales", "sdt", "tds"],
}


def load_standards(path=None):
    path = Path(path) if path else Path(__file__).resolve().parent.parent / "data" / "waterStandards.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas (español/inglés), convierte tipos y garantiza todas las columnas."""
    lookup = {a.lower().strip(): k for k, v in ALIASES.items() for a in v}
    df = df.rename(columns={c: lookup.get(str(c).lower().strip(), c) for c in df.columns})
    for c in ALL_COLS:
        if c not in df.columns:
            df[c] = pd.NA
    df = df[ALL_COLS].copy()
    for c in ["lat", "lon"] + PARAMS:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    for c in ["source_name", "source_type", "location"]:
        df[c] = df[c].fillna("").astype(str)
    df = df.dropna(subset=["lat", "lon"])
    df = df[df["lat"].between(-90, 90) & df["lon"].between(-180, 180)]
    return assign_point_ids(df)


def assign_point_ids(df: pd.DataFrame) -> pd.DataFrame:
    """ID automático P-001, P-002… por coordenada única (5 decimales), en orden de aparición."""
    df = df.copy()
    keys = list(zip(df["lat"].round(5), df["lon"].round(5)))
    ids, mapping = [], {}
    for k in keys:
        if k not in mapping:
            mapping[k] = f"P-{len(mapping) + 1:03d}"
        ids.append(mapping[k])
    df["point_id"] = ids
    return df.reset_index(drop=True)


def has_limit(limits: dict) -> bool:
    return bool(limits) and ("min" in limits or "max" in limits)


def limit_text(limits: dict) -> str:
    if not has_limit(limits):
        return "Sin valor de referencia"
    lo, hi = limits.get("min"), limits.get("max")
    if lo is not None and hi is not None:
        return f"{lo} – {hi}"
    if lo is not None:
        return f"{'>' if limits.get('strict') else '≥'} {lo}"
    return f"≤ {hi}"


def evaluate_value(value, limits: dict, margin: float = 0.10) -> str:
    if pd.isna(value):
        return "Sin dato"
    if not has_limit(limits):
        return "Sin referencia"
    lo, hi, strict = limits.get("min"), limits.get("max"), limits.get("strict", False)
    if lo is not None and (value < lo or (strict and value <= lo)):
        return "Fuera de valor"
    if hi is not None and value > hi:
        return "Fuera de valor"
    # Zona de alerta (criterio de diseño, no normativo)
    if lo is not None and hi is not None:
        band = margin * (hi - lo)
        if value < lo + band or value > hi - band:
            return "Alerta"
    elif lo is not None and value < lo * (1 + margin):
        return "Alerta"
    elif hi is not None and value > hi * (1 - margin):
        return "Alerta"
    return "Normal"


def overall_status(statuses) -> str:
    s = [x for x in statuses if x in STATUS_ORDER]
    if not s:
        return "Sin referencia"
    if "Fuera de valor" in s:
        return "Fuera de valor"
    return "Alerta" if "Alerta" in s else "Normal"


CLASSIFICATION = {
    "Normal": "Cumple los valores de referencia evaluados",
    "Alerta": "Cumple, con parámetros próximos al límite",
    "Fuera de valor": "No cumple: al menos un parámetro supera el valor de referencia",
    "Sin referencia": "No evaluable: sin valores de referencia aplicables",
}


def evaluate_dataframe(df: pd.DataFrame, standards: dict, use_key: str, margin: float = 0.10) -> pd.DataFrame:
    limits = standards["uses"][use_key]["limits"]
    out = df.copy()
    for p in PARAMS:
        out[f"{p}_status"] = [evaluate_value(v, limits.get(p, {}), margin) for v in out[p]]
    out["overall"] = [overall_status(r) for r in out[[f"{p}_status" for p in PARAMS]].values]
    out["classification"] = out["overall"].map(CLASSIFICATION)
    return out


def summary_by_point(ev: pd.DataFrame) -> pd.DataFrame:
    if ev.empty:
        return pd.DataFrame()
    g = ev.groupby("point_id")
    s = g.agg(source_name=("source_name", "first"), location=("location", "first"),
              lat=("lat", "first"), lon=("lon", "first"), n_samples=("point_id", "size"),
              **{p: (p, "mean") for p in PARAMS},
              **{f"{p}_std": (p, "std") for p in PARAMS},
              **{f"{p}_min": (p, "min") for p in PARAMS},
              **{f"{p}_max": (p, "max") for p in PARAMS})
    s["pct_fuera"] = g["overall"].apply(lambda x: 100 * (x == "Fuera de valor").mean())
    s["overall"] = g["overall"].apply(lambda x: overall_status(
        ["Fuera de valor" if (x == "Fuera de valor").any() else ("Alerta" if (x == "Alerta").any() else "Normal")]
        if (x.isin(STATUS_ORDER)).any() else []))
    return s.reset_index()


def parameter_counts(ev: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p in PARAMS:
        c = ev[f"{p}_status"].value_counts()
        rows.append({"parameter": p, **{k: int(c.get(k, 0)) for k in
                     ["Normal", "Alerta", "Fuera de valor", "Sin referencia", "Sin dato"]}})
    return pd.DataFrame(rows)


def conclusions(ev: pd.DataFrame, standards: dict, use_key: str) -> list:
    """Conclusiones orientativas generadas automáticamente."""
    use = standards["uses"][use_key]
    params = standards["parameters"]
    if ev.empty:
        return ["No hay muestras para evaluar."]
    out = [f"Se evaluaron {len(ev)} muestras en {ev['point_id'].nunique()} puntos frente a: {use['label']}."]
    n_out = int((ev["overall"] == "Fuera de valor").sum())
    n_al = int((ev["overall"] == "Alerta").sum())
    out.append(f"{n_out} muestras superan al menos un valor de referencia y {n_al} presentan alerta (cerca del límite).")
    for p in PARAMS:
        n = int((ev[f"{p}_status"] == "Fuera de valor").sum())
        if n:
            pts = ", ".join(sorted(ev.loc[ev[f"{p}_status"] == "Fuera de valor", "point_id"].unique()))
            out.append(f"{params[p]['label']}: {n} resultado(s) fuera de valor (puntos {pts}).")
    sin = [params[p]["label"] for p in PARAMS if not has_limit(use["limits"].get(p, {}))]
    if sin:
        out.append("Sin valor de referencia aplicable para este uso: " + ", ".join(sin) + ".")
    out.append("Resultado orientativo: no sustituye un monitoreo acreditado ni la evaluación de la autoridad competente.")
    return out
