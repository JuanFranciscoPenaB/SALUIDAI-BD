"""paginas/reportes.py — Reportes estadísticos de toda la data"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import COLORES
from database import db
from modelo.entrenar_modelo import cargar_modelo
from utils.calculos import clasificar_imc

ORDEN = ["Bajo", "Medio", "Alto"]


def render():
    st.title("Reportes Estadísticos")

    # Sin base de datos no se muestra NADA: ni respaldos ni datos de ejemplo.
    conectado, mensaje = db.estado_conexion()
    if not conectado:
        st.error("⛔ **Sin acceso a la base SQLite.** Los reportes solo muestran datos "
                 "reales de la base, así que no hay nada que mostrar.")
        with st.expander("Ver detalle del error"):
            st.caption(mensaje)
            st.caption("Revisa host, base, usuario y contraseña en **config.py**.")
        return

    df = _cargar_datos()

    if df.empty:
        st.warning("La base está conectada, pero todavía no hay consultas con "
                   "predicción registradas. Registra una consulta en **Datos del "
                   "Estudiante** y su predicción en **Signos Vitales & IA**.")
        return

    st.success(f"🐘 Mostrando **{len(df):,} consultas** registradas en SQLite.")

    # ═══════════════ FILTROS ═══════════════
    f1, f2, f3 = st.columns([1, 1, 1])
    generos = ["Todos"] + sorted(df["genero"].dropna().unique().tolist())
    g_sel = f1.selectbox("Género", generos)
    niveles = ["Todos"] + [n for n in ORDEN if n in df["nivel_riesgo"].unique()]
    n_sel = f2.selectbox("Nivel de riesgo", niveles)

    if g_sel != "Todos":
        df = df[df["genero"] == g_sel]
    if n_sel != "Todos":
        df = df[df["nivel_riesgo"] == n_sel]

    f3.write("")
    f3.write("")
    f3.download_button("⬇  Exportar CSV", df.to_csv(index=False).encode("utf-8"),
                       "reporte_saludai.csv", "text/csv", use_container_width=True)

    if df.empty:
        st.warning("Ningún registro cumple los filtros seleccionados.")
        return

    # ═══════════════ KPIs ═══════════════
    total = len(df)
    conteo = df["nivel_riesgo"].value_counts()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total registros", f"{total:,}")
    for col, nivel in ((k2, "Bajo"), (k3, "Medio"), (k4, "Alto")):
        n = int(conteo.get(nivel, 0))
        col.metric(f"Riesgo {nivel.lower()}", f"{n:,}",
                   f"{n/total*100:.1f} % del total", delta_color="off")

    st.divider()

    # ═══════════════ FILA 1 ═══════════════
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### Distribución de niveles de riesgo")
        st.plotly_chart(_donut(conteo, total), use_container_width=True,
                        config={"displayModeBar": False})
    with c2:
        st.markdown("##### Riesgo según género")
        st.plotly_chart(_barras_genero(df), use_container_width=True,
                        config={"displayModeBar": False})

    # ═══════════════ FILA 2 ═══════════════
    c3, c4 = st.columns(2)
    with c3:
        st.markdown("##### Clasificación por índice de masa corporal")
        st.plotly_chart(_barras_imc(df), use_container_width=True,
                        config={"displayModeBar": False})
    with c4:
        st.markdown("##### Distribución de frecuencia cardiaca")
        st.plotly_chart(_histograma(df, "frecuencia_cardiaca", "bpm"),
                        use_container_width=True, config={"displayModeBar": False})

    # ═══════════════ FILA 3 ═══════════════
    c5, c6 = st.columns(2)
    with c5:
        st.markdown("##### Saturación de oxígeno vs. frecuencia cardiaca")
        st.plotly_chart(_dispersion(df), use_container_width=True,
                        config={"displayModeBar": False})
    with c6:
        st.markdown("##### Matriz de confusión del modelo")
        st.plotly_chart(_matriz_confusion(), use_container_width=True,
                        config={"displayModeBar": False})
        try:
            m = cargar_modelo()["metricas"]
            st.caption(f"Exactitud global **{m['exactitud']:.2%}** · "
                       f"F1 macro **{m['f1_macro']:.3f}** · "
                       f"Validación cruzada **{m['cv5_media']:.2%}**")
        except Exception:
            pass

    # ═══════════════ TABLA RESUMEN ═══════════════
    st.divider()
    st.markdown("##### Promedios clínicos por nivel de riesgo")
    cols = ["imc", "presion_sistolica", "presion_diastolica",
            "frecuencia_cardiaca", "saturacion_oxigeno_pct", "temperatura_corporal_c"]
    existentes = [c for c in cols if c in df.columns]

    resumen = (df.groupby("nivel_riesgo")[existentes].mean().round(2)
                 .reindex([n for n in ORDEN if n in df["nivel_riesgo"].unique()]))
    resumen.insert(0, "Casos", df["nivel_riesgo"].value_counts().reindex(resumen.index))
    resumen.columns = ["Casos", "IMC", "P. sistólica", "P. diastólica",
                       "Frec. cardiaca", "SpO₂ (%)", "Temp. (°C)"][:len(resumen.columns)]
    st.dataframe(resumen, use_container_width=True)

    with st.expander("🔎 Ver los datos crudos"):
        st.dataframe(df, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════
#  CARGA DE DATOS
# ═══════════════════════════════════════════════════════════
@st.cache_data(ttl=60, show_spinner=False)
def _cargar_datos() -> pd.DataFrame:
    """
    Devuelve ÚNICAMENTE las consultas reales de SQLite que ya tienen
    predicción. No hay respaldo con el dataset de entrenamiento: si la base
    no responde o está vacía, esta pantalla no muestra ningún dato.
    """
    df = db.historia_completa()
    if df.empty or "nivel_riesgo" not in df.columns:
        return pd.DataFrame()
    return df[df["nivel_riesgo"].notna()].copy()


# ═══════════════════════════════════════════════════════════
#  GRÁFICOS
# ═══════════════════════════════════════════════════════════
def _donut(conteo, total) -> go.Figure:
    etiquetas = [n for n in ORDEN if n in conteo.index]
    valores = [int(conteo[n]) for n in etiquetas]

    fig = go.Figure(go.Pie(
        labels=etiquetas, values=valores, hole=0.55, sort=False,
        marker=dict(colors=[COLORES[n] for n in etiquetas],
                    line=dict(color="#ffffff", width=2)),
        textinfo="label+percent", textposition="outside",
        hovertemplate="%{label}: %{value:,} casos (%{percent})<extra></extra>"))
    fig.add_annotation(text=f"<b>{total:,}</b><br><span style='font-size:11px'>registros</span>",
                       showarrow=False, font=dict(size=22, color="#0b0b0b"))
    fig.update_layout(height=330, margin=dict(l=0, r=0, t=20, b=0), showlegend=False,
                      paper_bgcolor="#ffffff",
                      font=dict(family="system-ui, sans-serif"))
    return fig


def _barras_genero(df) -> go.Figure:
    tabla = pd.crosstab(df["genero"], df["nivel_riesgo"])
    fig = go.Figure()
    for nivel in ORDEN:
        if nivel in tabla.columns:
            fig.add_trace(go.Bar(
                y=tabla.index, x=tabla[nivel], name=nivel, orientation="h",
                marker=dict(color=COLORES[nivel], line=dict(color="#ffffff", width=2)),
                hovertemplate=f"{nivel}: %{{x:,}} casos<extra></extra>"))
    fig.update_layout(
        barmode="stack", height=330, margin=dict(l=0, r=0, t=20, b=0),
        xaxis=dict(title="Casos", gridcolor="#e1e0d9"),
        yaxis=dict(title=""),
        legend=dict(orientation="h", y=-0.2, x=0),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig


def _barras_imc(df) -> go.Figure:
    if "imc" not in df.columns:
        return go.Figure()
    cats = df["imc"].apply(lambda v: clasificar_imc(v)[0])
    orden_imc = ["Bajo peso", "Normal", "Sobrepeso", "Obesidad"]
    colores = {"Bajo peso": "#86b6ef", "Normal": "#0ca30c",
               "Sobrepeso": "#fab219", "Obesidad": "#d03b3b"}
    conteo = cats.value_counts().reindex(orden_imc).fillna(0)
    total = conteo.sum()

    fig = go.Figure(go.Bar(
        x=orden_imc, y=conteo.values,
        marker=dict(color=[colores[c] for c in orden_imc]),
        text=[f"{int(v):,}<br>{v/total*100:.1f} %" for v in conteo.values],
        textposition="outside", textfont=dict(size=11),
        hovertemplate="%{x}: %{y:,} casos<extra></extra>"))
    fig.update_layout(
        height=330, margin=dict(l=0, r=0, t=30, b=0), showlegend=False,
        yaxis=dict(gridcolor="#e1e0d9", title="Casos"),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig


def _histograma(df, columna, unidad) -> go.Figure:
    if columna not in df.columns:
        return go.Figure()
    fig = go.Figure(go.Histogram(
        x=df[columna].dropna(), nbinsx=20,
        marker=dict(color=COLORES["primario"], line=dict(color="#ffffff", width=1)),
        hovertemplate=f"%{{x}} {unidad}: %{{y}} casos<extra></extra>"))
    fig.update_layout(
        height=330, margin=dict(l=0, r=0, t=20, b=0), showlegend=False,
        xaxis=dict(title=unidad), yaxis=dict(title="Casos", gridcolor="#e1e0d9"),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig


def _dispersion(df) -> go.Figure:
    fig = go.Figure()
    for nivel in ORDEN:
        sub = df[df["nivel_riesgo"] == nivel]
        if sub.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sub["frecuencia_cardiaca"], y=sub["saturacion_oxigeno_pct"],
            mode="markers", name=nivel,
            marker=dict(color=COLORES[nivel], size=7, opacity=0.65,
                        line=dict(color="#ffffff", width=1)),
            hovertemplate="FC %{x} bpm · SpO₂ %{y} %<extra>" + nivel + "</extra>"))
    fig.update_layout(
        height=330, margin=dict(l=0, r=0, t=20, b=0),
        xaxis=dict(title="Frecuencia cardiaca (bpm)", gridcolor="#e1e0d9"),
        yaxis=dict(title="Saturación O₂ (%)", gridcolor="#e1e0d9"),
        legend=dict(orientation="h", y=-0.25, x=0),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig


def _matriz_confusion() -> go.Figure:
    try:
        m = cargar_modelo()["metricas"]
    except Exception:
        return go.Figure()

    traducir = {"Bajo": "Bajo", "Moderado": "Medio", "Alto": "Alto"}
    etiquetas = [traducir.get(e, e) for e in m["etiquetas"]]
    matriz = m["matriz_confusion"]

    # Reordenar a Bajo → Medio → Alto
    idx = [etiquetas.index(n) for n in ORDEN if n in etiquetas]
    orden_et = [etiquetas[i] for i in idx]
    matriz = [[matriz[i][j] for j in idx] for i in idx]

    fig = go.Figure(go.Heatmap(
        z=matriz, x=orden_et, y=orden_et,
        colorscale=[[0, "#eef4fd"], [0.5, "#6da7ec"], [1, "#184f95"]],
        showscale=False, xgap=3, ygap=3,
        text=matriz, texttemplate="%{text}",
        textfont=dict(size=16),
        hovertemplate="Real %{y} → Predicho %{x}: %{z} casos<extra></extra>"))
    fig.update_layout(
        height=330, margin=dict(l=0, r=0, t=30, b=0),
        xaxis=dict(title="Predicho por el modelo", side="top"),
        yaxis=dict(title="Real", autorange="reversed"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig
