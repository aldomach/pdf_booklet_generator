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
from core.cover_templates import PLANTILLAS, completar_datos, generar_tapa, generar_contratapa
from ui.widgets.pdf_adjustment_widget import PDFAdjustmentWidget
from ui.dialogs.cover_generator_dialog import CoverGeneratorDialog





class BlankInsertionDialog(QDialog):
    """Diálogo para configurar la inserción de tapa y contratapa"""
    
    def __init__(self, current_config=None, parent=None, formato="A5"):
        super().__init__(parent)
        self.formato = formato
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
        
        self.btn_plantilla = QPushButton("Crear con plantilla...")
        self.btn_plantilla.clicked.connect(self.crear_con_plantilla)
        main_layout.addWidget(self.btn_plantilla, alignment=Qt.AlignmentFlag.AlignLeft)
        
        # Tabs para Tapa y Contratapa
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid palette(mid);
                background-color: palette(base);
                border-radius: 4px;
            }
            QTabBar::tab {
                padding: 10px 30px;
                font-size: 13px;
                font-weight: bold;
                background-color: palette(window);
                color: palette(window-text);
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: palette(base);
                border: 1px solid palette(mid);
                border-bottom: 2px solid palette(highlight);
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
            self.tapa_config.pop("plantilla", None)
            self.btn_select_tapa.setText(os.path.basename(archivo))
            self.tapa_widget.set_pages(self.load_images(archivo))
    
    def seleccionar_contratapa(self):
        """Selecciona el archivo de contratapa"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Contratapa", "",
            "PDF/Imágenes (*.pdf *.png *.jpg *.jpeg *.bmp)"
        )
        if archivo:
            self.contratapa_config["archivo"] = archivo
            self.contratapa_config.pop("plantilla", None)
            self.btn_select_contratapa.setText(os.path.basename(archivo))
            # Por defecto, la última página del PDF
            pages = self.load_images(archivo)
            self.contratapa_widget.set_pages(pages, len(pages) - 1)
    
    def crear_con_plantilla(self):
        """Abre el generador y usa el resultado como tapa y/o contratapa"""
        en_tapa = self.tapa_config.get("plantilla")
        en_contratapa = self.contratapa_config.get("plantilla")
        datos = en_tapa or en_contratapa
        dlg = CoverGeneratorDialog(
            copy.deepcopy(datos), self.formato,
            usar_tapa=bool(en_tapa) or not datos,
            usar_contratapa=bool(en_contratapa) or not datos,
            parent=self
        )
        if not dlg.exec():
            return
        
        for usar, cara, config, widget, check in (
            (dlg.result["tapa"], "tapa", self.tapa_config, self.tapa_widget, self.check_tapa),
            (dlg.result["contratapa"], "contratapa", self.contratapa_config,
             self.contratapa_widget, self.check_contratapa)
        ):
            if usar:
                config["plantilla"] = copy.deepcopy(dlg.result["datos"])
                config["archivo"] = None
                config["adjustment"] = {}
                widget.set_config(None)
                check.setChecked(True)
                self.actualizar_cara(cara)
            elif config.pop("plantilla", None):
                self.actualizar_cara(cara)
    
    def actualizar_widgets(self):
        """Restaura en los widgets el contenido, la página y los ajustes guardados"""
        self.actualizar_cara("tapa")
        self.actualizar_cara("contratapa")
    
    def actualizar_cara(self, cara):
        """Restaura una cara ("tapa" o "contratapa") desde su configuración"""
        if cara == "tapa":
            config, widget, boton = self.tapa_config, self.tapa_widget, self.btn_select_tapa
            generar = generar_tapa
        else:
            config, widget, boton = self.contratapa_config, self.contratapa_widget, self.btn_select_contratapa
            generar = generar_contratapa
        
        archivo = config.get("archivo")
        if config.get("plantilla"):
            nombre = PLANTILLAS[completar_datos(config["plantilla"])["plantilla"]]["nombre"]
            boton.setText(f"Plantilla: {nombre}")
            widget.set_pages([generar(config["plantilla"])])
        elif not archivo:
            boton.setText("Seleccionar PDF/Imagen")
            widget.set_pages([])
        elif os.path.exists(archivo):
            widget.set_pages(self.load_images(archivo), config.get("page_number", 1) - 1)
        
        if config.get("adjustment"):
            widget.set_config(config["adjustment"])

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