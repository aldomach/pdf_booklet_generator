"""
Widget para la sección de vista previa avanzada en UI principal
ACTUALIZADO: Con scroll y muestra booklet final
"""
from PySide6.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout, 
    QScrollArea, QWidget, QSizePolicy,
    QTabWidget, QLabel, QComboBox
)
from PySide6.QtCore import Qt, Signal
import sys
import os

# Agregar el path del módulo viewers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from ui.viewers import AdvancedViewer
from ui.viewers.sheet_viewer import SheetViewer
from ui.widgets.custom_widgets import BotonFlotante, resaltar_pestanas
from ui.widgets.task_panel import TaskPanel
from core.booklet_builder import CALIDADES


class PreviewSection(QGroupBox):
    """Sección de vista previa avanzada con formato libro - CON SCROLL"""
    
    # Señales
    page_exclusion_requested = Signal(int)  # page_number
    sheet_preview_requested = Signal(bool) # True=Simulated, False=Real
    page_count_changed = Signal(int)
    calidad_changed = Signal(str)
    # Desde los íconos que aparecen en el modo lectura
    volver_pedido = Signal()
    pantalla_pedida = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Vista Previa del Booklet Final", parent)
        self.current_pages_cache = [] 
        self.init_ui()
        
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # Tabs
        self.tabs = QTabWidget()
        resaltar_pestanas(self.tabs)
        
        # Calidad de las vistas, en la esquina de las pestañas
        esquina = QWidget()
        self.fila_esquina = fila = QHBoxLayout(esquina)
        fila.setContentsMargins(0, 0, 0, 2)
        fila.addWidget(QLabel("Calidad de vista:"))
        self.combo_calidad = QComboBox()
        for clave, calidad in CALIDADES.items():
            self.combo_calidad.addItem(calidad.nombre, clave)
        self.combo_calidad.setToolTip(
            "Rápida carga mucho antes y usa menos memoria, pero se ve borroso.\n"
            "El PDF final siempre sale en calidad completa."
        )
        self.combo_calidad.currentIndexChanged.connect(
            lambda: self.calidad_changed.emit(self.combo_calidad.currentData())
        )
        self.combo_calidad.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Las flechas son para pasar las hojas
        fila.addWidget(self.combo_calidad)
        self.tabs.setCornerWidget(esquina)
        
        # TAB 1: VISOR ACTUAL (AdvancedViewer)
        self.tab_booklet = QWidget()
        layout_booklet = QVBoxLayout(self.tab_booklet)
        layout_booklet.setContentsMargins(0, 0, 0, 0)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        viewer_container = QWidget()
        viewer_layout = QVBoxLayout()
        viewer_layout.setContentsMargins(5, 5, 5, 5)
        viewer_layout.setSpacing(5)
        
        self.viewer = AdvancedViewer()
        self.viewer.page_exclusion_requested.connect(self.on_exclusion_from_viewer)
        viewer_layout.addWidget(self.viewer)
        
        viewer_container.setLayout(viewer_layout)
        scroll_area.setWidget(viewer_container)
        
        layout_booklet.addWidget(scroll_area)
        
        self.tabs.addTab(self.tab_booklet, "Páginas del Libro")
        
        # TAB 2: VISOR DE HOJAS (SheetViewer)
        self.sheet_viewer = SheetViewer()
        self.sheet_viewer.simulation_toggled.connect(self.on_simulation_toggled)
        self.sheet_viewer.page_count_changed.connect(self.page_count_changed.emit)
        self.sheet_viewer.update_requested.connect(self.on_sheet_update_requested)
        self.tabs.addTab(self.sheet_viewer, "Vista de Impresión (Hojas)")
        
        # Íconos sobre las dos vistas: uno para entrar al modo lectura, y otros dos cuando ya se está ahí
        self.botones_leer, self.botones_volver, self.botones_pantalla = [self.viewer.btn_leer], [], []
        for area in (self.viewer.scroll_area, self.sheet_viewer.scroll_area):
            for botones, dibujo, ayuda, lugar, senal in (
                (self.botones_leer, BotonFlotante.AGRANDAR, "Modo lectura (F11)", 0, self.viewer.lectura_pedida),
                (self.botones_volver, BotonFlotante.VOLVER, "Volver a la ventana principal", 1, self.volver_pedido),
                (self.botones_pantalla, BotonFlotante.AGRANDAR, "", 0, self.pantalla_pedida)
            ):
                boton = BotonFlotante(area, dibujo, ayuda, lugar)
                boton.clicked.connect(lambda _, s=senal: s.emit())
                botones.append(boton)
        self.mostrar_iconos(False)
        
        self.tabs.currentChanged.connect(self.on_tab_changed)
        
        layout.addWidget(self.tabs)
        
        self.trabajos = TaskPanel()
        layout.addWidget(self.trabajos)
        
        self.setLayout(layout)
        self.habilitada = True
        self.ancho_barras = self.minimumSizeHint().width() + 20  # Con los botones en un solo renglón
    
    def set_ancho(self, ancho):
        """Acomoda las barras de botones al ancho que va a tener la vista previa"""
        for visor in (self.viewer, self.sheet_viewer):
            visor.set_angosta(ancho < self.ancho_barras)
    
    # Modo lectura
    def mostrar_iconos(self, leyendo):
        for boton in self.botones_leer:
            boton.setVisible(not leyendo)
        for boton in (*self.botones_volver, *self.botones_pantalla):
            boton.setVisible(leyendo)
    
    def set_pantalla_completa(self, completa):
        """Cambia el ícono: entrar o salir de la pantalla completa"""
        for boton in self.botones_pantalla:
            if completa:
                boton.mostrar_como(BotonFlotante.ACHICAR, "Salir de pantalla completa (F11)")
            else:
                boton.mostrar_como(BotonFlotante.AGRANDAR, "Pantalla completa (F11)")
    
    def prestar(self, layout, boton):
        """Pasa las pestañas y el avance a otra ventana, con un botón más en la esquina"""
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.trabajos)
        self.mostrar_iconos(True)
        self.fila_esquina.addWidget(boton)
        self.tabs.show()
        self.viewer.lienzo.setFocus()
    
    def recuperar(self, boton):
        """Vuelve a poner todo en su lugar"""
        self.fila_esquina.removeWidget(boton)
        boton.setParent(None)
        self.layout().addWidget(self.tabs)
        self.layout().addWidget(self.trabajos)
        self.mostrar_iconos(False)
        self.set_preview_enabled(self.habilitada)

    def set_calidad(self, clave):
        """Muestra una calidad sin emitir la señal"""
        self.combo_calidad.blockSignals(True)
        self.combo_calidad.setCurrentIndex(self.combo_calidad.findData(clave))
        self.combo_calidad.blockSignals(False)
    
    def set_preview_enabled(self, enabled):
        """Habilita o deshabilita la vista previa"""
        self.habilitada = enabled
        self.tabs.setVisible(enabled)
    
    def on_exclusion_from_viewer(self, page_number):
        """Maneja la solicitud de exclusión desde el visor"""
        self.page_exclusion_requested.emit(page_number)
        
    def on_simulation_toggled(self, checked):
        # NOT triggering automatic update to avoid performance issues
        # User must click "Actualizar Vista"
        pass
        
    def on_sheet_update_requested(self):
        """User clicked Update View button"""
        is_simulated = self.sheet_viewer.is_simulation_active()
        self.sheet_preview_requested.emit(is_simulated)
    
    def on_tab_changed(self, index):
        # NOT triggering automatic update to avoid performance issues
        # User must click "Actualizar Vista"
        pass
            
    def load_pages(self, pages, excluded_pages=None):
        """
        Carga las páginas en el visor de booklet (Tab 1)
        """
        self.current_pages_cache = pages
        self.viewer.load_pages(pages, excluded_pages)
        
    def update_excluded_pages(self, excluded_pages):
        """Actualiza las páginas excluidas"""
        self.viewer.update_excluded_pages(excluded_pages)
