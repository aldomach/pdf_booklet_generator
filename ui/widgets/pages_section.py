"""
Widget consolidado para la sección de páginas
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel
from PySide6.QtCore import Signal


class PagesSection(QGroupBox):
    """Sección consolidada de configuración de páginas"""
    
    # Señales
    exclusion_changed = Signal(bool)
    modules_changed = Signal(bool)
    covers_changed = Signal(bool)
    numbering_changed = Signal(bool)
    exclusion_config_requested = Signal()
    modules_config_requested = Signal()
    covers_config_requested = Signal()
    numbering_config_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Páginas", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila 1: Excluir Páginas
        row1 = QHBoxLayout()
        self.check_exclusion = QCheckBox("Excluir Páginas")
        self.check_exclusion.toggled.connect(self.exclusion_changed.emit)
        row1.addWidget(self.check_exclusion)
        row1.addStretch()
        self.btn_exclusion_config = QPushButton("Config")
        self.btn_exclusion_config.setEnabled(False)
        self.check_exclusion.toggled.connect(self.btn_exclusion_config.setEnabled)
        self.btn_exclusion_config.clicked.connect(self.exclusion_config_requested.emit)
        row1.addWidget(self.btn_exclusion_config)
        layout.addLayout(row1)
        
        # Fila 2: Insertar Páginas Blancas
        row2 = QHBoxLayout()
        self.check_modules = QCheckBox("Insertar Páginas")
        self.check_modules.toggled.connect(self.modules_changed.emit)
        row2.addWidget(self.check_modules)
        row2.addStretch()
        self.btn_modules_config = QPushButton("Config")
        self.btn_modules_config.setEnabled(False)
        self.check_modules.toggled.connect(self.btn_modules_config.setEnabled)
        self.btn_modules_config.clicked.connect(self.modules_config_requested.emit)
        row2.addWidget(self.btn_modules_config)
        layout.addLayout(row2)
        
        # Fila 3: Tapa, Contratapa y Lomo
        row3 = QHBoxLayout()
        self.check_covers = QCheckBox("Tapa, Contratapa y Lomo")
        self.check_covers.toggled.connect(self.covers_changed.emit)
        row3.addWidget(self.check_covers)
        row3.addStretch()
        self.btn_covers_config = QPushButton("Config")
        self.btn_covers_config.setEnabled(False)
        self.check_covers.toggled.connect(self.btn_covers_config.setEnabled)
        self.btn_covers_config.clicked.connect(self.covers_config_requested.emit)
        row3.addWidget(self.btn_covers_config)
        layout.addLayout(row3)
        
        # Fila 4: Numeración de Páginas
        row4 = QHBoxLayout()
        self.check_numbering = QCheckBox("Numeración de Páginas")
        self.check_numbering.toggled.connect(self.numbering_changed.emit)
        row4.addWidget(self.check_numbering)
        row4.addStretch()
        self.btn_numbering_config = QPushButton("Config")
        self.btn_numbering_config.setEnabled(False)
        self.check_numbering.toggled.connect(self.btn_numbering_config.setEnabled)
        self.btn_numbering_config.clicked.connect(self.numbering_config_requested.emit)
        row4.addWidget(self.btn_numbering_config)
        layout.addLayout(row4)
        
        # Fila 5: Contadores
        row5 = QHBoxLayout()
        self.label_counters = QLabel("Agregadas Auto Ajuste:0 Usuario:0 Total:0")
        self.label_counters.setStyleSheet("font-size: 9px;")
        row5.addWidget(self.label_counters)
        layout.addLayout(row5)
        
        self.setLayout(layout)
    
    # Métodos de estado
    def is_exclusion_enabled(self):
        return self.check_exclusion.isChecked()
    
    def is_modules_enabled(self):
        return self.check_modules.isChecked()
    
    def is_covers_enabled(self):
        return self.check_covers.isChecked()
    
    def is_numbering_enabled(self):
        return self.check_numbering.isChecked()
    
    def set_exclusion_enabled(self, enabled):
        self.check_exclusion.setChecked(enabled)
    
    def set_modules_enabled(self, enabled):
        self.check_modules.setChecked(enabled)
    
    def set_covers_enabled(self, enabled):
        self.check_covers.setChecked(enabled)
    
    def set_numbering_enabled(self, enabled):
        self.check_numbering.setChecked(enabled)
    
    # Métodos de contador
    def update_counters(self, auto_ajuste, usuario, total):
        """Actualiza los contadores"""
        self.label_counters.setText(f"Agregadas Auto Ajuste:{auto_ajuste} Usuario:{usuario} Total:{total}")
    
    def reset_counters(self):
        """Resetea los contadores a 0"""
        self.update_counters(0, 0, 0)
