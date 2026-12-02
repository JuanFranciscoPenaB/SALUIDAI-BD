"""
config.py — Configuración central de SaludAI-BD
================================================
EDITA ESTE ARCHIVO. Todo lo que cambia entre computadoras está aquí.
"""
import os
from pathlib import Path

# ─────────────────────────────────────────────────────────────
# 1. DATOS DEL PROYECTO  ← CAMBIA LOS NOMBRES AQUÍ
# ─────────────────────────────────────────────────────────────
PROYECTO = {
    "nombre_corto": "SaludAI-BD",
    "nombre_completo": "Inteligencia Artificial Al Servicio De Tu Salud",
    "institucion": "Instituto Tecnológico Superior",
    "carrera": "Tecnología Superior en Desarrollo de Software",
    "periodo": "2026",
    "descripcion": (
        "SaludAI-BD integra la captura de signos vitales mediante una placa ESP32 "
        "(saturación de oxígeno, frecuencia cardiaca y temperatura corporal) con un "
        "modelo de Random Forest entrenado sobre datos clínicos históricos, almacenando "
        "toda la información en SQLite para generar predicciones de riesgo en salud "
        "y reportes estadísticos institucionales."
    ),
}

INTEGRANTES = [
    {"nombre": "Juan Francisco Peña B", "rol": "Hardware ESP32 / IoT/ Desarrollo Backend / Base de Datos"},
    {"nombre": "Mario Freddy  Molina Estrella", "rol": "Modelado Machine Learning"},
    {"nombre": "Arturo Santiago  Molina Leon", "rol": "Frontend / Streamlit"},
    
]

TUTORES = [
    {"nombre": "Mgtr. Verónica Paulina Chimbo Coronel", "rol": "Tutor Académico"},
    {"nombre": "Mgrt. Jéssica Elizabeth Pinos Pinos ", "rol": "Tutor Técnico"},
]

# ─────────────────────────────────────────────────────────────
# 2. SQLITE  ← la base es un solo archivo, sin servidor ni contraseña
# ─────────────────────────────────────────────────────────────
DB = {
    "ruta": os.getenv("DB_RUTA", str(Path(__file__).parent / "database" / "saludai.db")),
}

# ─────────────────────────────────────────────────────────────
# 3. ESP32 — PUERTO SERIAL  ← CAMBIA EL PUERTO SI NO ES COM3
# ─────────────────────────────────────────────────────────────
SERIAL = {
    # Windows: COM3 · Linux: /dev/ttyUSB0 · Mac: /dev/cu.usbserial-0001
    "puerto":   os.getenv("ESP32_PORT", "COM3"),
    "baudios":  115200,     # debe coincidir con el Serial.begin() del sketch

    "timeout":  2.0,        # segundos de espera por cada línea
    # Tu sketch imprime un bloque completo cada ~2 s (100 muestras del
    # MAX30102 + delay). 12 s da margen para 4–5 bloques.
    # ¿Por qué 35 segundos y no menos?
    # Tu sketch tarda ~6 s en cada bloque (el MAX30102 junta 100 muestras a
    # 25/s = 4 s, más DS18B20, DHT22 y el delay final), y al abrir el puerto
    # el ESP32 se reinicia y gasta otros ~4.5 s en el setup.
    # El PRIMER bloque llega a los ~10.5 s. Con 12 s solo alcanzaba a leer uno,
    # y si en ese justo momento el dedo no estaba estable, fallaba.
    # Con 35 s entran unos 5 bloques: basta con que UNO salga bien.
    "segundos_espera": 35,

    # El DS18B20 mide la temperatura de la PIEL, más baja que la corporal.
    # Compara una lectura con un termómetro clínico y pon aquí la diferencia.
    # Ejemplo: si el DS18B20 marca 34.5 y el termómetro 36.5, escribe 2.0.
    "ajuste_temperatura": 0.0,
}

# ─────────────────────────────────────────────────────────────
# 4. MODELO
# ─────────────────────────────────────────────────────────────
BASE_DIR    = Path(__file__).parent
MODELO_PKL  = BASE_DIR / "modelo" / "modelo_rf.pkl"
DATASET     = BASE_DIR / "modelo" / "Datos_Clinicos.xlsx"
LOGO        = BASE_DIR / "assets" / "logo_saludai_icono.png"   # barra lateral
LOGO_TEC    = BASE_DIR / "assets" / "logo_tec_azuay.png"       # banner de Inicio

# Orden EXACTO de las columnas que espera el modelo. No lo cambies
# sin volver a ejecutar modelo/entrenar_modelo.py
FEATURES = [
    "edad",
    "frecuencia_cardiaca",
    "saturacion_oxigeno_pct",
    "temperatura_corporal_c",
    "presion_sistolica",
    "presion_diastolica",
    "presion_pulso",
    "presion_arterial_media",
    "peso_kg",
    "altura_m",
    "imc",
    "genero_num",
]

