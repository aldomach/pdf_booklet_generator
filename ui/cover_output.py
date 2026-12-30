"""
Imprimir o guardar las tapas sin crear el libro: sueltas, en pliego o el lomo solo. Lo usan la
ventana de tapas y la principal
"""
import logging
import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMenu, QMessageBox

from core.cover_sheet import (
    ancho_lomo_activo, caras_listas, crear_pdf_caras, crear_pdf_lomo, crear_pliego_tapa, hoja_para_cara
)
from ui.printing import imprimir_pdf


class SalidaTapas:
    def __init__(self, padre, config, formato, elegir_destino):
        """
        Args:
            config: Función que retorna la configuración de "tapa", "contratapa" y "lomo"
            formato: Función que retorna el tamaño del libro
            elegir_destino: Función (título, nombre sugerido) -> ruta donde guardar, o ""
        """
        self.padre, self.config, self.formato, self.elegir_destino = padre, config, formato, elegir_destino
    
    def crear_menu(self, boton):
        """Menú con todas las opciones; las del lomo se apagan si no se agregó"""
        menu = QMenu(boton)
        lomo = []
        for opcion in (
            ("Imprimir tapa y contratapa sueltas...", self.imprimir_caras, False),
            ("Imprimir el pliego (contratapa, lomo y tapa juntos)...", self.imprimir_pliego, False),
            ("Imprimir el lomo solo...", self.imprimir_lomo, True),
            None,
            ("Guardar tapa y contratapa sueltas (PDF)...", self.guardar_caras, False),
            ("Guardar el pliego (PDF)...", self.guardar_pliego, False),
            ("Guardar el lomo solo (PDF)...", self.guardar_lomo, True)
        ):
            if opcion is None:
                menu.addSeparator()
                continue
            accion = menu.addAction(opcion[0])
            accion.triggered.connect(lambda _, f=opcion[1]: f())
            if opcion[2]:
                lomo.append(accion)
        
        def revisar():
            for accion in lomo:
                accion.setEnabled(ancho_lomo_activo(self.config()) > 0)
        
        menu.aboutToShow.connect(revisar)
        return menu
    
    # Qué se crea. Cada función retorna el nombre de la hoja donde se imprime
    def _pliego(self, archivo):
        return crear_pliego_tapa(self.config(), self.formato(), archivo)
    
    def _caras(self, archivo):
        crear_pdf_caras(self.config(), self.formato(), archivo, en_hoja=True)
        return hoja_para_cara(self.formato())[0]
    
    def _lomo(self, archivo):
        nombre, hoja = hoja_para_cara(self.formato())
        crear_pdf_lomo(self.config(), self.formato(), archivo, hoja)
        return nombre
    
    def hay_caras(self):
        """Avisa y retorna False si no hay ninguna cara para imprimir"""
        if caras_listas(self.config()):
            return True
        QMessageBox.information(
            self.padre, "Sin tapas", "Todavía no hay tapa ni contratapa: elegí un archivo o usá una plantilla."
        )
        return False
    
    def crear(self, que, crear, archivo):
        """Crea un PDF con crear(archivo). Si falla avisa y retorna None"""
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return crear(archivo) or True
        except Exception as e:
            error = e
            logging.error(f"Error al crear {que}: {e}", exc_info=True)
        finally:
            QGuiApplication.restoreOverrideCursor()
        QMessageBox.critical(self.padre, "Error", f"No se pudo crear {que}:\n{error}")
        return None
    
    # Guardar
    def guardar_pliego(self):
        """Guarda la contratapa, el lomo y la tapa juntos"""
        archivo = self.elegir_destino("Guardar pliego de tapa", "pliego_tapa.pdf")
        hoja = archivo and self.crear("el pliego", self._pliego, archivo)
        if hoja:
            QMessageBox.information(
                self.padre, "Pliego guardado",
                f"Imprimilo en hoja {hoja}, horizontal, al 100 % (sin ajustar a la página)."
            )
    
    def guardar_caras(self):
        """Guarda la tapa y la contratapa, cada una en una página del tamaño del libro"""
        archivo = self.hay_caras() and self.elegir_destino("Guardar tapa y contratapa", "tapas.pdf")
        if archivo and self.crear(
            "las tapas", lambda ruta: crear_pdf_caras(self.config(), self.formato(), ruta), archivo
        ):
            QMessageBox.information(
                self.padre, "Tapas guardadas",
                f"Se guardaron en {os.path.basename(archivo)}, a tamaño real. "
                "Para imprimirlas: al 100 % (sin ajustar a la página)."
            )
    
    def guardar_lomo(self):
        """Guarda el lomo solo, con marcas de corte"""
        archivo = self.elegir_destino("Guardar lomo", "lomo.pdf")
        hoja = archivo and self.crear("el lomo", self._lomo, archivo)
        if hoja:
            QMessageBox.information(
                self.padre, "Lomo guardado", f"Imprimilo en hoja {hoja}, al 100 % (sin ajustar a la página)."
            )
    
    # Imprimir
    def imprimir_pliego(self):
        self.imprimir("el pliego", "Pliego de tapa", self._pliego)
    
    def imprimir_caras(self):
        """Imprime la tapa y la contratapa, una por hoja, con marcas de corte"""
        if self.hay_caras():
            self.imprimir("las tapas", "Tapa y contratapa", self._caras)
    
    def imprimir_lomo(self):
        self.imprimir("el lomo", "Lomo", self._lomo)
    
    def imprimir(self, que, titulo, crear):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as carpeta:
            archivo = os.path.join(carpeta, "tapas.pdf")
            hoja = self.crear(que, crear, archivo)
            if hoja:
                imprimir_pdf(archivo, titulo, hoja, self.padre)
