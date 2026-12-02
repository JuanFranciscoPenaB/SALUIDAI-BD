"""
database/db.py — Capa de acceso a SQLite
=========================================
Escrita contra el esquema de saludai_bd_ddl.sql (claves VARCHAR(10)
generadas por la aplicación, persona como tabla base de médico y estudiante).

La base es un solo archivo (config.DB["ruta"]). Si el archivo no existe se
crea vacío y inicializar_bd() arma las tablas y siembra los catálogos.
"""
from __future__ import annotations

import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import CATALOGOS, DB, GENERO_APP, GENERO_BD, RIESGO_APP, RIESGO_BD  # noqa: E402

# SQLite guarda las fechas como texto 'AAAA-MM-DD'. Estos adaptadores hacen que
# date/datetime entren como texto y que las columnas DATE salgan como date,
# igual que con psycopg2 (así las páginas no tienen que cambiar).
sqlite3.register_adapter(date, lambda d: d.isoformat())
sqlite3.register_adapter(datetime, lambda d: d.isoformat(sep=" "))
sqlite3.register_converter("DATE", lambda b: date.fromisoformat(b.decode()))


# ═══════════════════════════════════════════════════════════
#  CONEXIÓN
# ═══════════════════════════════════════════════════════════
def get_conn():
    """Abre una conexión nueva. Devuelve None si falla (no lanza excepción)."""
    try:
        ruta = Path(DB["ruta"])
        ruta.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(ruta, timeout=5, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row            # filas accesibles por índice y por nombre
        conn.execute("PRAGMA foreign_keys = ON;")  # SQLite las ignora si no se activa
        return conn
    except Exception:
        return None


@contextmanager
def _cur(conn):
    """sqlite3 no permite 'with conn.cursor()'; este helper lo reemplaza."""
    cur = conn.cursor()
    try:
        yield cur
    finally:
        cur.close()


@contextmanager
def cursor(dict_rows: bool = False):
    """
    Uso:
        with cursor() as (cur, conn):
            if cur is None: ...   # sin BD
            cur.execute(...)
    Hace commit automático al salir sin error, rollback si algo falla.
    (dict_rows se conserva por compatibilidad: las filas siempre son sqlite3.Row.)
    """
    conn = get_conn()
    if conn is None:
        yield None, None
        return
    cur = conn.cursor()
    try:
        yield cur, conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def estado_conexion() -> tuple[bool, str]:
    """(conectado, mensaje) — para el indicador de la barra lateral."""
    conn = get_conn()
    if conn is None:
        return False, f"No se pudo abrir {DB['ruta']}"
    try:
        with _cur(conn) as cur:
            cur.execute("SELECT sqlite_version();")
            version = "SQLite " + cur.fetchone()[0]
        return True, version
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════
#  GENERADOR DE CÓDIGOS
#  El esquema usa claves CHARACTER VARYING(10) en lugar de SERIAL,
#  así que la aplicación es la que arma el siguiente código:
#  E000001, M000001, H000001, D000001, L000001…
# ═══════════════════════════════════════════════════════════
def _siguiente(cur, tabla: str, columna: str, prefijo: str, ancho: int = 6) -> str:
    # Solo cuentan los códigos con forma PREFIJO + dígitos (E000123); GLOB reemplaza
    # a la expresión regular '~' de PostgreSQL.
    cur.execute(
        f"SELECT COALESCE(MAX(CAST(SUBSTR({columna}, {len(prefijo) + 1}) "
        f"AS INTEGER)), 0) + 1 FROM {tabla} "
        f"WHERE {columna} GLOB ? AND {columna} NOT GLOB ?;",
        (f"{prefijo}[0-9]*", f"{prefijo}*[^0-9]*"))
    return f"{prefijo}{cur.fetchone()[0]:0{ancho}d}"


# ═══════════════════════════════════════════════════════════
#  CREACIÓN DE LA BASE Y CATÁLOGOS
# ═══════════════════════════════════════════════════════════
def inicializar_bd() -> tuple[bool, str]:
    """
    Crea las tablas si todavía no existen y siembra los catálogos.
    Es idempotente: se puede llamar cuantas veces se quiera.
    El archivo saludai_bd_ddl.sql NO se modifica nunca.
    """
    ruta = Path(__file__).parent / "saludai_bd_ddl.sql"
    if not ruta.exists():
        return False, "No se encontró saludai_bd_ddl.sql"
    conn = get_conn()
    if conn is None:
        return False, "Sin conexión a la base de datos"
    try:
        # El DDL usa CREATE TABLE IF NOT EXISTS: es seguro ejecutarlo siempre.
        conn.executescript(ruta.read_text(encoding="utf-8"))
        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        return False, str(e)
    conn.close()

    ok, msg = sembrar_catalogos()
    if not ok:
        return False, msg
    return True, "Tablas verificadas correctamente"


def sembrar_catalogos() -> tuple[bool, str]:
    """
    Inserta provincias, cantones, carreras y períodos si faltan.
    estudiante.cod_carrera y cod_periodo son NOT NULL y con clave foránea,
    así que sin estos catálogos no se puede registrar a nadie.
    """
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"
            cur.executemany(
                "INSERT INTO provincia (cod_provincia, nombre_provincia) "
                "VALUES (?,?) ON CONFLICT (cod_provincia) DO NOTHING;",
                CATALOGOS["provincia"])
            cur.executemany(
                "INSERT INTO canton (cod_canton, cod_provincia, nombre_canton) "
                "VALUES (?,?,?) ON CONFLICT (cod_canton) DO NOTHING;",
                CATALOGOS["canton"])
            cur.executemany(
                "INSERT INTO carrera (cod_carrera, nombre_carrera, siglas_carrera, "
                "ciudad_carrera) VALUES (?,?,?,?) "
                "ON CONFLICT (cod_carrera) DO NOTHING;",
                CATALOGOS["carrera"])
            cur.executemany(
                "INSERT INTO periodo (cod_periodo, anio, ciclo, fecha_inicio, fecha_fin) "
                "VALUES (?,?,?,?,?) ON CONFLICT (cod_periodo) DO NOTHING;",
                CATALOGOS["periodo"])
        return True, "Catálogos sembrados"
    except Exception as e:
        return False, str(e)


def _catalogo(tabla: str, cod: str, nombre: str) -> pd.DataFrame:
    conn = get_conn()
    if conn is None:
        return pd.DataFrame(columns=[cod, nombre])
    try:
        return pd.read_sql(f"SELECT {cod}, {nombre} FROM {tabla} ORDER BY {nombre};", conn)
    except Exception:
        return pd.DataFrame(columns=[cod, nombre])
    finally:
        conn.close()


def listar_carreras() -> pd.DataFrame:
    return _catalogo("carrera", "cod_carrera", "nombre_carrera")


def listar_provincias() -> pd.DataFrame:
    return _catalogo("provincia", "cod_provincia", "nombre_provincia")


def listar_cantones(cod_provincia: str | None = None) -> pd.DataFrame:
    conn = get_conn()
    cols = ["cod_canton", "nombre_canton"]
    if conn is None:
        return pd.DataFrame(columns=cols)
    try:
        if cod_provincia:
            return pd.read_sql(
                "SELECT cod_canton, nombre_canton FROM canton "
                "WHERE cod_provincia = ? ORDER BY nombre_canton;",
                conn, params=(cod_provincia,))
        return pd.read_sql(
            "SELECT cod_canton, nombre_canton FROM canton ORDER BY nombre_canton;", conn)
    except Exception:
        return pd.DataFrame(columns=cols)
    finally:
        conn.close()


def listar_periodos() -> pd.DataFrame:
    conn = get_conn()
    cols = ["cod_periodo", "etiqueta"]
    if conn is None:
        return pd.DataFrame(columns=cols)
    try:
        return pd.read_sql(
            "SELECT cod_periodo, anio || '-' || ciclo AS etiqueta FROM periodo "
            "ORDER BY anio DESC, ciclo DESC;", conn)
    except Exception:
        return pd.DataFrame(columns=cols)
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════
#  MÉDICO   (persona + medico)
# ═══════════════════════════════════════════════════════════
def sugerir_codigo(tabla: str, columna: str, prefijo: str, ancho: int = 6) -> str:
    """Siguiente código libre, para proponerlo en el formulario."""
    conn = get_conn()
    if conn is None:
        return f"{prefijo}{1:0{ancho}d}"
    try:
        with _cur(conn) as cur:
            return _siguiente(cur, tabla, columna, prefijo, ancho)
    except Exception:
        return f"{prefijo}{1:0{ancho}d}"
    finally:
        conn.close()


def insertar_medico(cedula, nombre, apellido, genero, email,
                    telefono=None, direccion=None,
                    codigo_medico=None) -> tuple[bool, str]:
    """
    Crea la persona y luego el médico, en una sola transacción.
    Si no se envía codigo_medico, se genera el siguiente automáticamente.
    """
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"

            cur.execute("SELECT 1 FROM medico WHERE cedula_medico = ?;", (cedula,))
            if cur.fetchone():
                return False, f"Ya existe un médico con la cédula {cedula}"

            codigo = (codigo_medico or "").strip().upper()
            if codigo:
                if len(codigo) > 10:
                    return False, "El código del médico no puede pasar de 10 caracteres"
                cur.execute("SELECT 1 FROM medico WHERE codigo_medico = ?;", (codigo,))
                if cur.fetchone():
                    return False, f"Ya existe un médico con el código {codigo}"
            else:
                codigo = _siguiente(cur, "medico", "codigo_medico", "M")

            cur.execute(
                """INSERT INTO persona (cedula, nombre, apellido, edad, genero,
                                        email_instituto)
                   VALUES (?,?,?,NULL,?,?)
                   ON CONFLICT (cedula) DO UPDATE SET
                       nombre = EXCLUDED.nombre, apellido = EXCLUDED.apellido,
                       genero = EXCLUDED.genero,
                       email_instituto = EXCLUDED.email_instituto;""",
                (cedula, nombre, apellido, GENERO_BD.get(genero), email or None))

            cur.execute(
                """INSERT INTO medico (codigo_medico, cedula_medico, telefono, direccion)
                   VALUES (?,?,?,?);""",
                (codigo, cedula, telefono or None, direccion or None))
            return True, f"Médico registrado con código {codigo}"
    except Exception as e:
        return False, str(e)


def listar_medicos() -> pd.DataFrame:
    cols = ["codigo_medico", "cedula", "nombre", "apellido", "genero", "email",
            "telefono", "direccion"]
    conn = get_conn()
    if conn is None:
        return pd.DataFrame(columns=cols)
    try:
        df = pd.read_sql(
            """SELECT m.codigo_medico, p.cedula, p.nombre, p.apellido,
                      p.genero AS genero, p.email_instituto AS email,
                      m.telefono, m.direccion
                 FROM medico m
                 JOIN persona p ON p.cedula = m.cedula_medico
                ORDER BY p.apellido, p.nombre;""", conn)
        if not df.empty:
            df["genero"] = df["genero"].map(GENERO_APP).fillna("—")
        return df
    except Exception:
        return pd.DataFrame(columns=cols)
    finally:
        conn.close()


def buscar_medico_por_cedula(cedula: str) -> dict | None:
    """Devuelve el médico con esa cédula (persona + medico), o None."""
    conn = get_conn()
    if conn is None:
        return None
    try:
        with _cur(conn) as cur:
            cur.execute(
                """SELECT m.codigo_medico, m.cedula_medico AS cedula, p.nombre,
                          p.apellido, p.edad, p.genero AS genero,
                          p.email_instituto, m.telefono, m.direccion
                     FROM medico m
                     JOIN persona p ON p.cedula = m.cedula_medico
                    WHERE m.cedula_medico = ?;""", (str(cedula).strip(),))
            row = cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["genero"] = GENERO_APP.get(d.get("genero"), "—")
        return d
    except Exception:
        return None
    finally:
        conn.close()


def eliminar_medico(codigo_medico: str) -> tuple[bool, str]:
    """
    El esquema no tiene columna 'activo', así que la baja es un DELETE real.
    Si el médico ya tiene atenciones o historiales, SQLite lo impide.
    """
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"
            cur.execute("DELETE FROM medico WHERE codigo_medico = ?;", (codigo_medico,))
            if cur.rowcount == 0:
                return False, f"No existe el médico {codigo_medico}"
        return True, f"Médico {codigo_medico} dado de baja"
    except Exception as e:
        if "FOREIGN KEY constraint failed" in str(e):
            return False, ("No se puede dar de baja: el médico ya tiene atenciones "
                           "o historiales registrados.")
        return False, str(e)


# ═══════════════════════════════════════════════════════════
#  ESTUDIANTE   (persona + estudiante)
# ═══════════════════════════════════════════════════════════
def insertar_estudiante(cedula, nombre, apellido, edad, genero,
                        email_instituto=None, cod_carrera=None, cod_periodo=None,
                        cod_canton=None, email_personal=None,
                        pais_origen=None, nacionalidad=None, etnia=None,
                        tipo_colegio=None, pais_residencia=None,
                        politica_cuota=None, tipo_estudiante=None,
                        codigo_estu=None) -> tuple[bool, str, str | None]:
    if not cod_carrera or not cod_periodo:
        return False, "La carrera y el período son obligatorios en esta base", None
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos", None

            cur.execute("SELECT codigo_estu FROM estudiante WHERE cedula_estu = ?;",
                        (cedula,))
            if cur.fetchone():
                return False, f"Ya existe un estudiante con la cédula {cedula}", None

            codigo = (codigo_estu or "").strip().upper()
            if codigo:
                if len(codigo) > 10:
                    return False, "El código del estudiante no puede pasar de 10 caracteres", None
                cur.execute("SELECT 1 FROM estudiante WHERE codigo_estu = ?;", (codigo,))
                if cur.fetchone():
                    return False, f"Ya existe un estudiante con el código {codigo}", None
            else:
                codigo = _siguiente(cur, "estudiante", "codigo_estu", "E")

            cur.execute(
                """INSERT INTO persona (cedula, nombre, apellido, edad, genero,
                                        email_instituto)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT (cedula) DO UPDATE SET
                       nombre = EXCLUDED.nombre, apellido = EXCLUDED.apellido,
                       edad = EXCLUDED.edad, genero = EXCLUDED.genero,
                       email_instituto = EXCLUDED.email_instituto;""",
                (cedula, nombre, apellido, int(edad), GENERO_BD.get(genero),
                 email_instituto or None))

            cur.execute(
                """INSERT INTO estudiante
                     (codigo_estu, cedula_estu, cod_canton, cod_carrera, cod_periodo,
                      pais_origen, nacionalidad, etnia, email_personal, tipo_colegio,
                      pais_residencia, politica_cuota, tipo_estudiante)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?);""",
                (codigo, cedula, cod_canton or None, cod_carrera, cod_periodo,
                 pais_origen or None, nacionalidad or None, etnia or None,
                 email_personal or None, tipo_colegio or None,
                 pais_residencia or None, politica_cuota or None,
                 tipo_estudiante or None))
            return True, f"Estudiante registrado con código {codigo}", codigo
    except Exception as e:
        return False, str(e), None


def actualizar_estudiante(codigo_estu, cedula, nombre, apellido, edad, genero,
                          email_instituto=None, cod_carrera=None, cod_periodo=None,
                          cod_canton=None) -> tuple[bool, str]:
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"

            cur.execute("SELECT cedula_estu FROM estudiante WHERE codigo_estu = ?;",
                        (codigo_estu,))
            fila = cur.fetchone()
            if not fila:
                return False, f"No existe el estudiante {codigo_estu}"
            cedula_actual = fila[0]

            cur.execute(
                """UPDATE persona
                      SET nombre = ?, apellido = ?, edad = ?, genero = ?,
                          email_instituto = ?
                    WHERE cedula = ?;""",
                (nombre, apellido, int(edad), GENERO_BD.get(genero),
                 email_instituto or None, cedula_actual))

            cur.execute(
                """UPDATE estudiante
                      SET cod_canton = ?, cod_carrera = ?, cod_periodo = ?
                    WHERE codigo_estu = ?;""",
                (cod_canton or None, cod_carrera, cod_periodo, codigo_estu))
        return True, f"Datos del estudiante {codigo_estu} actualizados"
    except Exception as e:
        return False, str(e)


def buscar_estudiante_por_cedula(cedula: str) -> dict | None:
    """Devuelve el estudiante con esa cédula (persona + estudiante), o None."""
    conn = get_conn()
    if conn is None:
        return None
    try:
        with _cur(conn) as cur:
            cur.execute(
                """SELECT e.codigo_estu, e.cedula_estu AS cedula, p.nombre, p.apellido,
                          p.edad, p.genero AS genero,
                          p.email_instituto, e.cod_canton, e.cod_carrera, e.cod_periodo,
                          c.nombre_carrera            AS carrera,
                          pr.nombre_provincia         AS provincia,
                          ca.nombre_canton            AS canton,
                          pe.anio || '-' || pe.ciclo  AS periodo
                     FROM estudiante e
                     JOIN persona p  ON p.cedula       = e.cedula_estu
                     JOIN carrera c  ON c.cod_carrera  = e.cod_carrera
                     JOIN periodo pe ON pe.cod_periodo = e.cod_periodo
                     LEFT JOIN canton    ca ON ca.cod_canton    = e.cod_canton
                     LEFT JOIN provincia pr ON pr.cod_provincia = ca.cod_provincia
                    WHERE e.cedula_estu = ?;""", (str(cedula).strip(),))
            row = cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["genero"] = GENERO_APP.get(d.get("genero"), "Femenino")
        return d
    except Exception:
        return None
    finally:
        conn.close()


def listar_estudiantes() -> pd.DataFrame:
    cols = ["codigo_estu", "cedula", "nombre", "apellido", "edad", "genero",
            "email_instituto", "carrera", "provincia", "canton", "periodo"]
    conn = get_conn()
    if conn is None:
        return pd.DataFrame(columns=cols)
    try:
        df = pd.read_sql(
            """SELECT e.codigo_estu, e.cedula_estu AS cedula, p.nombre, p.apellido,
                      p.edad, p.genero AS genero, p.email_instituto,
                      c.nombre_carrera  AS carrera,
                      pr.nombre_provincia AS provincia,
                      ca.nombre_canton  AS canton,
                      pe.anio || '-' || pe.ciclo AS periodo
                 FROM estudiante e
                 JOIN persona  p  ON p.cedula      = e.cedula_estu
                 JOIN carrera  c  ON c.cod_carrera = e.cod_carrera
                 JOIN periodo  pe ON pe.cod_periodo = e.cod_periodo
                 LEFT JOIN canton    ca ON ca.cod_canton    = e.cod_canton
                 LEFT JOIN provincia pr ON pr.cod_provincia = ca.cod_provincia
                ORDER BY e.codigo_estu DESC;""", conn)
        if not df.empty:
            df["genero"] = df["genero"].map(GENERO_APP).fillna("—")
        return df
    except Exception:
        return pd.DataFrame(columns=cols)
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════
#  HISTORIAL MÉDICO  (uno por estudiante)
# ═══════════════════════════════════════════════════════════
def obtener_historial(codigo_estu: str) -> dict | None:
    conn = get_conn()
    if conn is None:
        return None
    try:
        with _cur(conn) as cur:
            cur.execute("SELECT * FROM historial_medico WHERE codigo_estu = ?;",
                        (codigo_estu,))
            row = cur.fetchone()
        return dict(row) if row else None
    except Exception:
        return None
    finally:
        conn.close()


def guardar_historial(codigo_estu, codigo_medico, fecha_apertura, tipo_sangre,
                      alergias, enfermedades_cronicas, discapacidad) -> tuple[bool, str]:
    """
    Crea el historial si no existe, o lo actualiza si ya existe.
    codigo_medico es obligatorio: la tabla lo declara NOT NULL.
    """
    if not codigo_medico:
        return False, "Debes elegir el médico que abre el historial"
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"
            cur.execute("SELECT cod_historial FROM historial_medico "
                        "WHERE codigo_estu = ?;", (codigo_estu,))
            fila = cur.fetchone()

            if fila:
                cur.execute(
                    """UPDATE historial_medico
                          SET codigo_medico = ?, fecha_apertura = ?, tipo_sangre = ?,
                              alergias = ?, enfermedades_cronicas = ?,
                              discapacidad = ?
                        WHERE cod_historial = ?;""",
                    (codigo_medico, fecha_apertura, tipo_sangre or None,
                     alergias or None, enfermedades_cronicas or None,
                     discapacidad or None, fila[0]))
                return True, f"Historial médico actualizado ({fila[0]})"

            cod = _siguiente(cur, "historial_medico", "cod_historial", "H")
            cur.execute(
                """INSERT INTO historial_medico
                     (cod_historial, codigo_estu, codigo_medico, fecha_apertura,
                      tipo_sangre, alergias, enfermedades_cronicas, discapacidad)
                   VALUES (?,?,?,?,?,?,?,?);""",
                (cod, codigo_estu, codigo_medico, fecha_apertura, tipo_sangre or None,
                 alergias or None, enfermedades_cronicas or None, discapacidad or None))
            return True, f"Historial médico creado ({cod})"
    except Exception as e:
        return False, str(e)


# ═══════════════════════════════════════════════════════════
#  ATENCIÓN
# ═══════════════════════════════════════════════════════════
def insertar_atencion(codigo_medico, codigo_estu, fecha_atencion
                      ) -> tuple[bool, str, str | None]:
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos", None
            cod = _siguiente(cur, "atencion", "cod_atencion", "A")
            cur.execute(
                """INSERT INTO atencion (cod_atencion, codigo_medico, codigo_estu,
                                         fecha_atencion)
                   VALUES (?,?,?,?);""",
                (cod, codigo_medico, codigo_estu, fecha_atencion))
            return True, f"Atención registrada ({cod})", cod
    except Exception as e:
        return False, str(e), None


# ═══════════════════════════════════════════════════════════
#  CONSULTA  →  detalle_historial
# ═══════════════════════════════════════════════════════════
def insertar_consulta(datos: dict) -> tuple[bool, str, str | None]:
    """
    datos: codigo_estu, codigo_medico, peso_kg, altura_m, presion_sistolica,
           presion_diastolica, motivo_consulta, fecha_consulta

    El detalle cuelga de historial_medico, así que si el estudiante todavía
    no tiene historial se crea uno automáticamente con esa misma fecha.
    El IMC lo calcula SQLite (columna GENERATED). Se conserva la validación
    de 99.99 como máximo que tenía el esquema original de PostgreSQL.
    """
    peso = float(datos["peso_kg"])
    talla = float(datos["altura_m"])
    imc = peso / (talla ** 2)
    if imc >= 100:
        return False, (f"El IMC calculado sería {imc:.2f} y la columna imc de "
                       "detalle_historial solo admite hasta 99.99. "
                       "Revisa el peso y la talla."), None

    presion = f"{int(datos['presion_sistolica'])}/{int(datos['presion_diastolica'])}"

    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos", None

            cur.execute("SELECT cod_historial FROM historial_medico "
                        "WHERE codigo_estu = ?;", (datos["codigo_estu"],))
            fila = cur.fetchone()
            if fila:
                cod_historial = fila[0]
            else:
                if not datos.get("codigo_medico"):
                    return False, ("El estudiante no tiene historial médico y no se "
                                   "indicó el médico que debe abrirlo."), None
                cod_historial = _siguiente(cur, "historial_medico", "cod_historial", "H")
                cur.execute(
                    """INSERT INTO historial_medico
                         (cod_historial, codigo_estu, codigo_medico, fecha_apertura)
                       VALUES (?,?,?,?);""",
                    (cod_historial, datos["codigo_estu"], datos["codigo_medico"],
                     datos["fecha_consulta"]))

            cod_detalle = _siguiente(cur, "detalle_historial", "cod_detalle", "D")
            cur.execute(
                """INSERT INTO detalle_historial
                     (cod_detalle, cod_historial, motivo_consulta, peso, talla,
                      presion_arterial, fecha_detalle)
                   VALUES (?,?,?,?,?,?,?);""",
                (cod_detalle, cod_historial, datos.get("motivo_consulta") or None,
                 round(peso, 2), round(talla, 2), presion, datos["fecha_consulta"]))

            if datos.get("codigo_medico"):
                cod_at = _siguiente(cur, "atencion", "cod_atencion", "A")
                cur.execute(
                    """INSERT INTO atencion (cod_atencion, codigo_medico, codigo_estu,
                                             fecha_atencion)
                       VALUES (?,?,?,?);""",
                    (cod_at, datos["codigo_medico"], datos["codigo_estu"],
                     datos["fecha_consulta"]))

            return True, f"Consulta guardada ({cod_detalle})", cod_detalle
    except Exception as e:
        return False, str(e), None


def consultas_de_estudiante(codigo_estu: str) -> pd.DataFrame:
    conn = get_conn()
    if conn is None:
        return pd.DataFrame()
    try:
        return pd.read_sql(_SQL_HISTORIA + " WHERE e.codigo_estu = ? "
                           "ORDER BY d.fecha_detalle DESC;", conn, params=(codigo_estu,))
    except Exception:
        return pd.DataFrame()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════
#  LECTURA IoT  (lo que envía el ESP32)
# ═══════════════════════════════════════════════════════════
def insertar_signos(spo2, bpm, temp, cod_detalle=None, origen="ESP32", puerto=None):
    """
    lectura_iot cuelga de detalle_historial, así que hace falta una consulta
    guardada antes. El esquema no tiene columnas de origen ni de puerto:
    esos datos se quedan solo en la pantalla.
    """
    if not cod_detalle:
        return False, ("Primero guarda la consulta en «Datos del Estudiante»: "
                       "la lectura del ESP32 se guarda colgada de ella."), None
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos", None
            cod = _siguiente(cur, "lectura_iot", "cod_lectura", "L")
            cur.execute(
                """INSERT INTO lectura_iot (cod_lectura, cod_detalle, frecuencia_cardiaca,
                                            saturacion_oxigeno, temperatura_corporal)
                   VALUES (?,?,?,?,?);""",
                (cod, cod_detalle, int(bpm), round(float(spo2), 2),
                 round(float(temp), 2)))
            return True, f"Signos vitales guardados ({cod})", cod
    except Exception as e:
        return False, str(e), None


def ultima_lectura() -> dict | None:
    conn = get_conn()
    if conn is None:
        return None
    try:
        with _cur(conn) as cur:
            cur.execute("SELECT * FROM lectura_iot ORDER BY cod_lectura DESC LIMIT 1;")
            row = cur.fetchone()
        return dict(row) if row else None
    except Exception:
        return None
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════
#  PREDICCIÓN
#
#  La tabla prediccion no tiene clave foránea hacia lectura_iot, así que
#  para no perder la trazabilidad el código de la predicción se deriva del
#  código de la lectura:  L000007  →  PR000007
#  Ese es el enlace que usan los reportes.
# ═══════════════════════════════════════════════════════════
def insertar_prediccion(nivel, p_bajo, p_medio, p_alto, cod_lectura=None):
    if not cod_lectura:
        return False, ("Primero guarda los signos vitales: la predicción se enlaza "
                       "con el código de esa lectura.")
    try:
        with cursor() as (cur, _):
            if cur is None:
                return False, "Sin conexión a la base de datos"
            cod = "PR" + str(cod_lectura)[1:]
            cur.execute(
                """INSERT INTO prediccion (cod_prediccion, nivel_riesgo, prob_bajo,
                                           prob_medio, prob_alto, confianza)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT (cod_prediccion) DO UPDATE SET
                       nivel_riesgo = EXCLUDED.nivel_riesgo,
                       prob_bajo    = EXCLUDED.prob_bajo,
                       prob_medio   = EXCLUDED.prob_medio,
                       prob_alto    = EXCLUDED.prob_alto,
                       confianza    = EXCLUDED.confianza;""",
                (cod, RIESGO_BD.get(nivel, "BAJO"), round(p_bajo, 2),
                 round(p_medio, 2), round(p_alto, 2),
                 round(max(p_bajo, p_medio, p_alto), 2)))
            return True, f"Predicción guardada ({cod})"
    except Exception as e:
        return False, str(e)


# ═══════════════════════════════════════════════════════════
#  REPORTES
#  El esquema no trae ninguna vista, así que la historia clínica completa
#  se arma con este JOIN. presion_arterial viene como texto '118/76' y se
#  parte aquí en sus dos componentes numéricos.
# ═══════════════════════════════════════════════════════════
_SQL_HISTORIA = """
SELECT
    d.cod_detalle,
    e.codigo_estu,
    e.cedula_estu                       AS estudiante_cedula,
    p.nombre                            AS estudiante_nombre,
    p.apellido                          AS estudiante_apellido,
    p.edad,
    p.genero                      AS genero,
    c.nombre_carrera                    AS carrera,
    h.tipo_sangre, h.alergias, h.enfermedades_cronicas, h.discapacidad,
    pm.nombre                           AS medico_nombre,
    pm.apellido                         AS medico_apellido,
    d.peso                              AS peso_kg,
    d.talla                             AS altura_m,
    d.imc,
    d.presion_arterial,
    CAST(substr(d.presion_arterial, 1, instr(d.presion_arterial, '/') - 1) AS INTEGER) AS presion_sistolica,
    CAST(substr(d.presion_arterial, instr(d.presion_arterial, '/') + 1) AS INTEGER) AS presion_diastolica,
    d.motivo_consulta,
    d.fecha_detalle                     AS fecha_consulta,
    l.saturacion_oxigeno                AS saturacion_oxigeno_pct,
    l.frecuencia_cardiaca,
    l.temperatura_corporal              AS temperatura_corporal_c,
    pr.nivel_riesgo               AS nivel_riesgo,
    pr.prob_bajo, pr.prob_medio, pr.prob_alto, pr.confianza
FROM detalle_historial d
JOIN historial_medico h ON h.cod_historial = d.cod_historial
JOIN estudiante       e ON e.codigo_estu   = h.codigo_estu
JOIN persona          p ON p.cedula        = e.cedula_estu
JOIN carrera          c ON c.cod_carrera   = e.cod_carrera
LEFT JOIN medico      m  ON m.codigo_medico = h.codigo_medico
LEFT JOIN persona     pm ON pm.cedula       = m.cedula_medico
LEFT JOIN lectura_iot l  ON l.cod_detalle   = d.cod_detalle
LEFT JOIN prediccion  pr ON pr.cod_prediccion = 'PR' || SUBSTR(l.cod_lectura, 2)
"""


@st.cache_data(ttl=60, show_spinner=False)
def historia_completa() -> pd.DataFrame:
    conn = get_conn()
    if conn is None:
        return pd.DataFrame()
    try:
        df = pd.read_sql(_SQL_HISTORIA + ";", conn)
        if not df.empty:
            df["genero"] = df["genero"].map(GENERO_APP).fillna("—")
            df["nivel_riesgo"] = df["nivel_riesgo"].map(RIESGO_APP)
            df["imc"] = pd.to_numeric(df["imc"], errors="coerce")
        return df
    except Exception:
        return pd.DataFrame()
    finally:
        conn.close()


def contar(tabla: str) -> int:
    conn = get_conn()
    if conn is None:
        return 0
    try:
        with _cur(conn) as cur:
            cur.execute(f"SELECT COUNT(*) FROM {tabla};")   # nombres fijos, no input del usuario
            return cur.fetchone()[0]
    except Exception:
        return 0
    finally:
        conn.close()
