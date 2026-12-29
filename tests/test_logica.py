"""Funciones puras: textos, decisiones del flujo y formatos."""
from siac_scraper.navegador.dialogo_windows import escapar_teclas
from siac_scraper.navegador.dom import a_entero, compacta, normaliza
from siac_scraper.resultados import FALLO, SIN_DATOS
from siac_scraper.siac import popups
from siac_scraper.siac.consulta import clasificar
from siac_scraper.siac.detalle import ACTIVAS, NO_ACTIVAS, Eleccion, elegir_fila
from siac_scraper.siac.estado_cuenta import elegir_factura, elegir_tabla
from siac_scraper.ui.formato import cortar, formato_miles, formato_tiempo

# Tabla de movimientos de la pestaña "Estado de Cuenta" (como en SIAC: de la más antigua a la más nueva)
CABECERA_CUENTA = ["Nro", "Detalle", "Documento", "Registro de Ajuste", "Descripción Pago", "Fec Registro",
                   "Fec Emisión", "Fec Venc", "Cargo", "Abono", "Importe Pendiente", "Monto Reclamado"]
MOVIMIENTOS = [
    ["1", "Factura", "SB01-0602123530", "Realizar Ajuste", "Facturacion Ciclo:06", "06/02/2026 12:00:00 a.m.",
     "06/02/2026 12:00:00 a.m.", "24/02/2026", "441.84", "0", "0", "0"],
    ["2", "PAGO", "000882616285", "", "OLC Pago - BANCO CREDITO", "26/02/2026 08:10:17 p.m.", "", "", "0",
     "441.84", "0", "0"],
    ["3", "Factura", "SB01-0609340684", "Realizar Ajuste", "Facturacion Ciclo:06", "06/03/2026 12:00:00 a.m.",
     "06/03/2026 12:00:00 a.m.", "24/03/2026", "349.28", "0", "0", "0"],
    ["4", "PAGO", "000899490161", "", "OLC Pago - BANCO CREDITO", "20/03/2026 08:52:50 p.m.", "", "", "0",
     "349.28", "0", "0"],
    ["5", "Factura", "SB01-0616237077", "Realizar Ajuste", "Facturacion Ciclo:06", "06/04/2026 12:00:00 a.m.",
     "06/04/2026 12:00:00 a.m.", "24/04/2026", "310.53", "0", "310.53", "0"],
]


def test_normaliza_quita_tildes_y_mayusculas():
    assert normaliza("SIAC Único Ñandú") == "siac unico nandu"
    assert normaliza(None) == ""


def test_compacta_y_a_entero():
    assert compacta("  a \n b\t c ") == "a b c"
    assert a_entero("1.234") == 1234
    assert a_entero("—") is None


def test_escapar_teclas():
    assert escapar_teclas("a+b%c{d}") == "a{+}b{%}c{{}d{}}"
    assert escapar_teclas("Clave123") == "Clave123"


def test_formatos():
    assert formato_tiempo(3725) == "01:02:05"
    assert formato_miles(80000) == "80.000"
    assert cortar("uno  dos tres", 7) == "uno do…"


# ------------------------- qué fila clicar -------------------------
def test_elegir_fila_prefiere_activas():
    assert elegir_fila([("MOVIL", 3, 1)]) == Eleccion(0, ACTIVAS, 3)


def test_elegir_fila_usa_no_activas_si_no_hay_activas():
    assert elegir_fila([("MOVIL", 0, 2)]) == Eleccion(0, NO_ACTIVAS, 2)


def test_elegir_fila_salta_filas_sin_lineas():
    assert elegir_fila([("MOVIL", 0, 0), ("MOVIL", 1, 0)]) == Eleccion(1, ACTIVAS, 1)


def test_elegir_fila_evita_hfc_y_ftth():
    totales = [("Plan HFC", 5, 0), ("FTTH 200", 1, 0), ("MOVIL", 0, 4)]
    assert elegir_fila(totales) == Eleccion(2, NO_ACTIVAS, 4)


def test_elegir_fila_usa_fijos_si_no_queda_otra():
    assert elegir_fila([("Plan HFC", 0, 0), ("FTTH", 2, 0)]) == Eleccion(1, ACTIVAS, 2)


