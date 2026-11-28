"""Pruebas sin internet: un servidor local imita a CONSAR y a Banxico.

Uso:  python -m pytest tests/
"""

import csv
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import descarga  # noqa: E402
import limpieza  # noqa: E402

CSV_TRASPASOS = "Fecha,Afore Cedente,Afore Receptora,Número de traspasos\n2024-01-01,Coppel,XXI Banorte,120\n"
SERIES = {"SF43718": "Tipo de cambio FIX", "SP1": "INPC"}


class Falso(BaseHTTPRequestHandler):
    pedidos: list[str] = []

    def log_message(self, *a):
        pass

    def _enviar(self, codigo, cuerpo, tipo="application/json"):
        datos = cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        Falso.pedidos.append(self.path)
        if self.path.startswith("/consar/"):
            return self._enviar(200, CSV_TRASPASOS, "text/csv")
        if self.path.startswith("/bmx/series/"):
            if self.headers.get("Bmx-Token") != "token-prueba":
                return self._enviar(401, '{"error":"token"}')
            partes = self.path.split("/")
            ids = partes[3].split(",")
            if "datos" in partes:
                series = [{"idSerie": i, "titulo": SERIES[i],
                           "datos": [{"fecha": "02/01/2024", "dato": "16.92"},
                                     {"fecha": "03/01/2024", "dato": "N/E"}]}
                          for i in ids if i in SERIES]
            else:
                series = [{"idSerie": i, "titulo": SERIES[i]} for i in ids if i in SERIES]
            return self._enviar(200, json.dumps({"bmx": {"series": series}}))
        self._enviar(404, "no")


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")      # por si hay proxy en la red
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    for mod in (descarga, limpieza):
        monkeypatch.setattr(mod, "RAIZ", tmp_path)
        monkeypatch.setattr(mod, "RAW", tmp_path / "data" / "raw")
    monkeypatch.setattr(descarga, "MANIFIESTO", tmp_path / "data" / "raw" / "manifiesto.csv")
    monkeypatch.setattr(limpieza, "PROC", tmp_path / "data" / "processed")
    config = {
        "consar": {"base_url": f"{base}/consar",
                   "bases": {"traspasos_afore_afore": "traspasos_afore_afore/08_traspasos.csv"}},
        "banxico": {"base_url": f"{base}/bmx", "desde": "2024-01-01",
                    "series": {"SF43718": "FIX", "SP1": "INPC", "XX999": "clave inventada"}},
    }
    Falso.pedidos = []
    yield tmp_path, config
    srv.shutdown()


def test_consar_baja_registra_y_no_repite(entorno):
    raiz, config = entorno
    s = descarga.nueva_sesion()
    [archivo] = descarga.descargar_consar(config, s)
    assert archivo.read_text(encoding="utf-8") == CSV_TRASPASOS
    filas = list(csv.DictReader(open(raiz / "data/raw/manifiesto.csv", encoding="utf-8")))
    assert filas[0]["fuente"] == "consar" and len(filas[0]["sha256"]) == 64

    assert descarga.descargar_consar(config, s) == []          # ya existe: no vuelve a bajar
    assert len(descarga.descargar_consar(config, s, forzar=True)) == 1
    assert not list((raiz / "data/raw/consar").glob("*.parcial"))


def test_banxico_metadatos_datos_y_clave_invalida(entorno, caplog):
    raiz, config = entorno
    bajados = descarga.descargar_banxico(config, descarga.nueva_sesion(), "token-prueba", hasta="2024-12-31")
    assert sorted(p.name for p in bajados) == ["SF43718.json", "SP1.json"]
    assert "XX999" in caplog.text                                # avisa de la clave que no existe
    meta = json.loads((raiz / "data/raw/banxico/_metadatos.json").read_text(encoding="utf-8"))
    assert {m["idSerie"] for m in meta} == {"SF43718", "SP1"}
    assert any("/datos/2024-01-01/2024-12-31" in p for p in Falso.pedidos)


def test_banxico_token_malo_falla(entorno):
    _, config = entorno
    with pytest.raises(Exception):
        descarga.descargar_banxico(config, descarga.nueva_sesion(), "malo")


def test_limpieza_de_punta_a_punta(entorno):
    raiz, config = entorno
    s = descarga.nueva_sesion()
    descarga.descargar_consar(config, s)
    descarga.descargar_banxico(config, s, "token-prueba")
    limpieza.main()
    proc = raiz / "data/processed"
    t = limpieza.pd.read_csv(proc / "consar_traspasos_afore_afore.csv")
    assert list(t.columns) == ["fecha", "afore_cedente", "afore_receptora", "numero_de_traspasos"]
    b = limpieza.pd.read_csv(proc / "banxico_series.csv")
    assert b["valor"].isna().sum() == 2                          # los "N/E" quedan como faltantes
    assert (proc / "diccionario.csv").exists()


def test_leer_token_desde_env(tmp_path, monkeypatch):
    monkeypatch.delenv("BANXICO_TOKEN", raising=False)
    monkeypatch.setattr(descarga, "RAIZ", tmp_path)
    (tmp_path / ".env").write_text('BANXICO_TOKEN="abc123"\n', encoding="utf-8")
    assert descarga.leer_token() == "abc123"


def test_consar_una_base_caida_no_detiene_las_demas(entorno):
    raiz, config = entorno
    config["consar"]["bases"] = {"rota": "../no_existe.csv", "traspasos_afore_afore": "x/08.csv"}
    with pytest.raises(RuntimeError, match="rota"):
        descarga.descargar_consar(config, descarga.nueva_sesion())
    assert (raiz / "data/raw/consar/traspasos_afore_afore.csv").exists()
    assert not (raiz / "data/raw/consar/rota.csv").exists()
