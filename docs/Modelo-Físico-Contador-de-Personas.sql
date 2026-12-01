-- ============================================================
--  Proyecto: Contador de Personas (Vision por Computadora)
--  Base de datos relacional MySQL / MariaDB  ·  esquema 'practica'
--  Ejecutar desde root:   mysql -u root -p < create_database.sql
-- ============================================================
CREATE DATABASE IF NOT EXISTS practica CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE practica;

CREATE TABLE IF NOT EXISTS entidad (
    ID_Entidad       INT PRIMARY KEY,
    Nombre           VARCHAR(100) NOT NULL,
    Descripcion      VARCHAR(255),
    Contacto         VARCHAR(100),
    ID_Tipo_Entidad  INT
);

CREATE TABLE IF NOT EXISTS registro_conteo (
    ID_Registro      INT PRIMARY KEY,
    ID_Entidad       INT,
    Fecha            DATE,
    Hora             TIME,
    Conteo_Hombres   INT DEFAULT 0,
    Conteo_Mujeres   INT DEFAULT 0,
    Conteo_Total     INT GENERATED ALWAYS AS (Conteo_Hombres + Conteo_Mujeres) STORED,
    CONSTRAINT fk_rc_entidad FOREIGN KEY (ID_Entidad) REFERENCES entidad (ID_Entidad)
);

CREATE TABLE IF NOT EXISTS personas (
    ID_Persona        INT PRIMARY KEY,
    ID_Registro       INT,
    Genero_Aproximado VARCHAR(20),
    Edad_Aproximada   INT,
    Color_Aproximado  VARCHAR(30),
    Corte_Cabello     VARCHAR(30),
    Altura_Aproximada FLOAT,
    CONSTRAINT fk_p_registro FOREIGN KEY (ID_Registro) REFERENCES registro_conteo (ID_Registro)
);

CREATE TABLE IF NOT EXISTS eventos (
    ID_Evento    INT PRIMARY KEY AUTO_INCREMENT,
    ID_Registro  INT,
    Fecha        DATE,
    Hora         TIME,
    Evento       VARCHAR(10),
    Genero       VARCHAR(20),
    Persona_ID   INT,
    CONSTRAINT fk_e_registro FOREIGN KEY (ID_Registro) REFERENCES registro_conteo (ID_Registro)
);
