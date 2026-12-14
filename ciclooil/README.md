# CiclOil – Proyecto final de Minería de Datos (ULEAM Ext. El Carmen)

Sistema inteligente de gestión y predicción del cambio de aceite vehicular: base de datos **MySQL**, interfaz web CRUD (**Node.js / Express**), módulo de minería de datos en **Python (scikit-learn)** y un **dashboard analítico** integrado a la aplicación.

- **Carrera:** Software (5.° Nivel) – ULEAM Ext. El Carmen
- **Docente:** Ing. Saed Reascos
- **Integrantes:** Cedeño Bolívar, Tapullo Jefferson, Robles Josué

## Cómo fluye la información
```
Interfaz web (CRUD) ──► MySQL (usuarios, vehiculos, cambios_aceite, registros_uso)
                              │
                 mineria/pipeline.py  (ETL + K-Means + Regresión)
                              │
              MySQL (mineria_segmentos, mineria_predicciones, mineria_ejecuciones)
                              │
              Dashboard de minería (pestaña de la misma aplicación)
```

## Estructura del repositorio
- `database/schema.sql`: creación de la base `ciclooil` (5 tablas normalizadas, PK/FK y restricciones).
- `database/seed.sql` y `database/generar_seed.py`: carga masiva reproducible (5,133 registros).
- `database/auditoria.sql`: consultas de auditoría y calidad de datos.
- `database/mineria.sql`: tablas donde se guardan los resultados de minería (las crea el pipeline si no existen).
- `server.js`: API REST (CRUD con validaciones) y endpoints `/api/mineria/*` del dashboard.
- `public/`: interfaz (`index.html`), dashboard (`dashboard.js`) y Chart.js local (`vendor/`, funciona sin internet).
- `mineria/`: módulo de minería de datos
  - `db.py` conexión a MySQL · `etl.py` extracción, variables, imputación, outliers, codificación y escalado
  - `modelos.py` K-Means y regresión (Ridge, Random Forest, Gradient Boosting) · `pipeline.py` orquesta y guarda en MySQL
  - `requirements.txt` librerías de Python.
- `docs/`: guía de demostración y estructura del informe técnico.

## Cómo ejecutar el proyecto localmente
1. Inicia **Wampserver** (icono en verde) y abre **phpMyAdmin**.
2. Pestaña **Importar** (sin seleccionar base): importa `database/schema.sql`. Luego selecciona `ciclooil` → **Importar** → `database/seed.sql`.
3. Instala **Python 3.9+** (python.org, marcando *Add Python to PATH*) y las librerías:
   ```bash
   pip install -r mineria/requirements.txt
   ```
4. En la carpeta del proyecto:
   ```bash
   npm install
   npm start
   ```
   *(Si `root` de MySQL tiene contraseña: `set DB_PASS=tuclave` en CMD o `$env:DB_PASS="tuclave"` en PowerShell. Si Python no se llama `python`, define `PYTHON`, por ejemplo `set PYTHON=py`.)*
5. Abre `http://localhost:3000` → pestaña **Dashboard de minería** → **Reentrenar modelos** (≈20 s la primera vez).

También se puede ejecutar el pipeline por consola: `python mineria/pipeline.py` (entrenamiento completo) o `python mineria/pipeline.py --modo inferencia` (usa los modelos guardados y solo actualiza perfiles y predicciones).

## Minería de datos
| Modelo | Tipo | Qué responde | Métricas |
|---|---|---|---|
| K-Means | No supervisado | ¿Qué perfiles reales de uso existen? (k elegido por silueta, k = 2..8) | Silueta, Davies-Bouldin, Calinski-Harabasz, ARI vs. uso declarado |
| Ridge / Random Forest / Gradient Boosting | Supervisado (regresión) | ¿Cuántos días faltan para el próximo cambio? | RMSE, MAE, R² (train/CV/test), importancia por permutación, error por perfil |

Validación: partición 80/20 **agrupada por vehículo** (evita fuga de datos) y `GroupKFold(5)` con `GridSearchCV` para los hiperparámetros. Los datos de CiclOil son simulados con `generar_seed.py`.
