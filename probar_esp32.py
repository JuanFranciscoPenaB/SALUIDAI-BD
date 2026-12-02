"""
probar_esp32.py — Diagnóstico de la conexión con el ESP32
==========================================================
Ejecuta esto ANTES de abrir la app:

    python probar_esp32.py

Te dice exactamente en qué paso falla la conexión y cómo arreglarlo.
No toca la base de datos ni el modelo: solo prueba el puerto serial.
"""
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from config import SERIAL                                    # noqa: E402
from utils.serial_esp32 import (LectorBloque, PYSERIAL_OK,   # noqa: E402
                                detalle_puertos, puertos_disponibles)

VERDE, ROJO, AMAR, AZUL, GRIS, FIN = (
    "\033[92m", "\033[91m", "\033[93m", "\033[94m", "\033[90m", "\033[0m")

SEGUNDOS_ESCUCHA = 20


def titulo(texto):
    print(f"\n{AZUL}{'═' * 64}{FIN}")
    print(f"{AZUL}  {texto}{FIN}")
    print(f"{AZUL}{'═' * 64}{FIN}")


def ok(t):    print(f"  {VERDE}✔{FIN} {t}")
def error(t): print(f"  {ROJO}✘{FIN} {t}")
def aviso(t): print(f"  {AMAR}!{FIN} {t}")
def dato(t):  print(f"    {GRIS}{t}{FIN}")