# El dataset trae "Moderado"; en la interfaz lo mostramos como "Medio"
ETIQUETAS = {"Bajo": "Bajo", "Moderado": "Medio", "Alto": "Alto"}

# ─────────────────────────────────────────────────────────────
# 5. COLORES (paleta accesible, validada para daltonismo)
# ─────────────────────────────────────────────────────────────
COLORES = {
    "Bajo":   "#0ca30c",
    "Medio":  "#fab219",
    "Alto":   "#d03b3b",
    "primario":  "#2a78d6",
    "acento":    "#17b8a6",
    "oscuro":    "#0e2a47",
    "gris":      "#898781",
}

# Rangos clínicos de referencia (para las alertas de la interfaz)
RANGOS = {
    "saturacion_oxigeno_pct": (95.0, 100.0),
    "frecuencia_cardiaca":    (60, 100),
    "temperatura_corporal_c": (36.0, 37.2),
    "presion_sistolica":      (90, 130),
    "presion_diastolica":     (60, 85),
}

OPCIONES = {
    # La base guarda el genero como ENUM genero_tipo ('M','F'): solo estas dos.
    "genero":      ["Masculino", "Femenino"],
    "tipo_sangre": ["No registra", "O+", "O-", "A+", "A-",
                    "B+", "B-", "AB+", "AB-"],
}

# Traduccion entre lo que se ve en pantalla y lo que acepta la base
GENERO_BD  = {"Masculino": "M", "Femenino": "F"}
GENERO_APP = {"M": "Masculino", "F": "Femenino"}
RIESGO_BD  = {"Bajo": "BAJO", "Medio": "MEDIO", "Alto": "ALTO"}
RIESGO_APP = {"BAJO": "Bajo", "MEDIO": "Medio", "ALTO": "Alto"}


