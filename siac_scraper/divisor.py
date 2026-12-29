"""Separa el CSV de resultados en dos: RUCs válidos y RUCs vacíos o bloqueados.

El robot lo hace solo cada vez que se detiene (termine bien o no); también se puede hacer a
mano con ``python -m siac_scraper dividir``. Copia las filas con todas sus columnas, una por
RUC: si un RUC se consultó más de una vez, vale su última fila (igual que en las métricas),
así un RUC que primero falló y luego salió bien queda solo en válidos.
"""
from __future__ import annotations

import csv
import logging
from pathlib import Path

from siac_scraper.resultados import CODIFICACION, VALIDO

log = logging.getLogger(__name__)


def dividir(entrada, salida_validos=None, salida_vacios=None):
    """Escribe ``rucs_validos.csv`` y ``rucs_vacios.csv`` junto al CSV de entrada.

    Todo lo que no es VALIDO (VACIO y BLOQUEADO) va a vacíos. Los dos archivos se escriben
    de nuevo cada vez, a partir del CSV completo.

    Parámetros:
        entrada: el CSV de resultados.
        salida_validos, salida_vacios: rutas de salida; por defecto, junto a la entrada.

    Devuelve:
        ``(cantidad de válidos, cantidad de vacíos)``, contando RUCs distintos.
    """
    entrada = Path(entrada)
    salida_validos = Path(salida_validos or entrada.with_name("rucs_validos.csv"))
    salida_vacios = Path(salida_vacios or entrada.with_name("rucs_vacios.csv"))

    with open(entrada, newline="", encoding=CODIFICACION) as f:
        lector = csv.DictReader(f)
        campos = lector.fieldnames
        ultimas = {}                          # ruc -> su última fila, en orden de primera aparición
        for fila in lector:
            ruc = (fila.get("ruc") or "").strip()
            if ruc:
                ultimas[ruc] = fila
    validos, vacios = [], []
    for fila in ultimas.values():
        destino = validos if (fila.get("estado_ruc") or "").strip().upper() == VALIDO else vacios
        destino.append(fila)

    for ruta, filas in ((salida_validos, validos), (salida_vacios, vacios)):
        with open(ruta, "w", newline="", encoding=CODIFICACION) as f:
            escritor = csv.DictWriter(f, fieldnames=campos)
            escritor.writeheader()
            escritor.writerows(filas)

    log.info("Válidos: %d -> %s", len(validos), salida_validos.resolve())
    log.info("Vacíos:  %d -> %s", len(vacios), salida_vacios.resolve())
    return len(validos), len(vacios)
