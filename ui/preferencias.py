"""
Preferencias del usuario en esta computadora: no van en los proyectos ni en las configuraciones
"""
from PySide6.QtCore import QSettings

from config.page_numbering import ESTADOS_NUMERO, OCULTO


def abrir():
    """Las pruebas la reemplazan: llamarla siempre como preferencias.abrir()"""
    return QSettings("aldo.net.ar", "PDF Booklet")


def numero_blancas():
    """Cómo empiezan las páginas en blanco que se insertan: una clave de ESTADOS_NUMERO"""
    elegido = abrir().value("numero_blancas", OCULTO)
    return elegido if elegido in dict(ESTADOS_NUMERO) else OCULTO