# Catalogos institucionales: codigos fijos para las tablas maestras.
# Se siembran una sola vez con database.db.sembrar_catalogos().
CATALOGOS = {
    "provincia": [
        ("P01", "AZUAY"),
        ("P02", "BOLIVAR"),
        ("P03", "CARCHI"),
        ("P04", "CAÑAR"),
        ("P05", "CHIMBORAZO"),
        ("P06", "COTOPAXI"),
        ("P07", "EL ORO"),
        ("P08", "ESMERALDAS"),
        ("P09", "GUAYAS"),
        ("P10", "IMBABURA"),
        ("P11", "LOJA"),
        ("P12", "LOS RIOS"),
        ("P13", "MANABI"),
        ("P14", "MORONA SANTIAGO"),
        ("P15", "NAPO"),
        ("P16", "NO APLICA"),
        ("P17", "ORELLANA"),
        ("P18", "PICHINCHA"),
        ("P19", "SANTA ELENA"),
        ("P20", "SANTO DOMINGO DE LOS TSACHILAS"),
        ("P21", "SUCUMBIOS"),
        ("P22", "TUNGURAHUA"),
        ("P23", "ZAMORA CHINCHIPE"),
    ],
    "canton": [
        ("C001", "P01", "CHORDELEG"),
        ("C002", "P01", "CUENCA"),
        ("C003", "P01", "EL PAN"),
        ("C004", "P01", "GIRON"),
        ("C005", "P01", "GUACHAPALA"),
        ("C006", "P01", "GUALACEO"),
        ("C007", "P01", "NABON"),
        ("C008", "P01", "PAUTE"),
        ("C009", "P01", "SAN FERNANDO"),
        ("C010", "P01", "SANTA ISABEL"),
        ("C011", "P01", "SEVILLA DE ORO"),
        ("C012", "P01", "SIGSIG"),
        ("C013", "P02", "CALUMA"),
        ("C014", "P02", "CHIMBO"),
        ("C015", "P02", "GUARANDA"),
        ("C016", "P03", "BOLIVAR"),
        ("C017", "P03", "MIRA"),
        ("C018", "P03", "TULCAN"),
        ("C019", "P04", "AZOGUES"),
        ("C020", "P04", "BIBLIAN"),
        ("C021", "P04", "CAÑAR"),
        ("C022", "P04", "DELEG"),
        ("C023", "P04", "LA TRONCAL"),
        ("C024", "P05", "ALAUSI"),
        ("C025", "P05", "GUANO"),
        ("C026", "P05", "PALLATANGA"),
        ("C027", "P05", "RIOBAMBA"),
        ("C028", "P06", "LATACUNGA"),
        ("C029", "P07", "ARENILLAS"),
        ("C030", "P07", "HUAQUILLAS"),
        ("C031", "P07", "LAS LAJAS"),
        ("C032", "P07", "MACHALA"),
        ("C033", "P07", "PASAJE"),
        ("C034", "P07", "PIÑAS"),
        ("C035", "P08", "ESMERALDAS"),
        ("C036", "P08", "MUISNE"),
        ("C037", "P08", "QUININDE"),
        ("C038", "P09", "DAULE"),
        ("C039", "P09", "GUAYAQUIL"),
        ("C040", "P09", "NARANJITO"),
        ("C041", "P10", "IBARRA"),
        ("C042", "P11", "CALVAS"),
        ("C043", "P11", "CATAMAYO"),
        ("C044", "P11", "LOJA"),
        ("C045", "P11", "PINDAL"),
        ("C046", "P11", "PUYANGO"),
        ("C047", "P11", "QUILANGA"),
        ("C048", "P12", "PUEBLOVIEJO"),
        ("C049", "P12", "QUEVEDO"),
        ("C050", "P12", "VINCES"),
        ("C051", "P13", "PORTOVIEJO"),
        ("C052", "P13", "SUCRE"),
        ("C053", "P14", "GUALAQUIZA"),
        ("C054", "P14", "MORONA"),
        ("C055", "P14", "SANTIAGO"),
        ("C056", "P15", "TENA"),
        ("C057", "P16", "NO APLICA"),
        ("C058", "P17", "AGUARICO"),
        ("C059", "P17", "LORETO"),
        ("C060", "P18", "CAYAMBE"),
        ("C061", "P18", "PUERTO QUITO"),
        ("C062", "P18", "QUITO"),
        ("C063", "P18", "RUMIÑAHUI"),
        ("C064", "P19", "SANTA ELENA"),
        ("C065", "P20", "SANTO DOMINGO"),
        ("C066", "P21", "LAGO AGRIO"),
        ("C067", "P22", "AMBATO"),
        ("C068", "P22", "BAÑOS DE AGUA SANTA"),
        ("C069", "P22", "SAN PEDRO DE PELILEO"),
        ("C070", "P22", "SANTIAGO DE PILLARO"),
        ("C071", "P23", "CHINCHIPE"),
    ],
    "carrera": [
        ("CA01", "ADMINISTRACION DE INFRAESTRUCTURA Y PLATAFORMAS TECNOLOGICAS", "TAIPT", "CUENCA"),
        ("CA02", "CONTABILIDAD", "TSC-AC1", "CUENCA"),
        ("CA03", "DESARROLLO DE SOFTWARE", "DESOFW", "CUENCA"),
        ("CA04", "EDUCACION INICIAL", "TSEI", "CUENCA"),
        ("CA05", "ENTRENAMIENTO DEPORTIVO", "TSUED", "CUENCA"),
        ("CA06", "ENTRENAMIENTO DEPORTIVO CON NIVEL EQUIVALENTE A TECNOLOGIA SUPERIOR", "EDTS", "CUENCA"),
        ("CA07", "MANTENIMIENTO ELECTRICO Y CONTROL INDUSTRIAL", "TSMECI-AC1", "CUENCA"),
        ("CA08", "METALMECANICA", "TSMM-AC1", "CUENCA"),
        ("CA09", "PRODUCCION Y REALIZACION AUDIOVISUAL CON NIVEL EQUIVALENTE A TECNOLOGIA SUPERIOR", "AVTS-AC1", "CUENCA"),
        ("CA10", "SEGURIDAD PENITENCIARIA", "TSSP", "CUENCA"),
        ("CA11", "SEGURIDAD Y PREVENCION DE RIESGOS LABORALES", "TSSPRL", "CUENCA"),
        ("CA12", "TECNOLOGIA SUPERIOR EN BIG DATA", "TSBD-R", "CUENCA"),
        ("CA13", "TECNOLOGIA SUPERIOR EN CIBERSEGURIDAD", "TSCS-AC1", "CUENCA"),
        ("CA14", "TECNOLOGIA SUPERIOR EN DESARROLLO DE SOFTWARE", "TDS", "CUENCA"),
        ("CA15", "TECNOLOGIA SUPERIOR EN DESARROLLO INFANTIL INTEGRAL", "DII R", "CUENCA"),
        ("CA16", "TECNOLOGIA SUPERIOR EN GESTION DEL PATRIMONIO HISTORICO CULTURAL", "TSGPHC", "CUENCA"),
        ("CA17", "TECNOLOGIA SUPERIOR EN MECATRONICA", "MC-AC", "CUENCA"),
        ("CA18", "TECNOLOGIA SUPERIOR EN PROCESAMIENTO INDUSTRIAL DE LA MADERA", "TSPM -AC1", "CUENCA"),
        ("CA19", "TRIBUTACION", "TSTR", "CUENCA"),
    ],
    "periodo": [
        ("PE01", 2025, "1P", "2025-03-03", "2025-07-25"),
        ("PE02", 2025, "2P", "2025-09-01", "2026-01-30"),
        ("PE03", 2026, "1P", "2026-03-02", "2026-07-31"),
    ],
}
