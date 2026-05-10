"""
Widget para la sección de tapa y contratapa
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel
from PySide6.QtCore import Signal


class CoversSection(QGroupBox):
    """Sección de tapa y contratapa"""
    
    # Señales
    enabled_changed = Signal(bool)
    config_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Tapa y Contratapa", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila: checkbox a la izquierda del botón
        row = QHBoxLayout()
        self.covers_checkbox = QCheckBox("Habilitar")
        self.covers_checkbox.toggled.connect(self.on_toggled)
        row.addWidget(self.covers_checkbox)
        
        self.covers_config_button = QPushButton("Configurar...")
        self.covers_config_button.setEnabled(False)
        self.covers_config_button.clicked.connect(self.on_config_clicked)
        row.addWidget(self.covers_config_button)
        
        layout.addLayout(row)
        
        # Hint debajo
        hint = QLabel("(NO se numeran)")
        hint.setStyleSheet("color: #666; font-size: 9px;")
        layout.addWidget(hint)
        
        self.setLayout(layout)
    
    def on_toggled(self, checked):
        """Manejador cuando se activa/desactiva"""
        self.covers_config_button.setEnabled(checked)
        self.enabled_changed.emit(checked)
    
    def on_config_clicked(self):
        """Manejador cuando se hace clic en configurar"""
        self.config_requested.emit()
    
    def is_enabled(self):
        """Retorna si está habilitado"""
        return self.covers_checkbox.isChecked()
    
    def set_enabled(self, enabled):
        """Establece el estado habilitado/deshabilitado"""
        self.covers_checkbox.setChecked(enabled)
