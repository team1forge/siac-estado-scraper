"""Excel de entrada, CSV de resultados, métricas y divisor."""
import csv

import pytest
from openpyxl import Workbook

from siac_scraper.divisor import dividir
from siac_scraper.entrada import leer_rucs
from siac_scraper.metricas import calcular, reporte
from siac_scraper.resultados import (BLOQUEO, COLUMNAS, FALLO, OK, SIN_DATOS, ArchivoResultados,
                                     Resultado)


def _excel(ruta, filas, hoja="Hoja1"):
    wb = Workbook()
    ws = wb.active
    ws.title = hoja
    for fila in filas:
        ws.append(fila)
    wb.save(ruta)
    return ruta


def _leer_csv(ruta):
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


# ------------------------------ Excel ------------------------------
def test_leer_rucs_detecta_columna_y_limpia(tmp_path):
    ruta = _excel(tmp_path / "e.xlsx", [["Nombre", "RUC"], ["A", 20123456789], ["B", "20999999999 "],
                                        ["C", 20123456789], ["D", None]])
    assert leer_rucs(ruta) == ["20123456789", "20999999999"]


def test_leer_rucs_sin_encabezados(tmp_path):
    ruta = _excel(tmp_path / "e.xlsx", [[20123456789], [20999999999], [20123456789]])
    assert leer_rucs(ruta) == ["20123456789", "20999999999"]


def test_leer_rucs_columna_por_nombre_e_indice(tmp_path):
    ruta = _excel(tmp_path / "e.xlsx", [["id", "doc"], [1, "111"], [2, "222"]])
    assert leer_rucs(ruta, columna="doc") == ["111", "222"]
    assert leer_rucs(ruta, columna=0) == ["1", "2"]


def test_leer_rucs_sin_extension(tmp_path):
    _excel(tmp_path / "FPP_SOLO_RUC_2026-11-20.xlsx", [["RUC"], ["20123456789"]])
    assert leer_rucs(tmp_path / "FPP_SOLO_RUC_2026-11-20") == ["20123456789"]


def test_leer_rucs_no_existe(tmp_path):
    with pytest.raises(FileNotFoundError):
        leer_rucs(tmp_path / "nada.xlsx")


# ------------------------------- CSV -------------------------------
def test_agregar_y_retomar(tmp_path):
    archivo = ArchivoResultados(tmp_path / "datos" / "r.csv")
    assert archivo.ultimo_ruc() is None
    archivo.agregar(Resultado("1", OK, "", {"id_cliente": "1001", "cliente": "ACME SAC", "monto_disputa": "0.00",
                                            "factura": "SB01-1", "factura_cargo": "310.53"}))
    archivo.agregar(Resultado("2", BLOQUEO, "No está autorizado"))
    filas = _leer_csv(archivo.ruta)
    assert filas[0] == COLUMNAS
    assert dict(zip(filas[0], filas[1])) == {
        **{c: "" for c in COLUMNAS}, "ruc": "1", "estado_ruc": "VALIDO", "id_cliente": "1001", "cliente": "ACME SAC",
        "monto_disputa": "0.00", "factura": "SB01-1", "factura_cargo": "310.53", "estado": "OK"}
    assert filas[2][:2] == ["2", "BLOQUEADO"]
    assert archivo.ultimo_ruc() == "2"
    assert archivo.cantidad_rucs() == 2
    assert archivo.ruta.read_bytes().count(b"\xef\xbb\xbf") == 1     # un solo BOM al agregar


def test_preparar_migra_formato_anterior(tmp_path):
    ruta = tmp_path / "r.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ruc", "cliente", "contacto", "representante_legal", "telefono", "email"])
        w.writerows([["1", "ACME", "", "", "", ""], ["2", "ERROR", "", "", "", ""], ["3", "", "", "", "", ""]])
    archivo = ArchivoResultados(ruta)
    archivo.preparar()
    filas = _leer_csv(ruta)
    assert filas[0] == COLUMNAS
    i = COLUMNAS.index("estado")
    assert [(f[0], f[1], f[i]) for f in filas[1:]] == [("1", "VALIDO", OK), ("2", "VACIO", FALLO),
                                                       ("3", "VACIO", SIN_DATOS)]
    assert archivo.ultimo_ruc() == "3"


def test_preparar_agrega_columnas_del_estado_de_cuenta(tmp_path):
    # CSV de antes del estado de cuenta: conserva lo guardado y deja vacías las columnas nuevas
    ruta = tmp_path / "r.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ruc", "estado_ruc", "cliente", "contacto", "representante_legal", "telefono", "email",
                    "estado", "detalle"])
        w.writerow(["1", "VALIDO", "ACME", "Ana", "", "", "a@b.pe", "OK", ""])
        w.writerow(["2", "VACIO", "", "", "", "", "", "SIN_DATOS", "popup sin productos"])
    ArchivoResultados(ruta).preparar()
    filas = _leer_csv(ruta)
    assert filas[0] == COLUMNAS
    uno, dos = (dict(zip(COLUMNAS, f)) for f in filas[1:])
    assert (uno["cliente"], uno["contacto"], uno["estado"]) == ("ACME", "Ana", OK)
    assert (uno["id_cliente"], uno["monto_disputa"], uno["factura"]) == ("", "", "")
    assert (dos["estado"], dos["detalle"]) == (SIN_DATOS, "popup sin productos")


