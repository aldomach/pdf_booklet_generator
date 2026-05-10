"""
Widget para la sección de numeración de páginas
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton
from PySide6.QtCore import Signal


class NumberingSection(QGroupBox):
    """Sección de numeración de páginas"""
    
    # Señales
    enabled_changed = Signal(bool)
    config_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Numeración de Páginas", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila: checkbox a la izquierda del botón
        row = QHBoxLayout()
        self.numbering_checkbox = QCheckBox("Numerar")
        self.numbering_checkbox.toggled.connect(self.on_toggled)
        row.addWidget(self.numbering_checkbox)
        
        self.numbering_button = QPushButton("Configurar...")
        self.numbering_button.setEnabled(False)
        self.numbering_button.clicked.connect(self.on_config_clicked)
        row.addWidget(self.numbering_button)
        
        layout.addLayout(row)
        
        self.setLayout(layout)
    
    def on_toggled(self, checked):
        """Manejador cuando se activa/desactiva"""
        self.numbering_button.setEnabled(checked)
        self.enabled_changed.emit(checked)
    
    def on_config_clicked(self):
        """Manejador cuando se hace clic en configurar"""
        self.config_requested.emit()
    
    def is_enabled(self):
        """Retorna si está habilitado"""
        return self.numbering_checkbox.isChecked()
    
    def set_enabled(self, enabled):
        """Establece el estado habilitado/deshabilitado"""
        self.numbering_checkbox.setChecked(enabled)
