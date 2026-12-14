"""CiclOil - Modelos de minería de datos (fases 4 y 5 de CRISP-DM).

Modelo 1 (no supervisado): K-Means -> perfiles de uso reales de los vehículos.
Modelo 2 (supervisado):    Regresión -> días hasta el próximo cambio de aceite.
"""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score,
                             mean_absolute_error, mean_squared_error, r2_score, silhouette_score)
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from etl import (BIN_REG, CAT_REG, FEATURES_KMEANS, NUM_REG, OBJETIVO, ORD_REG, LimitadorIQR,
                 preprocesador_regresion)

SEMILLA = 42
COLS_REG = NUM_REG + ORD_REG + CAT_REG + BIN_REG
NOMBRES_K3 = ["Uso alto", "Uso medio", "Uso bajo"]      # de menos a más días entre cambios


def _rmse(y, p):
    return float(np.sqrt(mean_squared_error(y, p)))


# =========================================================== K-MEANS
def entrenar_kmeans(veh):
    """Agrupa vehículos por su comportamiento real (días y km entre cambios).
    Elige k con el coeficiente de silueta (k = 2..8)."""
    prep = Pipeline([("outliers", LimitadorIQR(1.5)), ("escalar", StandardScaler())])
    X = prep.fit_transform(veh[FEATURES_KMEANS])

    seleccion, mejor = [], None
    for k in range(2, min(8, len(veh) - 1) + 1):
        km = KMeans(n_clusters=k, n_init=20, random_state=SEMILLA).fit(X)
        sil = float(silhouette_score(X, km.labels_))
        seleccion.append({"k": k, "silueta": round(sil, 4), "inercia": round(float(km.inertia_), 2),
                          "davies_bouldin": round(float(davies_bouldin_score(X, km.labels_)), 4),
                          "calinski_harabasz": round(float(calinski_harabasz_score(X, km.labels_)), 1)})
        if mejor is None or sil > mejor[0]:
            mejor = (sil, k, km)
    sil, k, km = mejor

    # reordenar clusters: 0 = menos días entre cambios (uso más intensivo)
    medias = veh.assign(c=km.labels_).groupby("c")["dias_prom"].mean().sort_values()
    orden = list(medias.index)                       # orden[r] = id original del cluster con rango r
    remap = {old: r for r, old in enumerate(orden)}
    etiquetas = np.array([remap[c] for c in km.labels_])
    if k == 3:
        nombres = NOMBRES_K3
    else:                                            # nombre descriptivo: frecuencia y km por día
        est = veh.assign(c=etiquetas).groupby("c")[["dias_prom", "km_dia"]].mean()
        nombres = [f"Grupo {r + 1} · {est.loc[r, 'dias_prom']:.0f} d · {est.loc[r, 'km_dia']:.0f} km/día" for r in range(k)]

    pca = PCA(n_components=2, random_state=SEMILLA).fit(X)
    coords = pca.transform(X)

    out = veh.copy()
    out["cluster"] = etiquetas
    out["perfil"] = [nombres[c] for c in etiquetas]
    out["pca1"], out["pca2"] = coords[:, 0], coords[:, 1]

    # tipo de uso declarado dominante en cada cluster (referencia para detectar inconsistencias)
    ref = {c: out[out.cluster == c]["tipo_uso"].mode().iloc[0] for c in range(k)}
    out["coincide"] = [int(t == ref[c]) for t, c in zip(out["tipo_uso"], out["cluster"])]

    perfiles = []
    for c in range(k):
        s = out[out.cluster == c]
        perfiles.append({
            "cluster": c, "nombre": nombres[c], "n": int(len(s)),
            "dias_prom": round(float(s.dias_prom.mean()), 1), "km_prom": round(float(s.km_prom.mean())),
            "km_dia": round(float(s.km_dia.mean()), 1), "declarado_dominante": ref[c],
            "declarado": {u: int((s.tipo_uso == u).sum()) for u in ["alto", "medio", "bajo"]},
        })

    resultado = {
        "algoritmo": "K-Means (n_init=20, random_state=42)",
        "variables": FEATURES_KMEANS,
        "k_optimo": int(k), "criterio_k": "mayor coeficiente de silueta (k = 2..8)",
        "silueta": round(sil, 4),
        "davies_bouldin": round(float(davies_bouldin_score(X, etiquetas)), 4),
        "calinski_harabasz": round(float(calinski_harabasz_score(X, etiquetas)), 1),
        "ari_vs_declarado": round(float(adjusted_rand_score(out["tipo_uso"], etiquetas)), 4),
        "pct_coincide": round(float(out["coincide"].mean() * 100), 1),
        "n_inconsistentes": int((out["coincide"] == 0).sum()),
        "varianza_pca": [round(float(v), 4) for v in pca.explained_variance_ratio_],
        "seleccion_k": seleccion, "perfiles": perfiles, "nombres": nombres,
    }
    bundle = {"prep": prep, "kmeans": km, "pca": pca, "remap": remap, "nombres": nombres, "ref": ref}
    return out, resultado, bundle


