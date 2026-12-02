"""paginas/inicio.py — Portada del proyecto"""
import streamlit as st

from config import DB, INTEGRANTES, LOGO_TEC, PROYECTO, TUTORES
from utils.calculos import imagen_base64
from database import db
from modelo.entrenar_modelo import cargar_modelo


def render():
    # ── Encabezado ──
    st.markdown(f"""
    <div style="background:linear-gradient(100deg,#0e2a47,#17b8a6);border-radius:12px;
                padding:26px 30px;color:#fff;display:flex;align-items:center;gap:22px;
                margin-bottom:24px">
      <div style="background:#fff;border-radius:12px;padding:14px 18px;flex-shrink:0;
                  display:flex;align-items:center;justify-content:center">
        <img src="data:image/png;base64,{imagen_base64(LOGO_TEC)}"
             style="width:190px;height:auto;display:block">
      </div>
      <div>
        <div style="font-size:11px;letter-spacing:2.4px;opacity:.85">PROYECTO INTEGRADOR</div>
        <div style="font-size:26px;font-weight:700;letter-spacing:-.6px;margin:3px 0">
            {PROYECTO['nombre_corto']}</div>
        <div style="font-size:14px;opacity:.92">{PROYECTO['nombre_completo']}</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Métricas ──
    try:
        metricas = cargar_modelo()["metricas"]
        exactitud = f"{metricas['exactitud']:.1%}"
    except Exception:
        exactitud = "—"

    n_consultas = db.contar("detalle_historial")
    n_estudiantes = db.contar("estudiante")
    n_medicos = db.contar("medico")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Consultas registradas", f"{n_consultas:,}")
    c2.metric("Estudiantes", f"{n_estudiantes:,}")
    c3.metric("Médicos", f"{n_medicos:,}")
    c4.metric("Precisión del modelo", exactitud, help="Random Forest sobre datos de prueba")

    # ── Descripción ──
    st.subheader("Descripción del proyecto")
    st.write(PROYECTO["descripcion"])

    st.divider()

    # ── Integrantes y tutores ──
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("👥 Integrantes")
        for p in INTEGRANTES:
            st.markdown(
                f"<div style='padding:9px 0;border-bottom:1px solid #f0f0ee'>"
                f"<b>{p['nombre']}</b><br>"
                f"<span style='color:#898781;font-size:12.5px'>{p['rol']}</span></div>",
                unsafe_allow_html=True)

    with col_b:
        st.subheader("🎓 Tutores")
        for p in TUTORES:
            st.markdown(
                f"<div style='padding:9px 0;border-bottom:1px solid #f0f0ee'>"
                f"<b>{p['nombre']}</b><br>"
                f"<span style='color:#898781;font-size:12.5px'>{p['rol']}</span></div>",
                unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("🗄️ Base de datos")
        conectado, mensaje = db.estado_conexion()
        if conectado:
            st.success(f"**Conexión establecida**\n\n`{DB['ruta']}`\n\n{mensaje}")
        else:
            st.error(f"**Sin conexión**\n\n{mensaje}")
            with st.expander("¿Cómo lo soluciono?"):
                st.markdown("""
1. Revisa que exista el archivo indicado en `DB["ruta"]` (config.py), normalmente `database/saludai.db`.
2. Si no existe, créalo con `python database/importar_dump_postgres.py saludai_bd.sql`.
3. Verifica que la carpeta `database/` tenga permisos de escritura.
                """)

    st.divider()

    # ── Arquitectura ──
    st.subheader("⚙️ Arquitectura del sistema")
    a, b, c, d = st.columns(4)
    bloques = [
        (a, "📟", "ESP32", "Captura SpO₂, frecuencia cardiaca y temperatura por puerto serial"),
        (b, "🐍", "Python + Streamlit", "Interfaz, validaciones y cálculo de IMC y presión media"),
        (c, "🌲", "Random Forest", "Clasifica el riesgo en Bajo, Medio o Alto"),
        (d, "🗄️", "SQLite", "Almacena médicos, estudiantes, consultas y predicciones"),
    ]
    for col, icono, titulo, texto in bloques:
        with col:
            st.markdown(
                f"<div style='background:#f7f9fc;border:1px solid rgba(11,11,11,.10);"
                f"border-radius:10px;padding:16px;height:150px'>"
                f"<div style='font-size:26px'>{icono}</div>"
                f"<b style='font-size:13.5px'>{titulo}</b>"
                f"<p style='font-size:12px;color:#52514e;margin-top:6px'>{texto}</p></div>",
                unsafe_allow_html=True)
