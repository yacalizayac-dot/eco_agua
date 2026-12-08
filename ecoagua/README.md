# 💧 EcoAgua – Monitoreo y evaluación de la calidad del agua

Aplicación web en **Python (Streamlit)** para registrar puntos de muestreo en un **mapa interactivo (Leaflet + OpenStreetMap, vía folium)**, cargar datos manualmente o por CSV/Excel, evaluarlos automáticamente contra los **ECA para Agua del Perú (D.S. N° 004-2017-MINAM)** y exportar resultados.

## Estructura
```
ecoagua/
├── app.py                      # Interfaz y flujo principal (equivale a index.html + app.js)
├── ecoagua/
│   ├── water_calculator.py     # Evaluación, estadísticas, clasificación, conclusiones
│   ├── map_view.py             # Mapa Leaflet/OSM (folium)
│   ├── charts.py               # Gráficos (matplotlib)
│   └── exporters.py            # CSV, Excel, PNG y PDF
├── data/waterStandards.json    # Valores de referencia configurables + fuentes
├── examples/sample_water.csv   # Datos de ejemplo (FICTICIOS)
├── .streamlit/config.toml      # Tema verde/azul
├── requirements.txt
└── README.md
```

## Ejecutar en local
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Se abre en el navegador (http://localhost:8501). Funciona en PC y celular (misma red).

## Subir a GitHub
```bash
git init
git add .
git commit -m "EcoAgua: versión inicial"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/ecoagua.git
git push -u origin main
```
(Cree antes el repositorio vacío `ecoagua` en github.com.)

## Publicarlo en línea (gratis)
GitHub Pages **no ejecuta Python**. Use **Streamlit Community Cloud**: entre a share.streamlit.io con su cuenta de GitHub → *New app* → elija el repositorio, rama `main` y archivo `app.py` → *Deploy*. Obtendrá un enlace que abre en cualquier navegador o celular.

## Funcionamiento
1. **Mapa:** clic para capturar coordenadas; cada coordenada única recibe un ID automático (P-001, P-002…).
2. **Datos:** formulario manual o carga CSV/Excel (encabezados en español o inglés).
3. **Evaluación:** cada parámetro se clasifica como *Normal*, *Alerta* o *Fuera de valor* (o *Sin referencia* si el estándar no define valor). Se calculan promedios, mín., máx. y desviación por punto.
4. **Salidas:** mapa coloreado, gráficos, tablas, comparación por fechas, y exportación CSV, Excel, PNG (zip) y PDF.

## Valores de referencia
Editables en `data/waterStandards.json`. Cada parámetro admite `min`, `max` y `strict`; si no hay valor se deja solo `note`. Usos incluidos: ECA Cat. 1 (A1, A2, A3), Cat. 3 (D1 riego, D2 bebida de animales), Cat. 4 (E2 ríos costa y sierra) y referencia OMS (solo SDT organoléptico).

**Fuentes:** D.S. N° 004-2017-MINAM; D.S. N° 015-2015-MINAM; OMS, *Guidelines for Drinking-water Quality* (4.ª ed., 2022).

## Limitaciones
- **Verifique los valores contra el Anexo oficial.** Los marcados «parcial» (A3, E2) no incluyen todos los parámetros.
- El ECA fija la **temperatura** como variación Δ3 °C respecto a la línea base: no hay límite absoluto, por eso no se evalúa.
- El **margen de alerta** (10 %) es un criterio del software, no normativo.
- La clasificación es **orientativa**; no es un índice de calidad (ICA) ni reemplaza un monitoreo acreditado.
- Los datos de `sample_water.csv` son ficticios, solo para pruebas.
- El mapa del PDF es un esquema lat/lon (sin teselas) para no depender de internet.
- Los datos viven en la sesión del navegador; exporte antes de cerrar.
