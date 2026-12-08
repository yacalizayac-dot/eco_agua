"""EcoAgua · Monitoreo y evaluación de la calidad del agua (Streamlit)."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from ecoagua import charts, exporters, map_view
from ecoagua import water_calculator as wc

st.set_page_config(page_title="EcoAgua", page_icon="💧", layout="wide")
st.markdown("""<style>
.hero{background:linear-gradient(90deg,#0f8b6d,#1a6fb0);color:#fff;padding:1rem 1.4rem;border-radius:14px;margin-bottom:1rem}
.hero h1{margin:0;font-size:1.7rem;color:#fff}.hero p{margin:.2rem 0 0;opacity:.9}
[data-testid=stMetric]{background:#eaf6f4;border-radius:12px;padding:.6rem .9rem}
</style><div class="hero"><h1>💧 EcoAgua</h1><p>Monitoreo, evaluación y análisis de la calidad del agua con mapa interactivo</p></div>""",
            unsafe_allow_html=True)

STD = wc.load_standards()
PARAM_META = STD["parameters"]
if "samples" not in st.session_state:
    st.session_state.samples = wc.normalize_columns(pd.DataFrame(columns=wc.ALL_COLS))
if "click" not in st.session_state:
    st.session_state.click = None


def add_rows(df_new):
    st.session_state.samples = wc.assign_point_ids(
        pd.concat([st.session_state.samples, df_new], ignore_index=True))


# ---------------- Barra lateral ----------------
with st.sidebar:
    st.header("⚙️ Evaluación")
    use_key = st.selectbox("Uso del agua / estándar", list(STD["uses"]),
                           format_func=lambda k: STD["uses"][k]["label"])
    margin = st.slider("Margen de alerta (% del límite)", 0, 30, int(STD["meta"]["alert_margin_default"] * 100)) / 100
    st.caption(STD["meta"]["note_alert_margin"])
    if st.button("📂 Cargar datos de ejemplo", use_container_width=True):
        sample = pd.read_csv(Path(__file__).parent / "examples" / "sample_water.csv")
        st.session_state.samples = wc.normalize_columns(sample)
    if st.button("🗑️ Borrar todas las muestras", use_container_width=True):
        st.session_state.samples = wc.normalize_columns(pd.DataFrame(columns=wc.ALL_COLS))

raw = st.session_state.samples
if len(raw):
    dmin, dmax = raw["datetime"].min(), raw["datetime"].max()
    with st.sidebar:
        st.header("🔎 Filtros")
        sel_pts = st.multiselect("Puntos", sorted(raw["point_id"].unique()), default=sorted(raw["point_id"].unique()))
        if pd.notna(dmin):
            rng = st.date_input("Rango de fechas", (dmin.date(), dmax.date()))
            if isinstance(rng, tuple) and len(rng) == 2:
                raw = raw[(raw["datetime"].isna()) | ((raw["datetime"].dt.date >= rng[0]) & (raw["datetime"].dt.date <= rng[1]))]
        raw = raw[raw["point_id"].isin(sel_pts)]

ev = wc.evaluate_dataframe(raw, STD, use_key, margin)
summary = wc.summary_by_point(ev)
limits = STD["uses"][use_key]["limits"]

tabs = st.tabs(["📊 Panel", "🗺️ Mapa", "➕ Ingreso de datos", "📈 Gráficos", "📋 Tablas", "⬇️ Exportar", "📚 Referencias"])

# ---------------- Panel ----------------
with tabs[0]:
    if ev.empty:
        st.info("Aún no hay muestras. Use «Cargar datos de ejemplo» en la barra lateral o la pestaña «Ingreso de datos».")
    else:
        c = st.columns(5)
        c[0].metric("Muestras", len(ev))
        c[1].metric("Puntos", ev["point_id"].nunique())
        c[2].metric("Normales", int((ev["overall"] == "Normal").sum()))
        c[3].metric("En alerta", int((ev["overall"] == "Alerta").sum()))
        c[4].metric("Fuera de valor", int((ev["overall"] == "Fuera de valor").sum()))
        a, b = st.columns([3, 2])
        with a:
            st_folium(map_view.build_map(summary), height=380, use_container_width=True, key="map_panel", returned_objects=[])
        with b:
            fig = charts.status_distribution(ev)
            st.pyplot(fig)
            plt.close(fig)
        st.subheader("⚠️ Alertas de posible contaminación")
        bad = ev[ev["overall"] == "Fuera de valor"]
        if bad.empty:
            st.success("Ninguna muestra supera los valores de referencia del uso seleccionado.")
        for _, r in bad.iterrows():
            ps = [PARAM_META[p]["label"] for p in wc.PARAMS if r[f"{p}_status"] == "Fuera de valor"]
            st.error(f"**{r['point_id']} · {r['source_name']}** ({r['datetime']}): fuera de valor en {', '.join(ps)}")
        st.subheader("Conclusiones orientativas")
        for line in wc.conclusions(ev, STD, use_key):
            st.write("• " + line)

# ---------------- Mapa ----------------
with tabs[1]:
    st.caption("Haga clic en el mapa para capturar latitud y longitud; luego vaya a «Ingreso de datos».")
    out = st_folium(map_view.build_map(summary), height=520, use_container_width=True, key="map_main",
                    returned_objects=["last_clicked"])
    if out and out.get("last_clicked"):
        st.session_state.click = (out["last_clicked"]["lat"], out["last_clicked"]["lng"])
    if st.session_state.click:
        st.success(f"Coordenada capturada: {st.session_state.click[0]:.5f}, {st.session_state.click[1]:.5f}")
    st.markdown("**Leyenda:** 🟢 Normal · 🟠 Alerta · 🔴 Fuera de valor · ⚪ Sin referencia")

# ---------------- Ingreso ----------------
with tabs[2]:
    m1, m2 = st.columns(2)
    with m1:
        st.subheader("Ingreso manual")
        clk = st.session_state.click or (-16.40, -71.53)
        with st.form("manual"):
            f1, f2 = st.columns(2)
            name = f1.text_input("Nombre de la fuente hídrica", "")
            stype = f2.selectbox("Tipo de fuente", ["Río", "Laguna", "Canal", "Manantial", "Otro"])
            loc = st.text_input("Ubicación (descripción)", "")
            g1, g2 = st.columns(2)
            lat = g1.number_input("Latitud", value=float(clk[0]), format="%.5f")
            lon = g2.number_input("Longitud", value=float(clk[1]), format="%.5f")
            d1, d2 = st.columns(2)
            d = d1.date_input("Fecha")
            t = d2.time_input("Hora")
            vals = {}
            cols = st.columns(3)
            for i, p in enumerate(wc.PARAMS):
                vals[p] = cols[i % 3].number_input(f"{PARAM_META[p]['label']} ({PARAM_META[p]['unit']})",
                                                   value=None, placeholder="opcional", format="%.3f")
            if st.form_submit_button("Agregar muestra", type="primary"):
                row = {"point_id": "", "source_name": name, "source_type": stype, "location": loc, "lat": lat,
                       "lon": lon, "datetime": pd.Timestamp.combine(d, t), **{p: vals[p] for p in wc.PARAMS}}
                add_rows(wc.normalize_columns(pd.DataFrame([row])))
                st.success("Muestra agregada.")
                st.rerun()
    with m2:
        st.subheader("Cargar CSV / Excel")
        st.caption("Columnas reconocidas (español o inglés): " + ", ".join(
            ["fuente", "tipo_fuente", "ubicacion", "latitud", "longitud", "fecha_hora", "ph", "temperatura",
             "turbidez", "oxigeno_disuelto", "conductividad", "solidos_disueltos"]))
        up = st.file_uploader("Archivo", type=["csv", "xlsx", "xls"])
        if up is not None and st.button("Importar archivo", type="primary"):
            try:
                df_up = pd.read_csv(up) if up.name.lower().endswith(".csv") else pd.read_excel(up)
                new = wc.normalize_columns(df_up)
                add_rows(new)
                st.success(f"{len(new)} muestras importadas (se omitieron filas sin coordenadas válidas).")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo leer el archivo: {e}")
        st.download_button("Descargar plantilla de ejemplo",
                           (Path(__file__).parent / "examples" / "sample_water.csv").read_bytes(),
                           "sample_water.csv", "text/csv")

# ---------------- Gráficos ----------------
with tabs[3]:
    if ev.empty:
        st.info("Sin datos.")
    else:
        p = st.selectbox("Parámetro", wc.PARAMS, format_func=lambda k: PARAM_META[k]["label"])
        meta, lim = PARAM_META[p], limits.get(p, {})
        if not wc.has_limit(lim):
            st.warning(f"Sin valor de referencia para {meta['label']} en este uso. " + lim.get("note", ""))
        g1, g2 = st.columns(2)
        f1 = charts.param_timeseries(ev, p, meta["label"], meta["unit"], lim)
        f2 = charts.param_comparison(summary, p, meta["label"], meta["unit"], lim)
        g1.pyplot(f1)
        g2.pyplot(f2)
        g1.download_button("PNG serie temporal", exporters.fig_to_png(f1), f"{p}_serie.png", "image/png")
        g2.download_button("PNG comparación", exporters.fig_to_png(f2), f"{p}_comparacion.png", "image/png")
        plt.close(f1)
        plt.close(f2)
        st.subheader("Comparación entre fechas (promedio mensual por punto)")
        if ev["datetime"].notna().any():
            tmp = ev.dropna(subset=["datetime"]).assign(mes=lambda d: d["datetime"].dt.strftime("%Y-%m"))
            st.dataframe(tmp.pivot_table(index="point_id", columns="mes", values=p, aggfunc="mean").round(2),
                         use_container_width=True)

# ---------------- Tablas ----------------
with tabs[4]:
    if ev.empty:
        st.info("Sin datos.")
    else:
        color = {"Normal": "background-color:#d9f2e3", "Alerta": "background-color:#fdeabf",
                 "Fuera de valor": "background-color:#f6cccc"}
        st.subheader("Resumen por punto de muestreo")
        cols = ["point_id", "source_name", "location", "n_samples"] + wc.PARAMS + ["pct_fuera", "overall"]
        st.dataframe(summary[cols].round(2).style.map(lambda v: color.get(v, ""), subset=["overall"]),
                     use_container_width=True)
        st.subheader("Resultado por parámetro (todas las muestras)")
        scols = ["point_id", "datetime"] + [c for p in wc.PARAMS for c in (p, f"{p}_status")] + ["overall"]
        sc = [f"{p}_status" for p in wc.PARAMS] + ["overall"]
        st.dataframe(ev[scols].style.map(lambda v: color.get(v, ""), subset=sc), use_container_width=True)
        st.subheader("Conteo por parámetro")
        st.dataframe(wc.parameter_counts(ev), use_container_width=True)

# ---------------- Exportar ----------------
with tabs[5]:
    if ev.empty:
        st.info("Sin datos para exportar.")
    else:
        st.write("Elija el formato de exportación:")
        e1, e2, e3, e4 = st.columns(4)
        e1.download_button("📄 CSV", exporters.to_csv(ev), "ecoagua_resultados.csv", "text/csv", use_container_width=True)
        e2.download_button("📗 Excel", exporters.to_excel(ev, summary, STD, use_key), "ecoagua_resultados.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
        e3.download_button("🖼️ PNG (zip de gráficos)", exporters.all_charts_zip(ev, summary, STD, use_key),
                           "ecoagua_graficos.zip", "application/zip", use_container_width=True)
        e4.download_button("📕 PDF informe", exporters.build_pdf(ev, summary, STD, use_key, margin),
                           "ecoagua_informe.pdf", "application/pdf", use_container_width=True)

# ---------------- Referencias ----------------
with tabs[6]:
    use = STD["uses"][use_key]
    st.subheader(use["label"])
    st.caption("Fuente: " + use["source"])
    st.dataframe(exporters.reference_table(STD, use_key).drop(columns=["Fuente"]), use_container_width=True)
    st.info(STD["meta"]["disclaimer"])
    st.markdown("**Fuentes:** D.S. N° 004-2017-MINAM (ECA para Agua) · D.S. N° 015-2015-MINAM · "
                "OMS, *Guidelines for Drinking-water Quality* (4.ª ed., 2022).")