def asignar_perfiles(bundle, veh):
    """Inferencia: asigna perfil a vehículos usando el K-Means ya entrenado."""
    X = bundle["prep"].transform(veh[FEATURES_KMEANS])
    etiquetas = np.array([bundle["remap"][c] for c in bundle["kmeans"].predict(X)])
    coords = bundle["pca"].transform(X)
    out = veh.copy()
    out["cluster"] = etiquetas
    out["perfil"] = [bundle["nombres"][c] for c in etiquetas]
    out["pca1"], out["pca2"] = coords[:, 0], coords[:, 1]
    out["coincide"] = [int(t == bundle["ref"][c]) for t, c in zip(out["tipo_uso"], out["cluster"])]
    return out


# ========================================================= REGRESIÓN
def _candidatos():
    return {
        "Ridge": (Ridge(), {"modelo__alpha": [0.1, 1, 10, 100]}),
        "Random Forest": (RandomForestRegressor(n_estimators=150, random_state=SEMILLA, n_jobs=1),
                          {"modelo__max_depth": [4, 8, None], "modelo__min_samples_leaf": [1, 5, 10]}),
        "Gradient Boosting": (GradientBoostingRegressor(random_state=SEMILLA),
                              {"modelo__n_estimators": [100, 200], "modelo__learning_rate": [0.05, 0.1],
                               "modelo__max_depth": [2, 3]}),
    }


def _pipe(estimador):
    return Pipeline([("prep", preprocesador_regresion()), ("modelo", estimador)])


