"""
utils/calculos.py — Fórmulas clínicas y validaciones
"""
from __future__ import annotations


# ═══════════════════════════════════════════════════════════
#  IMC
# ═══════════════════════════════════════════════════════════
def calcular_imc(peso_kg: float, altura_m: float) -> float:
    """IMC = peso (kg) / altura (m)²"""
    if altura_m <= 0:
        return 0.0
    return round(peso_kg / (altura_m ** 2), 2)


def clasificar_imc(imc: float) -> tuple[str, str]:
    """Devuelve (categoría, color) según los cortes de la OMS."""
    if imc < 18.5:
        return "Bajo peso", "#86b6ef"
    if imc < 25:
        return "Normal", "#0ca30c"
    if imc < 30:
        return "Sobrepeso", "#fab219"
    return "Obesidad", "#d03b3b"


# ═══════════════════════════════════════════════════════════
#  PRESIÓN ARTERIAL
# ═══════════════════════════════════════════════════════════
def presion_pulso(sistolica: int, diastolica: int) -> int:
    """Presión de pulso = sistólica − diastólica"""
    return int(sistolica) - int(diastolica)


def presion_arterial_media(sistolica: int, diastolica: int) -> float:
    """PAM = (sistólica + 2 × diastólica) / 3"""
    return round((int(sistolica) + 2 * int(diastolica)) / 3, 2)


def clasificar_presion(sistolica: int, diastolica: int) -> tuple[str, str]:
    """Clasificación según la American Heart Association."""
    if sistolica >= 180 or diastolica >= 120:
        return "Crisis hipertensiva", "#d03b3b"
    if sistolica >= 140 or diastolica >= 90:
        return "Hipertensión grado 2", "#d03b3b"
    if sistolica >= 130 or diastolica >= 80:
        return "Hipertensión grado 1", "#fab219"
    if sistolica >= 120:
        return "Presión elevada", "#fab219"
    if sistolica < 90 or diastolica < 60:
        return "Hipotensión", "#fab219"
    return "Normal", "#0ca30c"


# ═══════════════════════════════════════════════════════════
#  SIGNOS VITALES — estado respecto al rango normal
# ═══════════════════════════════════════════════════════════
def evaluar_signo(valor: float, minimo: float, maximo: float) -> tuple[str, str]:
    """Devuelve (estado, color) comparando el valor con su rango de referencia."""
    if valor < minimo:
        return "Bajo", "#fab219"
    if valor > maximo:
        return "Alto", "#d03b3b"
    return "Normal", "#0ca30c"


# ═══════════════════════════════════════════════════════════
#  VALIDACIONES
# ═══════════════════════════════════════════════════════════
def validar_cedula_ecuatoriana(cedula: str) -> tuple[bool, str]:
    """
    Valida los 10 dígitos y el dígito verificador (algoritmo módulo 10).
    Si usas Pasaporte o RUC, esta función no se aplica.
    """
    cedula = (cedula or "").strip()
    if not cedula.isdigit():
        return False, "La cédula debe contener solo números"
    if len(cedula) != 10:
        return False, "La cédula debe tener exactamente 10 dígitos"
    if int(cedula[:2]) < 1 or int(cedula[:2]) > 24:
        return False, "Los dos primeros dígitos deben corresponder a una provincia (01–24)"

    coef = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    total = 0
    for c, k in zip(cedula[:9], coef):
        p = int(c) * k
        total += p - 9 if p > 9 else p
    verificador = (10 - total % 10) % 10
    if verificador != int(cedula[9]):
        return False, "El dígito verificador no es válido"
    return True, "Cédula válida"


def validar_email(email: str) -> tuple[bool, str]:
    import re
    patron = r"^[\w\.\-\+]+@[\w\-]+\.[\w\.\-]+$"
    if not re.match(patron, (email or "").strip()):
        return False, "El formato del email no es válido"
    return True, "Email válido"


def validar_texto(texto: str, campo: str, minimo: int = 2) -> tuple[bool, str]:
    texto = (texto or "").strip()
    if len(texto) < minimo:
        return False, f"{campo} debe tener al menos {minimo} caracteres"
    if not all(c.isalpha() or c.isspace() or c in "'-." for c in texto):
        return False, f"{campo} solo puede contener letras"
    return True, "OK"


def genero_a_numero(genero: str) -> int:
    """
    El modelo se entrenó con la columna genero_num: Hombre = 1, Mujer = 0.
    En los formularios usamos "Masculino"/"Femenino"/"Otro", así que hay que traducir.
    "Otro" se codifica como 0 (es la categoría de referencia del entrenamiento).
    """
    g = str(genero).strip().lower()
    return 1 if g in ("masculino", "hombre", "m", "h") else 0


# ═══════════════════════════════════════════════════════════
#  IMÁGENES
# ═══════════════════════════════════════════════════════════
def imagen_base64(ruta) -> str:
    """
    Convierte una imagen a texto base64 para incrustarla en HTML.
    Se usa para los logos, porque st.image() no permite ponerles
    fondo blanco redondeado ni centrarlos con precisión.
    """
    import base64
    from pathlib import Path
    p = Path(ruta)
    if not p.exists():
        return ""
    return base64.b64encode(p.read_bytes()).decode()
