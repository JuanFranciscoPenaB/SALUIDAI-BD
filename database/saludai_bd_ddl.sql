-- SaludAI-BD · Esquema para SQLite (equivalente al de PostgreSQL)
-- Cambios respecto a PostgreSQL:
--   · ENUM genero_tipo / riesgo_tipo  ->  CHECK (col IN (...))
--   · CHARACTER VARYING(n)            ->  VARCHAR(n)
--   · DECIMAL(p,s)                    ->  REAL
--   · imc GENERATED ... POWER()       ->  ROUND(peso / (talla*talla), 2)

CREATE TABLE IF NOT EXISTS provincia (
    cod_provincia    VARCHAR(10) PRIMARY KEY,
    nombre_provincia VARCHAR(50) NOT NULL
);

CREATE TABLE IF NOT EXISTS canton (
    cod_canton    VARCHAR(10) PRIMARY KEY,
    cod_provincia VARCHAR(10) NOT NULL,
    nombre_canton VARCHAR(50) NOT NULL,
    FOREIGN KEY (cod_provincia) REFERENCES provincia(cod_provincia)
);

CREATE TABLE IF NOT EXISTS carrera (
    cod_carrera    VARCHAR(10) PRIMARY KEY,
    nombre_carrera VARCHAR(100) NOT NULL,
    siglas_carrera VARCHAR(20),
    ciudad_carrera VARCHAR(30)
);

CREATE TABLE IF NOT EXISTS periodo (
    cod_periodo  VARCHAR(10) PRIMARY KEY,
    anio         INTEGER NOT NULL,
    ciclo        VARCHAR(10) NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin    DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS persona (
    cedula          VARCHAR(10) PRIMARY KEY,
    nombre          VARCHAR(50) NOT NULL,
    apellido        VARCHAR(50) NOT NULL,
    edad            INTEGER,
    genero          VARCHAR(1) CHECK (genero IN ('M', 'F')),
    email_instituto VARCHAR(60)
);

CREATE TABLE IF NOT EXISTS estudiante (
    codigo_estu     VARCHAR(10) PRIMARY KEY,
    cedula_estu     VARCHAR(10) NOT NULL UNIQUE,
    cod_canton      VARCHAR(10),
    cod_carrera     VARCHAR(10) NOT NULL,
    cod_periodo     VARCHAR(10) NOT NULL,
    pais_origen     VARCHAR(30),
    nacionalidad    VARCHAR(30),
    etnia           VARCHAR(30),
    email_personal  VARCHAR(60),
    tipo_colegio    VARCHAR(20),
    pais_residencia VARCHAR(30),
    politica_cuota  VARCHAR(20),
    tipo_estudiante VARCHAR(20),
    FOREIGN KEY (cedula_estu) REFERENCES persona(cedula),
    FOREIGN KEY (cod_canton)  REFERENCES canton(cod_canton),
    FOREIGN KEY (cod_carrera) REFERENCES carrera(cod_carrera),
    FOREIGN KEY (cod_periodo) REFERENCES periodo(cod_periodo)
);

CREATE TABLE IF NOT EXISTS medico (
    codigo_medico VARCHAR(10) PRIMARY KEY,
    cedula_medico VARCHAR(10) NOT NULL UNIQUE,
    telefono      VARCHAR(20),
    direccion     VARCHAR(120),
    FOREIGN KEY (cedula_medico) REFERENCES persona(cedula)
);

CREATE TABLE IF NOT EXISTS atencion (
    cod_atencion   VARCHAR(10) PRIMARY KEY,
    codigo_medico  VARCHAR(10) NOT NULL,
    codigo_estu    VARCHAR(10) NOT NULL,
    fecha_atencion DATE NOT NULL,
    FOREIGN KEY (codigo_medico) REFERENCES medico(codigo_medico),
    FOREIGN KEY (codigo_estu)   REFERENCES estudiante(codigo_estu)
);

CREATE TABLE IF NOT EXISTS historial_medico (
    cod_historial         VARCHAR(10) PRIMARY KEY,
    codigo_estu           VARCHAR(10) NOT NULL UNIQUE,
    codigo_medico         VARCHAR(10) NOT NULL,
    fecha_apertura        DATE NOT NULL,
    tipo_sangre           VARCHAR(5),
    alergias              VARCHAR(100),
    enfermedades_cronicas VARCHAR(50),
    discapacidad          VARCHAR(30),
    FOREIGN KEY (codigo_estu)   REFERENCES estudiante(codigo_estu),
    FOREIGN KEY (codigo_medico) REFERENCES medico(codigo_medico)
);

CREATE TABLE IF NOT EXISTS detalle_historial (
    cod_detalle      VARCHAR(10) PRIMARY KEY,
    cod_historial    VARCHAR(10) NOT NULL,
    motivo_consulta  VARCHAR(100),
    peso             REAL,
    talla            REAL,
    imc              REAL GENERATED ALWAYS AS (ROUND(peso / (talla * talla), 2)) STORED,
    presion_arterial VARCHAR(10),
    fecha_detalle    DATE NOT NULL,
    FOREIGN KEY (cod_historial) REFERENCES historial_medico(cod_historial)
);

CREATE TABLE IF NOT EXISTS lectura_iot (
    cod_lectura          VARCHAR(10) PRIMARY KEY,
    cod_detalle          VARCHAR(10) NOT NULL,
    frecuencia_cardiaca  INTEGER,
    saturacion_oxigeno   REAL,
    temperatura_corporal REAL,
    FOREIGN KEY (cod_detalle) REFERENCES detalle_historial(cod_detalle)
);

CREATE TABLE IF NOT EXISTS prediccion (
    cod_prediccion VARCHAR(10) PRIMARY KEY,
    nivel_riesgo   VARCHAR(5) NOT NULL CHECK (nivel_riesgo IN ('BAJO', 'MEDIO', 'ALTO')),
    prob_bajo      REAL,
    prob_medio     REAL,
    prob_alto      REAL,
    confianza      REAL
);
