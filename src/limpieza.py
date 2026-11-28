"""Primer paso de limpieza: de data/raw/ a data/processed/.

Por ahora hace lo mínimo y seguro, sin supuestos sobre el contenido:
  * CONSAR: lee cada CSV detectando la codificación, normaliza los nombres de
    columna (minúsculas, sin acentos, con guion bajo) y lo guarda en processed/.
  * Banxico: junta los JSON en una tabla larga (fecha, serie, valor), con los
    valores "N/E" como faltantes.
  * Diccionario: escribe data/processed/diccionario.csv con cada columna, su
    tipo, % de faltantes y un ejemplo. Es el borrador del diccionario de
    variables de la fase 2; la columna "descripcion" se llena a mano.

La limpieza de fondo (fechas, claves de Afore, SIEFORE, deflactar) se agrega
aquí en la semana 2, una vez visto el contenido real de cada archivo.

Uso:  python src/limpieza.py
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
PROC = RAIZ / "data" / "processed"


def normalizar_nombre(col: str) -> str:
    s = unicodedata.normalize("NFKD", str(col)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()
    return s or "columna"


def leer_csv(ruta: Path) -> pd.DataFrame:
    for cod in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(ruta, encoding=cod, low_memory=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No pude leer {ruta}")


def limpiar_consar() -> dict[str, pd.DataFrame]:
    tablas = {}
    for ruta in sorted((RAW / "consar").glob("*.csv")):
        df = leer_csv(ruta)
        df.columns = [normalizar_nombre(c) for c in df.columns]
        df.to_csv(PROC / f"consar_{ruta.stem}.csv", index=False)
        tablas[f"consar_{ruta.stem}"] = df
        print(f"CONSAR {ruta.stem:34s} {len(df):>9,d} filas  {df.shape[1]} columnas")
    return tablas


def limpiar_banxico() -> pd.DataFrame | None:
    filas = []
    for ruta in sorted((RAW / "banxico").glob("*.json")):
        if ruta.name.startswith("_"):
            continue
        serie = json.loads(ruta.read_text(encoding="utf-8"))
        for d in serie.get("datos", []):
            filas.append({"fecha": d["fecha"], "serie": serie["idSerie"], "valor": d["dato"]})
    if not filas:
        return None
    df = pd.DataFrame(filas)
    df["fecha"] = pd.to_datetime(df["fecha"], format="%d/%m/%Y")
    df["valor"] = pd.to_numeric(df["valor"].str.replace(",", ""), errors="coerce")  # "N/E" -> NaN
    df = df.sort_values(["serie", "fecha"]).reset_index(drop=True)
    df.to_csv(PROC / "banxico_series.csv", index=False)
    print(f"Banxico {df['serie'].nunique()} series, {len(df):,d} observaciones")
    return df


def escribir_diccionario(tablas: dict[str, pd.DataFrame]) -> None:
    filas = []
    for nombre, df in tablas.items():
        for col in df.columns:
            no_nulos = df[col].dropna()
            filas.append({
                "tabla": nombre,
                "columna": col,
                "tipo": str(df[col].dtype),
                "pct_faltantes": round(100 * df[col].isna().mean(), 2),
                "valores_distintos": df[col].nunique(),
                "ejemplo": no_nulos.iloc[0] if len(no_nulos) else "",
                "descripcion": "",
            })
    pd.DataFrame(filas).to_csv(PROC / "diccionario.csv", index=False)
    print(f"Diccionario: {len(filas)} columnas en data/processed/diccionario.csv")


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    tablas = limpiar_consar()
    bmx = limpiar_banxico()
    if bmx is not None:
        tablas["banxico_series"] = bmx
    escribir_diccionario(tablas)


if __name__ == "__main__":
    main()
