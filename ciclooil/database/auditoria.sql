-- =====================================================
-- CiclOil - Consultas de auditoría de calidad de datos
-- Ejecutar después de schema.sql y seed.sql
-- =====================================================
USE ciclooil;

-- 1. Conteo de registros por tabla (volumen total)
SELECT 'usuarios' AS tabla, COUNT(*) AS total FROM usuarios
UNION ALL SELECT 'vehiculos', COUNT(*) FROM vehiculos
UNION ALL SELECT 'tipos_aceite', COUNT(*) FROM tipos_aceite
UNION ALL SELECT 'cambios_aceite', COUNT(*) FROM cambios_aceite
UNION ALL SELECT 'registros_uso', COUNT(*) FROM registros_uso;

SELECT (SELECT COUNT(*) FROM usuarios) + (SELECT COUNT(*) FROM vehiculos)
     + (SELECT COUNT(*) FROM tipos_aceite) + (SELECT COUNT(*) FROM cambios_aceite)
     + (SELECT COUNT(*) FROM registros_uso) AS total_registros_bd;

-- 2. Valores nulos en columnas clave y opcionales
SELECT
  SUM(telefono IS NULL) AS usuarios_sin_telefono,
  COUNT(*)              AS usuarios_total
FROM usuarios;

SELECT
  SUM(taller IS NULL)        AS cambios_sin_taller,
  SUM(observaciones IS NULL) AS cambios_sin_observaciones,
  SUM(km_al_cambio IS NULL OR fecha_cambio IS NULL OR costo IS NULL) AS nulos_en_campos_criticos
FROM cambios_aceite;

-- 3. Duplicados
SELECT placa, COUNT(*) AS veces FROM vehiculos GROUP BY placa HAVING COUNT(*) > 1;
SELECT correo, COUNT(*) AS veces FROM usuarios GROUP BY correo HAVING COUNT(*) > 1;
SELECT id_vehiculo, fecha_cambio, COUNT(*) AS veces
FROM cambios_aceite GROUP BY id_vehiculo, fecha_cambio HAVING COUNT(*) > 1;

-- 4. Rangos válidos
SELECT MIN(anio) AS anio_min, MAX(anio) AS anio_max, MIN(km_actual) AS km_min, MAX(km_actual) AS km_max FROM vehiculos;
SELECT MIN(fecha_cambio) AS primera_fecha, MAX(fecha_cambio) AS ultima_fecha,
       MIN(costo) AS costo_min, MAX(costo) AS costo_max, ROUND(AVG(costo),2) AS costo_prom
FROM cambios_aceite;
SELECT COUNT(*) AS cambios_con_fecha_futura FROM cambios_aceite WHERE fecha_cambio > CURRENT_DATE;

-- 5. Integridad referencial (deben devolver 0)
SELECT COUNT(*) AS vehiculos_sin_usuario
FROM vehiculos v LEFT JOIN usuarios u ON u.id_usuario = v.id_usuario WHERE u.id_usuario IS NULL;
SELECT COUNT(*) AS cambios_sin_vehiculo
FROM cambios_aceite c LEFT JOIN vehiculos v ON v.id_vehiculo = c.id_vehiculo WHERE v.id_vehiculo IS NULL;

-- 6. Coherencia: el km del odómetro nunca debe bajar entre cambios consecutivos (debe dar 0)
SELECT COUNT(*) AS cambios_con_km_que_retrocede
FROM (
  SELECT id_vehiculo, km_al_cambio,
         LAG(km_al_cambio) OVER (PARTITION BY id_vehiculo ORDER BY fecha_cambio) AS km_prev
  FROM cambios_aceite
) t WHERE km_prev IS NOT NULL AND km_al_cambio < km_prev;

-- 7. Vista previa de minería: intervalo promedio entre cambios según tipo de uso declarado
SELECT v.tipo_uso,
       COUNT(DISTINCT v.id_vehiculo) AS vehiculos,
       ROUND(AVG(t.dias_entre_cambios), 1) AS dias_promedio_entre_cambios,
       ROUND(AVG(t.km_entre_cambios))      AS km_promedio_entre_cambios
FROM (
  SELECT id_vehiculo,
         DATEDIFF(fecha_cambio, LAG(fecha_cambio) OVER (PARTITION BY id_vehiculo ORDER BY fecha_cambio)) AS dias_entre_cambios,
         km_al_cambio - LAG(km_al_cambio) OVER (PARTITION BY id_vehiculo ORDER BY fecha_cambio)          AS km_entre_cambios
  FROM cambios_aceite
) t
JOIN vehiculos v ON v.id_vehiculo = t.id_vehiculo
WHERE t.dias_entre_cambios IS NOT NULL
GROUP BY v.tipo_uso
ORDER BY dias_promedio_entre_cambios;
