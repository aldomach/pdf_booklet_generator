"""
Visor básico de páginas en formato grid para diálogo de exclusión
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, 
    QLabel, QPushButton, QGridLayout, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPainter, QColor, QPen

from ui.widgets.custom_widgets import pil_a_pixmap


class PageThumbnail(QFrame):
    """Widget para mostrar una miniatura de página"""
    
    clicked = Signal(int)  # Emite el número de página
    
    def __init__(self, page_number, miniaturas, excluded=False, parent=None):
        super().__init__(parent)
        self.page_number = page_number
        self.miniaturas = miniaturas
        self.excluded = excluded
        
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFixedSize(120, 160)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Imagen
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setFixedSize(110, 140)
        
        layout.addWidget(self.image_label)
        
        # Número de página
        self.number_label = QLabel(f"Pág. {page_number}")
        self.number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_label.setStyleSheet("font-weight: bold; font-size: 10px;")
        layout.addWidget(self.number_label)
        
        self.setLayout(layout)
        self.update_style()
    
    def paintEvent(self, event):
        # Solo se dibuja lo que está a la vista: es el momento de pedir la imagen
        if self.image_label.pixmap().isNull():
            self.mostrar()
        super().paintEvent(event)
    
    def mostrar(self):
        """Muestra la miniatura si ya está lista; si no, la pide"""
        imagen = self.miniaturas.obtener(self.page_number)
        if imagen:
            miniatura = imagen.copy()
            miniatura.thumbnail((110, 140))
            self.image_label.setPixmap(pil_a_pixmap(miniatura))
    
    def set_excluded(self, excluded):
        """Marca/desmarca como excluida"""
        self.excluded = excluded
        self.update_style()
    
    def update_style(self):
        """Actualiza el estilo según estado"""
        if self.excluded:
            self.setStyleSheet("""
                PageThumbnail {
                    background-color: #ffcccc;
                    border: 2px solid #cc0000;
                }
            """)
            self.number_label.setStyleSheet(
                "font-weight: bold; font-size: 10px; color: #cc0000;"
            )
        else:
            self.setStyleSheet("""
                PageThumbnail {
                    background-color: white;
                    border: 1px solid #ccc;
                }
                PageThumbnail:hover {
                    border: 2px solid #0066cc;
                }
            """)
            self.number_label.setStyleSheet(
                "font-weight: bold; font-size: 10px; color: black;"
            )
    
    def mousePressEvent(self, event):
        """Maneja el clic en la miniatura"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.page_number)
        super().mousePressEvent(event)


class BasicViewer(QWidget):
    """Visor básico de páginas en grid"""
    
    page_exclusion_toggled = Signal(int, bool)  # page_number, excluded
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.miniaturas = None
        self.thumbnails = []
        self.excluded_pages = set()
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Área de scroll con grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(400)
        
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(10)
        self.grid_container.setLayout(self.grid_layout)
        
        scroll.setWidget(self.grid_container)
        layout.addWidget(scroll)
        
        self.setLayout(layout)
    
    def load_pages(self, total, miniaturas, excluded_pages=None):
        """
        Carga las páginas en el visor
        
        Args:
            total: Cantidad de páginas
            miniaturas: ColaVisible que las consigue a medida que se ven
            excluded_pages: Set de números de página excluidos
        """
        # Limpiar grid anterior
        for thumb in self.thumbnails:
            thumb.deleteLater()
        self.thumbnails.clear()
        
        if self.miniaturas:
            self.miniaturas.llego.disconnect(self.miniatura_llego)
        self.miniaturas = miniaturas
        miniaturas.llego.connect(self.miniatura_llego)
        self.excluded_pages = set(excluded_pages) if excluded_pages else set()
        
        # Crear miniaturas
        cols = 5  # 5 columnas
        for i in range(total):
            page_number = i + 1
            excluded = page_number in self.excluded_pages
            
            thumb = PageThumbnail(page_number, miniaturas, excluded)
            thumb.clicked.connect(self.on_thumbnail_clicked)
            
            row = i // cols
            col = i % cols
            self.grid_layout.addWidget(thumb, row, col)
            
            self.thumbnails.append(thumb)
    
    def miniatura_llego(self, page_number):
        self.thumbnails[page_number - 1].mostrar()
    
    def on_thumbnail_clicked(self, page_number):
        """Maneja el clic en una miniatura"""
        excluded = page_number in self.excluded_pages
        new_state = not excluded
        
        if new_state:
            self.excluded_pages.add(page_number)
        else:
            self.excluded_pages.discard(page_number)
        
        # Actualizar miniatura
        for thumb in self.thumbnails:
            if thumb.page_number == page_number:
                thumb.set_excluded(new_state)
                break
        
        self.page_exclusion_toggled.emit(page_number, new_state)
    
    def update_excluded_pages(self, excluded_pages):
        """Actualiza las páginas excluidas desde fuente externa"""
        self.excluded_pages = set(excluded_pages)
        
        for thumb in self.thumbnails:
            excluded = thumb.page_number in self.excluded_pages
            thumb.set_excluded(excluded)
    
    def get_excluded_pages(self):
        """Retorna el set de páginas excluidas"""
        return self.excluded_pages.copy()
