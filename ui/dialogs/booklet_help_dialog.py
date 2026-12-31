"""
Diálogo de ayuda para formatos de booklet
"""
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QGroupBox, QLabel, QTabWidget, QVBoxLayout, QWidget

from core.formatos import HOJAS_LIBRO, nombre_libro, patrones
from core.pdf_utils import COLORES_LINEAS
from ui.widgets.format_diagram import FormatDiagram
from ui.widgets.custom_widgets import permitir_maximizar, resaltar_pestanas


class BookletHelpDialog(QDialog):
    """Muestra cómo se arma cada libro, con una pestaña por hoja"""
    
    def __init__(self, parent=None, hoja="a4"):
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Cómo se arma cada libro")
        self.setMinimumWidth(940)
        layout = QVBoxLayout(self)
        
        tabs = QTabWidget()
        resaltar_pestanas(tabs)
        for clave, datos in HOJAS_LIBRO.items():
            pagina = QWidget()
            grilla = QGridLayout(pagina)
            for i, formato in enumerate(datos.formatos):
                maximo = patrones(formato, clave)[-1][0]
                grupo = QGroupBox(f"{nombre_libro(formato)} - hasta {maximo} por cuadernillo")
                QVBoxLayout(grupo).addWidget(FormatDiagram(formato, clave))
                grilla.addWidget(grupo, i // 2, i % 2)
            tabs.addTab(pagina, f"Hoja {datos.nombre}")
        tabs.setCurrentIndex(list(HOJAS_LIBRO).index(hoja))
        layout.addWidget(tabs)
        
        nota = QLabel(
            f"<span style='color: {COLORES_LINEAS['corte']};'>┅ Corte</span>&nbsp;&nbsp;"
            f"<span style='color: {COLORES_LINEAS['doblez']};'>┅ Doblez</span>&nbsp;&nbsp; "
            "Se corta el cuadernillo entero y se apilan las partes como se lee la hoja: de izquierda a derecha y de "
            "arriba a abajo, la primera encima. Así quedan en orden: se doblan todas juntas, con la página 1 hacia afuera. "
            "Imprimir al 100 %, sin ajustar a la página."
        )
        nota.setWordWrap(True)
        layout.addWidget(nota)
        
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botones.accepted.connect(self.accept)
        layout.addWidget(botones)
