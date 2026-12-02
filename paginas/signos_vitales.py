"""paginas/signos_vitales.py — Lectura del ESP32 (COM3) y predicción Random Forest"""
import plotly.graph_objects as go
import streamlit as st

from config import COLORES, RANGOS, SERIAL
from database import db
from modelo.entrenar_modelo import predecir
from utils import serial_esp32
from utils.calculos import evaluar_signo, genero_a_numero

ETIQUETAS_ES = {
    "edad": "Edad",
    "frecuencia_cardiaca": "Frecuencia cardiaca",
    "saturacion_oxigeno_pct": "Saturación de oxígeno",
    "temperatura_corporal_c": "Temperatura corporal",
    "presion_sistolica": "Presión sistólica",
    "presion_diastolica": "Presión diastólica",
    "presion_pulso": "Presión de pulso",
    "presion_arterial_media": "Presión arterial media",
    "peso_kg": "Peso",
    "altura_m": "Altura",
    "imc": "IMC",
    "genero_num": "Género",
}


def render():
    st.title("Signos Vitales & Predicción con IA")
    st.caption(f"Lectura en tiempo real desde la placa ESP32 por el puerto "
               f"**{SERIAL['puerto']}** y clasificación del riesgo mediante Random Forest.")

    if "lectura" not in st.session_state:
        st.session_state.lectura = None
    if "historial_lecturas" not in st.session_state:
        st.session_state.historial_lecturas = []

    izq, der = st.columns([1, 2])

    with izq:
        _panel_esp32()

    with der:
        _panel_lectura()

    st.divider()
    _panel_prediccion()


# ═══════════════════════════════════════════════════════════
#  PANEL IZQUIERDO — CONEXIÓN SERIAL
# ═══════════════════════════════════════════════════════════
def _panel_esp32():
    st.markdown("##### 📟 ESP32 — Conexión Serial")

    puertos = serial_esp32.puertos_disponibles()
    if puertos:
        idx = puertos.index(SERIAL["puerto"]) if SERIAL["puerto"] in puertos else 0
        puerto = st.selectbox("Puerto serial", puertos, index=idx)
        st.success(f"Puertos detectados: {', '.join(puertos)}")
    else:
        puerto = st.text_input("Puerto serial", value=SERIAL["puerto"])
        st.warning("No se detectó ningún puerto serial. Revisa el cable USB "
                   "y que el driver CP210x / CH340 esté instalado.")

    st.caption(f"Velocidad: **{SERIAL['baudios']}** baudios · Placa: ESP32 DevKit v1")

    if st.button("🔌  Leer sensor", type="primary", use_container_width=True):
        st.warning("🖐️ **Mantén el dedo sobre el sensor sin moverlo** "
                   "durante toda la lectura. El circuito sigue funcionando "
                   "normalmente: la app solo escucha, no lo reinicia.")
        with st.spinner(f"Escuchando {puerto} durante {SERIAL['segundos_espera']} s… "
                        "no sueltes el dedo"):
            datos, msg = serial_esp32.leer_una_lectura(puerto=puerto)
        if datos:
            st.session_state.lectura = datos
            st.session_state.historial_lecturas.append(datos)
            st.session_state.historial_lecturas = st.session_state.historial_lecturas[-20:]
            st.success(msg)
        else:
            st.error(msg)

 

    st.caption("Python abre el puerto con `pyserial`, lee cada línea del "
               "`Serial.println()` del sketch y la guarda en `lectura_iot`.")


