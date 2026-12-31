"""Dónde guarda el CSV de resultados según la línea de comandos."""
from pathlib import Path

from siac_scraper.cli import _config_desde_args, _parser


def _cfg(*argv):
    return _config_desde_args(_parser().parse_args(list(argv)))


def test_cada_excel_guarda_en_su_carpeta():
    cfg = _cfg("ejecutar", "--excel", "DATANOVIEMBRE26.xlsx")
    assert cfg.lote.resultados.parent.name == "DATANOVIEMBRE26"
    assert cfg.lote.resultados.parent.parent.name == "datos"
    assert cfg.lote.resultados.name == "resultado_rucs.csv"


def test_salida_explicita_manda():
    cfg = _cfg("ejecutar", "--excel", "X.xlsx", "--salida", "otro.csv")
    assert cfg.lote.resultados == Path("otro.csv")


def test_metricas_no_cambia_la_ruta():
    assert _cfg("metricas").lote.resultados.parent.name == "datos"


def test_lote_con_varios_excels():
    from types import SimpleNamespace
    from siac_scraper.cli import _primer_excel
    assert _primer_excel(SimpleNamespace(excels=[Path("datos/A.xlsx"), Path("datos/B.xlsx")])) == Path("datos/A.xlsx")
    assert _primer_excel(SimpleNamespace(excels=[])) is None
    assert _primer_excel(SimpleNamespace(excel=Path("X.xlsx"))) == Path("X.xlsx")
