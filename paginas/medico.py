"""paginas/medico.py — Gestión de médicos y registro de estudiantes"""
from datetime import date

import streamlit as st

from config import OPCIONES
from database import db
from utils.calculos import validar_cedula_ecuatoriana, validar_email, validar_texto


def render():
    st.title("Gestión de Médicos y Estudiantes")
    st.caption("Registro y consulta del personal médico y de los estudiantes atendidos.")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["📋  Datos del Médico", "➕  Nuevo Médico", "🎓  Registrar Estudiante",
         "🩺  Historial del Estudiante"])

    with tab1:
        _lista_medicos()
    with tab2:
        _form_medico()
    with tab3:
        _form_estudiante()
    with tab4:
        _form_historial()


# ═══════════════════════════════════════════════════════════
#  TAB 1 — LISTA DE MÉDICOS
# ═══════════════════════════════════════════════════════════
def _lista_medicos():
    st.subheader("Médicos registrados")

    df = db.listar_medicos()
    if df.empty:
        st.info("Todavía no hay médicos registrados. Usa la pestaña **Nuevo Médico**.")
        return

    col1, col2 = st.columns([3, 1])
    with col1:
        busqueda = st.text_input("🔍 Buscar por cédula, nombre, apellido o email",
                                 placeholder="Escribe para filtrar…")
    with col2:
        st.write("")
        st.write("")
        st.download_button("⬇ Exportar CSV", df.to_csv(index=False).encode("utf-8"),
                           "medicos.csv", "text/csv")

    if busqueda:
        mascara = df.apply(
            lambda r: busqueda.lower() in " ".join(str(v).lower() for v in r.values), axis=1)
        df = df[mascara]

    st.dataframe(
        df.rename(columns={
            "codigo_medico": "Código", "cedula": "Cédula",
            "nombre": "Nombre", "apellido": "Apellido", "genero": "Género",
            "email": "Email", "telefono": "Teléfono", "direccion": "Dirección",
            "fecha_registro": "Registrado"}),
        use_container_width=True, hide_index=True)

    st.caption(f"{len(df)} médico(s) · consulta: "
               "`SELECT … FROM medico JOIN persona ON cedula = cedula_medico;`")

    # ── Dar de baja ──
    with st.expander("🗑 Dar de baja a un médico"):
        opciones = {f"{r.codigo_medico} — {r.nombre} {r.apellido}": r.codigo_medico
                    for r in df.itertuples()}
        if opciones:
            elegido = st.selectbox("Selecciona el médico", list(opciones.keys()))
            if st.button("Confirmar baja", type="primary"):
                ok, msg = db.eliminar_medico(opciones[elegido])
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()