def test_elegir_fila_sin_lineas():
    assert elegir_fila([("MOVIL", 0, 0)]) is None
    assert elegir_fila([]) is None


# ------------------------- clasificar el popup -------------------------
def test_clasificar():
    assert clasificar(popups.SIN_RUC, [], "RUC", 3) == (SIN_DATOS, "Consulta de Clientes sin opción RUC")
    assert clasificar(popups.VACIO, [], "RUC", 3) == (SIN_DATOS, "popup sin productos")
    assert clasificar(popups.SIN_RESPUESTA, [], "RUC", 3) == (FALLO, "el popup no cargó en 3 s")
    assert clasificar(popups.DATOS, [], "RUC", 3) == (SIN_DATOS, "popup sin filas de servicios")
    assert clasificar(popups.CLIENTES, [], "RUC", 3) == (SIN_DATOS, "popup sin filas de servicios")
    assert clasificar(popups.DATOS, [("0|1", 0, 0)], "RUC", 3) == (SIN_DATOS, "0 líneas activas y 0 no activas")
    assert clasificar(popups.DATOS, [("0|1", 0, 0), ("0|2", 0, 1)], "RUC", 3) is None


# ------------------------- estado de cuenta -------------------------
def test_elegir_factura_toma_la_mas_reciente_y_no_los_pagos():
    assert elegir_factura(CABECERA_CUENTA, MOVIMIENTOS) == {
        "factura": "SB01-0616237077", "factura_fec_registro": "06/04/2026 12:00:00 a.m.", "factura_fec_emision": "06/04/2026 12:00:00 a.m.",
        "factura_fec_venc": "24/04/2026", "factura_cargo": "310.53", "factura_abono": "0",
        "factura_importe_pendiente": "310.53", "factura_monto_reclamado": "0"}


def test_elegir_factura_no_depende_del_orden():
    invertida = elegir_factura(CABECERA_CUENTA, list(reversed(MOVIMIENTOS)))
    assert invertida["factura"] == "SB01-0616237077"


def test_elegir_factura_sin_fechas_toma_la_primera():
    filas = [["1", "Factura", "A", "", "", "", "", "", "1", "0", "0", "0"],
             ["2", "Factura", "B", "", "", "", "", "", "2", "0", "0", "0"]]
    assert elegir_factura(CABECERA_CUENTA, filas)["factura"] == "A"


def test_elegir_factura_sin_facturas():
    assert elegir_factura(CABECERA_CUENTA, [MOVIMIENTOS[1], MOVIMIENTOS[3]]) == {}
    assert elegir_factura(CABECERA_CUENTA, [["No existen datos"]]) == {}
    assert elegir_factura(["Nro", "Documento"], MOVIMIENTOS) == {}        # tabla sin columna Detalle


def test_elegir_factura_columnas_que_faltan_quedan_vacias():
    cabecera = ["Detalle", "Documento", "Fec. Emisión"]
    assert elegir_factura(cabecera, [["Factura", "X1", "01/01/2026"]]) == {
        "factura": "X1", "factura_fec_registro": "",
        "factura_fec_emision": "01/01/2026", "factura_fec_venc": "", "factura_cargo": "", "factura_abono": "",
        "factura_importe_pendiente": "", "factura_monto_reclamado": ""}


def test_elegir_tabla():
    otra = {"cabecera": ["Cliente", "Contacto"], "filas": [["ACME", "Ana"]]}
    # encabezado fijo en una <table> y cuerpo con scroll en la siguiente
    encabezado = {"cabecera": CABECERA_CUENTA, "filas": []}
    cuerpo = {"cabecera": [], "filas": MOVIMIENTOS}
    assert elegir_tabla([otra, encabezado, cuerpo]) == (CABECERA_CUENTA, MOVIMIENTOS)
    # DataTables: el cuerpo repite el encabezado
    assert elegir_tabla([encabezado, {"cabecera": CABECERA_CUENTA, "filas": MOVIMIENTOS}]) == (
        CABECERA_CUENTA, MOVIMIENTOS)
    # cargando: la tabla está, todavía sin filas
    assert elegir_tabla([encabezado]) == (CABECERA_CUENTA, [])
    assert elegir_tabla([otra]) is None
