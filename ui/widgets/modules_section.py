"""
Widget para la sección de módulos de inserción de páginas blancas
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel
from PySide6.QtCore import Signal


class ModulesSection(QGroupBox):
    """Sección de módulos de inserción de páginas blancas intermedias"""
    
    # Señales
    enabled_changed = Signal(bool)
    config_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Inserción de Páginas Blancas", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila: checkbox a la izquierda del botón
        row = QHBoxLayout()
        self.modules_checkbox = QCheckBox("Habilitar")
        self.modules_checkbox.toggled.connect(self.on_toggled)
        row.addWidget(self.modules_checkbox)
        
        self.modules_config_button = QPushButton("Configurar...")
        self.modules_config_button.setEnabled(False)
        self.modules_config_button.clicked.connect(self.on_config_clicked)
        row.addWidget(self.modules_config_button)
        
        layout.addLayout(row)
        
        # Hint debajo
        hint = QLabel("(se numerarán)")
        hint.setStyleSheet("color: #666; font-size: 9px;")
        layout.addWidget(hint)
        
        self.setLayout(layout)
    
    def on_toggled(self, checked):
        """Manejador cuando se activa/desactiva"""
        self.modules_config_button.setEnabled(checked)
        self.enabled_changed.emit(checked)
    
    def on_config_clicked(self):
        """Manejador cuando se hace clic en configurar"""
        self.config_requested.emit()
    
    def is_enabled(self):
        """Retorna si está habilitado"""
        return self.modules_checkbox.isChecked()
    
    def set_enabled(self, enabled):
        """Establece el estado habilitado/deshabilitado"""
        self.modules_checkbox.setChecked(enabled)