# ═══════════════════════════════════════════════════════════
#  PANEL DERECHO — LECTURA ACTUAL
# ═══════════════════════════════════════════════════════════
def _panel_lectura():
    lectura = st.session_state.lectura

    if lectura is None:
        st.info("👈 Coloca el dedo sobre el sensor MAX30102 y presiona **Leer sensor** "
                "para obtener los signos vitales desde el ESP32 por el puerto serial.")
        return

    spo2, bpm, temp = lectura["spo2"], lectura["bpm"], lectura["temp"]

    c1, c2, c3 = st.columns(3)
    for col, valor, unidad, clave, titulo in (
            (c1, spo2, "%", "saturacion_oxigeno_pct", "Saturación de oxígeno"),
            (c2, bpm, "bpm", "frecuencia_cardiaca", "Frecuencia cardiaca"),
            (c3, temp, "°C", "temperatura_corporal_c", "Temperatura corporal")):
        minimo, maximo = RANGOS[clave]
        estado, color = evaluar_signo(valor, minimo, maximo)
        with col:
            st.markdown(
                f"<div style='background:#ffffff;border:1px solid rgba(11,11,11,.10);"
                f"border-radius:10px;padding:18px 12px;text-align:center'>"
                f"<div style='font-size:11px;color:#898781;letter-spacing:.6px'>"
                f"{titulo.upper()}</div>"
                f"<div style='font-size:38px;font-weight:600;color:{color};"
                f"letter-spacing:-1.5px;margin:2px 0'>{valor}"
                f"<span style='font-size:17px'> {unidad}</span></div>"
                f"<div style='font-size:11.5px;color:#898781'>{estado} · "
                f"rango {minimo}–{maximo}</div></div>", unsafe_allow_html=True)

    # ── Gráfico de monitoreo ──
    if len(st.session_state.historial_lecturas) > 1:
        st.markdown("##### 📈 Monitoreo — últimas lecturas")
        st.plotly_chart(_grafico_monitoreo(st.session_state.historial_lecturas),
                        use_container_width=True, config={"displayModeBar": False})

    if st.button("💾  Guardar signos vitales en SQLite"):
        cod_detalle = st.session_state.get("consulta_actual", {}).get("cod_detalle")
        ok, msg, cod_lectura = db.insertar_signos(
            spo2, bpm, temp, cod_detalle=cod_detalle,
            origen="ESP32" if lectura.get("puerto") not in ("SIMULADO", "MANUAL")
            else lectura.get("puerto"),
            puerto=lectura.get("puerto"))
        if ok:
            st.session_state.cod_lectura = cod_lectura
            st.success(msg)
        else:
            st.error(msg)


