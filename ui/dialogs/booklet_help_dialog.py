"""
Diálogo de ayuda para formatos de booklet
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QScrollArea, QTabWidget, QVBoxLayout,
    QWidget
)

from core.formatos import ARMADOS, HOJAS_LIBRO, clave_armado, instrucciones, nombre_libro, patrones
from core.pdf_utils import COLORES_LINEAS
from ui.widgets.format_diagram import FormatDiagram, StackDiagram
from ui.widgets.custom_widgets import permitir_maximizar, resaltar_pestanas


class BookletHelpDialog(QDialog):
    """Los pasos para armar el libro elegido y, con una pestaña por hoja, un resumen de todos"""
    
    def __init__(self, parent=None, hoja="a4", formato=None, firma=None, **libro):
        """
        Args:
            formato, firma: Libro y páginas por cuadernillo; sin ellos, los primeros de esa hoja
            libro: Lo demás que recibe formatos.instrucciones
        """
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Cómo imprimir y armar el libro")
        self.setMinimumWidth(940)
        layout = QVBoxLayout(self)
        
        tabs = QTabWidget()
        resaltar_pestanas(tabs)
        formato = formato or HOJAS_LIBRO[hoja].formatos[0]
        tabs.addTab(self.crear_pasos(formato, hoja, firma or patrones(formato, hoja)[-1][1], libro), "Tu libro, paso a paso")
        for clave, datos in HOJAS_LIBRO.items():
            pagina = QWidget()
            grilla = QGridLayout(pagina)
            for i, formato in enumerate(datos.formatos):
                maximo = patrones(formato, clave)[-1][0]
                grupo = QGroupBox(f"{nombre_libro(formato)} - hasta {maximo} por cuadernillo")
                QVBoxLayout(grupo).addWidget(FormatDiagram(formato, clave))
                grilla.addWidget(grupo, i // 2, i % 2)
            tabs.addTab(pagina, f"Hoja {datos.nombre}")
        layout.addWidget(tabs)
        
        nota = QLabel(
            f"<span style='color: {COLORES_LINEAS['corte']};'>┅ Corte</span>&nbsp;&nbsp;"
            f"<span style='color: {COLORES_LINEAS['doblez']};'>┅ Doblez</span>&nbsp;&nbsp; "
            "Los pasos completos están en la primera pestaña, y cambian según el libro y el patrón elegidos."
        )
        nota.setWordWrap(True)
        layout.addWidget(nota)
        
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botones.accepted.connect(self.accept)
        layout.addWidget(botones)
    
    @staticmethod
    def crear_pasos(formato, hoja, firma, libro):
        """La pestaña con las instrucciones del libro elegido"""
        pagina = QWidget()
        layout = QHBoxLayout(pagina)
        lista = instrucciones(formato, hoja, firma, **libro)
        texto = QLabel(
            f"<h3>{nombre_libro(formato)}, en hoja {HOJAS_LIBRO[hoja].nombre}</h3>"
            + "".join(f"<p><b>{i}. {titulo}.</b> {como}</p>" for i, (titulo, como) in enumerate(lista, 1))
        )
        texto.setWordWrap(True)
        texto.setAlignment(Qt.AlignmentFlag.AlignTop)
        texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QFrame.Shape.NoFrame)
        desplazable.setWidget(texto)
        layout.addWidget(desplazable, 3)
        
        dibujos = QVBoxLayout()
        dibujos.addWidget(FormatDiagram(formato, hoja))
        if ARMADOS[clave_armado(formato, hoja)].cantidad_piezas > 1:
            dibujos.addWidget(StackDiagram(formato, hoja), 1)
        dibujos.addStretch()
        layout.addLayout(dibujos, 2)
        return pagina
