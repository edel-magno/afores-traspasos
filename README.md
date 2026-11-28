# afores-traspasos

**¿Qué impulsa los traspasos entre Afores, y qué tan bien se pueden pronosticar?**
Caso de estudio con datos públicos de CONSAR y Banxico.

> *English summary:* What drives account transfers between Mexican pension fund
> administrators (Afores): returns, fees or sales force? A reproducible analysis
> with public data from CONSAR and Banxico. *(Se completa con los hallazgos.)*

## Hallazgos

*Pendiente (semana 4).*

## Cómo reproducir

Requisitos: Python 3.11 o más reciente.

```bash
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # y pon tu token de Banxico en .env
python src/descarga.py           # baja todo a data/raw/
python src/limpieza.py           # deja tablas y diccionario en data/processed/
```

Opciones útiles de `descarga.py`:

| Comando | Qué hace |
|---|---|
| `python src/descarga.py --fuente consar` | Solo CONSAR (no necesita token) |
| `python src/descarga.py --fuente banxico --desde 2010-01-01` | Solo Banxico, desde una fecha |
| `python src/descarga.py --forzar` | Vuelve a bajar aunque ya exista el archivo |

Cada descarga queda en `data/raw/manifiesto.csv` con fecha, URL, tamaño y
huella SHA-256, así se sabe exactamente qué versión de los datos se usó.

Pruebas (sin internet, con un servidor local que imita a las fuentes):

```bash
python -m pytest tests/
```

## Fuentes

Todas las fuentes y series están en [`fuentes.toml`](fuentes.toml); para
agregar una serie basta con editar ese archivo.

* **CONSAR**, en la [Plataforma Nacional de Datos Abiertos](https://www.datos.gob.mx/organization/consar)
  (licencia CC BY 4.0): traspasos Afore–Afore, comisiones, rendimientos,
  cuentas administradas, activos netos, recursos registrados, entradas y
  salidas, precios de bolsa y de gestión de las SIEFORE.
* **Banxico SIE**, por su [API REST](https://www.banxico.org.mx/SieAPIRest/service/v1/)
  con [token gratuito](https://www.banxico.org.mx/SieAPIRest/service/v1/token):
  tipo de cambio FIX, tasa objetivo, TIIE 28, Cetes 28, INPC y UDI.

## Estructura

```
afores-traspasos/
├── README.md
├── fuentes.toml          # catálogo de fuentes y series
├── data/
│   ├── raw/              # descargas originales (no se editan)
│   └── processed/        # datos limpios + diccionario.csv
├── src/
│   ├── descarga.py       # baja los datos de las fuentes
│   └── limpieza.py
├── notebooks/
│   ├── 01_eda.ipynb
│   └── 02_modelo.ipynb
├── reporte/
│   ├── ejecutivo.pdf     # 1–2 páginas para la empresa (pendiente)
│   └── tecnico.tex       # apéndice matemático
├── tests/
└── requirements.txt
```

## Limitaciones

Solo datos públicos y agregados. No hay información de cuentahabientes
individuales ni de la fuerza de ventas interna de cada Afore.