# ═══════════════════════════════════════════════════════════
#  TAB 2 — NUEVO MÉDICO
# ═══════════════════════════════════════════════════════════
def _form_medico():
    st.info("Estos son los **8 datos** que se registran de un médico. "
            "Los campos marcados con **\\*** son obligatorios.")

    izq, der = st.columns([1.5, 1])

    sugerido = db.sugerir_codigo("medico", "codigo_medico", "M")

    with izq:
        with st.form("form_medico", clear_on_submit=False):
            st.markdown("##### ➕ Formulario — Nuevo Médico")

            c0, c00 = st.columns(2)
            codigo = c0.text_input("1️⃣  Código del médico *", value=sugerido,
                                   max_chars=10,
                                   help="Clave primaria de la tabla medico. "
                                        "Máximo 10 caracteres. Puedes cambiarlo.")
            cedula = c00.text_input("2️⃣  Cédula *",
                                    placeholder="0102030405", max_chars=10,
                                    help="Se valida el dígito verificador")

            c1, c2 = st.columns(2)
            nombre = c1.text_input("3️⃣  Nombre *", placeholder="Carlos")
            apellido = c2.text_input("4️⃣  Apellido *", placeholder="Vera Mendoza")

            genero = st.selectbox("5️⃣  Género *", OPCIONES["genero"])
            email = st.text_input("6️⃣  Email *", placeholder="c.vera@salud.ec")

            c3, c4 = st.columns(2)
            telefono = c3.text_input("7️⃣  Teléfono", placeholder="0987654321",
                                     max_chars=20)
            direccion = c4.text_input("8️⃣  Dirección", max_chars=120,
                                      placeholder="Av. Solano y 12 de Abril")

            guardar = st.form_submit_button("💾  Guardar médico", type="primary",
                                            use_container_width=True)

        if guardar:
            errores = []

            if not codigo.strip():
                errores.append("El código del médico es obligatorio")

            ok, msg = validar_cedula_ecuatoriana(cedula)
            if not ok:
                errores.append(msg)

            for valor, campo in ((nombre, "El nombre"), (apellido, "El apellido")):
                ok, msg = validar_texto(valor, campo)
                if not ok:
                    errores.append(msg)

            ok, msg = validar_email(email)
            if not ok:
                errores.append(msg)

            if errores:
                for e in errores:
                    st.error(e)
            else:
                ok, msg = db.insertar_medico(
                    cedula.strip(), nombre.strip(), apellido.strip(),
                    genero, email.strip().lower(),
                    telefono.strip(), direccion.strip(),
                    codigo_medico=codigo.strip())
                if ok:
                    st.success(msg)
                    st.balloons()
                else:
                    st.error(msg)

    with der:
        st.markdown("##### 👁 Vista previa del registro")
        st.dataframe({
            "Campo": ["codigo_medico", "cedula", "nombre", "apellido", "genero",
                      "email", "telefono", "direccion"],
            "Valor": [codigo or "—", cedula or "—", nombre or "—", apellido or "—",
                      genero, email or "—", telefono or "—", direccion or "—"],
        }, use_container_width=True, hide_index=True)

        st.markdown("##### 🗄 Sentencias que se ejecutan")
        st.caption("Un médico se guarda en **dos tablas**: sus datos personales "
                   "van a `persona` y los de contacto a `medico`.")
        st.code("""INSERT INTO persona (
    cedula, nombre, apellido, genero, email_instituto
) VALUES (?,?,?,?,?);

INSERT INTO medico (
    codigo_medico, cedula_medico, telefono, direccion
) VALUES (?,?,?,?);""", language="sql")


