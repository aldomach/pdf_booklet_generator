"""
Visor básico de páginas en formato grid para diálogo de exclusión
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, 
    QLabel, QPushButton, QGridLayout, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen
from PIL import Image
import io


class PageThumbnail(QFrame):
    """Widget para mostrar una miniatura de página"""
    
    clicked = Signal(int)  # Emite el número de página
    
    def __init__(self, page_number, pil_image, excluded=False, parent=None):
        super().__init__(parent)
        self.page_number = page_number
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
        
        # Convertir PIL a QPixmap
        if pil_image:
            pixmap = self._pil_to_pixmap(pil_image)
            scaled = pixmap.scaled(110, 140, Qt.AspectRatioMode.KeepAspectRatio, 
                                  Qt.TransformationMode.SmoothTransformation)
            self.image_label.setPixmap(scaled)
        
        layout.addWidget(self.image_label)
        
        # Número de página
        self.number_label = QLabel(f"Pág. {page_number}")
        self.number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_label.setStyleSheet("font-weight: bold; font-size: 10px;")
        layout.addWidget(self.number_label)
        
        self.setLayout(layout)
        self.update_style()
    
    def _pil_to_pixmap(self, pil_image):
        """Convierte imagen PIL a QPixmap"""
        buffer = io.BytesIO()
        pil_image.save(buffer, format='PNG')
        buffer.seek(0)
        pixmap = QPixmap()
        pixmap.loadFromData(buffer.read())
        return pixmap
    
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
        self.pages = []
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
    
    def load_pages(self, pages, excluded_pages=None):
        """
        Carga las páginas en el visor
        
        Args:
            pages: Lista de imágenes PIL
            excluded_pages: Set de números de página excluidos
        """
        # Limpiar grid anterior
        for thumb in self.thumbnails:
            thumb.deleteLater()
        self.thumbnails.clear()
        
        self.pages = pages
        self.excluded_pages = set(excluded_pages) if excluded_pages else set()
        
        # Crear miniaturas
        cols = 5  # 5 columnas
        for i, page in enumerate(pages):
            page_number = i + 1
            excluded = page_number in self.excluded_pages
            
            thumb = PageThumbnail(page_number, page, excluded)
            thumb.clicked.connect(self.on_thumbnail_clicked)
            
            row = i // cols
            col = i % cols
            self.grid_layout.addWidget(thumb, row, col)
            
            self.thumbnails.append(thumb)
    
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
