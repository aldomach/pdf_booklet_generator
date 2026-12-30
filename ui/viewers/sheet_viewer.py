from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QGridLayout, QLabel, 
    QCheckBox, QHBoxLayout, QFrame, QRadioButton, QButtonGroup,
    QSpinBox, QGroupBox, QPushButton, QSlider
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QImage, QResizeEvent
from PIL import Image
from core.pdf_utils import COLORES_LINEAS
from ui.widgets.custom_widgets import ResetSlider

class SheetViewer(QWidget):
    """
    Visor de Hojas (Imposición)
    Muestra las hojas A4 tal como se imprimirán (Anverso/Reverso).
    Permite simular el contenido con números grandes.
    """
    simulation_toggled = Signal(bool) # True=Simulated, False=Real
    page_count_changed = Signal(int)
    update_requested = Signal()
    opciones_cambiadas = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.zoom_level = 0.5 # Default zoom (scaling factor)
        self.sheet_images = [] # Store images
        self.init_ui()
        
        
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Barra de herramientas con opciones de visualización
        controls_layout = QHBoxLayout()
        
        # Grupo de Modo de Vista
        grp_mode = QGroupBox("Modo de Vista")
        mode_layout = QHBoxLayout()
        mode_layout.setContentsMargins(5, 5, 5, 5)
        
        self.rad_simulation = QRadioButton("Simulación (Esquemática)")
        self.rad_simulation.setChecked(True) # Default
        self.rad_simulation.toggled.connect(self.on_mode_changed)
        
        self.rad_real = QRadioButton("Contenido Real")
        self.rad_real.setEnabled(False) # Disabled by default (no file)
        self.rad_real.toggled.connect(self.on_mode_changed)
        
        self.mode_group = QButtonGroup()
        self.mode_group.addButton(self.rad_simulation)
        self.mode_group.addButton(self.rad_real)
        
        mode_layout.addWidget(self.rad_simulation)
        mode_layout.addWidget(self.rad_real)
        grp_mode.setLayout(mode_layout)
        
        controls_layout.addWidget(grp_mode)
        
        # Grupo de Cantidad de Páginas
        grp_pages = QGroupBox("Configuración")
        pages_layout = QHBoxLayout()
        pages_layout.setContentsMargins(5, 5, 5, 5)
        
        pages_layout.addWidget(QLabel("Páginas:"))
        self.spin_pages = QSpinBox()
        self.spin_pages.setRange(1, 1000)
        self.spin_pages.setValue(32)
        self.spin_pages.valueChanged.connect(self.on_page_count_changed)
        pages_layout.addWidget(self.spin_pages)
        
        grp_pages.setLayout(pages_layout)
        
        controls_layout.addWidget(grp_pages)
        
        # Botón Actualizar
        self.btn_update = QPushButton("Actualizar Vista")
        self.btn_update.clicked.connect(self.on_update_clicked)
        columna_actualizar = QVBoxLayout()
        columna_actualizar.addWidget(self.btn_update)
        # Mismos colores que las líneas de la vista
        leyenda = QLabel(
            f"<span style='color: {COLORES_LINEAS['corte']};'>┅ Corte</span>&nbsp;&nbsp;"
            f"<span style='color: {COLORES_LINEAS['doblez']};'>┅ Doblez</span>"
        )
        leyenda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        columna_actualizar.addWidget(leyenda)
        controls_layout.addLayout(columna_actualizar)
        
        # Zoom Controls
        controls_layout.addSpacing(20)
        controls_layout.addWidget(QLabel("Zoom:"))
        self.slider_zoom = ResetSlider(Qt.Orientation.Horizontal, default_value=50)
        self.slider_zoom.setRange(20, 200) # 20% to 200%
        self.slider_zoom.setValue(50) # Default 50%
        self.slider_zoom.setFixedWidth(150)
        self.slider_zoom.valueChanged.connect(self.on_zoom_changed)
        controls_layout.addWidget(self.slider_zoom)
        
        self.lbl_zoom_val = QLabel("50%")
        controls_layout.addWidget(self.lbl_zoom_val)
        
        controls_layout.addStretch()
        
        layout.addLayout(controls_layout)
        
        # Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        
        self.content_widget = QWidget()
        self.grid_layout = QGridLayout(self.content_widget)
        self.grid_layout.setSpacing(20)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.scroll_area.setWidget(self.content_widget)
        layout.addWidget(self.scroll_area)
        
        self.setLayout(layout)
    def on_zoom_changed(self, value):
        self.zoom_level = value / 100.0
        self.lbl_zoom_val.setText(f"{value}%")
        # Update all items
        for i in range(self.grid_layout.count()):
            item = self.grid_layout.itemAt(i)
            if item and item.widget():
                if isinstance(item.widget(), SheetItemWidget):
                    item.widget().set_zoom(self.zoom_level)

    def on_mode_changed(self):
        # No regenera la vista (es lento), solo avisa que quedó vieja
        self.opciones_cambiadas.emit()

    def on_page_count_changed(self, value):
        # No regenera la vista (es lento), solo avisa que quedó vieja
        self.opciones_cambiadas.emit()
        
    def set_file_status(self, has_file, page_count=0):
        """
        Actualiza el estado de los controles según si hay un archivo cargado.
        """
        if has_file:
            self.rad_real.setEnabled(True)
            self.spin_pages.setValue(page_count)
            self.spin_pages.setEnabled(False) # Deshabilitar manual, usar del archivo
        else:
            self.rad_real.setEnabled(False)
            self.rad_simulation.setChecked(True)
            self.spin_pages.setEnabled(True) # Habilitar manual
            
    def set_desactualizada(self, desactualizada):
        """Resalta el botón cuando hay cambios que la vista todavía no muestra"""
        self.btn_update.setStyleSheet(
            "background-color: #fd7e14; color: black; font-weight: bold; padding: 5px 10px;"
            if desactualizada else ""
        )
        self.btn_update.setToolTip(
            "Hay cambios que la vista todavía no muestra" if desactualizada else "La vista está al día"
        )
    
    def get_manual_page_count(self):
        return self.spin_pages.value()
        
    def is_simulation_active(self):
        return self.rad_simulation.isChecked()
        
    def load_sheets(self, sheet_images):
        """
        Carga las imágenes de las hojas (imposición).
        sheet_images: Lista de imágenes PIL [Sheet1_Front, Sheet1_Back, Sheet2_Front, ...]
        """
        self.clean_layout()
        self.sheet_images = sheet_images
        
        if not sheet_images:
            return

        # Display in grid: 2 Columns (Front, Back)
        # Use full available width for columns
        
        row = 0
        for i in range(0, len(sheet_images), 2):
            # Front
            if i < len(sheet_images):
                img_front = sheet_images[i]
                self.add_sheet_widget(img_front, f"Hoja {row+1} - Anverso", row, 0)
            
            # Back
            if i+1 < len(sheet_images):
                img_back = sheet_images[i+1]
                self.add_sheet_widget(img_back, f"Hoja {row+1} - Reverso", row, 1)
                
            row += 1
            
    def on_update_clicked(self):
        self.update_requested.emit()
            
    def add_sheet_widget(self, pil_image, title, row, col):
        container = SheetItemWidget(pil_image, title, self.zoom_level)
        self.grid_layout.addWidget(container, row, col)
        
    def clean_layout(self):
        # Remove all widgets
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

