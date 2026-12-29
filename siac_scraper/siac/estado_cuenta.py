"""Pestaña "Estado de Cuenta" de la ficha del cliente.

Con la ficha ya abierta (``ficha.py``), se clica la pestaña "Estado de Cuenta" y se lee:

- "Monto de Disputa" y "Deuda Castigada de Cliente": pares etiqueta/valor, como la ficha.
- La factura más reciente de la tabla de movimientos. La tabla mezcla facturas y pagos y no
  se confía en su orden (puede ir de la más antigua a la más nueva), así que se elige la
  factura con la "Fec Emisión" más reciente.

Las etiquetas y los encabezados que se buscan están en ``selectores.py``.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import date

from selenium.webdriver.common.by import By

from siac_scraper.navegador.dom import centrar, clic, compacta, normaliza, visibles, xpath_opcion_menu
from siac_scraper.resultados import CAMPOS_ESTADO_CUENTA
from siac_scraper.siac import selectores
from siac_scraper.siac.ficha import leer_etiquetas
from siac_scraper.siac.tablas import describir_tablas

log = logging.getLogger(__name__)

REINTENTO_CLIC = 2      # segundos sin ver la pestaña abierta antes de volver a clicarla

# Encabezados y filas de cada tabla visible, en el orden de la página. Los encabezados se
# leen con innerText (convierte "Fec<br>Emisión" en "Fec Emisión"; textContent daría
# "FecEmisión") y, si sale vacío, con textContent: con encabezado fijo y cuerpo con scroll
# (DataTables), la copia del encabezado dentro del cuerpo puede no tener texto visible.
_JS_TABLAS = r"""
const compacta = s => (s || '').replace(/\s+/g, ' ').trim();
function texto(td) {
  const campo = td.querySelector('input,textarea');
  return compacta(td.innerText) || compacta(campo && campo.value);
}
const encabezado = th => compacta(th.innerText) || compacta(th.textContent);
const out = [];
for (const t of document.querySelectorAll('table')) {
  if (!t.offsetParent) continue;                      // oculta, ej. en otra pestaña
  let cabecera = [];
  const filas = [];
  for (const r of t.rows) {                           // solo las de esta tabla, no las anidadas
    const celdas = [...r.cells];
    if (celdas.length && celdas.every(c => c.tagName === 'TH')) {
      if (!cabecera.length) cabecera = celdas.map(encabezado);
    } else if (celdas.some(c => c.tagName === 'TD')) {
      filas.push(celdas.map(texto));
    }
  }
  out.push({cabecera: cabecera, filas: filas});
}
return out;
"""


# ----------------------- lógica pura (sin navegador) -----------------------
def _clave(texto):
    """Texto de un encabezado para comparar: minúsculas, sin tildes ni signos ("Fec. Emisión" -> "fec emision")."""
    return compacta(re.sub(r"[^a-z0-9]+", " ", normaliza(texto)))


def _indice(cabecera, textos):
    """Posición de la primera columna cuyo encabezado contiene alguno de ``textos``, o None."""
    claves = [_clave(h) for h in cabecera]
    for texto in textos:
        objetivo = _clave(texto)
        for j, h in enumerate(claves):
            if objetivo in h:
                return j
    return None


def _fecha(texto):
    """La fecha dd/mm/aaaa del texto ("24/02/2026 12:00:00 a.m." -> 2026-02-24), o None."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def elegir_tabla(tablas):
    """De las tablas visibles, la de movimientos del estado de cuenta.

    Se reconoce por tener las columnas "Detalle" y "Fec Emisión". Si esa tabla solo trae el
    encabezado (encabezado fijo y cuerpo con scroll en otra ``<table>``), las filas se toman
    de la tabla siguiente, siempre que no tenga encabezados propios distintos.

    Parámetros:
        tablas: ``[{"cabecera": [...], "filas": [[...], ...]}, ...]`` como las da ``_JS_TABLAS``.

    Devuelve:
        ``(cabecera, filas)`` de la primera que tenga filas (o de la primera, si ninguna
        tiene: aún cargando o sin movimientos), o None si no está.
    """
    sin_filas = None
    for i, tabla in enumerate(tablas):
        cabecera, filas = tabla["cabecera"], tabla["filas"]
        if (_indice(cabecera, selectores.COLUMNA_TIPO_MOVIMIENTO) is None
                or _indice(cabecera, selectores.COLUMNAS_FACTURA["factura_fec_emision"]) is None):
            continue
        if not filas and i + 1 < len(tablas) and tablas[i + 1]["cabecera"] in ([], cabecera):
            filas = tablas[i + 1]["filas"]
        if filas:
            return cabecera, filas
        sin_filas = sin_filas or (cabecera, filas)
    return sin_filas


