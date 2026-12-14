#!/usr/bin/env python3
"""CiclOil - Pipeline de minería de datos conectado a MySQL.

  python mineria/pipeline.py                  entrenamiento completo (ETL + K-Means + Regresión)
  python mineria/pipeline.py --modo inferencia  reutiliza los modelos guardados y solo actualiza
                                              perfiles y predicciones con los datos nuevos

Lee de las tablas transaccionales, entrena, y escribe los resultados en
mineria_ejecuciones / mineria_segmentos / mineria_predicciones, que son las que
consume el dashboard de la aplicación.
"""
import argparse
import json
import os
import sys
import time

import joblib
import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from db import conectar, consulta, ejecutar_script          # noqa: E402
from etl import dataset_eventos, dataset_vehiculos, extraer, informe_etl   # noqa: E402
from modelos import (asignar_perfiles, entrenar_kmeans, entrenar_regresion,   # noqa: E402
                     predecir_proximos)

RUTA_MODELOS = os.path.join(AQUI, "modelos")
F_REG = os.path.join(RUTA_MODELOS, "regresion.joblib")
F_KM = os.path.join(RUTA_MODELOS, "kmeans.joblib")


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def _json_seguro(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    return str(o)


def guardar(con, segmentos, predicciones, resultado, modo, duracion):
    ahora = consulta(con, "SELECT NOW() AS t")["t"].iloc[0]
    seg = [(int(r.id_vehiculo), int(r.cluster), str(r.perfil), str(r.tipo_uso), int(r.coincide), int(r.n_cambios),
            round(float(r.dias_prom), 2), round(float(r.km_prom), 2), round(float(r.km_dia), 2),
            float(r.pca1), float(r.pca2), ahora) for r in segmentos.itertuples()]
    pred = [(int(r.id_vehiculo), r.fecha_cambio.date(), int(r.n_cambios_prev) + 1, round(float(r.dias_predichos), 1),
             r.fecha_estimada.date(), str(r.modelo_nombre), ahora) for r in predicciones.itertuples()]
    with con.cursor() as cur:
        cur.execute("DELETE FROM mineria_segmentos")
        cur.executemany("""INSERT INTO mineria_segmentos (id_vehiculo, cluster_id, perfil, perfil_declarado, coincide,
            n_cambios, dias_prom, km_prom, km_dia, pca1, pca2, calculado_en) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", seg)
        cur.execute("DELETE FROM mineria_predicciones")
        cur.executemany("""INSERT INTO mineria_predicciones (id_vehiculo, ultimo_cambio, n_cambios, dias_predichos,
            fecha_estimada, modelo, calculado_en) VALUES (%s,%s,%s,%s,%s,%s,%s)""", pred)
        cur.execute("""INSERT INTO mineria_ejecuciones (ejecutado_en, modo, duracion_seg, n_vehiculos, n_cambios, resultado)
            VALUES (%s,%s,%s,%s,%s,%s)""", (ahora, modo, round(duracion, 2), resultado["datos"]["vehiculos"],
                                            resultado["datos"]["cambios"],
                                            json.dumps(resultado, default=_json_seguro, ensure_ascii=False)))
    con.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["completo", "inferencia"], default="completo")
    modo = ap.parse_args().modo
    t0 = time.time()
    os.makedirs(RUTA_MODELOS, exist_ok=True)

    con = conectar()
    try:
        ejecutar_script(con, os.path.join(AQUI, "..", "database", "mineria.sql"))
        log("1/4 Extrayendo datos de MySQL...")
        vehiculos, cambios = extraer(con)
        if len(cambios) < 50:
            raise SystemExit("Hay muy pocos cambios de aceite para entrenar (mínimo 50).")
        eventos = dataset_eventos(vehiculos, cambios)
        veh = dataset_vehiculos(vehiculos, cambios)
        etl = informe_etl(vehiculos, cambios, eventos, veh)

        b_reg = b_km = None
        if modo == "inferencia":
            try:
                b_reg, b_km = joblib.load(F_REG), joblib.load(F_KM)
            except Exception as e:       # no existen o fueron guardados con otra versión de scikit-learn
                log(f"No se pudieron cargar los modelos guardados ({type(e).__name__}): se hará un entrenamiento completo.")
                modo = "completo"

        if modo == "completo":
            log("2/4 Entrenando K-Means (perfiles de uso)...")
            segmentos, res_km, b_km = entrenar_kmeans(veh)
            log("3/4 Entrenando regresión (Ridge, Random Forest, Gradient Boosting)...")
            perfil_por_veh = dict(zip(segmentos["id_vehiculo"], segmentos["perfil"]))
            res_reg, b_reg = entrenar_regresion(eventos, perfil_por_veh)
            joblib.dump(b_reg, F_REG)
            joblib.dump(b_km, F_KM)
        else:
            log("2/4 Usando modelos guardados (sin reentrenar)...")
            segmentos = asignar_perfiles(b_km, veh)
            previo = consulta(con, "SELECT resultado FROM mineria_ejecuciones ORDER BY id_ejecucion DESC LIMIT 1")
            base = json.loads(previo["resultado"].iloc[0])
            res_km, res_reg = base["kmeans"], base["regresion"]

        log("4/4 Calculando predicciones y guardando en MySQL...")
        predicciones = predecir_proximos(b_reg, eventos)
        resultado = {"etl": etl, "kmeans": res_km, "regresion": res_reg,
                     "datos": {"vehiculos": int(len(vehiculos)), "cambios": int(len(cambios))}}
        dur = time.time() - t0
        guardar(con, segmentos, predicciones, resultado, modo, dur)
    finally:
        con.close()

    mejor = next(m for m in res_reg["modelos"] if m["nombre"] == res_reg["mejor"])
    print(json.dumps({"ok": True, "modo": modo, "duracion_seg": round(dur, 1), "k": res_km["k_optimo"],
                      "silueta": res_km["silueta"], "mejor_modelo": res_reg["mejor"], "test_r2": mejor["test_r2"],
                      "test_rmse": mejor["test_rmse"], "predicciones": int(len(predicciones))}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:                      # el servidor Express muestra este mensaje en el dashboard
        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        sys.exit(1)
