"""
Widget para la sección de recuento de páginas
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QPushButton, QLabel
from PySide6.QtCore import Signal


class CounterSection(QGroupBox):
    """Sección de recuento de páginas"""
    
    def __init__(self, parent=None):
        super().__init__("Recuento de Páginas", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QHBoxLayout()
        
        # Páginas automáticas
        self.label_paginas_automaticas = QLabel("Ajuste automático: 0")
        self.label_paginas_automaticas.setStyleSheet("color: #006600; font-size: 9px;")
        layout.addWidget(self.label_paginas_automaticas)
        
        # Páginas usuario
        self.label_paginas_usuario = QLabel("Agregadas: 0")
        self.label_paginas_usuario.setStyleSheet("color: #cc6600; font-size: 9px;")
        layout.addWidget(self.label_paginas_usuario)
        
        # Total final
        self.label_total_final = QLabel("TOTAL: 0")
        self.label_total_final.setStyleSheet("color: #cc0000; font-weight: bold; font-size: 10px;")
        layout.addWidget(self.label_total_final)
        
        self.setLayout(layout)
    
    def update_counters(self, paginas_automaticas, paginas_usuario, total_final):
        """Actualiza los contadores"""
        self.label_paginas_automaticas.setText(f"Ajuste automático: {paginas_automaticas}")
        self.label_paginas_usuario.setText(f"Agregadas: {paginas_usuario}")
        self.label_total_final.setText(f"TOTAL: {total_final}")
    
    def reset_counters(self):
        """Resetea los contadores a 0"""
        self.update_counters(0, 0, 0)