def _grafico_monitoreo(historial) -> go.Figure:
    x = list(range(1, len(historial) + 1))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=[h["bpm"] for h in historial], name="Frecuencia cardiaca (bpm)",
        mode="lines+markers", line=dict(color=COLORES["primario"], width=2),
        marker=dict(size=7)))
    fig.add_trace(go.Scatter(
        x=x, y=[h["spo2"] for h in historial], name="Saturación O₂ (%)",
        mode="lines+markers", line=dict(color="#1baf7a", width=2),
        marker=dict(size=7)))
    fig.update_layout(
        height=250, margin=dict(l=0, r=0, t=10, b=0),
        xaxis=dict(title="Lectura nº", showgrid=False),
        yaxis=dict(gridcolor="#e1e0d9"),
        legend=dict(orientation="h", y=-0.28, x=0),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif", size=12))
    return fig


# ═══════════════════════════════════════════════════════════
#  PREDICCIÓN
# ═══════════════════════════════════════════════════════════
def _panel_prediccion():
    st.subheader("🤖 Predicción de riesgo — Random Forest")

    lectura = st.session_state.lectura
    consulta = st.session_state.get("consulta_actual")

    if lectura is None:
        st.info("Primero obtén una lectura de signos vitales.")
        return

    if consulta is None:
        st.warning("No hay una consulta activa. Ve a **Datos del Estudiante**, "
                   "guarda una consulta y vuelve aquí. Mientras tanto puedes usar "
                   "los valores de ejemplo de abajo.")
        with st.expander("Usar datos antropométricos de ejemplo"):
            e1, e2 = st.columns(2)
            peso = e1.number_input("Peso (kg)", 20.0, 250.0, 58.4, 0.1)
            talla = e2.number_input("Talla (m)", 0.8, 2.5, 1.62, 0.01)
            e3, e4 = st.columns(2)
            sist = e3.number_input("Sistólica", 70, 220, 118)
            diast = e4.number_input("Diastólica", 40, 140, 76)
            e5, e6 = st.columns(2)
            genero = e5.selectbox("Género", ["Masculino", "Femenino"], index=1)
            edad_m = e6.number_input("Edad", 5, 99, 20, 1)
            consulta = {
                "cod_detalle": None, "genero": genero,
                "edad": int(edad_m),
                "peso_kg": peso, "altura_m": talla,
                "imc": round(peso / (talla ** 2), 2),
                "presion_sistolica": sist, "presion_diastolica": diast,
                "presion_pulso": sist - diast,
                "presion_arterial_media": round((sist + 2 * diast) / 3, 2),
            }

    # ── Vector de entrada ──
    entrada = {
        "edad":                   consulta.get("edad", 20),
        "frecuencia_cardiaca":    lectura["bpm"],
        "saturacion_oxigeno_pct": lectura["spo2"],
        "temperatura_corporal_c": lectura["temp"],
        "presion_sistolica":      consulta["presion_sistolica"],
        "presion_diastolica":     consulta["presion_diastolica"],
        "presion_pulso":          consulta["presion_pulso"],
        "presion_arterial_media": consulta["presion_arterial_media"],
        "peso_kg":                consulta["peso_kg"],
        "altura_m":               consulta["altura_m"],
        "imc":                    consulta["imc"],
        "genero_num":             genero_a_numero(consulta.get("genero", "Femenino")),
    }

    try:
        resultado = predecir(entrada)
    except Exception as e:
        st.error(f"No se pudo ejecutar el modelo: {e}\n\n"
                 "Ejecuta `python modelo/entrenar_modelo.py` para regenerarlo.")
        return

    nivel = resultado["nivel"]
    probs = resultado["probabilidades"]
    color = COLORES[nivel]

    c1, c2, c3 = st.columns([1, 1, 1.1])

    # ── Velocímetro ──
    with c1:
        st.markdown("###### Nivel de riesgo predicho")
        st.plotly_chart(_gauge(probs), use_container_width=True,
                        config={"displayModeBar": False})
        st.markdown(
            f"<div style='text-align:center'>"
            f"<div style='font-size:23px;font-weight:700;color:{color}'>"
            f"RIESGO {nivel.upper()}</div>"
            f"<div style='font-size:12.5px;color:#52514e'>Confianza del modelo: "
            f"<b>{resultado['confianza']:.1f} %</b></div></div>",
            unsafe_allow_html=True)

        recomendaciones = {
            "Bajo":  ("success", "Sin señales de alerta. Control de rutina en 6 meses."),
            "Medio": ("warning", "Se recomienda seguimiento en 30 días y control de "
                                 "presión arterial y peso."),
            "Alto":  ("error",   "Derivación a valoración médica prioritaria. "
                                 "Repetir la toma de signos vitales."),
        }
        tipo, texto = recomendaciones[nivel]
        getattr(st, tipo)(texto)

    # ── Probabilidades ──
    with c2:
        st.markdown("###### Probabilidad por categoría")
        st.plotly_chart(_barras_probabilidad(probs), use_container_width=True,
                        config={"displayModeBar": False})
        st.caption("Salida de `rf.predict_proba(X)` — las tres probabilidades suman 100 %.")

    # ── Importancias ──
    with c3:
        st.markdown("###### Variables que más pesan en la decisión")
        st.plotly_chart(_barras_importancia(resultado["importancias"]),
                        use_container_width=True, config={"displayModeBar": False})

    # ── Vector enviado ──
    with st.expander("🧾 Ver el vector exacto que recibió el modelo"):
        origen = {"edad": "Formulario", "frecuencia_cardiaca": "ESP32", "saturacion_oxigeno_pct": "ESP32",
                  "temperatura_corporal_c": "ESP32", "imc": "Calculado",
                  "presion_pulso": "Calculado", "presion_arterial_media": "Calculado"}
        st.dataframe({
            "Variable": [ETIQUETAS_ES.get(k, k) for k in entrada],
            "Columna": list(entrada.keys()),
            "Valor": [str(v) for v in entrada.values()],
            "Origen": [origen.get(k, "Formulario") for k in entrada],
        }, use_container_width=True, hide_index=True)

    # ── Guardar ──
    if st.button("💾  Guardar predicción en SQLite", type="primary"):
        ok, msg = db.insertar_prediccion(
            nivel, probs["Bajo"], probs["Medio"], probs["Alto"],
            cod_lectura=st.session_state.get("cod_lectura"))
        (st.success if ok else st.error)(msg)


# ═══════════════════════════════════════════════════════════
#  GRÁFICOS
# ═══════════════════════════════════════════════════════════
def _gauge(probs: dict) -> go.Figure:
    """Velocímetro: 0–33 Bajo, 33–66 Medio, 66–100 Alto."""
    puntaje = probs["Bajo"] * 0.165 + probs["Medio"] * 0.50 + probs["Alto"] * 0.835

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(puntaje, 1),
        number={"suffix": " pts", "font": {"size": 24, "color": "#0b0b0b"}},
        gauge={
            "axis": {"range": [0, 100], "tickvals": [0, 33, 66, 100],
                     "tickfont": {"size": 10, "color": "#898781"}},
            "bar": {"color": "#0b0b0b", "thickness": 0.25},
            "borderwidth": 0,
            "steps": [
                {"range": [0, 33],   "color": COLORES["Bajo"]},
                {"range": [33, 66],  "color": COLORES["Medio"]},
                {"range": [66, 100], "color": COLORES["Alto"]},
            ],
        }))
    # Etiquetas de las zonas, fuera del arco para que no se corten
    for x, texto, color in ((0.10, "BAJO", COLORES["Bajo"]),
                            (0.50, "MEDIO", COLORES["Medio"]),
                            (0.90, "ALTO", COLORES["Alto"])):
        fig.add_annotation(x=x, y=-0.02, xref="paper", yref="paper", text=texto,
                           showarrow=False, font=dict(size=10, color=color, family="system-ui"))
    fig.update_layout(height=230, margin=dict(l=45, r=45, t=20, b=24),
                      paper_bgcolor="#ffffff",
                      font=dict(family="system-ui, sans-serif"))
    return fig