def elegir_factura(cabecera, filas):
    """Los datos de la factura más reciente de la tabla de movimientos.

    Solo cuenta las filas cuyo "Detalle" es Factura (descarta pagos y ajustes). Elige la de
    "Fec Emisión" más reciente (o "Fec Registro" si no tiene emisión); a igual fecha, o si
    no se puede leer ninguna, la que aparece primero en la tabla.

    Devuelve:
        ``{campo: valor}`` con los campos de ``selectores.COLUMNAS_FACTURA`` ("" en las
        columnas que la tabla no tiene), o {} si la tabla no tiene facturas.
    """
    i_tipo = _indice(cabecera, selectores.COLUMNA_TIPO_MOVIMIENTO)
    if i_tipo is None:
        return {}
    indices = {campo: _indice(cabecera, textos) for campo, textos in selectores.COLUMNAS_FACTURA.items()}
    celda = lambda fila, campo: (fila[indices[campo]]  # noqa: E731
                                 if indices[campo] is not None and indices[campo] < len(fila) else "")
    facturas = [f for f in filas if i_tipo < len(f) and selectores.MOVIMIENTO_FACTURA.search(f[i_tipo])]
    if not facturas:
        return {}

    def orden(par):
        n, fila = par
        fecha = _fecha(celda(fila, "factura_fec_emision")) or _fecha(celda(fila, "factura_fec_registro"))
        return (fecha or date.min, -n)        # -n: a igual fecha gana la que está más arriba
    _, elegida = max(enumerate(facturas), key=orden)
    return {campo: celda(elegida, campo) for campo in indices}


# ------------------------------- navegador -------------------------------
def _pestana(driver):
    """El elemento visible de la pestaña "Estado de Cuenta", o None.

    Prefiere el que está en una barra de pestañas (``<li>``, ``role=tab``, ``data-toggle``)
    por si el mismo texto aparece en otra parte de la página (un título, un menú)."""
    xp = xpath_opcion_menu(selectores.PESTANA_ESTADO_CUENTA)
    candidatos = visibles(driver.find_elements(By.XPATH, xp))
    for el in candidatos:
        try:
            if el.find_elements(By.XPATH, "./ancestor-or-self::*[self::li or @role='tab'"
                                          " or @data-toggle='tab' or @data-bs-toggle='tab']"):
                return el
        except Exception:
            continue                          # se repintó mientras lo revisaba
    return candidatos[0] if candidatos else None


def _clic_pestana(driver):
    """Clica la pestaña "Estado de Cuenta". True si la encontró y la clicó."""
    try:
        el = _pestana(driver)
        if el is None:
            return False
        enlace = el.find_elements(By.XPATH, "./ancestor-or-self::a[1]")   # el <a> si el texto está en un <span>
        el = enlace[0] if enlace else el
        centrar(driver, el)
        log.info("Clic en la pestaña %s (%s).", selectores.PESTANA_ESTADO_CUENTA, clic(driver, el))
        return True
    except Exception as e:
        log.debug("No pude clicar la pestaña %s: %s", selectores.PESTANA_ESTADO_CUENTA, e)
        return False


def _leer(driver):
    """Una lectura de la pestaña: ``(montos, tabla)``; tabla es ``(cabecera, filas)`` o None."""
    montos = leer_etiquetas(driver, selectores.ETIQUETAS_ESTADO_CUENTA)
    try:
        tablas = driver.execute_script(_JS_TABLAS) or []
    except Exception:
        tablas = []                           # la página se está pintando
    return montos, elegir_tabla(tablas)


def _con_movimientos(tabla):
    """True si la tabla tiene al menos una fila con varias celdas (no "Cargando..." ni "No existen datos")."""
    return tabla is not None and any(len(fila) > 1 for fila in tabla[1])


def leer_estado_cuenta(driver, timeout):
    """Abre la pestaña "Estado de Cuenta" de la ficha y lee los montos y la factura más reciente.

    Supone que el driver está en la ventana de SIAC con la ficha del cliente. Clica la pestaña
    (y la vuelve a clicar si no se abre) y relee hasta que aparezcan los dos montos y la
    tabla con movimientos, o hasta ``timeout``. Un cliente sin movimientos espera el
    ``timeout`` completo. No lanza excepciones: lo que no pudo leer queda vacío.

    Devuelve:
        ``(datos, problema)``: ``datos`` es ``{campo: valor}`` con todos los
        ``CAMPOS_ESTADO_CUENTA`` ("" en los que no aparecieron); ``problema`` es "" si se leyó
        todo, o qué faltó (va a la columna ``detalle``).
    """
    fin = time.time() + timeout
    montos, tabla = {}, None
    clicada, ultimo_clic = False, 0.0
    while time.time() < fin:
        abierta = any(montos.values()) or tabla is not None
        if not abierta and time.time() - ultimo_clic >= REINTENTO_CLIC:
            clicada = _clic_pestana(driver) or clicada
            ultimo_clic = time.time()
        time.sleep(0.5)
        montos, tabla = _leer(driver)
        if all(montos.get(c) for c in selectores.ETIQUETAS_ESTADO_CUENTA) and _con_movimientos(tabla):
            break

    datos = {c: "" for c in CAMPOS_ESTADO_CUENTA}
    datos.update({c: montos.get(c, "") for c in selectores.ETIQUETAS_ESTADO_CUENTA})
    problemas = []
    if not clicada:
        problemas.append(f"no encontré la pestaña {selectores.PESTANA_ESTADO_CUENTA}")
    elif tabla is None:
        problemas.append("no cargó la tabla de movimientos")
        describir_tablas(driver)              # solo hace algo con --debug
    else:
        factura = elegir_factura(*tabla)
        datos.update(factura)
        if not factura:
            problemas.append("sin facturas")
    if clicada:
        faltan = [c for c in selectores.ETIQUETAS_ESTADO_CUENTA if not datos[c]]
        if faltan:
            problemas.append("sin " + ", ".join(faltan))
    problema = "estado de cuenta: " + "; ".join(problemas) if problemas else ""

    log.info("Estado de cuenta: %s%s", " | ".join(f"{c}: {datos[c]!r}" for c in CAMPOS_ESTADO_CUENTA if datos[c]),
             f" ({problema})" if problema else "")
    return datos, problema