def entrenar_regresion(eventos, perfil_por_vehiculo):
    """Predice dias_al_siguiente. Partición 80/20 agrupada por vehículo,
    validación cruzada GroupKFold(5) y búsqueda de hiperparámetros."""
    ev = eventos[eventos[OBJETIVO].notna()].reset_index(drop=True)
    X, y, grupos = ev[COLS_REG], ev[OBJETIVO].astype(float), ev["id_vehiculo"]

    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEMILLA).split(X, y, grupos))
    Xtr, Xte, ytr, yte, gtr = X.iloc[tr], X.iloc[te], y.iloc[tr], y.iloc[te], grupos.iloc[tr]

    cv = GroupKFold(n_splits=5)
    scoring = {"rmse": "neg_root_mean_squared_error", "r2": "r2"}
    modelos, ajustados = [], {}
    for nombre, (est, rejilla) in _candidatos().items():
        gs = GridSearchCV(_pipe(est), rejilla, cv=cv, scoring=scoring, refit="rmse", n_jobs=-1)
        gs.fit(Xtr, ytr, groups=gtr)
        i = gs.best_index_
        pte, ptr = gs.predict(Xte), gs.predict(Xtr)
        ajustados[nombre] = (gs, pte)
        modelos.append({
            "nombre": nombre,
            "mejores_params": {k.replace("modelo__", ""): (None if v is None else (v if isinstance(v, (int, float)) else str(v)))
                               for k, v in gs.best_params_.items()},
            "combinaciones": int(len(gs.cv_results_["params"])),
            "cv_rmse": round(float(-gs.cv_results_["mean_test_rmse"][i]), 3),
            "cv_r2": round(float(gs.cv_results_["mean_test_r2"][i]), 4),
            "train_r2": round(float(r2_score(ytr, ptr)), 4),
            "test_rmse": round(_rmse(yte, pte), 3), "test_mae": round(float(mean_absolute_error(yte, pte)), 3),
            "test_r2": round(float(r2_score(yte, pte)), 4),
        })

    # líneas base para comparar
    media = DummyRegressor(strategy="mean").fit(Xtr, ytr).predict(Xte)
    mediana_ant = float(np.nanmedian(Xtr["dias_cambio_ant"]))
    ingenuo = Xte["dias_cambio_ant"].fillna(mediana_ant).to_numpy()
    baselines = [
        {"nombre": "Línea base: promedio global", "test_rmse": round(_rmse(yte, media), 3),
         "test_mae": round(float(mean_absolute_error(yte, media)), 3), "test_r2": round(float(r2_score(yte, media)), 4)},
        {"nombre": "Línea base: repetir intervalo anterior", "test_rmse": round(_rmse(yte, ingenuo), 3),
         "test_mae": round(float(mean_absolute_error(yte, ingenuo)), 3), "test_r2": round(float(r2_score(yte, ingenuo)), 4)},
    ]

    mejor = min(modelos, key=lambda m: m["cv_rmse"])["nombre"]   # se elige con CV, no con el test
    gs_mejor, pred_te = ajustados[mejor]

    imp = permutation_importance(gs_mejor.best_estimator_, Xte, yte, scoring="neg_root_mean_squared_error",
                                 n_repeats=10, random_state=SEMILLA, n_jobs=1)
    importancia = sorted(({"variable": c, "importancia": round(float(m), 3), "desv": round(float(s), 3)}
                          for c, m, s in zip(COLS_REG, imp.importances_mean, imp.importances_std)),
                         key=lambda d: -d["importancia"])

    ev_te = ev.iloc[te].assign(pred=pred_te, real=yte.to_numpy())
    ev_te["perfil"] = ev_te["id_vehiculo"].map(perfil_por_vehiculo).fillna("Sin perfil")
    error_perfil = [{"perfil": p, "n": int(len(s)), "rmse": round(_rmse(s.real, s.pred), 2),
                     "mae": round(float(mean_absolute_error(s.real, s.pred)), 2)}
                    for p, s in ev_te.groupby("perfil")]
    muestra = ev_te.sample(min(350, len(ev_te)), random_state=SEMILLA)
    dispersion = [{"real": float(r), "pred": round(float(p), 1), "perfil": pf}
                  for r, p, pf in zip(muestra.real, muestra.pred, muestra.perfil)]

    resultado = {
        "variable_objetivo": "días hasta el próximo cambio de aceite",
        "variables": COLS_REG, "mejor": mejor,
        "validacion": "Partición 80/20 agrupada por vehículo + GroupKFold(5) con búsqueda de hiperparámetros (GridSearchCV)",
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "vehiculos_train": int(grupos.iloc[tr].nunique()), "vehiculos_test": int(grupos.iloc[te].nunique()),
        "modelos": modelos, "baselines": baselines, "importancia": importancia,
        "error_por_perfil": error_perfil, "dispersion": dispersion,
    }

    # modelo final: se reentrena con TODOS los datos etiquetados para predecir
    estimador = _candidatos()[mejor][0].set_params(**{k.replace("modelo__", ""): v for k, v in gs_mejor.best_params_.items()})
    final = _pipe(estimador).fit(X, y)
    return resultado, {"modelo": final, "nombre": mejor}


def predecir_proximos(bundle, eventos):
    """Aplica el modelo al último cambio de cada vehículo (fila sin objetivo)."""
    ult = eventos[eventos[OBJETIVO].isna()].copy()
    ult["dias_predichos"] = np.clip(bundle["modelo"].predict(ult[COLS_REG]), 1, None)
    ult["fecha_estimada"] = ult["fecha_cambio"] + pd.to_timedelta(ult["dias_predichos"].round(), unit="D")
    ult["modelo_nombre"] = bundle["nombre"]
    return ult
