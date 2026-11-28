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
> (out of sample) with a 5.7% mean monthly error, versus 9.1% for the best naive
> rule (last year's share). Across all 10 Afores that naive rule wins (9.8% vs 11.9%).

## Hallazgos

1. **Las salidas de XXI Banorte se pronostican bien, dado el total del sistema.**
   Un modelo Poisson con efectos fijos, entrenado con abril 2015 a diciembre 2022,
   pronosticó las salidas mensuales por traspaso de 2023-2025 (fuera de muestra)
   con 5.7 % de error promedio al mes. La mejor regla simple, "cada Afore conserva
   la parte que tuvo el año anterior", se equivocó 9.1 % (congelada en la parte de
   2022, 21.8 %). La ventaja viene de que el modelo actualiza cada mes el tamaño de
   cada Afore. El modelo estima qué parte del total le toca a XXI Banorte; el total
   del sistema no se pronostica aquí.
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

Error relativo (suma de errores absolutos entre la suma de lo real), 2023-2025:

| Método | 10 Afores | XXI Banorte | Inbursa | Profuturo |
|---|---|---|---|---|
| Poisson entrenado 2015-2022 | 11.9 % | 5.6 % | 68.3 % | 40.4 % |
| Poisson reentrenado cada año | 11.3 % | 5.6 % | 64.2 % | 36.1 % |
| Poisson entrenado solo con el año anterior | 10.3 % | 8.5 % | 18.4 % | 15.4 % |
| Regla: parte del año anterior | **9.8 %** | 10.2 % | 16.9 % | 14.1 % |
| Regla: parte de 2022 | 15.0 % | 22.9 % | 36.7 % | 30.9 % |

En XXI Banorte, con el error promedio de cada mes: modelo 5.7 %, regla del año
anterior 9.1 %, regla de 2022 21.8 %.

* **En el sistema completo, la regla que se actualiza cada año gana** a todas las
  versiones del modelo. La comparación original (11.9 % vs 15.0 %) favorecía al
  modelo porque la regla se quedaba congelada en 2022.
* **En XXI Banorte el modelo sí aporta** (5.7 % vs 9.1 %). No es por la
  temporada: el efecto de mes es igual para todas las Afores y se cancela al
  calcular la parte (sin él, el error es el mismo). Es por el tamaño: con las
  cuentas de cada Afore fijas en diciembre de 2022, el error sube a 9.0 %.
* **Inbursa y Profuturo quedaron sobreestimadas los 36 de 36 meses**; XXI Banorte
  quedó sin sesgo (18 meses arriba, 18 abajo). El efecto fijo de cada Afore
  promedia 2015-2022, y la tasa de salida de Profuturo bajó de ~2.3 a ~1.0 por cada
  mil cuentas al mes; la de Inbursa, de ~5.8 a ~2.3. Reentrenar cada año casi no
  ayuda, porque sigue promediando desde 2015; entrenar solo con el año anterior sí
  las corrige, pero empeora a XXI Banorte.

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
