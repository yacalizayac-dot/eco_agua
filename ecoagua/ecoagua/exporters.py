"""Exportación: CSV, Excel, PNG y PDF consolidado."""
import io
import zipfile
from datetime import datetime

import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import charts
from .water_calculator import PARAMS, conclusions, has_limit, limit_text


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def reference_table(standards, use_key) -> pd.DataFrame:
    use = standards["uses"][use_key]
    rows = []
    for p in PARAMS:
        lim = use["limits"].get(p, {})
        rows.append({"Parámetro": standards["parameters"][p]["label"], "Unidad": standards["parameters"][p]["unit"],
                     "Valor de referencia": limit_text(lim), "Observación": lim.get("note", ""), "Fuente": use["source"]})
    return pd.DataFrame(rows)


def to_excel(ev, summary, standards, use_key) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        ev.to_excel(xw, sheet_name="Muestras evaluadas", index=False)
        summary.to_excel(xw, sheet_name="Resumen por punto", index=False)
        reference_table(standards, use_key).to_excel(xw, sheet_name="Valores de referencia", index=False)
    return buf.getvalue()


def fig_to_png(fig, dpi=200) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    return buf.getvalue()


def all_charts_zip(ev, summary, standards, use_key) -> bytes:
    use = standards["uses"][use_key]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in PARAMS:
            if ev[p].notna().any():
                meta = standards["parameters"][p]
                fig = charts.param_timeseries(ev, p, meta["label"], meta["unit"], use["limits"].get(p, {}))
                z.writestr(f"grafico_{p}.png", fig_to_png(fig))
                plt.close(fig)
        fig = charts.status_distribution(ev)
        z.writestr("grafico_niveles_alerta.png", fig_to_png(fig))
        plt.close(fig)
    return buf.getvalue()


def _safe(t) -> str:
    """Reemplaza símbolos fuera de Latin-1 para las fuentes base de PDF."""
    return str(t).replace("Δ", "Delta ").replace("≥", ">=").replace("≤", "<=").replace("–", "-").replace("·", "-")


def _img(fig, width_cm):
    png = io.BytesIO(fig_to_png(fig, 160))
    plt.close(fig)
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(png).getSize()
    png.seek(0)
    return Image(png, width=width_cm * cm, height=width_cm * cm * h / w)


def build_pdf(ev, summary, standards, use_key, margin) -> bytes:
    use = standards["uses"][use_key]
    st = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm, title="Informe EcoAgua")
    S = []
    P = lambda t, s="BodyText": S.append(Paragraph(_safe(t), st[s]))
    P("EcoAgua · Informe de calidad del agua", "Title")
    P(f"Generado: {datetime.now():%Y-%m-%d %H:%M} · Uso evaluado: {use['label']}")
    P(f"Margen de alerta usado: {margin:.0%} (criterio del software, no normativo).")
    S.append(Spacer(1, 8))
    P("1. Conclusiones", "Heading2")
    for c in conclusions(ev, standards, use_key):
        P("- " + c)
    P("2. Mapa de puntos de muestreo", "Heading2")
    S.append(_img(charts.schematic_map(summary), 12))
    P("3. Resumen por punto de muestreo", "Heading2")
    hdr = ["Punto", "Fuente", "N", "pH", "T °C", "Turb.", "OD", "CE", "SDT", "Estado"]
    data = [hdr] + [[r["point_id"], r["source_name"][:18], int(r["n_samples"])] +
                    [("" if r[p] != r[p] else f"{r[p]:.1f}") for p in PARAMS] + [r["overall"]]
                    for _, r in summary.iterrows()]
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f8b6d")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    S.append(t)
    S.append(PageBreak())
    P("4. Gráficos por parámetro", "Heading2")
    for p in PARAMS:
        if ev[p].notna().any():
            m = standards["parameters"][p]
            S.append(_img(charts.param_timeseries(ev, p, m["label"], m["unit"], use["limits"].get(p, {})), 14))
    S.append(_img(charts.status_distribution(ev), 9))
    S.append(PageBreak())
    P("5. Valores de referencia utilizados y fuentes", "Heading2")
    rt = reference_table(standards, use_key)
    data = [["Parámetro", "Unidad", "Valor", "Observación"]] + [
        [Paragraph(_safe(r["Parámetro"]), st["BodyText"]), _safe(r["Unidad"]), _safe(r["Valor de referencia"]),
         Paragraph(_safe(r["Observación"]), st["BodyText"])] for _, r in rt.iterrows()]
    t = Table(data, colWidths=[4 * cm, 3 * cm, 3.5 * cm, 6.5 * cm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a6fb0")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    S.append(t)
    S.append(Spacer(1, 6))
    P("Fuente: " + use["source"])
    P(standards["meta"]["disclaimer"])
    doc.build(S)
    return buf.getvalue()
