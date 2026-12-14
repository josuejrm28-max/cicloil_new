-- =====================================================
-- CiclOil - Tablas de resultados de minería de datos
-- (las crea automáticamente mineria/pipeline.py si no existen)
-- =====================================================

CREATE TABLE IF NOT EXISTS mineria_ejecuciones (
  id_ejecucion   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  ejecutado_en   DATETIME     NOT NULL,
  modo           ENUM('completo','inferencia') NOT NULL,
  duracion_seg   DECIMAL(7,2) NOT NULL,
  n_vehiculos    INT UNSIGNED NOT NULL,
  n_cambios      INT UNSIGNED NOT NULL,
  resultado      LONGTEXT     NOT NULL      -- JSON con métricas, parámetros y gráficos
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mineria_segmentos (
  id_vehiculo      INT UNSIGNED PRIMARY KEY,
  cluster_id       TINYINT UNSIGNED NOT NULL,
  perfil           VARCHAR(40)  NOT NULL,   -- perfil de uso descubierto por K-Means
  perfil_declarado VARCHAR(10)  NOT NULL,   -- tipo_uso registrado por el usuario
  coincide         TINYINT(1)   NOT NULL,   -- 1 si el declarado coincide con el descubierto
  n_cambios        INT UNSIGNED NOT NULL,
  dias_prom        DECIMAL(7,2) NOT NULL,
  km_prom          DECIMAL(9,2) NOT NULL,
  km_dia           DECIMAL(8,2) NOT NULL,
  pca1             DOUBLE       NOT NULL,
  pca2             DOUBLE       NOT NULL,
  calculado_en     DATETIME     NOT NULL,
  CONSTRAINT fk_seg_vehiculo FOREIGN KEY (id_vehiculo)
    REFERENCES vehiculos (id_vehiculo) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mineria_predicciones (
  id_vehiculo     INT UNSIGNED PRIMARY KEY,
  ultimo_cambio   DATE         NOT NULL,
  n_cambios       INT UNSIGNED NOT NULL,
  dias_predichos  DECIMAL(7,1) NOT NULL,    -- días hasta el próximo cambio (regresión)
  fecha_estimada  DATE         NOT NULL,
  modelo          VARCHAR(40)  NOT NULL,
  calculado_en    DATETIME     NOT NULL,
  CONSTRAINT fk_pred_vehiculo FOREIGN KEY (id_vehiculo)
    REFERENCES vehiculos (id_vehiculo) ON DELETE CASCADE
) ENGINE=InnoDB;
