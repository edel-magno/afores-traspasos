"""Descarga reproducible de los datos públicos del piloto afores-traspasos.

Fuentes:
  * CONSAR, vía la Plataforma Nacional de Datos Abiertos (archivos CSV).
  * Banxico, vía la API REST del SIE (requiere token gratuito).

Todo lo que se baja va a data/raw/ tal cual llega, sin editar. Cada descarga
se registra en data/raw/manifiesto.csv con fecha, URL, tamaño y huella SHA-256,
así se puede saber si la fuente cambió entre una corrida y otra.

Uso (desde la raíz del proyecto):
    python src/descarga.py                    # todo
    python src/descarga.py --fuente consar    # solo CONSAR
    python src/descarga.py --fuente banxico --desde 2010-01-01
    python src/descarga.py --forzar           # vuelve a bajar aunque ya exista

El token de Banxico se lee de la variable de entorno BANXICO_TOKEN, o de un
archivo .env en la raíz con la línea BANXICO_TOKEN=tu_token.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import logging
import os
import sys
import time
import tomllib
from pathlib import Path

import requests

try:
    # Usa los certificados de Windows/macOS en lugar de los de certifi. Sin esto,
    # en algunas computadoras (antivirus o red que revisa HTTPS) falla con
    # CERTIFICATE_VERIFY_FAILED al conectar con Banxico y datos.gob.mx.
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
MANIFIESTO = RAW / "manifiesto.csv"
CAMPOS_MANIFIESTO = ["fecha_descarga", "fuente", "nombre", "archivo", "url", "bytes", "sha256"]

# Banxico acepta hasta 20 series por consulta.
SERIES_POR_CONSULTA = 20

log = logging.getLogger("descarga")


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def cargar_config(ruta: Path = RAIZ / "fuentes.toml") -> dict:
    with open(ruta, "rb") as f:
        return tomllib.load(f)


def nueva_sesion() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "afores-traspasos/1.0 (descarga de datos abiertos)"
    return s


def pedir(sesion: requests.Session, url: str, *, intentos: int = 4, **kw) -> requests.Response:
    """GET con reintentos y espera exponencial (1, 2, 4 s...)."""
    kw.setdefault("timeout", 120)
    for i in range(intentos):
        try:
            r = sesion.get(url, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            no_reintentable = (
                isinstance(e, requests.HTTPError)
                and e.response is not None
                and e.response.status_code not in (429, 500, 502, 503, 504)
            )
            if no_reintentable or i == intentos - 1:
                raise
            espera = 2**i
            log.warning("Falló %s (%s). Reintento en %d s.", url, e, espera)
            time.sleep(espera)
    raise RuntimeError("inalcanzable")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def registrar(fuente: str, nombre: str, archivo: Path, url: str) -> str:
    """Agrega una fila al manifiesto y regresa la huella del archivo."""
    huella = sha256(archivo)
    nuevo = not MANIFIESTO.exists()
    MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFIESTO, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_MANIFIESTO)
        if nuevo:
            w.writeheader()
        w.writerow({
            "fecha_descarga": dt.datetime.now().isoformat(timespec="seconds"),
            "fuente": fuente,
            "nombre": nombre,
            "archivo": archivo.relative_to(RAIZ).as_posix(),
            "url": url,
            "bytes": archivo.stat().st_size,
            "sha256": huella,
        })
    return huella


def huella_anterior(archivo: Path) -> str | None:
    """Última huella registrada para un archivo, si existe."""
    if not MANIFIESTO.exists():
        return None
    rel = archivo.relative_to(RAIZ).as_posix()
    ultima = None
    with open(MANIFIESTO, newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["archivo"] == rel:
                ultima = fila["sha256"]
    return ultima


def leer_token() -> str | None:
    token = os.environ.get("BANXICO_TOKEN")
    if token:
        return token.strip()
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            clave, _, valor = linea.partition("=")
            if clave.strip() == "BANXICO_TOKEN" and valor.strip():
                return valor.strip().strip('"').strip("'")
    return None


# ---------------------------------------------------------------------------
# CONSAR
# ---------------------------------------------------------------------------

def descargar_consar(config: dict, sesion: requests.Session, forzar: bool = False) -> list[Path]:
    base = config["consar"]["base_url"].rstrip("/")
    destino = RAW / "consar"
    destino.mkdir(parents=True, exist_ok=True)
    bajados, fallidas = [], []

    for nombre, ruta in config["consar"]["bases"].items():
        url = f"{base}/{ruta}"
        archivo = destino / f"{nombre}.csv"
        if archivo.exists() and not forzar:
            log.info("CONSAR %-34s ya existe, se omite (usa --forzar).", nombre)
            continue

        temporal = archivo.with_suffix(".csv.parcial")
        try:
            r = pedir(sesion, url, stream=True)
            with open(temporal, "wb") as f:
                for bloque in r.iter_content(1 << 16):
                    f.write(bloque)
            if temporal.stat().st_size == 0:
                raise RuntimeError("el archivo llegó vacío")
        except Exception as e:  # noqa: BLE001  una base que falla no detiene a las demás
            temporal.unlink(missing_ok=True)
            log.error("CONSAR %-34s falló: %s", nombre, e)
            respuesta = getattr(e, "response", None)
            if respuesta is not None and respuesta.status_code == 403:
                log.error(
                    "  El servidor bloquea descargas automáticas. Bájalo a mano desde "
                    "https://www.datos.gob.mx/dataset/%s (botón Descargar) y guárdalo como %s",
                    nombre, archivo.relative_to(RAIZ),
                )
            fallidas.append(nombre)
            continue

        previa = huella_anterior(archivo)
        temporal.replace(archivo)
        huella = registrar("consar", nombre, archivo, url)
        estado = "sin cambios" if previa == huella else ("actualizado" if previa else "nuevo")
        log.info("CONSAR %-34s %9.1f KB  %s", nombre, archivo.stat().st_size / 1024, estado)
        bajados.append(archivo)

    if fallidas:
        raise RuntimeError(f"no se pudieron bajar {len(fallidas)} bases: {', '.join(fallidas)}")
    return bajados


# ---------------------------------------------------------------------------
# Banxico SIE
# ---------------------------------------------------------------------------

def _en_grupos(lista: list[str], n: int):
    for i in range(0, len(lista), n):
        yield lista[i : i + n]


def descargar_banxico(
    config: dict,
    sesion: requests.Session,
    token: str,
    desde: str | None = None,
    hasta: str | None = None,
    forzar: bool = False,
) -> list[Path]:
    cfg = config["banxico"]
    base = cfg["base_url"].rstrip("/")
    desde = desde or cfg.get("desde", "1997-07-01")
    hasta = hasta or dt.date.today().isoformat()
    ids = list(cfg["series"])
    destino = RAW / "banxico"
    destino.mkdir(parents=True, exist_ok=True)
    cabeceras = {"Bmx-Token": token, "Accept": "application/json"}

    # 1) Metadatos: títulos, periodicidad y unidades oficiales, para verificar claves.
    metadatos = []
    for grupo in _en_grupos(ids, SERIES_POR_CONSULTA):
        url = f"{base}/series/{','.join(grupo)}"
        r = pedir(sesion, url, headers=cabeceras)
        metadatos += r.json()["bmx"]["series"]
    (destino / "_metadatos.json").write_text(
        json.dumps(metadatos, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    for m in metadatos:
        log.info("Banxico %-8s %s", m.get("idSerie"), m.get("titulo", "")[:90])
    encontradas = {m.get("idSerie") for m in metadatos}
    faltantes = [i for i in ids if i not in encontradas]
    if faltantes:
        log.warning("Banxico no reconoce estas claves: %s. Revisa fuentes.toml.", faltantes)

    # 2) Datos, un JSON crudo por serie.
    bajados = []
    pendientes = [
        i for i in ids
        if i in encontradas and (forzar or not (destino / f"{i}.json").exists())
    ]
    for grupo in _en_grupos(pendientes, SERIES_POR_CONSULTA):
        url = f"{base}/series/{','.join(grupo)}/datos/{desde}/{hasta}"
        r = pedir(sesion, url, headers=cabeceras)
        for serie in r.json()["bmx"]["series"]:
            archivo = destino / f"{serie['idSerie']}.json"
            serie["_consulta"] = {"desde": desde, "hasta": hasta}
            archivo.write_text(json.dumps(serie, ensure_ascii=False, indent=1), encoding="utf-8")
            registrar("banxico", serie["idSerie"], archivo, url)
            log.info("Banxico %-8s %6d observaciones", serie["idSerie"], len(serie.get("datos", [])))
            bajados.append(archivo)

    return bajados


# ---------------------------------------------------------------------------
# Línea de comandos
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Descarga los datos del piloto afores-traspasos.")
    p.add_argument("--fuente", choices=["consar", "banxico", "todas"], default="todas")
    p.add_argument("--desde", help="Fecha inicial para Banxico, AAAA-MM-DD.")
    p.add_argument("--hasta", help="Fecha final para Banxico, AAAA-MM-DD (por omisión, hoy).")
    p.add_argument("--forzar", action="store_true", help="Vuelve a bajar aunque el archivo exista.")
    p.add_argument("--config", type=Path, default=RAIZ / "fuentes.toml")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    config = cargar_config(args.config)
    sesion = nueva_sesion()
    errores = 0

    if args.fuente in ("consar", "todas"):
        try:
            descargar_consar(config, sesion, forzar=args.forzar)
        except Exception as e:  # noqa: BLE001  se reporta y se sigue con Banxico
            log.error("CONSAR falló: %s", e)
            errores += 1

    if args.fuente in ("banxico", "todas"):
        token = leer_token()
        if not token:
            log.error(
                "Falta BANXICO_TOKEN. Pídelo gratis en "
                "https://www.banxico.org.mx/SieAPIRest/service/v1/token y ponlo en .env"
            )
            errores += 1
        else:
            try:
                descargar_banxico(config, sesion, token, args.desde, args.hasta, forzar=args.forzar)
            except Exception as e:  # noqa: BLE001
                log.error("Banxico falló: %s", e)
                errores += 1

    log.info("Listo%s. Manifiesto: %s", " con errores" if errores else "", MANIFIESTO.relative_to(RAIZ))
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
