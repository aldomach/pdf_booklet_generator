"""
Widget para la sección de líneas de corte y doblado
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QCheckBox
from PySide6.QtCore import Signal


class LinesSection(QGroupBox):
    """Sección de líneas de corte/doblado"""
    
    # Señales
    lines_changed = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Líneas de Corte / Doblado", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        self.cut_checkbox = QCheckBox("Línea de Corte")
        self.cut_checkbox.setChecked(True)
        self.cut_checkbox.toggled.connect(self.lines_changed.emit)
        layout.addWidget(self.cut_checkbox)
        
        self.fold_checkbox = QCheckBox("Línea de Doblado")
        self.fold_checkbox.setChecked(True)
        self.fold_checkbox.toggled.connect(self.lines_changed.emit)
        layout.addWidget(self.fold_checkbox)
        
        self.setLayout(layout)
    
    def update_for_booklet_type(self, booklet_type):
        """Actualiza las opciones según el tipo de booklet"""
        if booklet_type == "Cortar Hojas A4 a la mitad":
            self.cut_checkbox.setEnabled(True)
            self.cut_checkbox.setChecked(True)
            self.fold_checkbox.setText("Línea de Doblado")
        else:
            self.cut_checkbox.setChecked(False)
            self.cut_checkbox.setEnabled(False)
            self.fold_checkbox.setText("Línea de Doblado")
    
    def is_cut_enabled(self):
        """Retorna si la línea de corte está habilitada"""
        return self.cut_checkbox.isChecked()
    
    def is_fold_enabled(self):
        """Retorna si la línea de doblado está habilitada"""
        return self.fold_checkbox.isChecked()
    
    def set_cut_enabled(self, enabled):
        """Establece el estado de línea de corte"""
        self.cut_checkbox.setChecked(enabled)
    
    def set_fold_enabled(self, enabled):
        """Establece el estado de línea de doblado"""
        self.fold_checkbox.setChecked(enabled)
