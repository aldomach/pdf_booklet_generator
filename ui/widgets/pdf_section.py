"""
Widget para la sección de selección de archivo PDF
"""
import os
import logging
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox
from PySide6.QtCore import Signal

from core import pdf_to_images


class PDFSection(QGroupBox):
    """Sección de selección de archivo PDF"""
    
    # Señales
    file_selected = Signal(str, int)  # file_path, total_pages
    adjustment_requested = Signal()   # Señal para solicitar ajuste
    
    def __init__(self, parent=None):
        super().__init__("Archivo PDF", parent)
        self.file_path = ""
        self.total_paginas_original = 0
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila: Etiqueta "Archivo:" a la izquierda del botón
        row = QHBoxLayout()
        self.label = QLabel("Archivo:")
        self.label.setMinimumWidth(60)
        row.addWidget(self.label)
        
        self.select_button = QPushButton("Seleccionar PDF")
        self.select_button.clicked.connect(self.seleccionar_archivo)
        row.addWidget(self.select_button)
        
        # Botón Ajustar PDF (inicialmente deshabilitado)
        self.btn_adjust = QPushButton("Ajustar PDF")
        self.btn_adjust.setEnabled(False)
        self.btn_adjust.clicked.connect(self.adjustment_requested.emit)
        self.btn_adjust.setStyleSheet("""
            QPushButton {
                background-color: #2c3e50;
                color: white;
                font-weight: bold;
            }
            QPushButton:disabled {
                background-color: #95a5a6;
            }
            QPushButton:hover {
                background-color: #34495e;
            }
        """)
        row.addWidget(self.btn_adjust)
        
        layout.addLayout(row)
        
        # Contador de páginas originales
        self.label_paginas_original = QLabel("Páginas originales: 0")
        self.label_paginas_original.setStyleSheet("color: #2b88d8; font-weight: bold;")
        layout.addWidget(self.label_paginas_original)
        
        self.setLayout(layout)
    
    def seleccionar_archivo(self):
        """Abre el diálogo para seleccionar un archivo PDF"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Selecciona el PDF", "", "Archivos PDF (*.pdf)"
        )
        if file_name:
            self.file_path = file_name
            nombre_corto = os.path.basename(file_name)
            if len(nombre_corto) > 30:
                nombre_corto = nombre_corto[:27] + "..."
            self.label.setText(f"Archivo: {nombre_corto}")
            
            # Habilitar botón de ajuste
            self.btn_adjust.setEnabled(True)
            
            # Contar páginas del archivo original
            try:
                paginas = pdf_to_images(file_name, dpi=72)  # Usar DPI bajo solo para contar
                self.total_paginas_original = len(paginas)
                self.label_paginas_original.setText(f"Páginas originales: {self.total_paginas_original}")
                
                # Emitir señal
                self.file_selected.emit(self.file_path, self.total_paginas_original)
            except Exception as e:
                logging.error(f"Error al contar páginas: {e}")
                QMessageBox.warning(self, "Advertencia", f"No se pudo contar las páginas: {e}")
                self.total_paginas_original = 0
                self.btn_adjust.setEnabled(False)
    
    def get_file_path(self):
        """Retorna la ruta del archivo seleccionado"""
        return self.file_path
    
    def get_total_pages(self):
        """Retorna el total de páginas originales"""
        return self.total_paginas_original