def test_preparar_quita_email_y_descripcion_y_renombra_factura(tmp_path):
    # CSV con email, factura_documento y factura_descripcion: conserva el avance y el documento
    ruta = tmp_path / "r.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ruc", "estado_ruc", "cliente", "contacto", "representante_legal", "telefono", "email",
                    "monto_disputa", "deuda_castigada", "factura_documento", "factura_descripcion",
                    "factura_fec_registro", "factura_fec_emision", "factura_fec_venc", "factura_cargo",
                    "factura_abono", "factura_importe_pendiente", "factura_monto_reclamado", "estado", "detalle"])
        w.writerow(["1", "VALIDO", "ACME", "Ana", "Ana", "999", "a@b.pe", "0.00", "0.00", "SB02-1",
                    "Facturacion Ciclo:20", "20/11/2026", "20/11/2026", "10/12/2026", "39.95", "0", "39.95", "0",
                    "OK", ""])
    archivo = ArchivoResultados(ruta)
    archivo.preparar()
    filas = _leer_csv(ruta)
    assert filas[0] == COLUMNAS
    assert "email" not in COLUMNAS and "factura_descripcion" not in COLUMNAS
    uno = dict(zip(COLUMNAS, filas[1]))
    assert (uno["ruc"], uno["cliente"], uno["telefono"], uno["id_cliente"]) == ("1", "ACME", "999", "")
    assert (uno["factura"], uno["factura_cargo"], uno["estado"]) == ("SB02-1", "39.95", OK)
    assert archivo.ultimo_ruc() == "1"


def test_preparar_aparta_csv_ajeno(tmp_path):
    ruta = tmp_path / "r.csv"
    ruta.write_text("otra,cosa\n1,2\n", encoding="utf-8")
    ArchivoResultados(ruta).preparar()
    assert not ruta.exists()
    assert len(list(tmp_path.glob("r_anterior_*.csv"))) == 1


# ----------------------------- métricas -----------------------------
def test_metricas_usa_la_ultima_fila_de_cada_ruc(tmp_path):
    archivo = ArchivoResultados(tmp_path / "r.csv")
    archivo.agregar(Resultado("1", FALLO, "excepción"))
    archivo.agregar(Resultado("1", OK, "", {"cliente": "ACME"}))
    archivo.agregar(Resultado("2", SIN_DATOS, "popup sin productos"))
    archivo.agregar(Resultado("3", BLOQUEO, "No está autorizado"))
    m = calcular(archivo)
    assert (m.total, m.filas) == (3, 4)
    assert (m.cantidad(OK), m.vacios, m.cantidad(BLOQUEO)) == (1, 1, 1)
    assert m.incompletos["id_cliente"] == 1
    texto = "\n".join(reporte(m, "r.csv"))
    assert "popup sin productos" in texto and "RUCs: 3" in texto


# ------------------------------ divisor ------------------------------
def test_dividir(tmp_path):
    archivo = ArchivoResultados(tmp_path / "r.csv")
    archivo.agregar(Resultado("1", OK, "", {"cliente": "ACME"}))
    archivo.agregar(Resultado("2", SIN_DATOS))
    archivo.agregar(Resultado("3", BLOQUEO))
    assert dividir(archivo.ruta) == (1, 2)
    validos = _leer_csv(tmp_path / "rucs_validos.csv")
    assert validos[0] == COLUMNAS                                  # con todas las columnas
    assert [f[0] for f in validos[1:]] == ["1"]
    assert [f[0] for f in _leer_csv(tmp_path / "rucs_vacios.csv")[1:]] == ["2", "3"]


def test_dividir_usa_la_ultima_fila_de_cada_ruc(tmp_path):
    archivo = ArchivoResultados(tmp_path / "r.csv")
    archivo.agregar(Resultado("1", FALLO, "excepción"))           # falló y al reintentar salió bien
    archivo.agregar(Resultado("2", OK, "", {"cliente": "B"}))
    archivo.agregar(Resultado("1", OK, "", {"cliente": "A"}))
    assert dividir(archivo.ruta) == (2, 0)
    validos = _leer_csv(tmp_path / "rucs_validos.csv")[1:]
    i = COLUMNAS.index("cliente")
    assert [(f[0], f[i]) for f in validos] == [("1", "A"), ("2", "B")]
    assert _leer_csv(tmp_path / "rucs_vacios.csv")[1:] == []
