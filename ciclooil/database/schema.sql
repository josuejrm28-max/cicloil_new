-- =====================================================
-- CiclOil - Sistema inteligente de gestión y predicción
-- del cambio de aceite vehicular
-- Motor: MySQL 8.0+
-- =====================================================

DROP DATABASE IF EXISTS ciclooil;
CREATE DATABASE ciclooil
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE ciclooil;

-- -----------------------------------------------------
-- 1. usuarios: dueños de los vehículos
-- -----------------------------------------------------
CREATE TABLE usuarios (
  id_usuario     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre         VARCHAR(100) NOT NULL,
  correo         VARCHAR(120) NOT NULL,
  telefono       VARCHAR(15)  NULL,
  fecha_registro DATE         NOT NULL DEFAULT (CURRENT_DATE),
  CONSTRAINT uq_usuarios_correo UNIQUE (correo),
  CONSTRAINT ck_usuarios_nombre CHECK (CHAR_LENGTH(TRIM(nombre)) >= 3)
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 2. tipos_aceite: catálogo de aceites
-- -----------------------------------------------------
CREATE TABLE tipos_aceite (
  id_tipo_aceite       TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre               VARCHAR(60) NOT NULL,
  viscosidad           VARCHAR(15) NOT NULL,            -- ej. 10W-40
  base                 ENUM('mineral','semisintetico','sintetico') NOT NULL,
  intervalo_km_recomendado INT UNSIGNED NOT NULL,
  CONSTRAINT uq_tipos_aceite_nombre UNIQUE (nombre),
  CONSTRAINT ck_tipos_aceite_intervalo CHECK (intervalo_km_recomendado BETWEEN 1000 AND 20000)
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 3. vehiculos: cada vehículo pertenece a un usuario
-- -----------------------------------------------------
CREATE TABLE vehiculos (
  id_vehiculo   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_usuario    INT UNSIGNED NOT NULL,
  placa         VARCHAR(8)   NOT NULL,                  -- ej. MBA-1234
  marca         VARCHAR(40)  NOT NULL,
  modelo        VARCHAR(40)  NOT NULL,
  anio          SMALLINT UNSIGNED NOT NULL,
  tipo_uso      ENUM('alto','medio','bajo') NOT NULL,   -- perfil declarado por el usuario
  km_actual     INT UNSIGNED NOT NULL DEFAULT 0,
  CONSTRAINT uq_vehiculos_placa UNIQUE (placa),
  CONSTRAINT ck_vehiculos_anio CHECK (anio BETWEEN 1990 AND 2027),
  CONSTRAINT ck_vehiculos_km   CHECK (km_actual >= 0),
  CONSTRAINT fk_vehiculos_usuario FOREIGN KEY (id_usuario)
    REFERENCES usuarios (id_usuario)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE INDEX idx_vehiculos_usuario ON vehiculos (id_usuario);

-- -----------------------------------------------------
-- 4. cambios_aceite: historial de mantenimiento
-- -----------------------------------------------------
CREATE TABLE cambios_aceite (
  id_cambio       INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_vehiculo     INT UNSIGNED NOT NULL,
  id_tipo_aceite  TINYINT UNSIGNED NOT NULL,
  fecha_cambio    DATE NOT NULL,
  km_al_cambio    INT UNSIGNED NOT NULL,
  costo           DECIMAL(7,2) NOT NULL,
  taller          VARCHAR(80)  NULL,
  observaciones   VARCHAR(255) NULL,
  CONSTRAINT ck_cambios_km    CHECK (km_al_cambio > 0),
  CONSTRAINT ck_cambios_costo CHECK (costo >= 0),
  CONSTRAINT uq_cambios_vehiculo_fecha UNIQUE (id_vehiculo, fecha_cambio),
  CONSTRAINT fk_cambios_vehiculo FOREIGN KEY (id_vehiculo)
    REFERENCES vehiculos (id_vehiculo)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_cambios_tipo FOREIGN KEY (id_tipo_aceite)
    REFERENCES tipos_aceite (id_tipo_aceite)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE INDEX idx_cambios_fecha ON cambios_aceite (fecha_cambio);

-- -----------------------------------------------------
-- 5. registros_uso: lecturas de odómetro / uso del vehículo
-- -----------------------------------------------------
CREATE TABLE registros_uso (
  id_registro     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_vehiculo     INT UNSIGNED NOT NULL,
  fecha_registro  DATE NOT NULL,
  km_odometro     INT UNSIGNED NOT NULL,
  km_recorridos   SMALLINT UNSIGNED NOT NULL DEFAULT 0, -- desde el registro anterior
  CONSTRAINT ck_uso_odometro CHECK (km_odometro >= 0),
  CONSTRAINT uq_uso_vehiculo_fecha UNIQUE (id_vehiculo, fecha_registro),
  CONSTRAINT fk_uso_vehiculo FOREIGN KEY (id_vehiculo)
    REFERENCES vehiculos (id_vehiculo)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- Datos base del catálogo
-- -----------------------------------------------------
INSERT INTO tipos_aceite (nombre, viscosidad, base, intervalo_km_recomendado) VALUES
  ('Mineral 20W-50',        '20W-50', 'mineral',       3000),
  ('Mineral 15W-40',        '15W-40', 'mineral',       4000),
  ('Semisintético 10W-40',  '10W-40', 'semisintetico', 5000),
  ('Semisintético 5W-30',   '5W-30',  'semisintetico', 6000),
  ('Sintético 5W-30',       '5W-30',  'sintetico',     8000),
  ('Sintético 0W-20',       '0W-20',  'sintetico',    10000);