# ═══════════════════════════════════════════════════════════
#  TAB 3 — REGISTRAR ESTUDIANTE
# ═══════════════════════════════════════════════════════════
def _form_estudiante():
    # ── Estado: estudiante que se está editando (None = registro nuevo) ──
    if "est_edit" not in st.session_state:
        st.session_state.est_edit = None

    # ═══════════════════════════════════════════════════════
    #  BUSCADOR POR CÉDULA
    # ═══════════════════════════════════════════════════════
    st.markdown("##### 🔍 Buscar estudiante por cédula")
    st.caption("Si el estudiante ya existe, se cargan sus datos para modificarlos. "
               "Si no existe, se registra como nuevo.")

    b1, b2, b3 = st.columns([3, 1, 1])
    cedula_busca = b1.text_input("Cédula / identificación", max_chars=20,
                                 placeholder="1712345678",
                                 label_visibility="collapsed")
    buscar = b2.button("🔍  Buscar", use_container_width=True)
    limpiar = b3.button("＋  Nuevo", use_container_width=True,
                        help="Limpia el formulario para registrar a otro estudiante")

    if limpiar:
        st.session_state.est_edit = None
        st.rerun()

    if buscar:
        if not cedula_busca.strip():
            st.warning("Escribe una cédula para buscar.")
        else:
            encontrado = db.buscar_estudiante_por_cedula(cedula_busca.strip())
            if encontrado:
                st.session_state.est_edit = encontrado
                st.rerun()
            else:
                st.session_state.est_edit = None
                st.warning(
                    f"No existe ningún estudiante con la cédula **{cedula_busca.strip()}**. "
                    "Puedes registrarlo con el formulario de abajo.")

    est = st.session_state.est_edit
    modo_edicion = est is not None

    if modo_edicion:
        st.success(f"✏️ **Modificando a:** {est['nombre']} {est['apellido']} "
                   f"· código {est['codigo_estu']} · cédula {est.get('cedula') or '—'}")
    else:
        st.info("🆕 **Modo registro:** los datos que llenes crearán un estudiante nuevo.")

    st.divider()

    # ═══════════════════════════════════════════════════════
    #  1. DATOS DEL ESTUDIANTE
    # ═══════════════════════════════════════════════════════
    st.markdown("##### 🎓 Datos del estudiante")

    # Catálogos: carrera y período son obligatorios y con clave foránea
    carreras = db.listar_carreras()
    periodos = db.listar_periodos()
    provincias = db.listar_provincias()

    if carreras.empty or periodos.empty:
        st.error("No hay carreras o períodos en la base. Revisa la conexión: "
                 "los catálogos se siembran solos al arrancar la aplicación.")
        return

    def v(campo, defecto=""):
        """Valor actual si estamos editando, o el valor por defecto."""
        return est.get(campo) if modo_edicion and est.get(campo) is not None else defecto

    def pos(codigos, valor):
        """Posición del código dentro de la lista, o 0 si no está."""
        codigos = list(codigos)
        return codigos.index(valor) if valor in codigos else 0

    # La provincia se elige FUERA del formulario: así, al cambiarla, la lista
    # de cantones se filtra al instante (dentro de un form no se recargaría).
    cod_canton_actual = v("cod_canton")

    cprov, ccant = st.columns(2)
    nom_prov = cprov.selectbox(
        "Provincia de residencia", list(provincias["nombre_provincia"]),
        key="est_provincia")
    cod_prov = provincias.loc[
        provincias["nombre_provincia"] == nom_prov, "cod_provincia"].iloc[0]

    cantones = db.listar_cantones(cod_prov)
    if cantones.empty:
        ccant.info("Sin cantones para esa provincia")
        f_canton = None
    else:
        nom_cant = ccant.selectbox("Cantón", list(cantones["nombre_canton"]),
                                   index=pos(cantones["cod_canton"], cod_canton_actual)
                                   if cod_canton_actual in list(cantones["cod_canton"])
                                   else 0,
                                   key="est_canton")
        f_canton = cantones.loc[
            cantones["nombre_canton"] == nom_cant, "cod_canton"].iloc[0]

    sugerido_est = (est["codigo_estu"] if modo_edicion
                    else db.sugerir_codigo("estudiante", "codigo_estu", "E"))

    with st.form("form_estudiante"):
        c0, c00 = st.columns(2)
        f_codigo = c0.text_input("1️⃣  Código del estudiante *", value=sugerido_est,
                                 max_chars=10, disabled=modo_edicion,
                                 help="Clave primaria de la tabla estudiante. "
                                      "Máximo 10 caracteres. Puedes cambiarlo.")
        f_cedula = c00.text_input("2️⃣  Cédula *",
                                  value=v("cedula", cedula_busca.strip()),
                                  max_chars=10, placeholder="1712345678")

        f_email = st.text_input("3️⃣  Email institucional",
                                value=v("email_instituto"), max_chars=60,
                                placeholder="mandrade@tecazuay.edu.ec")

        c3, c4 = st.columns(2)
        f_nombre = c3.text_input("4️⃣  Nombre *", value=v("nombre"),
                                 placeholder="María José")
        f_apellido = c4.text_input("5️⃣  Apellido *", value=v("apellido"),
                                   placeholder="Andrade Pinto")

        c5, c6 = st.columns(2)
        f_edad = c5.number_input("6️⃣  Edad *", 5, 99, int(v("edad", 19)), 1)
        f_genero = c6.selectbox(
            "7️⃣  Género *", OPCIONES["genero"],
            index=OPCIONES["genero"].index(v("genero", "Femenino"))
            if v("genero", "Femenino") in OPCIONES["genero"] else 1)

        nom_carrera = st.selectbox(
            "8️⃣  Carrera *", list(carreras["nombre_carrera"]),
            index=pos(carreras["cod_carrera"], v("cod_carrera")))
        f_carrera = carreras.loc[
            carreras["nombre_carrera"] == nom_carrera, "cod_carrera"].iloc[0]

        etq_periodo = st.selectbox(
            "9️⃣  Período *", list(periodos["etiqueta"]),
            index=pos(periodos["cod_periodo"], v("cod_periodo")))
        f_periodo = periodos.loc[
            periodos["etiqueta"] == etq_periodo, "cod_periodo"].iloc[0]

        st.caption(f"Residencia seleccionada arriba: **{nom_prov}**"
                   + (f" · {nom_cant}" if f_canton else ""))

        etiqueta = "💾  Actualizar estudiante" if modo_edicion else "💾  Registrar estudiante"
        guardar = st.form_submit_button(etiqueta, type="primary",
                                        use_container_width=True)

    if guardar:
        errores = []
        if not f_codigo.strip():
            errores.append("El código del estudiante es obligatorio")

        ok, msg = validar_cedula_ecuatoriana(f_cedula)
        if not ok:
            errores.append(msg)

        for valor, campo in ((f_nombre, "El nombre"), (f_apellido, "El apellido")):
            ok, msg = validar_texto(valor, campo)
            if not ok:
                errores.append(msg)

        if f_email.strip():
            ok, msg = validar_email(f_email)
            if not ok:
                errores.append(msg)

        if errores:
            for e in errores:
                st.error(e)
        elif modo_edicion:
            ok, msg = db.actualizar_estudiante(
                est["codigo_estu"], f_cedula.strip(), f_nombre.strip(),
                f_apellido.strip(), f_edad, f_genero, f_email.strip().lower(),
                f_carrera, f_periodo, f_canton)
            if ok:
                st.success(msg)
                st.session_state.est_edit = db.buscar_estudiante_por_cedula(f_cedula.strip())
                st.rerun()
            else:
                st.error(msg)
        else:
            ok, msg, nuevo = db.insertar_estudiante(
                f_cedula.strip(), f_nombre.strip(), f_apellido.strip(),
                f_edad, f_genero, f_email.strip().lower(),
                f_carrera, f_periodo, f_canton,
                codigo_estu=f_codigo.strip())
            if ok:
                st.success(msg + " — su historial médico se llena en la pestaña "
                                 "**Historial del Estudiante**.")
                st.session_state.est_edit = db.buscar_estudiante_por_cedula(f_cedula.strip())
                st.balloons()
                st.rerun()
            else:
                st.error(msg)

    _tabla_estudiantes()


