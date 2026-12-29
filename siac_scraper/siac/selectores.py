"""Textos y patrones con los que el robot reconoce las pantallas de SIAC.

Si SIAC cambia un título, un mensaje o una etiqueta, normalmente basta con ajustar este archivo.

Las expresiones regulares se aplican al título, la URL o el texto visible de la ventana, y
aceptan la palabra con y sin tilde (SIAC no es consistente).
"""
import re

# Ventana de SIAC Único (por título o URL)
VENTANA_SIAC = re.compile(r"siac", re.I)

# Popup "Consulta de Productos" que sale al presionar la lupa
POPUP_PRODUCTOS = re.compile(r"popup|consulta de productos", re.I)

# Popup "Consulta de Clientes": sale cuando el documento tiene varios clientes (RUC, Pasaporte...)
CONSULTA_CLIENTES = re.compile(r"consulta de clientes", re.I)

# Alerta "Usted no está autorizado para consultar este tipo de producto"
ALERTA = re.compile(r"no est[aá] autorizad|^\s*alerta\s*$", re.I | re.M)

# Tabla de servicios que solo dice "No existen datos"
SIN_DATOS = re.compile(r"no existen datos|no hay datos|sin datos|ning[uú]n dato", re.I)

# Título del detalle de líneas (ventana nueva o dentro del mismo popup)
DETALLE_LINEAS = re.compile(r"l[ií]neas asociadas", re.I)

# Productos fijos: su detalle suele fallar, así que se prefiere otra fila (ej. MOVIL)
PRODUCTO_FIJO = re.compile(r"hfc|ftth", re.I)

# Textos posibles del botón del desplegable de tipo de búsqueda
OPCIONES_BUSQUEDA = ("Teléfono", "Telefono", "Cuenta", "Customer Id", "ICCID", "Nombres",
                     "Documento Identidad", "Número de Recibo", "Razón Social")

# Panel "Datos del Cliente": campo del CSV -> etiquetas posibles en SIAC
# (en minúsculas y sin tildes; se comparan contra el texto exacto de la etiqueta)
ETIQUETAS_CLIENTE = {
    # aún sin confirmar contra SIAC: si id_cliente sale vacío, poner aquí el texto exacto de la
    # etiqueta (no se incluye "id" a secas: coincidiría con encabezados de tablas)
    "id_cliente": ["customer id", "customer id:", "id cliente", "id de cliente", "id del cliente",
                   "codigo de cliente", "codigo cliente", "cod. cliente", "cod cliente"],
    "cliente": ["cliente", "razon social", "nombres y apellidos"],
    "contacto": ["contacto"],
    "representante_legal": ["representante legal", "rep. legal"],
    "telefono": ["tel. referencia 1", "tel. referencia", "telefono referencia", "telefono"],
}

# Pestaña de la ficha con los montos y los movimientos (facturas, pagos) del cliente
PESTANA_ESTADO_CUENTA = "Estado de Cuenta"

# Pestaña "Estado de Cuenta": campo del CSV -> etiquetas posibles (como ETIQUETAS_CLIENTE)
ETIQUETAS_ESTADO_CUENTA = {
    "monto_disputa": ["monto de disputa", "monto disputa"],
    "deuda_castigada": ["deuda castigada de cliente", "deuda castigada"],
}

# Tabla de movimientos de "Estado de Cuenta": campo del CSV -> textos que puede tener el
# encabezado de su columna (en minúsculas, sin tildes ni puntos; basta con que lo contenga)
COLUMNAS_FACTURA = {
    "factura": ["documento"],
    "factura_fec_registro": ["fec registro", "fecha registro", "fecha de registro"],
    "factura_fec_emision": ["fec emision", "fecha emision", "fecha de emision"],
    "factura_fec_venc": ["fec venc", "fecha venc", "fecha de venc"],
    "factura_cargo": ["cargo"],
    "factura_abono": ["abono"],
    "factura_importe_pendiente": ["importe pendiente"],
    "factura_monto_reclamado": ["monto reclam"],
}

# Columna de la tabla de movimientos que dice qué es cada fila, y el valor de las facturas
# (las demás filas son pagos, ajustes...)
COLUMNA_TIPO_MOVIMIENTO = ["detalle"]
MOVIMIENTO_FACTURA = re.compile(r"^\s*factura", re.I)
