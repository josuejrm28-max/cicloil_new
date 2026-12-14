# Guía de la demostración en vivo (10 minutos)

La rúbrica pide el flujo completo: **ingreso de un dato en la interfaz → almacenamiento en BD → actualización/inferencia en el dashboard**.

## Antes de entrar al aula (checklist)
- [ ] Wampserver en verde. `ciclooil` importada (schema + seed). Abrir phpMyAdmin en la base `ciclooil`.
- [ ] `python --version` responde (3.9+) y `pip install -r mineria/requirements.txt` ya se ejecutó.
- [ ] `npm install` hecho y `npm start` corriendo (`http://localhost:3000`).
- [ ] Entrar a **Dashboard de minería** y pulsar **Reentrenar modelos** una vez (≈20 s) para dejarlo cargado.
- [ ] Anotar el total de registros (`SELECT COUNT(*) FROM cambios_aceite;`) para comparar después de insertar.
- [ ] Repositorio de GitHub abierto en una pestaña y público (probar en ventana de incógnito).

## Guion sugerido (10 min, 3 integrantes)
| Min | Quién | Qué muestra |
|---|---|---|
| 0–1 | Integrante 1 | Problema: la lubricadora no sabe cuándo vuelve cada cliente. Arquitectura (diagrama del README). |
| 1–3 | Integrante 1 | Base de datos: DER, diccionario, 5 tablas, ≥5,000 registros. Ejecutar `database/auditoria.sql`. |
| 3–5 | Integrante 2 | **Flujo en vivo**: pestaña *Cambios de aceite* → registrar un cambio para un vehículo → mostrar la fila en phpMyAdmin → `SELECT COUNT(*)` (subió en 1). |
| 5–6 | Integrante 2 | Dashboard: aparece el aviso «1 cambio nuevo» → **Actualizar predicciones** (≈1 s) → buscar la placa y mostrar que su fecha estimada cambió. |
| 6–8 | Integrante 3 | Modelos: K-Means (por qué k=4, silueta) y regresión (3 modelos, línea base, RMSE/R², importancia). Mostrar **Reentrenar modelos**. |
| 8–10 | Integrante 3 | Decisiones: vehículos vencidos / posible abandono, 16 vehículos con uso mal declarado, limitaciones y trabajo futuro. |

## Preguntas probables y respuestas cortas
- **¿Por qué estos dos modelos?** K-Means descubre perfiles reales sin usar la etiqueta; la regresión predice cuántos días faltan. Responden las dos preguntas del negocio (¿quién es cada cliente? ¿cuándo vuelve?).
- **¿Por qué k = 4 y no 3?** Se probó k = 2..8 y la silueta es máxima en 4 (0.685; con k = 3 es 0.665). El perfil de uso alto se divide en dos grupos con la misma frecuencia (cada ~32 días) pero distinto kilometraje (121 vs 164 km/día).
- **¿Cómo evitaron la fuga de datos?** Cada fila es un cambio y usa solo información previa a ese cambio; la partición train/test es **por vehículo** (ningún vehículo está en ambos lados); imputación, límites IQR y escalado se aprenden solo con el entrenamiento (están dentro del `Pipeline`).
- **¿Por qué elegir el modelo con CV y no con el test?** Para que el test siga siendo una evaluación independiente. Random Forest y Gradient Boosting quedan prácticamente empatados (RMSE ≈ 8.3 días); ambos superan por mucho a las líneas base (19.3 y 11.6 días).
- **¿Qué significa R² ≈ 0.81?** El modelo explica ~81 % de la variación en los días entre cambios; el error típico es ≈ 8 días sobre intervalos de 30–80 días.
- **¿Los datos son reales?** No: son simulados con `generar_seed.py` con perfiles de uso realistas (se declara en el informe). Con datos reales de una lubricadora se reentrena con el mismo botón.
- **¿Qué es «Posible abandono»?** Regla de negocio (no modelo): el cambio lleva más retraso que la mitad del intervalo previsto.
- **¿Cómo se conecta Python con la base?** `mineria/db.py` (PyMySQL) lee las tablas, `pipeline.py` escribe en `mineria_*` y Express las lee para el dashboard.

## Si algo falla
| Síntoma | Solución |
|---|---|
| «No se encontró Python 3» | Instalar Python marcando *Add Python to PATH*, o `set PYTHON=py` y reiniciar `npm start`. |
| «Faltan librerías de Python» | `pip install -r mineria/requirements.txt` |
| Dashboard vacío | Pulsar **Reentrenar modelos**. |
| Error de conexión a MySQL | Revisar que Wampserver esté en verde y `DB_PASS` si `root` tiene clave. |
| El reentrenamiento tarda | Normal la primera vez (≈20–40 s según el equipo); mientras tanto explicar el ETL. |
