"""Gráficos (matplotlib) para pantalla, PNG y PDF."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .water_calculator import STATUS_COLORS, STATUS_ORDER

GREEN, BLUE = "#0f8b6d", "#1a6fb0"


def _style(ax, title, ylabel):
    ax.set_title(title, fontsize=11, color="#12343b", weight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)


def param_timeseries(ev, param, label, unit, limits):
    fig, ax = plt.subplots(figsize=(7, 3.4))
    for pid, g in ev.sort_values("datetime").groupby("point_id"):
        x = g["datetime"] if g["datetime"].notna().any() else range(len(g))
        ax.plot(x, g[param], marker="o", label=pid, linewidth=1.6)
    if limits.get("min") is not None:
        ax.axhline(limits["min"], color="#d64545", ls="--", lw=1.2, label=f"Mín. {limits['min']}")
    if limits.get("max") is not None:
        ax.axhline(limits["max"], color="#d64545", ls="--", lw=1.2, label=f"Máx. {limits['max']}")
    _style(ax, f"{label} por punto de muestreo", f"{label} ({unit})")
    ax.legend(fontsize=7, ncol=3)
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def param_comparison(summary, param, label, unit, limits):
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.bar(summary["point_id"], summary[param], color=BLUE, alpha=0.85)
    if limits.get("min") is not None:
        ax.axhline(limits["min"], color="#d64545", ls="--", lw=1.2)
    if limits.get("max") is not None:
        ax.axhline(limits["max"], color="#d64545", ls="--", lw=1.2)
    _style(ax, f"Promedio de {label} por punto", f"{label} ({unit})")
    fig.tight_layout()
    return fig


def status_distribution(ev):
    fig, ax = plt.subplots(figsize=(4.5, 3.4))
    counts = [int((ev["overall"] == s).sum()) for s in STATUS_ORDER]
    ax.bar(STATUS_ORDER, counts, color=[STATUS_COLORS[s] for s in STATUS_ORDER])
    _style(ax, "Muestras por nivel de alerta", "N.º de muestras")
    fig.tight_layout()
    return fig


def schematic_map(summary):
    """Mapa esquemático (lat/lon) sin teselas; se usa en el PDF (sin conexión a internet)."""
    fig, ax = plt.subplots(figsize=(6, 4))
    for s in STATUS_ORDER:
        d = summary[summary["overall"] == s]
        ax.scatter(d["lon"], d["lat"], s=140, color=STATUS_COLORS[s], edgecolor="#12343b", label=s, zorder=3)
    for _, r in summary.iterrows():
        ax.annotate(r["point_id"], (r["lon"], r["lat"]), xytext=(6, 6), textcoords="offset points", fontsize=8)
    ax.set_xlabel("Longitud")
    ax.set_ylabel("Latitud")
    ax.set_title("Ubicación de puntos de muestreo (esquema)", fontsize=11, weight="bold", color="#12343b")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig
