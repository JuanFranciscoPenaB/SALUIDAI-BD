"""
modelo/entrenar_modelo.py — Entrenamiento del Random Forest
============================================================
Ejecuta:   python modelo/entrenar_modelo.py

Lee Datos_Clinicos.xlsx, entrena el clasificador y guarda modelo_rf.pkl
junto con las métricas de evaluación.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import cross_val_score, train_test_split

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import DATASET, FEATURES, MODELO_PKL  # noqa: E402

AQUI = Path(__file__).parent


def cargar_datos() -> pd.DataFrame:
    if not DATASET.exists():
        raise FileNotFoundError(f"No se encontró el dataset en {DATASET}")
    df = pd.read_excel(DATASET)
    # El Excel trae la columna 'genero' con Hombre/Mujer → la codificamos
    df["genero_num"] = (df["genero"] == "Hombre").astype(int)
    return df


def entrenar(verbose: bool = True) -> dict:
    df = cargar_datos()

    faltantes = [c for c in FEATURES + ["categoria_riesgo_modelo"] if c not in df.columns]
    if faltantes:
        raise ValueError(f"Al dataset le faltan columnas: {faltantes}")

    X = df[FEATURES]
    y = df["categoria_riesgo_modelo"]           # Bajo / Moderado / Alto

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y)

    modelo = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_leaf=1,
        class_weight="balanced",   # compensa que el 80% de los casos son "Moderado"
        random_state=42,
        n_jobs=-1,
    )
    modelo.fit(X_tr, y_tr)

    y_pred = modelo.predict(X_te)
    acc = accuracy_score(y_te, y_pred)
    f1m = f1_score(y_te, y_pred, average="macro")
    cv = cross_val_score(modelo, X, y, cv=5, n_jobs=-1)
    etiquetas = list(modelo.classes_)
    cm = confusion_matrix(y_te, y_pred, labels=etiquetas)

    importancias = sorted(
        [{"variable": f, "importancia": round(float(i), 4)}
         for f, i in zip(FEATURES, modelo.feature_importances_)],
        key=lambda d: -d["importancia"])

    metricas = {
        "exactitud": round(float(acc), 4),
        "f1_macro": round(float(f1m), 4),
        "cv5_media": round(float(cv.mean()), 4),
        "cv5_desviacion": round(float(cv.std()), 4),
        "n_total": int(len(df)),
        "n_entrenamiento": int(len(X_tr)),
        "n_prueba": int(len(X_te)),
        "etiquetas": etiquetas,
        "matriz_confusion": cm.tolist(),
        "importancias": importancias,
        "distribucion_clases": y.value_counts().to_dict(),
        "reporte": classification_report(y_te, y_pred, output_dict=True, zero_division=0),
    }

    # Guardamos modelo + metadatos en un solo archivo
    joblib.dump({"modelo": modelo, "features": FEATURES,
                 "clases": etiquetas, "metricas": metricas}, MODELO_PKL)
    (AQUI / "metricas.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False), encoding="utf-8")

    if verbose:
        print("═" * 62)
        print("  ENTRENAMIENTO COMPLETADO — Random Forest")
        print("═" * 62)
        print(f"  Registros totales    : {len(df):,}")
        print(f"  Entrenamiento/Prueba : {len(X_tr):,} / {len(X_te):,}")
        print(f"  Exactitud            : {acc:.2%}")
        print(f"  F1 macro             : {f1m:.4f}")
        print(f"  Validación cruzada   : {cv.mean():.2%} (±{cv.std():.2%})")
        print("\n  Variables más importantes:")
        for d in importancias[:6]:
            barra = "█" * int(d["importancia"] * 60)
            print(f"    {d['variable']:<24} {d['importancia']:.4f} {barra}")
        print(f"\n  Matriz de confusión ({', '.join(etiquetas)}):")
        for fila, et in zip(cm, etiquetas):
            print(f"    {et:<10} {fila}")
        print(f"\n  ✔ Modelo guardado en: {MODELO_PKL}")
        print("═" * 62)

    return metricas


# ═══════════════════════════════════════════════════════════
#  CARGA Y PREDICCIÓN (lo que usa la app)
# ═══════════════════════════════════════════════════════════
def cargar_modelo():
    """Devuelve el diccionario guardado. Si no existe el .pkl, entrena primero."""
    if not MODELO_PKL.exists():
        print("No se encontró modelo_rf.pkl — entrenando por primera vez...")
        entrenar(verbose=False)
    return joblib.load(MODELO_PKL)


def predecir(datos: dict) -> dict:
    """
    datos: diccionario con las 11 claves de config.FEATURES
    Devuelve: nivel ('Bajo'/'Medio'/'Alto'), probabilidades y confianza.
    """
    paquete = cargar_modelo()
    modelo, features = paquete["modelo"], paquete["features"]

    fila = pd.DataFrame([[float(datos[f]) for f in features]], columns=features)
    proba = modelo.predict_proba(fila)[0]
    clases = list(modelo.classes_)

    # El dataset dice "Moderado"; en la interfaz lo llamamos "Medio"
    traducir = {"Bajo": "Bajo", "Moderado": "Medio", "Alto": "Alto"}
    probs = {traducir.get(c, c): round(float(p) * 100, 2) for c, p in zip(clases, proba)}
    for k in ("Bajo", "Medio", "Alto"):
        probs.setdefault(k, 0.0)

    nivel = max(probs, key=probs.get)
    return {
        "nivel": nivel,
        "probabilidades": probs,
        "confianza": probs[nivel],
        "importancias": paquete["metricas"]["importancias"],
    }


if __name__ == "__main__":
    entrenar()
