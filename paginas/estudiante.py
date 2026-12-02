"""paginas/estudiante.py — Datos clínicos del estudiante (consulta médica)"""
from datetime import date

import plotly.graph_objects as go
import streamlit as st

from database import db
from paginas.medico import _buscadores
from utils.calculos import (calcular_imc, clasificar_imc, clasificar_presion,
                            presion_arterial_media, presion_pulso)


def render():
    st.title("Datos del Estudiante — Consulta Médica")
    st.caption("Registro antropométrico y clínico. El IMC se calcula automáticamente "
               "a partir del peso y la talla.")

    # ═══════════════════════════════════════════════════════
    #  BÚSQUEDA POR CÉDULA — es la única forma de elegir
    # ═══════════════════════════════════════════════════════
    est, med = _buscadores("c", "Médico responsable")
    if est is None or med is None:
        return

    codigo_estu = est["codigo_estu"]
    codigo_medico = med["codigo_medico"]
    genero_est = est["genero"]
    edad_est = est["edad"]
    sel_est = f"{est['codigo_estu']} — {est['nombre']} {est['apellido']}"

    st.divider()

    izq, der = st.columns([1.2, 1])

    # ═══════════════════════════════════════════════════════
    #  FORMULARIO
    # ═══════════════════════════════════════════════════════
    with izq:
        st.markdown("##### 📝 Datos de la consulta")

        c1, c2 = st.columns(2)
        peso = c1.number_input("Peso (kg) *", 20.0, 250.0, 58.4, 0.1, format="%.1f")
        talla = c2.number_input("Talla (m) *", 0.80, 2.50, 1.62, 0.01, format="%.2f")

        # ── IMC en vivo ──
        imc = calcular_imc(peso, talla)
        cat_imc, color_imc = clasificar_imc(imc)
        st.markdown(
            f"<div style='background:{color_imc}1a;border:1px solid {color_imc};"
            f"border-radius:8px;padding:12px 15px;margin:4px 0 14px'>"
            f"<span style='font-size:11.5px;color:#52514e'>IMC — CALCULADO AUTOMÁTICAMENTE</span><br>"
            f"<b style='font-size:22px;color:{color_imc}'>{imc} kg/m²</b>"
            f"<span style='font-size:14px;color:{color_imc}'> · {cat_imc}</span></div>",
            unsafe_allow_html=True)

        c3, c4 = st.columns(2)
        sistolica = c3.number_input("Presión sistólica (mmHg) *", 70, 220, 118, 1)
        diastolica = c4.number_input("Presión diastólica (mmHg) *", 40, 140, 76, 1)

        pulso = presion_pulso(sistolica, diastolica)
        pam = presion_arterial_media(sistolica, diastolica)
        cat_pa, color_pa = clasificar_presion(sistolica, diastolica)

        motivo = st.text_area(
            "Motivo de consulta *", height=90,
            placeholder="Chequeo preventivo semestral. Refiere fatiga leve…")

        fecha = st.date_input("Fecha de la atención *", value=date.today())

        if st.button("💾  Guardar consulta y continuar a Signos Vitales →",
                     type="primary", use_container_width=True):
            if not motivo.strip():
                st.error("El motivo de consulta es obligatorio")
            elif diastolica >= sistolica:
                st.error("La presión diastólica no puede ser mayor o igual a la sistólica")
            else:
                ok, msg, cod_detalle = db.insertar_consulta({
                    "codigo_estu": codigo_estu, "codigo_medico": codigo_medico,
                    "peso_kg": peso, "altura_m": talla,
                    "presion_sistolica": sistolica, "presion_diastolica": diastolica,
                    "motivo_consulta": motivo.strip(), "fecha_consulta": fecha,
                })
                if ok:
                    st.success(msg)
                    # Se pasa a la página de signos vitales
                    st.session_state.consulta_actual = {
                        "cod_detalle": cod_detalle,
                        "estudiante": sel_est,
                        "genero": genero_est,
                        "edad": int(edad_est),
                        "peso_kg": peso, "altura_m": talla, "imc": imc,
                        "presion_sistolica": sistolica, "presion_diastolica": diastolica,
                        "presion_pulso": pulso, "presion_arterial_media": pam,
                    }
                    st.info("Consulta lista. Abre **Signos Vitales & IA** para leer el ESP32 "
                            "y predecir el riesgo.")
                else:
                    st.error(msg)

    # ═══════════════════════════════════════════════════════
    #  PANEL DERECHO
    # ═══════════════════════════════════════════════════════
    with der:
        st.markdown("##### 📐 Cálculo del IMC")
        st.code(f"""imc = peso_kg / (talla_m ** 2)
    = {peso} / ({talla} ** 2)
    = {imc} kg/m²""", language="python")

        st.plotly_chart(_grafico_imc(imc), use_container_width=True,
                        config={"displayModeBar": False})

        st.markdown("##### 🩺 Resumen")
        m1, m2, m3 = st.columns(3)
        m1.metric("IMC", f"{imc}", cat_imc)
        m2.metric("Presión", f"{sistolica}/{diastolica}", cat_pa)
        m3.metric("P. media", f"{pam}", f"pulso {pulso}")

        st.markdown("##### 🕓 Historial de este estudiante")
        hist = db.consultas_de_estudiante(codigo_estu)
        if hist.empty:
            st.caption("Sin consultas previas registradas.")
        else:
            vista = hist[["fecha_consulta", "imc", "presion_sistolica",
                          "presion_diastolica", "nivel_riesgo"]].copy()
            vista["Presión"] = (vista.presion_sistolica.astype(str) + "/" +
                                vista.presion_diastolica.astype(str))
            vista = vista[["fecha_consulta", "imc", "Presión", "nivel_riesgo"]]
            vista.columns = ["Fecha", "IMC", "Presión", "Riesgo"]
            st.dataframe(vista.head(10), use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════
#  GRÁFICO — escala del IMC
# ═══════════════════════════════════════════════════════════
def _grafico_imc(imc: float) -> go.Figure:
    tramos = [(12, 18.5, "#86b6ef", "Bajo peso"),
              (18.5, 25, "#0ca30c", "Normal"),
              (25, 30, "#fab219", "Sobrepeso"),
              (30, 42, "#d03b3b", "Obesidad")]

    fig = go.Figure()
    for inicio, fin, color, etiqueta in tramos:
        fig.add_trace(go.Bar(
            x=[fin - inicio], y=["IMC"], base=inicio, orientation="h",
            marker=dict(color=color, line=dict(color="#ffffff", width=2)),
            name=etiqueta, hovertemplate=f"{etiqueta}: {inicio}–{fin}<extra></extra>"))

    fig.add_vline(x=min(max(imc, 12), 42), line=dict(color="#0b0b0b", width=3),
                  annotation_text=f"  {imc}", annotation_position="top",
                  annotation_font=dict(size=13, color="#0b0b0b"))

    fig.update_layout(
        barmode="stack", height=150, showlegend=True,
        margin=dict(l=0, r=0, t=28, b=0),
        xaxis=dict(range=[12, 42], title="kg/m²", showgrid=False),
        yaxis=dict(showticklabels=False),
        legend=dict(orientation="h", y=-0.45, x=0, font=dict(size=11)),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(family="system-ui, sans-serif"))
    return fig
