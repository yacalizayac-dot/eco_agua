"""Mapa interactivo (Leaflet vía folium + OpenStreetMap)."""
import folium
from .water_calculator import STATUS_COLORS, PARAMS


def build_map(summary, center=(-16.40, -71.53), zoom=9):
    """summary: DataFrame de summary_by_point. Devuelve folium.Map."""
    if summary is not None and len(summary):
        center = (summary["lat"].mean(), summary["lon"].mean())
    m = folium.Map(location=center, zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)
    if summary is None or summary.empty:
        return m
    for _, r in summary.iterrows():
        rows = "".join(
            f"<tr><td>{p}</td><td><b>{r[p]:.2f}</b></td></tr>" for p in PARAMS if r[p] == r[p])
        html = (f"<b>{r['point_id']}</b> · {r['source_name']}<br>{r['location']}<br>"
                f"Muestras: {int(r['n_samples'])}<br>Estado: <b>{r['overall']}</b>"
                f"<table style='font-size:12px'><tr><th>Parámetro</th><th>Promedio</th></tr>{rows}</table>")
        folium.CircleMarker(
            location=(r["lat"], r["lon"]), radius=11, weight=2, color="#12343b",
            fill=True, fill_color=STATUS_COLORS.get(r["overall"], "#8a9aa0"), fill_opacity=0.9,
            tooltip=f"{r['point_id']} · {r['source_name']} · {r['overall']}",
            popup=folium.Popup(html, max_width=300)).add_to(m)
    if len(summary) > 1:
        m.fit_bounds([[summary["lat"].min(), summary["lon"].min()], [summary["lat"].max(), summary["lon"].max()]])
    return m