def main():
    puerto = SERIAL["puerto"]
    baudios = SERIAL["baudios"]

    print(f"\n{AZUL}╔{'═' * 62}╗{FIN}")
    print(f"{AZUL}║{FIN}  SaludAI-BD — Diagnóstico del ESP32                           {AZUL}║{FIN}")
    print(f"{AZUL}╚{'═' * 62}╝{FIN}")
    print(f"\n  Puerto configurado en config.py : {AMAR}{puerto}{FIN}")
    print(f"  Velocidad                       : {baudios} baudios")

    # ── PASO 1: pyserial instalado ──
    titulo("PASO 1 — Librería pyserial")
    if not PYSERIAL_OK:
        error("pyserial NO está instalado")
        dato("Solución:  python -m pip install pyserial")
        return 1
    ok("pyserial instalado correctamente")

    # ── PASO 2: puertos detectados ──
    titulo("PASO 2 — Puertos serial detectados en la computadora")
    puertos = detalle_puertos()
    if not puertos:
        error("No se detectó NINGÚN puerto serial")
        dato("1. Revisa que el cable USB esté conectado (y que sea de datos, no")
        dato("   solo de carga: algunos cables baratos solo llevan corriente).")
        dato("2. Instala el driver del ESP32: CP210x o CH340 según tu placa.")
        dato("3. Ábrelo en el Administrador de dispositivos de Windows,")
        dato("   sección 'Puertos (COM y LPT)'.")
        return 1

    for p in puertos:
        marca = f"{VERDE}← este es el configurado{FIN}" if p["puerto"] == puerto else ""
        print(f"  • {p['puerto']:<14} {p['descripcion']}  {marca}")

    if puerto not in puertos_disponibles():
        error(f"{puerto} NO aparece en la lista de arriba")
        dato(f"Cambia el puerto en config.py por uno de los detectados, por ejemplo:")
        dato(f"    SERIAL = {{'puerto': '{puertos[0]['puerto']}', ...}}")
        aviso("Voy a intentar abrirlo de todas formas...")
    else:
        ok(f"{puerto} está disponible")

    # ── PASO 3: abrir el puerto ──
    titulo(f"PASO 3 — Abriendo {puerto}")
    import serial
    try:
        sp = serial.Serial(puerto, baudios, timeout=2)
    except Exception as e:
        msg = str(e).lower()
        error(f"No se pudo abrir {puerto}")
        dato(f"Mensaje del sistema: {e}")
        if "permission" in msg or "acceso denegado" in msg or "denied" in msg:
            print()
            aviso("CAUSA MÁS PROBABLE: el puerto está ocupado por otro programa.")
            dato("Cierra el MONITOR SERIAL del IDE de Arduino (la lupa 🔍 arriba")
            dato("a la derecha) y vuelve a ejecutar este script.")
            dato("Windows no deja que dos programas usen COM3 al mismo tiempo.")
        return 1

    ok(f"Puerto {puerto} abierto")
    dato("Esperando 2 s: el ESP32 se reinicia al abrirse el puerto...")
    time.sleep(2)
    sp.reset_input_buffer()

    # ── PASO 4: escuchar ──
    titulo(f"PASO 4 — Escuchando datos durante {SEGUNDOS_ESCUCHA} s")
    print(f"  {AMAR}➜ COLOCA EL DEDO sobre el sensor MAX30102 AHORA{FIN}\n")

    lector = LectorBloque()
    lecturas = []
    crudas = 0
    limite = time.time() + SEGUNDOS_ESCUCHA

    try:
        while time.time() < limite and len(lecturas) < 3:
            linea = sp.readline().decode("utf-8", errors="ignore").strip()
            if not linea:
                continue
            crudas += 1
            print(f"    {GRIS}{linea}{FIN}")
            datos = lector.alimentar(linea)
            if datos:
                lecturas.append(datos)
                print(f"    {VERDE}▲ LECTURA COMPLETA: SpO2={datos['spo2']} %  "
                      f"FC={datos['bpm']} bpm  Temp={datos['temp']} °C{FIN}\n")
    except KeyboardInterrupt:
        print("\n  (interrumpido)")
    finally:
        sp.close()

    # ── RESULTADO ──
    titulo("RESULTADO")

    if lecturas:
        ok(f"{len(lecturas)} lectura(s) completa(s) recibidas")
        print()
        for i, d in enumerate(lecturas, 1):
            print(f"    Lectura {i}:")
            print(f"      Saturación de oxígeno : {VERDE}{d['spo2']} %{FIN}")
            print(f"      Frecuencia cardiaca   : {VERDE}{d['bpm']} bpm{FIN}")
            print(f"      Temperatura corporal  : {VERDE}{d['temp']} °C{FIN}")

        temps = [d["temp"] for d in lecturas]
        if max(temps) < 35.0:
            print()
            aviso(f"La temperatura ({max(temps)} °C) está por debajo de 35 °C.")
            dato("El DS18B20 mide la piel, no la temperatura corporal real.")
            dato("Compárala con un termómetro clínico y ajusta en config.py:")
            dato("    SERIAL = {..., 'ajuste_temperatura': 2.0}")

        print()
        ok("Todo listo. Ya puedes ejecutar:  streamlit run app.py")
        print(f"  {GRIS}(recuerda cerrar este script y el Monitor Serial de Arduino){FIN}")
        return 0

    if crudas == 0:
        error(f"El puerto se abrió pero NO llegó ningún dato en {SEGUNDOS_ESCUCHA} s")
        dato("1. ¿Subiste el sketch al ESP32? Abre el IDE de Arduino y súbelo.")
        dato(f"2. ¿El Serial.begin() del sketch usa {baudios}? Debe coincidir.")
        dato("3. Presiona el botón EN / RESET de la placa y reintenta.")
        return 1

    error(f"Llegaron {crudas} líneas, pero ninguna lectura completa")
    faltan = lector.faltantes()
    if faltan:
        dato(f"Faltó recibir: {', '.join(faltan)}")
    print()
    if any(x in " ".join(lector.lineas).lower() for x in ("sin lectura",)):
        aviso("El sketch reporta 'Sin lectura' en el MAX30102.")
        dato("No hay dedo sobre el sensor, o la presión es incorrecta.")
        dato("Apoya el dedo cubriendo por completo los dos LEDs, firme pero")
        dato("sin apretar, y quédate quieto unos 15 segundos.")
    if "desconectado" in " ".join(lector.lineas).lower():
        aviso("El DS18B20 aparece como desconectado.")
        dato("Revisa el cable de datos en GPIO 18 y la resistencia pull-up")
        dato("de 4.7 kΩ entre el pin de datos y 3V3.")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelado por el usuario.")
        sys.exit(1)
