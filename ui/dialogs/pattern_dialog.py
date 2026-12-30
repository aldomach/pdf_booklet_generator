"""
Diálogo para comparar cómo queda el libro con cada patrón
"""
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout
)
from PySide6.QtCore import Qt


class PatternDialog(QDialog):
    """Tabla con un patrón por fila. Al aceptar, deja el índice elegido en self.result"""
    
    def __init__(self, nombres, resumen, actual, parent=None, hoja="A4"):
        """
        Args:
            resumen: Lista de diccionarios de core.booklet_builder.comparar_patrones
            actual: Índice del patrón que se está usando
        """
        super().__init__(parent)
        self.setWindowTitle("Comparar patrones")
        self.resize(640, 380)
        self.result = actual
        layout = QVBoxLayout(self)
        
        self.tabla = QTableWidget(len(nombres), 5)
        self.tabla.setHorizontalHeaderLabels(["Patrón", "Cuadernillos", "El último tiene", f"Hojas {hoja}", "Blancas de relleno"])
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for i, (nombre, fila) in enumerate(zip(nombres, resumen)):
            textos = (
                nombre + (" ★" if fila["recomendado"] else ""), str(fila["cuadernillos"]),
                f"{fila['ultimo']} páginas", str(fila["hojas"]), str(fila["blancas"])
            )
            for columna, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                if columna:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla.setItem(i, columna, item)
            if fila["recomendado"]:
                self.tabla.selectRow(i)
        self.tabla.doubleClicked.connect(self.accept)
        layout.addWidget(self.tabla)
        
        nota = QLabel(
            "★ Sugerido: menos blancas y menos cuadernillos, sin que el último quede muy finito. "
            "Los cuadernillos gruesos son más difíciles de doblar y abrochar."
        )
        nota.setWordWrap(True)
        layout.addWidget(nota)
        
        botones = QDialogButtonBox()
        botones.addButton("Usar este patrón", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
    
    def accept(self):
        self.result = self.tabla.currentRow()
        super().accept()
