"""
Diálogo de ayuda para formatos de booklet
"""
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QDialogButtonBox
from PySide6.QtCore import Qt


class BookletHelpDialog(QDialog):
    """Diálogo de ayuda para los formatos de booklet"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ayuda - Formatos de Libro")
        self.setMinimumWidth(500)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Título
        title = QLabel("Formatos de Libro")
        title.setStyleSheet("font-weight: bold; font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(title)
        
        # Descripción Libro A5
        label_a5 = QLabel(
            "<b>Libro A5 (14,8 × 21 cm):</b><br>"
            "- Se doblan hojas A4 a la mitad.<br>"
            "- Máximo: 8 hojas A4 → equivalen a 32 páginas A5."
        )
        label_a5.setWordWrap(True)
        label_a5.setStyleSheet("margin-bottom: 15px;")
        layout.addWidget(label_a5)
        
        # Descripción Libro A6
        label_a6 = QLabel(
            "<b>Libro A6 (10,5 × 14,8 cm):</b><br>"
            "- Cortar A4 en 2 A5 de 14,8 × 21 cm y al doblar se obtienen páginas de A6.<br>"
            "- Máximo: 4 hojas A4 → equivalen a 16 páginas A6."
        )
        label_a6.setWordWrap(True)
        label_a6.setStyleSheet("margin-bottom: 15px;")
        layout.addWidget(label_a6)
        
        # Descripción Pocket / A7
        label_pocket = QLabel(
            "<b>Pocket / A7 (7,4 × 10,5 cm):</b><br>"
            "- Cortar A4 en 4 partes de 10,5 × 14,8 cm y al doblar cada parte obtenemos páginas de A7.<br>"
            "- Máximo: 2 hojas A4 → equivalen a 32 páginas A7."
        )
        label_pocket.setWordWrap(True)
        label_pocket.setStyleSheet("margin-bottom: 15px;")
        layout.addWidget(label_pocket)
        
        # Descripción Mini / A8
        label_mini = QLabel(
            "<b>Mini / A8 (5,2 × 7,4 cm):</b><br>"
            "- Cortar A4 en 8 partes de 7,4 × 10,5 cm y al doblar cada parte obtenemos páginas de A8.<br>"
            "- Máximo: 1 hoja A4 → equivalen a 32 páginas A8."
        )
        label_mini.setWordWrap(True)
        label_mini.setStyleSheet("margin-bottom: 15px;")
        layout.addWidget(label_mini)
        
        # Botón OK
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)
        
        self.setLayout(layout)
