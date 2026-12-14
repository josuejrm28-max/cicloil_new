"""CiclOil - ETL y preparación de datos (fase 3 de CRISP-DM).

Extrae los datos de MySQL, construye las variables de análisis y define los
transformadores de preprocesamiento (imputación, outliers, codificación y
escalado) que se usan dentro de los pipelines de scikit-learn, de modo que
todo se ajusta SOLO con datos de entrenamiento (sin fuga de datos).
"""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from db import consulta

ORDEN_USO = ["bajo", "medio", "alto"]
ORDEN_BASE = ["mineral", "semisintetico", "sintetico"]


# ---------------------------------------------------------------- extracción
def extraer(con):
    vehiculos = consulta(con, "SELECT id_vehiculo, id_usuario, placa, marca, modelo, anio, tipo_uso FROM vehiculos")
    cambios = consulta(con, """
        SELECT c.id_cambio, c.id_vehiculo, c.fecha_cambio, c.km_al_cambio, c.costo,
               t.base, t.intervalo_km_recomendado
        FROM cambios_aceite c JOIN tipos_aceite t ON t.id_tipo_aceite = c.id_tipo_aceite
        ORDER BY c.id_vehiculo, c.fecha_cambio""")
    cambios["fecha_cambio"] = pd.to_datetime(cambios["fecha_cambio"])
    return vehiculos, cambios


# ------------------------------------------------- transformador de outliers
class LimitadorIQR(BaseEstimator, TransformerMixin):
    """Recorta (winsorize) cada columna a [Q1-k*IQR, Q3+k*IQR].
    Los límites se aprenden en fit() solo con los datos de entrenamiento."""

    def __init__(self, k=1.5):
        self.k = k

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        q1 = np.nanpercentile(X, 25, axis=0)
        q3 = np.nanpercentile(X, 75, axis=0)
        iqr = q3 - q1
        self.inf_ = q1 - self.k * iqr
        self.sup_ = q3 + self.k * iqr
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.inf_, self.sup_)

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features, dtype=object)


# ------------------------------------- variables para la REGRESIÓN (eventos)
NUM_REG = ["dias_cambio_ant", "km_cambio_ant", "km_por_dia_ant", "prom_dias_prev",
           "prom_km_prev", "n_cambios_prev", "antiguedad", "km_al_cambio",
           "intervalo_km_recomendado"]
ORD_REG = ["tipo_uso", "base"]
CAT_REG = ["marca"]
BIN_REG = ["primer_cambio"]   # 1 = aún no hay historial previo (indicador de faltante)
OBJETIVO = "dias_al_siguiente"


def dataset_eventos(vehiculos, cambios):
    """Una fila por cambio de aceite. Las variables describen SOLO lo que se
    sabía hasta ese cambio; el objetivo es cuántos días pasaron hasta el
    siguiente cambio (NaN en el último cambio de cada vehículo: esas filas
    se usan para la predicción real)."""
    d = cambios.sort_values(["id_vehiculo", "fecha_cambio"]).copy()
    g = d.groupby("id_vehiculo")
    d["dias_cambio_ant"] = g["fecha_cambio"].diff().dt.days
    d["km_cambio_ant"] = g["km_al_cambio"].diff()
    d["km_por_dia_ant"] = d["km_cambio_ant"] / d["dias_cambio_ant"]
    # promedio histórico "hasta el cambio anterior" (expanding, sin incluir el actual)
    d["prom_dias_prev"] = g["dias_cambio_ant"].transform(lambda s: s.expanding().mean())
    d["prom_km_prev"] = g["km_cambio_ant"].transform(lambda s: s.expanding().mean())
    d["n_cambios_prev"] = g.cumcount()
    d[OBJETIVO] = g["fecha_cambio"].shift(-1).sub(d["fecha_cambio"]).dt.days
    d = d.merge(vehiculos[["id_vehiculo", "placa", "marca", "anio", "tipo_uso"]], on="id_vehiculo", how="left")
    d["antiguedad"] = d["fecha_cambio"].dt.year - d["anio"]
    d["primer_cambio"] = (d["n_cambios_prev"] == 0).astype(int)
    return d


