"""
═══════════════════════════════════════════════════════════════════
  SaludAI-BD — Plataforma Inteligente de Salud Predictiva
  Punto de entrada de la aplicación.

  Ejecutar:   streamlit run app.py
═══════════════════════════════════════════════════════════════════
"""
from pathlib import Path

import streamlit as st

from config import DB, LOGO, PROYECTO, SERIAL
from utils.calculos import imagen_base64
from database import db
from paginas import estudiante, inicio, medico, reportes, signos_vitales

# ─────────────────────────────────────────────────────────────
#  CONFIGURACIÓN DE LA PÁGINA
# ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=PROYECTO["nombre_corto"],
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────
#  ESTILOS
# ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .stApp { background: #ffffff; }
  section[data-testid="stSidebar"] {
      background: linear-gradient(180deg, #0e2a47, #12365c);
  }
  section[data-testid="stSidebar"] * { color: #dbe6f2; }
  section[data-testid="stSidebar"] h1,
  section[data-testid="stSidebar"] h2,
  section[data-testid="stSidebar"] h3 { color: #ffffff; }

  /* Botones del menú lateral */
  section[data-testid="stSidebar"] .stButton > button {
      width: 100%; text-align: left; background: transparent;
      border: none; color: #cfe0f2; padding: 10px 12px;
      border-radius: 8px; font-size: 15px; transition: .15s;
  }
  section[data-testid="stSidebar"] .stButton > button:hover {
      background: rgba(255,255,255,.10); color: #ffffff;
  }
  section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
      background: #17b8a6; color: #04231f; font-weight: 600;
  }

  /* Tarjetas de métrica */
  div[data-testid="stMetric"] {
      background: #f7f9fc; border: 1px solid rgba(11,11,11,.10);
      border-left: 3px solid #2a78d6; border-radius: 8px; padding: 14px 16px;
  }
  h1 { letter-spacing: -.5px; }
  .stTabs [data-baseweb="tab"] { font-size: 15px; }
  footer, #MainMenu, div[data-testid="stToolbar"] { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────
#  ESTADO DE SESIÓN
# ─────────────────────────────────────────────────────────────
if "pagina" not in st.session_state:
    st.session_state.pagina = "Inicio"
if "bd_inicializada" not in st.session_state:
    st.session_state.bd_inicializada = False

MENU = [
    ("Inicio",               "🏠"),
    ("Médico",               "👨‍⚕️"),
    ("Datos del Estudiante", "📋"),
    ("Signos Vitales & IA",  "💓"),
    ("Reportes",             "📊"),
]


# ─────────────────────────────────────────────────────────────
#  BARRA LATERAL
# ─────────────────────────────────────────────────────────────
with st.sidebar:
    if LOGO.exists():
        # Tarjeta blanca redondeada: el logo tiene partes azul marino que
        # se perderían sobre el fondo oscuro de la barra lateral.
        st.markdown(
            f"<div style='display:flex;justify-content:center;margin:4px 0 10px'>"
            f"  <div style='background:#ffffff;border-radius:18px;padding:12px;"
            f"              width:112px;height:112px;display:flex;"
            f"              align-items:center;justify-content:center;"
            f"              box-shadow:0 4px 14px rgba(0,0,0,.22)'>"
            f"    <img src='data:image/png;base64,{imagen_base64(LOGO)}'"
            f"         style='width:100%;height:auto;display:block'>"
            f"  </div>"
            f"</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align:center;font-size:56px'>🏥</div>",
                    unsafe_allow_html=True)

    st.markdown(
        f"<h2 style='text-align:center;margin:6px 0 2px;font-size:20px'>"
        f"{PROYECTO['nombre_corto']}</h2>"
        f"<p style='text-align:center;font-size:11px;color:#8fb0d4;margin:0 0 18px'>"
        f"{PROYECTO['nombre_completo']}</p>",
        unsafe_allow_html=True)

    st.markdown("<p style='font-size:11px;letter-spacing:1.5px;color:#7fa3cc;"
                "margin-bottom:4px'>NAVEGACIÓN</p>", unsafe_allow_html=True)

    for nombre, icono in MENU:
        activo = st.session_state.pagina == nombre
        if st.button(f"{icono}  {nombre}", key=f"nav_{nombre}",
                     type="primary" if activo else "secondary"):
            st.session_state.pagina = nombre
            st.rerun()

    st.markdown("<hr style='border-color:rgba(255,255,255,.15);margin:18px 0 12px'>",
                unsafe_allow_html=True)

    # ── Estado de la base SQLite ──
    conectado, mensaje = db.estado_conexion()
    if conectado:
        st.markdown(
            "<div style='background:rgba(12,163,12,.16);color:#7ee87e;padding:5px 10px;"
            "border-radius:20px;font-size:11px;font-weight:600;display:inline-block'>"
            "● SQLite conectado</div>", unsafe_allow_html=True)
        st.markdown(
            f"<p style='font-size:10.5px;color:#8fb0d4;margin-top:8px;font-family:monospace'>"
            f"{Path(DB['ruta']).name}</p>", unsafe_allow_html=True)

        if not st.session_state.bd_inicializada:
            ok, msg = db.inicializar_bd()
            st.session_state.bd_inicializada = ok
    else:
        st.markdown(
            "<div style='background:rgba(208,59,59,.18);color:#ffb3b3;padding:5px 10px;"
            "border-radius:20px;font-size:11px;font-weight:600;display:inline-block'>"
            "● Sin conexión a BD</div>", unsafe_allow_html=True)
        with st.expander("Ver detalle"):
            st.caption(mensaje)
            st.caption("Revisa host, usuario y contraseña en **config.py**")

    # ── Estado del ESP32 ──
    from utils import serial_esp32
    puertos = serial_esp32.puertos_disponibles()
    if SERIAL["puerto"] in puertos:
        color, texto = "#7ee87e", f"● {SERIAL['puerto']} · {SERIAL['baudios']}"
    else:
        color, texto = "#ffb3b3", f"○ {SERIAL['puerto']} no detectado"
    st.markdown(
        f"<p style='font-size:11px;margin-top:10px'>ESP32 "
        f"<span style='color:{color};font-family:monospace'>{texto}</span></p>",
        unsafe_allow_html=True)

    st.markdown(
        f"<p style='font-size:10px;color:#8fb0d4;opacity:.6;margin-top:16px'>"
        f"v1.0 · {PROYECTO['periodo']}</p>", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────
#  ENRUTADOR
# ─────────────────────────────────────────────────────────────
PAGINAS = {
    "Inicio":               inicio.render,
    "Médico":               medico.render,
    "Datos del Estudiante": estudiante.render,
    "Signos Vitales & IA":  signos_vitales.render,
    "Reportes":             reportes.render,
}

PAGINAS[st.session_state.pagina]()
