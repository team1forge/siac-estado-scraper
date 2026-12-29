"""Lectura del panel "Datos del Cliente" de SIAC.

La ficha no tiene ids estables: los datos están como pares "etiqueta: valor" en celdas,
labels o divs. Se busca cada etiqueta por su texto exacto y se toma el elemento de al lado.
Las etiquetas posibles de cada campo están en ``selectores.ETIQUETAS_CLIENTE``.
"""
from __future__ import annotations

import logging
import re
import time

from siac_scraper.resultados import CAMPOS_CLIENTE
from siac_scraper.siac.selectores import ETIQUETAS_CLIENTE

log = logging.getLogger(__name__)

# arguments[0] = {campo: [etiquetas...]}. Para cada campo prueba sus etiquetas en orden;
# compara el texto exacto del elemento (sin tildes ni mayúsculas) y devuelve el texto del
# elemento siguiente, o del siguiente de su padre (cuando la etiqueta está en un <b> dentro
# de la celda); si ese elemento no tiene texto, el valor de su <input>. Ignora los elementos
# ocultos (offsetParent null), como los de una pestaña que no está abierta.
_JS_ETIQUETAS = r"""
const compacta = s => (s || '').replace(/\s+/g, ' ').trim();
const norm = s => compacta(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
const els = document.querySelectorAll('td,th,label,dt,dd,div,span,strong,b,p');
function texto(el) {
  const campo = el.matches('input,textarea') ? el : el.querySelector('input,textarea');
  return compacta(el.innerText) || compacta(campo && campo.value);
}
function valor(etiquetas) {
  for (const et of etiquetas) {
    for (const el of els) {
      if (!el.offsetParent || norm(el.innerText) !== et) continue;
      const sib = el.nextElementSibling || (el.parentElement && el.parentElement.nextElementSibling);
      const v = sib ? texto(sib) : '';
      if (v) return v;
    }
  }
  return '';
}
const out = {};
for (const [campo, etiquetas] of Object.entries(arguments[0])) out[campo] = valor(etiquetas);
return out;
"""


def leer_etiquetas(driver, etiquetas):
    """Lee los pares "etiqueta: valor" visibles en la ventana actual.

    Parámetros:
        etiquetas: ``{campo: [etiquetas posibles...]}``, en minúsculas y sin tildes.

    Devuelve:
        ``{campo: valor}`` ("" en los que no aparecieron), o {} si la página no se pudo leer
        (se está pintando).
    """
    try:
        return driver.execute_script(_JS_ETIQUETAS, etiquetas) or {}
    except Exception:
        return {}


def leer_datos_cliente(driver, timeout):
    """Lee los datos del cliente de la ficha que muestra la ventana actual de SIAC.

    Relee cada segundo hasta que aparezca el nombre del cliente (la ficha se pinta de a
    poco) o hasta ``timeout``.

    Devuelve:
        ``{campo: valor}`` con todos los ``CAMPOS_CLIENTE`` ("" en los que no aparecieron).
        Si "cliente" queda vacío, la ficha no cargó.
    """
    fin = time.time() + timeout
    datos = {}
    while time.time() < fin:
        datos = leer_etiquetas(driver, ETIQUETAS_CLIENTE) or datos   # {} = aún se está pintando
        if datos.get("cliente"):
            break
        time.sleep(1)
    datos = {c: datos.get(c, "") for c in CAMPOS_CLIENTE}
    # junto al nombre hay un botón "..." (ver más) cuyo texto se cuela en la lectura
    datos["cliente"] = re.sub(r"\s*\.\.\.\s*$", "", datos["cliente"])
    log.info("Ficha: %s", " | ".join(f"{c}: {datos[c]!r}" for c in CAMPOS_CLIENTE))
    return datos