def preprocesador_regresion():
    """Imputación (mediana) + indicador de faltante + límites IQR + escalado
    para numéricas; codificación ordinal para tipo_uso/base; One-Hot para marca."""
    numericas = Pipeline([
        ("imputar", SimpleImputer(strategy="median")),
        ("outliers", LimitadorIQR(1.5)),
        ("escalar", StandardScaler()),
    ])
    ordinales = Pipeline([
        ("imputar", SimpleImputer(strategy="most_frequent")),
        ("ordinal", OrdinalEncoder(categories=[ORDEN_USO, ORDEN_BASE], handle_unknown="use_encoded_value", unknown_value=-1)),
        ("escalar", StandardScaler()),
    ])
    categoricas = Pipeline([
        ("imputar", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    return ColumnTransformer([
        ("num", numericas, NUM_REG),
        ("ord", ordinales, ORD_REG),
        ("cat", categoricas, CAT_REG),
        ("bin", "passthrough", BIN_REG),
    ])


# ----------------------------------- variables para K-MEANS (por vehículo)
FEATURES_KMEANS = ["dias_prom", "km_prom", "km_dia"]


def dataset_vehiculos(vehiculos, cambios):
    """Una fila por vehículo con >= 2 cambios (hace falta al menos un intervalo)."""
    d = cambios.sort_values(["id_vehiculo", "fecha_cambio"]).copy()
    g = d.groupby("id_vehiculo")
    d["dias"] = g["fecha_cambio"].diff().dt.days
    d["km"] = g["km_al_cambio"].diff()
    agg = g.agg(n_cambios=("id_cambio", "count"), primera=("fecha_cambio", "min"),
                ultima=("fecha_cambio", "max"), km_ini=("km_al_cambio", "min"),
                km_fin=("km_al_cambio", "max"))
    agg["dias_prom"] = g["dias"].mean()
    agg["km_prom"] = g["km"].mean()
    span = (agg["ultima"] - agg["primera"]).dt.days.replace(0, np.nan)
    agg["km_dia"] = (agg["km_fin"] - agg["km_ini"]) / span
    agg = agg[agg["n_cambios"] >= 2].dropna(subset=FEATURES_KMEANS).reset_index()
    return agg.merge(vehiculos[["id_vehiculo", "placa", "marca", "modelo", "tipo_uso"]], on="id_vehiculo", how="left")


# --------------------------------------------- informe de calidad (ETL)
def contar_outliers_iqr(serie, k=1.5):
    s = serie.dropna()
    q1, q3 = s.quantile(.25), s.quantile(.75)
    iqr = q3 - q1
    return int(((s < q1 - k * iqr) | (s > q3 + k * iqr)).sum())


def informe_etl(vehiculos, cambios, eventos, veh_feat):
    """Resumen de lo que hizo el pipeline, para mostrarlo en el dashboard y
    documentarlo en el informe técnico."""
    n_obj = int(eventos[OBJETIVO].notna().sum())
    nulos = {c: int(eventos[c].isna().sum()) for c in NUM_REG if eventos[c].isna().any()}
    out = {c: contar_outliers_iqr(eventos[c]) for c in ["dias_cambio_ant", "km_cambio_ant", "km_por_dia_ant"]}
    out[OBJETIVO] = contar_outliers_iqr(eventos[OBJETIVO])
    return {
        "vehiculos": int(len(vehiculos)),
        "cambios": int(len(cambios)),
        "eventos_modelables": n_obj,
        "eventos_sin_objetivo": int(len(eventos) - n_obj),
        "vehiculos_clustering": int(len(veh_feat)),
        "vehiculos_excluidos_clustering": int(len(vehiculos) - len(veh_feat)),
        "nulos_por_variable": nulos,
        "outliers_iqr": out,
        "pasos": [
            "Extracción desde MySQL (vehiculos, cambios_aceite, tipos_aceite)",
            "Variables de historial por cambio (intervalo anterior, promedios previos, antigüedad)",
            "Imputación de nulos con la mediana + variable indicadora primer_cambio (el primer cambio de cada vehículo no tiene historial)",
            "Límite de outliers por regla IQR (1.5 x IQR), aprendido solo con datos de entrenamiento",
            "Codificación ordinal (tipo_uso, base de aceite) y One-Hot (marca)",
            "Escalado estándar (StandardScaler) dentro del pipeline, ajustado solo con entrenamiento",
            "Partición train/test agrupada por vehículo (evita fuga de datos entre filas del mismo vehículo)",
        ],
    }
