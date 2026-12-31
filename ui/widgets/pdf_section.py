"""
Widget para abrir archivos: el PDF, o algo guardado con la app
"""
import os
import logging
from PySide6.QtWidgets import (
    QBoxLayout, QCheckBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox, QSizePolicy
)
from PySide6.QtCore import Signal

from core.image_utils import contar_paginas_pdf
from ui import preferencias
from ui.file_dialogs import carpeta_inicial, filtro

SIN_ARCHIVO = "Ningún archivo elegido"


class PDFSection(QGroupBox):
    """Sección para abrir el PDF, o un proyecto o una configuración"""
    
    # Señales
    file_selected = Signal(str, int)  # file_path, total_pages
    adjustment_requested = Signal()   # Señal para solicitar ajuste
    guardado_pedido = Signal()
    ordenar_pedido = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Abrir", parent)
        self.file_path = ""
        self.total_paginas_original = 0
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        # Tres partes: al lado, o una debajo de la otra (ver set_angosta)
        self.fila = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        row = QHBoxLayout()
        self.fila.addLayout(row)
        self.select_button = QPushButton("Seleccionar PDF")
        self.select_button.clicked.connect(self.seleccionar_archivo)
        row.addWidget(self.select_button)
        self.btn_guardado = QPushButton("Abrir guardado...")
        self.btn_guardado.setToolTip(
            "Un proyecto, para seguir con ese libro, o una configuración, para usar sus opciones en el que está abierto"
        )
        self.btn_guardado.clicked.connect(self.guardado_pedido.emit)
        row.addWidget(self.btn_guardado)
        self.btn_ordenar = QPushButton("Ordenar páginas...")
        self.btn_ordenar.setToolTip(
            "Cambiar el orden de las páginas, y traer otras de más PDF, para armar la base del libro"
        )
        self.btn_ordenar.clicked.connect(self.ordenar_pedido.emit)
        row.addWidget(self.btn_ordenar)
        row.addStretch()
        
        row = QHBoxLayout()
        self.fila.addLayout(row, 1)
        
        self.label = QLabel(SIN_ARCHIVO)
        # Un nombre largo se corta en lugar de agrandar la ventana; completo está en la ayuda
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.label, 1)
        
        # Contador de páginas originales
        self.label_paginas_original = QLabel("Páginas originales: 0")
        self.label_paginas_original.setStyleSheet("color: #2b88d8; font-weight: bold;")
        row.addWidget(self.label_paginas_original)
        
        row = QHBoxLayout()
        self.fila.addLayout(row)
        self.check_recordar = QCheckBox("Recordar carpeta")
        self.check_recordar.setToolTip(
            "Marcada: al abrir, empieza en la carpeta del último PDF.\nSin marcar: empieza en Documentos."
        )
        self.check_recordar.setChecked(preferencias.abrir().value("pdf/recordar_carpeta", False, type=bool))
        self.check_recordar.toggled.connect(self.on_recordar_cambiado)
        row.addWidget(self.check_recordar)
        row.addStretch()
        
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
    
    def set_angosta(self, angosta):
        """Pone las partes en tres renglones, para que entren en una columna"""
        self.fila.setDirection(QBoxLayout.Direction.TopToBottom if angosta else QBoxLayout.Direction.LeftToRight)
    
    def carpeta_inicial(self):
        """Dónde empezar a buscar el PDF: la última carpeta, si se pidió recordarla, o Documentos"""
        return carpeta_inicial("pdf/carpeta", self.check_recordar.isChecked())
    
    def on_recordar_cambiado(self, recordar):
        preferencias.abrir().setValue("pdf/recordar_carpeta", recordar)
        self.recordar_carpeta()
    
    def recordar_carpeta(self):
        """Anota la carpeta del PDF abierto. Sin la casilla, borra la que había"""
        recuerdo = preferencias.abrir()
        if not self.check_recordar.isChecked():
            recuerdo.remove("pdf/carpeta")
        elif self.file_path:
            recuerdo.setValue("pdf/carpeta", os.path.dirname(os.path.abspath(self.file_path)))
    
    def seleccionar_archivo(self):
        """Abre el diálogo para seleccionar un archivo PDF"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Selecciona el PDF", self.carpeta_inicial(), filtro("Archivos PDF", "pdf")
        )
        if file_name:
            self.abrir(file_name)
    
    def abrir(self, file_name):
        """Abre un PDF. Retorna False si no se pudo"""
        try:
            total = contar_paginas_pdf(file_name)
        except Exception as e:
            logging.error(f"Error al abrir {file_name}: {e}")
            QMessageBox.warning(self, "Advertencia", f"No se pudo abrir el PDF:\n{e}")
            return False
        
        self.file_path = file_name
        self.recordar_carpeta()
        self.total_paginas_original = total
        self.label.setText(os.path.basename(file_name))
        self.label.setToolTip(file_name)
        self.btn_adjust.setEnabled(True)
        self.label_paginas_original.setText(f"Páginas originales: {total}")
        self.file_selected.emit(file_name, total)
        return True
    
    def cerrar(self):
        """Deja la sección sin ningún PDF"""
        self.file_path = ""
        self.total_paginas_original = 0
        self.label.setText(SIN_ARCHIVO)
        self.label.setToolTip("")
        self.btn_adjust.setEnabled(False)
        self.label_paginas_original.setText("Páginas originales: 0")
