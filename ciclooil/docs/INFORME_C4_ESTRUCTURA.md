# Estructura del informe técnico C4 (APA 7.ª ed., metodología CRISP-DM)

Los números de abajo corresponden a la ejecución sobre los datos actuales del repositorio. **Antes de entregar, vuelvan a copiar las cifras desde el dashboard** (pueden variar levemente si agregan datos o reentrenan).

## Portada y resumen
Universidad, carrera, asignatura, título («CiclOil: sistema inteligente con minería de datos para la predicción del cambio de aceite vehicular»), integrantes (Apellido Nombre), docente, fecha, enlace al repositorio. Resumen de ~150 palabras.

## 1. Comprensión del negocio
- Problema: la lubricadora no sabe cuándo debe volver cada vehículo; cambios a destiempo = pérdida de clientes o desgaste del motor.
- Objetivos de minería: (1) descubrir perfiles reales de uso; (2) predecir los días hasta el próximo cambio.
- Criterios de éxito: silueta > 0.5; RMSE menor que las líneas base (19.3 d promedio global; 11.6 d repetir intervalo anterior).

## 2. Comprensión de los datos
- DER (Figura 1) y diccionario de datos (Tabla 1). 5 tablas, 5,133 registros (110 usuarios, 131 vehículos, 1,810 cambios, 3,076 registros de uso, 6 tipos de aceite) + los ingresados desde la interfaz.
- Auditoría SQL (nulos, duplicados, rangos, integridad) y exploración: distribución de días entre cambios, km por día, diferencias por tipo de uso.
- Aclarar que los datos son **simulados** (`generar_seed.py`).

## 3. Preparación de los datos (ETL)
Pasos implementados en `mineria/etl.py`: variables de historial por cambio; imputación con mediana (131 nulos por variable: el primer cambio de cada vehículo) + indicador `primer_cambio`; límite de outliers por IQR (8 casos en `km_cambio_ant`); codificación ordinal (`tipo_uso`, `base`) y One-Hot (`marca`); `StandardScaler`; partición agrupada por vehículo. Justificar el escalado: K-Means y Ridge son sensibles a la escala.

## 4. Modelado
- **K-Means**: variables `dias_prom`, `km_prom`, `km_dia`; k de 2 a 8; criterio silueta (k=4: 0.685; k=3: 0.665); n_init=20.
- **Regresión**: Ridge, Random Forest, Gradient Boosting; `GridSearchCV` + `GroupKFold(5)`; líneas base; selección por RMSE en validación cruzada.

## 5. Evaluación
- K-Means: silueta 0.685, Davies-Bouldin 0.407, ARI vs. uso declarado 0.607; 16 vehículos (12.2 %) con uso mal declarado.
- Regresión (test, 355 cambios de 27 vehículos): Random Forest RMSE 8.36 / R² 0.812; Gradient Boosting RMSE 8.33 / R² 0.813; Ridge RMSE 9.18 / R² 0.774. Mejor por CV: el que muestre el dashboard (están prácticamente empatados).
- Interpretabilidad: `km_por_dia_ant` (km/día del intervalo anterior) domina la importancia por permutación.
- Análisis de errores por perfil: el error crece con el intervalo (≈ 5 d en uso alto, ≈ 11 d en uso bajo).
- Discutir sobreajuste (R² train 0.90 vs test 0.81 en Random Forest) y limitaciones.

## 6. Despliegue
Dashboard integrado (capturas): KPIs, perfiles, selección de k, comparación de modelos, predicho vs. real, importancia, tabla de próximos cambios con filtros y alertas (vencido / posible abandono). Botones *Actualizar predicciones* (inferencia ≈ 1 s) y *Reentrenar modelos*. Recomendaciones accionables para la lubricadora.

## 7. Bitácora de uso de IA (obligatoria)
Tabla con: fecha · herramienta · para qué se usó · prompt resumido · qué se aceptó/modificó · quién del equipo lo verificó. **Escríbanla con lo que realmente hicieron**: si la herramienta generó código del módulo de minería, del dashboard o de los scripts SQL, indíquenlo, y anoten cómo lo revisaron y probaron (por ejemplo: ejecutar `auditoria.sql`, comprobar que el reentrenamiento actualiza el dashboard). Cada integrante debe poder explicar lo que el código hace.

## 8. Conclusiones, limitaciones y trabajo futuro
Datos simulados; un solo concesionario; sin factores externos (clima, tipo de ruta); siguiente paso: datos reales, modelo de abandono (clasificación) y alertas por WhatsApp/correo.

## Referencias (APA 7)
Han, J., Kamber, M. y Pei, J. (2012); Pedregosa et al. (2011) para scikit-learn; Chapman et al. (2000) para CRISP-DM; documentación de MySQL, Express y Chart.js. Verificar cada referencia antes de incluirla.

## Formato
El enunciado del C4 no indica un máximo de páginas (el del C3 era de 8): confírmenlo con el ingeniero y, aun así, mantengan el informe compacto con tablas y capturas pequeñas. Rotular **Tabla n** y **Figura n** con título en cursiva.