def _barras_probabilidad(probs: dict) -> go.Figure:
    orden = ["Bajo", "Medio", "Alto"]
    valores = [probs[k] for k in orden]
    fig = go.Figure(go.Bar(
        x=valores, y=orden, orientation="h", width=0.55,
        marker=dict(color=[COLORES[k] for k in orden]),
        text=[f" {v:.1f} %" for v in valores], textposition="outside",
        cliponaxis=False, textfont=dict(size=13, color="#0b0b0b"),
        hovertemplate="%{y}: %{x:.2f} %<extra></extra>"))
    fig.update_layout(
        height=230, margin=dict(l=0, r=70, t=10, b=0), showlegend=False,
        xaxis=dict(range=[0, 100], showgrid=False, showticklabels=False, fixedrange=True),
        yaxis=dict(categoryorder="array", categoryarray=orden[::-1],
                   tickfont=dict(size=13)),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig


def _barras_importancia(importancias: list) -> go.Figure:
    top = importancias[:8][::-1]
    valores = [d["importancia"] * 100 for d in top]
    fig = go.Figure(go.Bar(
        x=valores,
        y=[ETIQUETAS_ES.get(d["variable"], d["variable"]) for d in top],
        orientation="h", width=0.62, marker=dict(color=COLORES["primario"]),
        text=[f" {v:.1f} %" for v in valores],
        textposition="outside", cliponaxis=False,
        textfont=dict(size=11, color="#52514e"),
        hovertemplate="%{y}: %{x:.2f} %<extra></extra>"))
    fig.update_layout(
        height=280, margin=dict(l=0, r=60, t=10, b=0), showlegend=False,
        xaxis=dict(range=[0, max(valores) * 1.02], showgrid=False,
                   showticklabels=False, fixedrange=True),
        yaxis=dict(tickfont=dict(size=11)),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig
