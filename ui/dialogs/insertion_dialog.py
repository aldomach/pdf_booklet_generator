"""
Diálogo de configuración de inserción de tapa y contratapa
"""
import os
import copy
import logging
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton,
    QCheckBox, QSpinBox, QDialogButtonBox, QFileDialog, QTabWidget, QWidget
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor # Not needed actually, widget handles it
from PIL import Image
from pdf2image import convert_from_path
from ui.widgets.pdf_adjustment_widget import PDFAdjustmentWidget





class BlankInsertionDialog(QDialog):
    """Diálogo para configurar la inserción de tapa y contratapa"""
    
    def __init__(self, current_config=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar Tapa y Contratapa")
        self.setMinimumSize(1100, 800) # Más grande para acomodar los ajustes
        self.resize(1100, 800)
        
        # Guardar configuración
        if current_config is not None:
            self.original_config = current_config
            self.config = copy.deepcopy(current_config)
        else:
            self.original_config = {}
            self.config = {
                "modules": [],
                "tapa": {
                    "agregar": True,
                    "archivo": None,
                    "pagina_blanco_despues": True,
                    "cantidad_blancos_despues": 1,
                    "page_number": 1,
                    "adjustment": {}
                },
                "contratapa": {
                    "agregar": True,
                    "archivo": None,
                    "pagina_blanco_antes": True,
                    "cantidad_blancos_antes": 1,
                    "page_number": 1,
                    "adjustment": {}
                }
            }
        
        self.modules = self.config.get("modules", [])
        self.tapa_config = self.config.get("tapa", {
            "agregar": True,
            "archivo": None,
            "pagina_blanco_despues": True,
            "cantidad_blancos_despues": 1,
            "page_number": 1
        })
        # Asegurar que exista cantidad_blancos_despues
        if "cantidad_blancos_despues" not in self.tapa_config:
            self.tapa_config["cantidad_blancos_despues"] = 1
            
        self.contratapa_config = self.config.get("contratapa", {
            "agregar": True,
            "archivo": None,
            "pagina_blanco_antes": True,
            "cantidad_blancos_antes": 1,
            "page_number": 1
        })
        # Asegurar que exista cantidad_blancos_antes
        if "cantidad_blancos_antes" not in self.contratapa_config:
            self.contratapa_config["cantidad_blancos_antes"] = 1
        
        self.init_ui()
        self.actualizar_widgets()
    
    def init_ui(self):
        """Inicializa la interfaz del diálogo"""
        main_layout = QVBoxLayout(self)
        
        # Tabs para Tapa y Contratapa
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #ccc;
                background-color: #f9f9f9;
                border-radius: 4px;
            }
            QTabBar::tab {
                padding: 10px 30px;
                font-size: 13px;
                font-weight: bold;
                background-color: #e1e1e1;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #f9f9f9;
                border: 1px solid #ccc;
                border-bottom-color: #f9f9f9;
                color: #0066cc;
            }
        """)
        
        # Tab Tapa
        self.tabs.addTab(self.create_tapa_section(), "Tapa")
        
        # Tab Contratapa
        self.tabs.addTab(self.create_contratapa_section(), "Contratapa")
        
        main_layout.addWidget(self.tabs)
        
        # Botones Aceptar/Cancelar
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
        
        self.setLayout(main_layout)
    
    def create_tapa_section(self):
        """Crea la sección de tapa"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Fila superior (Configuración)
        row_top = QHBoxLayout()
        
        self.check_tapa = QCheckBox("Agregar Tapa")
        self.check_tapa.setChecked(self.tapa_config.get("agregar", True))
        row_top.addWidget(self.check_tapa)
        
        self.btn_select_tapa = QPushButton("Seleccionar PDF/Imagen")
        self.btn_select_tapa.clicked.connect(self.seleccionar_tapa)
        if self.tapa_config.get("archivo"):
            base_name = os.path.basename(self.tapa_config["archivo"])
            self.btn_select_tapa.setText(base_name)
        row_top.addWidget(self.btn_select_tapa)
        
        layout.addLayout(row_top)
        
        # Widget de Ajuste (Preview + Controles)
        self.tapa_widget = PDFAdjustmentWidget()
        layout.addWidget(self.tapa_widget)
        
        # Opciones extra
        row_blank = QHBoxLayout()
        self.check_tapa_blanco = QCheckBox("Agregar página/s en blanco después")
        self.check_tapa_blanco.setChecked(self.tapa_config.get("pagina_blanco_despues", True))
        self.check_tapa_blanco.toggled.connect(self.on_tapa_blanco_toggled)
        row_blank.addWidget(self.check_tapa_blanco)
        
        row_blank.addWidget(QLabel("Cantidad:"))
        self.spin_tapa_blancos = QSpinBox()
        self.spin_tapa_blancos.setRange(1, 99)
        self.spin_tapa_blancos.setValue(self.tapa_config.get("cantidad_blancos_despues", 1))
        self.spin_tapa_blancos.setEnabled(self.check_tapa_blanco.isChecked())
        row_blank.addWidget(self.spin_tapa_blancos)
        
        layout.addLayout(row_blank)
        
        return widget
    
    def create_contratapa_section(self):
        """Crea la sección de contratapa"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Fila superior
        row_top = QHBoxLayout()
        
        self.check_contratapa = QCheckBox("Agregar Contratapa")
        self.check_contratapa.setChecked(self.contratapa_config.get("agregar", True))
        row_top.addWidget(self.check_contratapa)
        
        self.btn_select_contratapa = QPushButton("Seleccionar PDF/Imagen")
        self.btn_select_contratapa.clicked.connect(self.seleccionar_contratapa)
        if self.contratapa_config.get("archivo"):
            base_name = os.path.basename(self.contratapa_config["archivo"])
            self.btn_select_contratapa.setText(base_name)
        row_top.addWidget(self.btn_select_contratapa)
        
        layout.addLayout(row_top)
        
        # Widget de Ajuste
        self.contratapa_widget = PDFAdjustmentWidget()
        layout.addWidget(self.contratapa_widget)
        
        # Opciones extra
        row_blank = QHBoxLayout()
        self.check_contratapa_blanco = QCheckBox("Agregar página/s en blanco antes")
        self.check_contratapa_blanco.setChecked(self.contratapa_config.get("pagina_blanco_antes", True))
        self.check_contratapa_blanco.toggled.connect(self.on_contratapa_blanco_toggled)
        row_blank.addWidget(self.check_contratapa_blanco)
        
        row_blank.addWidget(QLabel("Cantidad:"))
        self.spin_contratapa_blancos = QSpinBox()
        self.spin_contratapa_blancos.setRange(1, 99)
        self.spin_contratapa_blancos.setValue(self.contratapa_config.get("cantidad_blancos_antes", 1))
        self.spin_contratapa_blancos.setEnabled(self.check_contratapa_blanco.isChecked())
        row_blank.addWidget(self.spin_contratapa_blancos)
        
        layout.addLayout(row_blank)
        
        return widget
    
    def on_tapa_blanco_toggled(self, checked):
        """Habilita/deshabilita el spinbox de cantidad de blancos en tapa"""
        self.spin_tapa_blancos.setEnabled(checked)
    
    def on_contratapa_blanco_toggled(self, checked):
        """Habilita/deshabilita el spinbox de cantidad de blancos en contratapa"""
        self.spin_contratapa_blancos.setEnabled(checked)
    
    def seleccionar_tapa(self):
        """Selecciona el archivo de tapa"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Tapa", "",
            "PDF/Imágenes (*.pdf *.png *.jpg *.jpeg *.bmp)"
        )
        if archivo:
            self.tapa_config["archivo"] = archivo
            self.btn_select_tapa.setText(os.path.basename(archivo))
            self.actualizar_widgets()
    
    def seleccionar_contratapa(self):
        """Selecciona el archivo de contratapa"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Contratapa", "",
            "PDF/Imágenes (*.pdf *.png *.jpg *.jpeg *.bmp)"
        )
        if archivo:
            self.contratapa_config["archivo"] = archivo
            self.btn_select_contratapa.setText(os.path.basename(archivo))
            self.actualizar_widgets()
    
    def actualizar_widgets(self):
        """Carga las imágenes y las asigna a los widgets"""
        # Tapa
        file_tapa = self.tapa_config.get("archivo")
        if file_tapa and os.path.exists(file_tapa):
            pages = self.load_images(file_tapa)
            self.tapa_widget.set_pages(pages)
            if self.tapa_config.get("adjustment"):
                self.tapa_widget.set_config(self.tapa_config.get("adjustment"))
        
        # Contratapa
        file_contra = self.contratapa_config.get("archivo")
        if file_contra and os.path.exists(file_contra):
            pages = self.load_images(file_contra)
            self.contratapa_widget.set_pages(pages)
            if self.contratapa_config.get("adjustment"):
                self.contratapa_widget.set_config(self.contratapa_config.get("adjustment"))

    def load_images(self, archivo):
        """Carga imágenes desde archivo"""
        ext = os.path.splitext(archivo)[1].lower()
        if ext == ".pdf":
            try:
                pages = convert_from_path(archivo, dpi=72)
                return pages
            except Exception as e:
                logging.error(f"Error al cargar PDF: {e}")
                return []
        else:
            try:
                return [Image.open(archivo)]
            except Exception as e:
                logging.error(f"Error al cargar imagen: {e}")
                return []
    

    
    def accept(self):
        """Guarda la configuración y acepta"""
        self.tapa_config["agregar"] = self.check_tapa.isChecked()
        self.tapa_config["pagina_blanco_despues"] = self.check_tapa_blanco.isChecked()
        self.tapa_config["cantidad_blancos_despues"] = self.spin_tapa_blancos.value()
        # Guardar Página seleccionada en widget (index + 1)
        if hasattr(self, 'tapa_widget') and self.tapa_widget.pages:
            self.tapa_config["page_number"] = self.tapa_widget.current_page_index + 1
            self.tapa_config["adjustment"] = self.tapa_widget.get_config()
        
        self.contratapa_config["agregar"] = self.check_contratapa.isChecked()
        self.contratapa_config["pagina_blanco_antes"] = self.check_contratapa_blanco.isChecked()
        self.contratapa_config["cantidad_blancos_antes"] = self.spin_contratapa_blancos.value()
        # Guardar Página
        if hasattr(self, 'contratapa_widget') and self.contratapa_widget.pages:
            self.contratapa_config["page_number"] = self.contratapa_widget.current_page_index + 1
            self.contratapa_config["adjustment"] = self.contratapa_widget.get_config()
        
        # Mantener los módulos existentes sin modificar
        self.config["modules"] = self.modules
        self.config["tapa"] = self.tapa_config
        self.config["contratapa"] = self.contratapa_config
        
        self.result = self.config
        super().accept()
    
    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()