-- Esquema MySQL del Contador de Personas (coincide con la base `practica`).
-- Si las tablas ya existen, database.py NO las altera. Este script sirve para
-- crear el esquema en una instalación nueva:
--     mysql -u root -p < esquema_mysql.sql
-- Es idempotente (IF NOT EXISTS): no borra ni modifica datos existentes.
-- Collation utf8mb4_unicode_ci: compatible con MySQL 5.7, 8.x y MariaDB.
-- (Una base `practica` creada antes con utf8mb4_0900_ai_ci sigue funcionando.)

CREATE DATABASE IF NOT EXISTS practica
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE practica;

-- Entidad/ubicación a la que pertenece el conteo (cámara, local, etc.).
CREATE TABLE IF NOT EXISTS entidad (
  ID_Entidad INT NOT NULL,
  Nombre VARCHAR(150) NOT NULL,
  Descripcion VARCHAR(255) DEFAULT NULL,
  Contacto VARCHAR(150) DEFAULT NULL,
  ID_Tipo_Entidad INT DEFAULT NULL,
  PRIMARY KEY (ID_Entidad),
  KEY ID_Tipo_Entidad (ID_Tipo_Entidad)
);

-- Una fila por persona re-identificada (identidad única).
CREATE TABLE IF NOT EXISTS personas (
  ID_Persona INT NOT NULL,
  Genero_Aproximado VARCHAR(50) DEFAULT NULL,
  Edad_Aproximada INT DEFAULT NULL,
  Color_Aproximado VARCHAR(100) DEFAULT NULL,   -- color de ropa estimado
  Corte_Cabello VARCHAR(100) DEFAULT NULL,      -- Corto/Medio/Largo (aprox.)
  Altura_Aproximada DECIMAL(5,2) DEFAULT NULL,  -- en cm
  PRIMARY KEY (ID_Persona)
);

-- Conteo agregado por entidad y sesión. Conteo_Total se calcula solo.
CREATE TABLE IF NOT EXISTS registro_conteo (
  ID_Registro INT NOT NULL,
  ID_Entidad INT NOT NULL,
  Fecha DATE DEFAULT NULL,
  Hora TIME DEFAULT NULL,
  Conteo_Hombres INT DEFAULT 0,
  Conteo_Mujeres INT DEFAULT 0,
  Conteo_Total INT GENERATED ALWAYS AS (Conteo_Hombres + Conteo_Mujeres) STORED,
  PRIMARY KEY (ID_Registro),
  KEY ID_Entidad (ID_Entidad),
  CONSTRAINT registro_conteo_ibfk_1 FOREIGN KEY (ID_Entidad)
      REFERENCES entidad (ID_Entidad)
);
