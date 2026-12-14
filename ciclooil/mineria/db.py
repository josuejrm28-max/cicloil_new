"""CiclOil - Acceso a MySQL para el módulo de minería de datos.

Usa las mismas variables de entorno que server.js (DB_HOST, DB_USER, DB_PASS,
DB_NAME) y, opcionalmente, DB_PORT.
"""
import os
import pymysql
import pandas as pd
from decimal import Decimal


def conectar():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASS", ""),
        database=os.environ.get("DB_NAME", "ciclooil"),
        port=int(os.environ.get("DB_PORT", "3306")),
        charset="utf8mb4",
        autocommit=False,
    )


def consulta(con, sql, params=None):
    """Ejecuta un SELECT y devuelve un DataFrame (Decimal -> float)."""
    with con.cursor() as cur:
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        filas = cur.fetchall()
    df = pd.DataFrame(list(filas), columns=cols)
    for c in df.columns:
        if df[c].dtype == object:
            validos = df[c].dropna()
            if len(validos) and isinstance(validos.iloc[0], Decimal):
                df[c] = df[c].astype(float)
    return df


def ejecutar_script(con, ruta):
    """Ejecuta un archivo .sql sencillo (sentencias separadas por ';')."""
    with open(ruta, encoding="utf-8") as fh:
        lineas = [l for l in fh.read().splitlines() if not l.strip().startswith("--")]
    with con.cursor() as cur:
        for sentencia in "\n".join(lineas).split(";"):
            if sentencia.strip():
                cur.execute(sentencia)
    con.commit()
