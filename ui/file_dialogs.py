"""
Elegir archivos igual en Windows y en Linux, donde importan las mayúsculas de la extensión y nadie
la agrega al guardar
"""
import os

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QFileDialog, QMessageBox

from ui import preferencias


def filtro(nombre, *extensiones):
    """Filtro para abrir archivos: filtro("Imágenes", "png") también muestra FOTO.PNG"""
    if os.name != "nt":
        extensiones = [*extensiones, *(extension.upper() for extension in extensiones)]
    return f"{nombre} ({' '.join('*.' + extension for extension in extensiones)})"


def guardar_como(padre, titulo, sugerido, nombre, extension):
    """Pregunta dónde guardar. Si el nombre no lleva extensión, la agrega. Retorna "" si se cancela"""
    ruta, _ = QFileDialog.getSaveFileName(padre, titulo, sugerido, f"{nombre} (*.{extension})")
    if not ruta or os.path.splitext(ruta)[1]:
        return ruta
    ruta += "." + extension
    # El sistema preguntó por el nombre sin la extensión, que es otro archivo
    if os.path.exists(ruta) and QMessageBox.question(
        padre, "Ya existe", f"{os.path.basename(ruta)} ya existe. ¿Reemplazarlo?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
    ) != QMessageBox.StandardButton.Yes:
        return ""
    return ruta


def carpeta_inicial(clave, recordar):
    """Dónde empezar: la última carpeta usada para eso, si se recuerda y todavía existe, o Documentos"""
    ultima = preferencias.abrir().value(clave, "")
    if recordar and os.path.isdir(ultima):
        return ultima
    return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