# ═══════════════════════════════════════════════════════════
#  FICHA DE IDENTIFICACIÓN
# ═══════════════════════════════════════════════════════════
def _buscadores(clave: str, etiqueta_medico: str = "Médico"):
    """
    Dos buscadores por cédula (estudiante y médico) con su ficha de datos.
    Es la ÚNICA forma de elegir: no hay listas desplegables.
    Devuelve (estudiante, medico) como diccionarios, o None en el que falte.
    `clave` distingue los widgets entre pantallas.
    """
    k_est, k_med = f"{clave}_est", f"{clave}_med"

    b1, b2, b3, b4 = st.columns([2, 1, 2, 1])

    ced_est = b1.text_input("🔍 Cédula del estudiante", max_chars=10,
                            placeholder="0150415800", key=f"{clave}_ced_est")
    b2.write("")
    b2.write("")
    if b2.button("Buscar", key=f"{clave}_btn_est", use_container_width=True):
        if not ced_est.strip():
            st.session_state.pop(k_est, None)
            st.warning("Escribe una cédula para buscar al estudiante.")
        else:
            hallado = db.buscar_estudiante_por_cedula(ced_est.strip())
            if hallado:
                st.session_state[k_est] = hallado
            else:
                st.session_state.pop(k_est, None)
                st.warning(f"No existe ningún estudiante con la cédula "
                           f"**{ced_est.strip()}**")

    ced_med = b3.text_input(f"🔍 Cédula del {etiqueta_medico.split()[0].lower()}",
                            max_chars=10, placeholder="0105780621",
                            key=f"{clave}_ced_med")
    b4.write("")
    b4.write("")
    if b4.button("Buscar", key=f"{clave}_btn_med", use_container_width=True):
        if not ced_med.strip():
            st.session_state.pop(k_med, None)
            st.warning("Escribe una cédula para buscar al médico.")
        else:
            hallado = db.buscar_medico_por_cedula(ced_med.strip())
            if hallado:
                st.session_state[k_med] = hallado
            else:
                st.session_state.pop(k_med, None)
                st.warning(f"No existe ningún médico con la cédula "
                           f"**{ced_med.strip()}**")

    est = st.session_state.get(k_est)
    med = st.session_state.get(k_med)

    # ── Fichas ──
    f1, f2 = st.columns(2)
    with f1:
        if est:
            _ficha("🎓 Estudiante", [
                ("Cédula", est["cedula"]), ("Código", est["codigo_estu"]),
                ("Nombres", est["nombre"]), ("Apellidos", est["apellido"]),
                ("Edad", f"{est['edad']} años"), ("Género", est["genero"]),
                ("Carrera", est.get("carrera")), ("Período", est.get("periodo"))])
        else:
            st.info("Busca al **estudiante** por su cédula para ver sus datos.")
    with f2:
        if med:
            _ficha("👨‍⚕️ Médico", [
                ("Cédula", med["cedula"]), ("Código", med["codigo_medico"]),
                ("Nombres", med["nombre"]), ("Apellidos", med["apellido"]),
                ("Género", med["genero"]), ("Teléfono", med.get("telefono")),
                ("Email", med.get("email_instituto"))])
        else:
            st.info("Busca al **médico** por su cédula para ver sus datos.")

    return est, med


