"""
Preferencias del usuario en esta computadora: no van en los proyectos ni en las configuraciones
"""
from PySide6.QtCore import QSettings


def abrir():
    """Las pruebas la reemplazan: llamarla siempre como preferencias.abrir()"""
    return QSettings("aldo.net.ar", "PDF Booklet")
