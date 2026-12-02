"""
utils/serial_esp32.py — Lectura del ESP32 por puerto serial (COM3)
===================================================================

Este lector entiende el formato EN BLOQUE que imprime tu sketch actual
(proyecto.ino), sin que tengas que modificar el Arduino:

    ================================
    DATOS DEL SISTEMA
    ================================
    Temperatura ambiente: 24.50 C     ← DHT22, se IGNORA
    Humedad: 55.00 %                  ← DHT22, se IGNORA
    Temperatura DS18B20: 36.80 C      ← ✔ temperatura corporal
    Frecuencia cardiaca: 82 BPM       ← ✔ frecuencia cardiaca
    SpO2: 97 %                        ← ✔ saturación de oxígeno
    ESTADO: NORMAL

Solo se guardan TRES variables: saturación de oxígeno, frecuencia
cardiaca y temperatura corporal. La temperatura ambiente y la humedad
del DHT22 se leen pero se descartan.

También acepta formatos de una sola línea, por si más adelante cambias
el sketch:

    DATA:SPO2=97,BPM=82,TEMP=36.80
    SPO2:97.80,BPM:82,TEMP:36.80
    97.8,82,36.80
    {"spo2":97.8,"bpm":82,"temp":36.8}

IMPORTANTE: mientras el Monitor Serial del IDE de Arduino esté abierto,
Windows no deja que Python abra el mismo puerto. Ciérralo antes.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import SERIAL  # noqa: E402

try:
    import serial
    from serial.tools import list_ports
    PYSERIAL_OK = True
except ImportError:                                    # pragma: no cover
    PYSERIAL_OK = False


# ═══════════════════════════════════════════════════════════
#  PUERTOS DISPONIBLES
# ═══════════════════════════════════════════════════════════
def puertos_disponibles() -> list[str]:
    """Lista los puertos serial detectados: ['COM1', 'COM3', ...]"""
    if not PYSERIAL_OK:
        return []
    try:
        return [p.device for p in list_ports.comports()]
    except Exception:
        return []


def detalle_puertos() -> list[dict]:
    """Igual que el anterior pero con la descripción del dispositivo."""
    if not PYSERIAL_OK:
        return []
    try:
        return [{"puerto": p.device, "descripcion": p.description, "hwid": p.hwid}
                for p in list_ports.comports()]
    except Exception:
        return []


# ═══════════════════════════════════════════════════════════
#  VALIDACIÓN FISIOLÓGICA
# ═══════════════════════════════════════════════════════════
def _validar(datos: dict) -> dict | None:
    """Comprueba que estén los tres valores y que sean posibles en una persona."""
    if not all(k in datos and datos[k] is not None for k in ("spo2", "bpm", "temp")):
        return None
    spo2, bpm, temp = datos["spo2"], datos["bpm"], datos["temp"]
    if not (50 <= spo2 <= 100):
        return None
    if not (20 <= bpm <= 250):
        return None
    if not (25 <= temp <= 45):
        return None
    return {"spo2": round(float(spo2), 2),
            "bpm": int(round(bpm)),
            "temp": round(float(temp) + SERIAL.get("ajuste_temperatura", 0.0), 2)}


# ═══════════════════════════════════════════════════════════
#  PARSER DE UNA SOLA LÍNEA
# ═══════════════════════════════════════════════════════════
_ALIAS = {
    "spo2": "spo2", "sp02": "spo2", "sat": "spo2", "saturacion": "spo2",
    "saturación": "spo2", "oxigeno": "spo2", "o2": "spo2",
    "bpm": "bpm", "hr": "bpm", "fc": "bpm", "heartrate": "bpm",
    "pulso": "bpm", "frecuenciacardiaca": "bpm",
    "temp": "temp", "temperatura": "temp", "tempc": "temp",
    "temperaturacorporal": "temp", "ds18b20": "temp",
}


def parsear_linea(linea: str) -> dict | None:
    """
    Intenta sacar los TRES valores de UNA sola línea.
    Devuelve None si la línea no los trae completos.
    """
    if not linea or not linea.strip():
        return None
    linea = linea.strip()

    # ── JSON ──
    if linea.startswith("{"):
        try:
            crudo = json.loads(linea)
            datos = {}
            for k, v in crudo.items():
                clave = _ALIAS.get(re.sub(r"[^a-z0-9]", "", str(k).lower()))
                if clave:
                    datos[clave] = float(v)
            return _validar(datos)
        except Exception:
            return None

    # ── Pares clave:valor / clave=valor en la misma línea ──
    pares = re.findall(
        r"([A-Za-zÁÉÍÓÚáéíóúñÑ_0-9]+)\s*[:=]\s*(-?\d+(?:[.,]\d+)?)", linea)
    if pares:
        datos = {}
        for k, v in pares:
            clave = _ALIAS.get(re.sub(r"[^a-z0-9]", "", k.lower()))
            if clave:
                datos[clave] = float(v.replace(",", "."))
        resultado = _validar(datos)
        if resultado:
            return resultado

    # ── CSV puro: spo2, bpm, temp ──
    if re.fullmatch(r"[\d.,\s;]+", linea):
        numeros = re.findall(r"\d+(?:\.\d+)?", linea)
        if len(numeros) >= 3:
            return _validar({"spo2": float(numeros[0]),
                             "bpm": float(numeros[1]),
                             "temp": float(numeros[2])})
    return None


# ═══════════════════════════════════════════════════════════
#  PARSER EN BLOQUE  (el que usa tu proyecto.ino)
# ═══════════════════════════════════════════════════════════
class LectorBloque:
    """
    Va acumulando líneas hasta juntar los tres valores.
    Se le pasa línea por línea con alimentar(); devuelve el diccionario
    completo en cuanto lo tiene, y se reinicia solo.
    """

    # Orden IMPORTANTE: 'ambiente' y 'humedad' se descartan ANTES de que
    # la regla genérica de temperatura los confunda con la corporal.
    _IGNORAR = (
        re.compile(r"temperatura\s+ambiente", re.I),
        re.compile(r"^\s*humedad", re.I),
    )

    _REGLAS = (
        # temperatura corporal — DS18B20
        ("temp", re.compile(
            r"temperatura\s*(?:ds18b20|corporal|cuerpo)?\s*[:=]\s*(-?\d+(?:[.,]\d+)?)", re.I)),
        ("temp", re.compile(r"\bds18b20\s*[:=]\s*(-?\d+(?:[.,]\d+)?)", re.I)),
        # frecuencia cardiaca
        ("bpm", re.compile(
            r"(?:frecuencia\s*cardiaca|heart\s*rate|\bbpm\b|\bhr\b)\s*[:=]\s*(\d+(?:[.,]\d+)?)", re.I)),
        # saturación de oxígeno
        ("spo2", re.compile(
            r"(?:spo2|sp02|saturaci[oó]n(?:\s*de\s*ox[ií]geno)?|\bo2\b)\s*[:=]\s*(\d+(?:[.,]\d+)?)", re.I)),
    )

    _REINICIO = re.compile(r"DATOS\s+DEL\s+SISTEMA", re.I)
    _SIN_LECTURA = re.compile(r"sin\s+lectura|desconectado", re.I)

    def __init__(self):
        self.datos: dict = {}
        self.lineas: list[str] = []

    def reiniciar(self):
        self.datos = {}
        self.lineas = []

    def faltantes(self) -> list[str]:
        nombres = {"spo2": "saturación de oxígeno",
                   "bpm": "frecuencia cardiaca",
                   "temp": "temperatura corporal"}
        return [nombres[k] for k in ("spo2", "bpm", "temp") if k not in self.datos]

    def alimentar(self, linea: str) -> dict | None:
        """Devuelve el diccionario completo cuando ya tiene los tres valores."""
        if not linea:
            return None
        linea = linea.strip()
        if not linea:
            return None

        # No guardamos las líneas de separación (====) en el historial
        if not re.fullmatch(r"[=\-*_\s]{3,}", linea):
            self.lineas.append(linea)
            self.lineas = self.lineas[-14:]

        # Empieza un bloque nuevo → descartamos lo anterior
        if self._REINICIO.search(linea):
            self.datos = {}
            return None

        # Una sola línea que ya trae todo (formato compacto)
        completo = parsear_linea(linea)
        if completo:
            self.datos = {}
            completo["linea_cruda"] = linea
            return completo

        # Líneas que NO aportan (DHT22: ambiente y humedad)
        for patron in self._IGNORAR:
            if patron.search(linea):
                return None

        # "Sin lectura" / "Sensor desconectado" → ese campo no es válido
        if self._SIN_LECTURA.search(linea):
            etiqueta = linea.split(":")[0]
            if re.search(r"frecuencia|bpm|heart", etiqueta, re.I):
                self.datos.pop("bpm", None)
            elif re.search(r"spo2|sp02|saturaci|o2", etiqueta, re.I):
                self.datos.pop("spo2", None)
            elif re.search(r"ds18b20|temperatura", etiqueta, re.I):
                self.datos.pop("temp", None)
            return None

        # Reglas normales
        for clave, patron in self._REGLAS:
            if clave in self.datos:
                continue
            m = patron.search(linea)
            if m:
                try:
                    self.datos[clave] = float(m.group(1).replace(",", "."))
                except ValueError:
                    pass
                break

        # ¿Ya están los tres?
        resultado = _validar(self.datos)
        if resultado:
            utiles = [l for l in self.lineas
                      if re.search(r"spo2|frecuencia\s*cardiaca|ds18b20|"
                                   r"temperatura\s*corporal", l, re.I)
                      and not re.search(r"ambiente|humedad", l, re.I)]
            resultado["linea_cruda"] = " | ".join(utiles[-3:] or self.lineas[-3:])
            self.datos = {}
            return resultado
        return None


# ═══════════════════════════════════════════════════════════
#  LECTURA DESDE EL PUERTO
# ═══════════════════════════════════════════════════════════
def _abrir(puerto: str, baudios: int, timeout: float):
    """
    Abre el puerto SIN reiniciar el ESP32.

    Las placas ESP32 tienen un circuito de auto-reset: cuando un programa abre
    el puerto serial, las señales DTR y RTS hacen que la placa se reinicie.
    Eso apagaba tu LCD, los LEDs y el buzzer cada vez que la app leía, y
    obligaba a esperar el setup() completo (~4.5 s) antes de la primera
    medición.

    Poniendo dtr y rts en False ANTES de abrir, la placa sigue corriendo sin
    interrupción: el circuito nunca se apaga y la lectura llega mucho antes.
    """
    sp = serial.Serial()
    sp.port = puerto
    sp.baudrate = baudios
    sp.timeout = timeout

    try:
        sp.dtr = False      # evita el auto-reset
        sp.rts = False
    except Exception:
        pass                # algunos drivers no lo permiten; se abre igual

    sp.open()
    time.sleep(0.4)         # breve margen para que el buffer se estabilice
    sp.reset_input_buffer()
    return sp


def leer_una_lectura(puerto: str | None = None,
                     baudios: int | None = None,
                     segundos: float | None = None) -> tuple[dict | None, str]:
    """
    Abre el puerto y escucha hasta juntar una lectura completa o agotar
    el tiempo. Devuelve (datos, mensaje).

    Tu sketch tarda ~2 s por bloque (100 muestras del MAX30102 + delay),
    así que el valor por defecto de config.SERIAL['segundos_espera'] es 12.
    """
    puerto   = puerto   or SERIAL["puerto"]
    baudios  = baudios  or SERIAL["baudios"]
    segundos = segundos or SERIAL.get("segundos_espera", 12)

    if not PYSERIAL_OK:
        return None, "pyserial no está instalado. Ejecuta: pip install pyserial"

    lector = LectorBloque()
    try:
        with _abrir(puerto, baudios, SERIAL["timeout"]) as sp:
            limite = time.time() + segundos
            recibio_algo = False
            while time.time() < limite:
                linea = sp.readline().decode("utf-8", errors="ignore")
                if not linea.strip():
                    continue
                recibio_algo = True
                datos = lector.alimentar(linea)
                if datos:
                    datos["puerto"] = puerto
                    return datos, f"Lectura recibida desde {puerto}"

            # Se acabó el tiempo
            if not recibio_algo:
                return None, (f"No llegó ninguna línea desde {puerto} en {segundos:.0f} s. "
                              "¿Está corriendo el sketch en el ESP32?")
            faltan = lector.faltantes()
            if faltan:
                ultimas = " · ".join(lector.lineas[-5:]) or "(ninguna)"
                pista = ""
                texto = " ".join(lector.lineas).lower()

                # El sketch equivocado: el de MLX90614 solo imprime comentarios "#"
                if "mlx90614" in texto or all(l.lstrip().startswith("#")
                                              for l in lector.lineas if l.strip()):
                    pista = ("\n\n⚠️ Parece que el ESP32 tiene cargado el sketch de "
                             "referencia (MLX90614) en vez del tuyo. Sube "
                             "**arduino/proyecto.ino** desde el IDE de Arduino.")
                elif "coloca el dedo" in texto or "sin lectura" in texto:
                    pista = ("\n\nEl sketch reporta que no detecta el dedo. Apoya el dedo "
                             "cubriendo por completo los dos LEDs del MAX30102, firme pero "
                             "sin apretar, y mantenlo quieto mientras lee.")
                elif "desconectado" in texto:
                    pista = ("\n\nEl DS18B20 aparece desconectado. Revisa el cable de datos "
                             "en GPIO 18 y la resistencia de 4.7 kΩ hacia 3V3.")

                return None, (f"El ESP32 está enviando datos, pero faltó: "
                              f"{', '.join(faltan)}."
                              f"{pista}\n\n**Últimas líneas recibidas:**\n\n`{ultimas}`")
            return None, ("Se recibieron datos pero fuera del rango válido. "
                          f"Últimas líneas: {' | '.join(lector.lineas[-3:])}")

    except Exception as e:
        msg = str(e)
        bajo = msg.lower()
        if "permission" in bajo or "acceso denegado" in bajo or "denied" in bajo:
            return None, (f"{puerto} está ocupado. Cierra el Monitor Serial del IDE "
                          "de Arduino y vuelve a intentar.")
        if "could not open port" in bajo or "filenotfound" in bajo or "no such file" in bajo:
            otros = [p for p in puertos_disponibles() if p != puerto]
            extra = f" Puertos detectados: {', '.join(otros)}." if otros else \
                    " No se detectó ningún puerto: revisa el cable USB y el driver CP210x/CH340."
            return None, f"No se pudo abrir {puerto}.{extra}"
        return None, f"Error al leer {puerto}: {msg}"


def leer_varias(n: int = 5, puerto: str | None = None,
                segundos: float | None = None) -> tuple[list[dict], str]:
    """Lee n lecturas seguidas — para la gráfica de monitoreo."""
    puerto   = puerto   or SERIAL["puerto"]
    segundos = segundos or SERIAL.get("segundos_espera", 12) * n

    if not PYSERIAL_OK:
        return [], "pyserial no está instalado"

    lector = LectorBloque()
    muestras: list[dict] = []
    try:
        with _abrir(puerto, SERIAL["baudios"], SERIAL["timeout"]) as sp:
            limite = time.time() + segundos
            while len(muestras) < n and time.time() < limite:
                linea = sp.readline().decode("utf-8", errors="ignore")
                datos = lector.alimentar(linea)
                if datos:
                    datos["puerto"] = puerto
                    muestras.append(datos)
        return muestras, f"{len(muestras)} lectura(s) obtenidas desde {puerto}"
    except Exception as e:
        return muestras, f"Error al leer {puerto}: {e}"


# ═══════════════════════════════════════════════════════════
#  SIMULADOR (para presentar sin la placa conectada)
# ═══════════════════════════════════════════════════════════
def lectura_simulada(perfil: str = "normal") -> dict:
    """Genera una lectura falsa. Útil para probar la app sin el ESP32."""
    import random
    perfiles = {
        "normal":  {"spo2": (96.0, 99.0), "bpm": (65, 90),   "temp": (36.3, 37.0)},
        "alerta":  {"spo2": (92.0, 95.0), "bpm": (95, 115),  "temp": (37.4, 38.2)},
        "critico": {"spo2": (85.0, 91.5), "bpm": (115, 140), "temp": (38.3, 39.5)},
    }
    r = perfiles.get(perfil, perfiles["normal"])
    spo2 = round(random.uniform(*r["spo2"]), 2)
    bpm = int(random.uniform(*r["bpm"]))
    temp = round(random.uniform(*r["temp"]), 2)
    return {"spo2": spo2, "bpm": bpm, "temp": temp,
            "linea_cruda": f"(simulado) SpO2: {spo2} % | Frecuencia cardiaca: {bpm} BPM | "
                           f"Temperatura DS18B20: {temp} C",
            "puerto": "SIMULADO"}


# ═══════════════════════════════════════════════════════════
#  PRUEBA RÁPIDA:  python utils/serial_esp32.py
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("Puertos detectados:")
    for p in detalle_puertos():
        print(f"  {p['puerto']:<12} {p['descripcion']}")
    if not detalle_puertos():
        print("  (ninguno)")

    print(f"\nEscuchando {SERIAL['puerto']} a {SERIAL['baudios']} baudios...")
    datos, msg = leer_una_lectura()
    print(f"\n{msg}")
    if datos:
        print(f"  Saturación de oxígeno : {datos['spo2']} %")
        print(f"  Frecuencia cardiaca   : {datos['bpm']} bpm")
        print(f"  Temperatura corporal  : {datos['temp']} °C")