def _ficha(titulo: str, campos: list[tuple[str, object]]):
    """Tarjeta con los datos de la persona seleccionada."""
    filas = "".join(
        f"<tr>"
        f"<td style='padding:3px 10px 3px 0;color:#898781;font-size:12.5px;"
        f"white-space:nowrap'>{k}</td>"
        f"<td style='padding:3px 0;font-size:13.5px;font-weight:600;color:#0b0b0b'>"
        f"{v if v not in (None, '') and str(v) != 'nan' else '—'}</td>"
        f"</tr>"
        for k, v in campos)
    st.markdown(
        f"<div style='background:#f7f9fc;border:1px solid rgba(11,11,11,.10);"
        f"border-left:3px solid #2a78d6;border-radius:8px;padding:12px 16px'>"
        f"<div style='font-size:12px;letter-spacing:.4px;color:#52514e;"
        f"margin-bottom:6px'>{titulo}</div>"
        f"<table style='border-collapse:collapse'>{filas}</table></div>",
        unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════
#  TAB 4 — HISTORIAL MÉDICO DEL ESTUDIANTE
# ═══════════════════════════════════════════════════════════
def _form_historial():
    st.subheader("Historial médico del estudiante")
    st.caption("Cada estudiante tiene un único historial. Si ya existe se cargan "
               "sus datos para modificarlos; si no, se crea al guardar.")

    # ═══════════════════════════════════════════════════════
    #  BÚSQUEDA POR CÉDULA — es la única forma de elegir
    # ═══════════════════════════════════════════════════════
    est, med = _buscadores("h", "Médico que abre el historial")
    if est is None or med is None:
        return

    codigo_estu = est["codigo_estu"]
    codigo_medico = med["codigo_medico"]

    st.divider()

    historial = db.obtener_historial(codigo_estu)
    if historial:
        st.caption(f"Historial existente **{historial['cod_historial']}** · "
                   f"abierto el {historial['fecha_apertura']}")
    else:
        st.caption("Este estudiante todavía no tiene historial médico. "
                   "Llénalo y se creará al guardar.")

    def h(campo, defecto=""):
        return historial.get(campo) if historial and historial.get(campo) is not None else defecto

    with st.form("form_historial"):
        h1, h2 = st.columns(2)
        f_fecha = h1.date_input("📅  Fecha de apertura *",
                                value=h("fecha_apertura", date.today()))
        sangre_actual = h("tipo_sangre", "No registra")
        f_sangre = h2.selectbox(
            "🩸  Tipo de sangre", OPCIONES["tipo_sangre"],
            index=OPCIONES["tipo_sangre"].index(sangre_actual)
            if sangre_actual in OPCIONES["tipo_sangre"] else 0)

        f_alergias = st.text_area(
            "⚠️  Alergias", value=h("alergias"), height=80, max_chars=100,
            placeholder="Penicilina, mariscos, polen… Escribe «Ninguna» si no tiene.")

        f_cronicas = st.text_area(
            "🫀  Enfermedades crónicas", value=h("enfermedades_cronicas"), height=80,
            max_chars=50,
            placeholder="Asma, diabetes tipo 1, hipertensión… Escribe «Ninguna» si no tiene.")

        f_discapacidad = st.text_area(
            "♿  Discapacidad", value=h("discapacidad"), height=80, max_chars=30,
            placeholder="Tipo y porcentaje, si aplica. Escribe «Ninguna» si no aplica.")

        guardar_h = st.form_submit_button(
            "💾  Guardar historial médico", type="primary", use_container_width=True)

    if guardar_h:
        ok, msg = db.guardar_historial(
            codigo_estu, codigo_medico, f_fecha,
            None if f_sangre == "No registra" else f_sangre,
            f_alergias.strip(), f_cronicas.strip(), f_discapacidad.strip())
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)

    # ── Resumen de la ficha ──
    if historial:
        with st.expander("📋 Ver ficha médica completa", expanded=True):
            st.dataframe({
                "Campo": ["Cédula", "Estudiante", "Edad", "Género", "Carrera",
                          "Fecha de apertura", "Tipo de sangre", "Alergias",
                          "Enfermedades crónicas", "Discapacidad"],
                "Valor": [est["cedula"] or "—",
                          f"{est['nombre']} {est['apellido']}",
                          str(est["edad"]), est["genero"],
                          est.get("carrera") or "—",
                          str(historial["fecha_apertura"]),
                          historial.get("tipo_sangre") or "No registra",
                          historial.get("alergias") or "—",
                          historial.get("enfermedades_cronicas") or "—",
                          historial.get("discapacidad") or "—"],
            }, use_container_width=True, hide_index=True)


