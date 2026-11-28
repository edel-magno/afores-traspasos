# afores-traspasos

**¿Qué impulsa los traspasos entre Afores, y qué tan bien se pueden pronosticar?**
Caso de estudio con datos públicos de CONSAR y Banxico.

**Resumen de 2 páginas:** [reporte/ejecutivo.pdf](reporte/ejecutivo.pdf) ·
**Modelo paso a paso:** [notebooks/02_modelo.ipynb](notebooks/02_modelo.ipynb) ·
**Guía de estudio completa:** [reporte/guia-estudio.pdf](reporte/guia-estudio.pdf)

> *English summary:* What drives account transfers between Mexican pension fund
> administrators (Afores): returns, fees or sales force? A reproducible analysis
> with public data from CONSAR and Banxico. Given the system-wide total, a Poisson
> model with fixed effects forecast XXI Banorte's monthly outflows in 2023-2025
> (out of sample) with a 5.6% mean error, versus 22.9% for a naive rule.

## Hallazgos

1. **Las salidas de XXI Banorte se pronostican bien, dado el total del sistema.**
   Un modelo Poisson con efectos fijos, entrenado con abril 2015 a diciembre 2022,
   pronosticó las salidas mensuales por traspaso de 2023-2025 (fuera de muestra)
   con 5.6 % de error promedio; la regla "misma parte que en 2022" se
   equivocó 22.9 %. El modelo estima qué parte del total le toca a XXI Banorte;
   el total del sistema no se pronostica aquí.
2. **La comisión relativa sí mueve cuentas, pero ya casi no varía.** En 2015-2021,
   0.10 puntos más que el promedio se asocian con ~25 % más salidas (IC 95 %: +7 %
   a +46 %). Sin Azteca y Banamex el intervalo incluye el cero.
3. **El rendimiento no muestra un efecto medible en 2020-2025**, lo que indica
   falta de información, no que no importe.
4. **XXI Banorte pasó de perder a ganar cuentas:** +42 mil netas en 2024 y +48 mil
   en 2025.

**Limitaciones:** CONSAR publica cuentas, no pesos; no hay datos públicos de
agentes promotores por Afore; son 10 Afores, así que todo se lee como hipótesis.

## Revisión de la validación (28 nov 2026)

Al revisar con más detalle el pronóstico de 2023-2025 (paso 5 del modelo):

* **El error de Inbursa (68 %) y Profuturo (40 %) es un sesgo, no ruido.** El
  modelo las sobreestimó los tres años, y a PensionISSSTE la subestimó (−29 %).
  El efecto fijo de cada Afore resume su comportamiento de 2015 a 2022. Desde
  2023, la tasa de salida de Profuturo bajó de ~2.3 a ~1.0 por cada mil cuentas
  al mes, y la de Inbursa de ~5.8 a ~2.3, más que el resto del sistema. El
  modelo siguió con el patrón viejo. XXI Banorte cambió al ritmo del sistema,
  por eso su parte se pronosticó bien.
* **Contra una regla que se actualiza cada año** (la parte del año inmediato
  anterior), el modelo gana en XXI Banorte (5.6 % vs 10.2 %) pero no en el
  promedio de las 10 Afores (11.9 % vs 9.8 %). Esa regla usa datos de 2023 y
  2024 que el modelo, congelado en 2022, no vio.
* **Siguiente paso:** reentrenar el modelo cada año, dar más peso a los años
  recientes o dejar que el efecto de cada Afore cambie en el tiempo.

![XXI Banorte: real vs. pronóstico](reporte/figuras/11_xxi_validacion.png)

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