class SheetItemWidget(QWidget):
    """Widget wrapper para mostrar imagen centrada y controlada por zoom"""
    def __init__(self, pil_image, title, zoom=0.5):
        super().__init__()
        self.pil_image = pil_image
        self.title = title
        self.zoom = zoom
        self.pixmap = None
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        # Centrar contenido verticalmente si sobra espacio
        self.layout.setAlignment(Qt.AlignmentFlag.AlignCenter) 
        
        # Label Title
        self.lbl_title = QLabel(title)
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_title.setStyleSheet("font-weight: bold;")
        self.layout.addWidget(self.lbl_title)
        
        # Image Label
        self.lbl_img = QLabel()
        self.lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Permite que el label se encoja si es necesario
        self.lbl_img.setMinimumSize(10, 10) 
        # Background para distinguir el area
        self.lbl_img.setStyleSheet("background-color: #f0f0f0; border: 1px solid #ccc;")
        
        self.layout.addWidget(self.lbl_img)
        
        # Convertir inicial
        self.pixmap = self.pil2pixmap(self.pil_image)
        
    def set_zoom(self, zoom):
        self.zoom = zoom
        self.update_image()
        
    def resizeEvent(self, event):
        self.update_image()
        super().resizeEvent(event)
        
    def showEvent(self, event):
        self.update_image()
        super().showEvent(event)
        
    def update_image(self):
        if not self.pixmap:
            return
            
        # Calcular ancho disponible en el widget contenedor
        available_w = self.width() - 20 
        if available_w <= 0: return
        
        # Ancho base (100% zoom)
        # Usamos un ancho base de referencia de la hoja real escalada a pantalla logica (ej. 595pt ~ 600px)
        # O usamos el ancho de la imagen original si es razonable.
        base_w = 600 # Ancho base "ideal" para visualización al 100%
        
        target_w = int(base_w * self.zoom)
        
        # Si el ancho calculado es mayor al disponible, restringirlo (responsive down)
        # Pero si es menor, mantenerlo chico (no estirar a full width)
        final_w = min(target_w, available_w)
        
        # Escalar pixmap manteniendo aspecto
        scaled = self.pixmap.scaledToWidth(final_w, Qt.TransformationMode.SmoothTransformation)
        self.lbl_img.setPixmap(scaled)
        
        # Fijar tamaño fijo en el label para que centre correctamente
        self.lbl_img.setFixedSize(scaled.size())


    def pil2pixmap(self, im):
        im = im.convert("RGBA")
        data = im.tobytes("raw", "RGBA")
        qim = QImage(data, im.width, im.height, QImage.Format.Format_RGBA8888)
        return QPixmap.fromImage(qim)