def _tabla_estudiantes():
    """Tabla de los últimos estudiantes, con acceso rápido a su ficha."""
    st.divider()
    st.subheader("Últimos estudiantes registrados")

    df = db.listar_estudiantes()
    if df.empty:
        st.info("Todavía no hay estudiantes registrados.")
        return

    vista = df.head(15).copy()
    vista["cedula"] = vista["cedula"].fillna("—")
    st.dataframe(
        vista.rename(columns={
            "codigo_estu": "Código", "cedula": "Cédula", "nombre": "Nombre",
            "apellido": "Apellido", "edad": "Edad", "genero": "Género",
            "email_instituto": "Email institucional", "carrera": "Carrera",
            "provincia": "Provincia", "canton": "Cantón", "periodo": "Período"}),
        use_container_width=True, hide_index=True)

    con_cedula = df[df["cedula"].notna()]
    if not con_cedula.empty:
        opciones = {f"{r.cedula} — {r.nombre} {r.apellido}": r.cedula
                    for r in con_cedula.itertuples()}
        col1, col2 = st.columns([3, 1])
        elegido = col1.selectbox("Abrir ficha de un estudiante", list(opciones.keys()),
                                 label_visibility="collapsed")
        if col2.button("📂  Abrir ficha", use_container_width=True):
            st.session_state.est_edit = db.buscar_estudiante_por_cedula(opciones[elegido])
            st.rerun()
