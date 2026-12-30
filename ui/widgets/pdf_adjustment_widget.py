"""
Vista de una página con sus ajustes, para "Ajustar PDF"
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGraphicsView, QGraphicsScene,
    QGraphicsPixmapItem, QFrame, QSpinBox, QGraphicsRectItem, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QPen, QPainterPath, QTransform
from core.image_transform_utils import tamano_pagina, ubicar_imagen
from core.simulation_utils import pagina_cargando
from .custom_widgets import ResetSlider, pil_a_pixmap
from .image_adjust_panel import ImageAdjustPanel


class ImagenMovible(QGraphicsPixmapItem):
    """Imagen que se arrastra con el mouse y avisa su nueva posición"""
    def __init__(self, pixmap, al_mover):
        super().__init__(pixmap)
        self.al_mover = al_mover
        self.setFlag(QGraphicsPixmapItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsPixmapItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
    
    def itemChange(self, change, value):
        if change == QGraphicsPixmapItem.GraphicsItemChange.ItemPositionHasChanged:
            self.al_mover(self.pos())
        return super().itemChange(change, value)


class PDFAdjustmentWidget(QWidget):
    """Ajusta las páginas del PDF (giro, espejo, escala y posición) con vista en tiempo real"""
    
    def __init__(self, fuente, current_config=None, parent=None):
        """
        Args:
            fuente: FuentePaginas del PDF abierto
        """
        super().__init__(parent)
        self.fuente = fuente
        fuente.llego.connect(self.pagina_llego)
        self.current_page_index = 0
        self.ubicando = False  # True mientras el programa (no el mouse) mueve la imagen
        
        self.init_ui(current_config)
        self.load_current_page()
    
    def init_ui(self, current_config):
        main_layout = QHBoxLayout(self)
        
        # --- VISTA PREVIA (IZQUIERDA/CENTRO) ---
        viewport_layout = QVBoxLayout()
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QColor("#404040"))
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        viewport_layout.addWidget(self.view)
        
        nota = QLabel(
            "Arrastrá la imagen para ubicarla. El marco rojo es el borde de la página: "
            "lo que queda afuera no se imprime."
        )
        nota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        viewport_layout.addWidget(nota)
        main_layout.addLayout(viewport_layout, stretch=1)
        
        # --- PANEL DERECHO (CONTROLES) ---
        panel_controls = QFrame()
        panel_controls.setFrameShape(QFrame.Shape.StyledPanel)
        panel_controls.setFixedWidth(380)
        layout_controls = QVBoxLayout(panel_controls)
        
        lbl_title = QLabel("Ajustes de Página")
        lbl_title.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout_controls.addWidget(lbl_title)
        
        self.panel = ImageAdjustPanel(current_config)
        self.panel.cambiado.connect(self.update_view_transform)
        self.panel.medidas = lambda: (
            self.image_item.pixmap().width(), self.image_item.pixmap().height(), *self.tamano_marco, False
        )
        layout_controls.addWidget(self.panel)
        layout_controls.addSpacing(20)
        
        layout_controls.addWidget(QLabel("Zoom Vista:"))
        self.slider_zoom_view = ResetSlider(Qt.Orientation.Horizontal, default_value=100)
        self.spin_zoom_view = QSpinBox()
        self.spin_zoom_view.setSingleStep(10)
        self.spin_zoom_view.setSuffix("%")
        for control in (self.slider_zoom_view, self.spin_zoom_view):
            control.setRange(10, 500)
            control.setValue(100)
            control.valueChanged.connect(self.apply_zoom)
            layout_controls.addWidget(control)
        
        btn_fit = QPushButton("Ajustar a Pantalla")
        btn_fit.clicked.connect(self.fit_view)
        layout_controls.addWidget(btn_fit)
        layout_controls.addSpacing(20)
        
        layout_controls.addWidget(QLabel("Navegación:"))
        nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton("<")
        self.btn_prev.setFixedSize(40, 30)
        self.btn_prev.clicked.connect(self.prev_page)
        nav_layout.addWidget(self.btn_prev)
        self.lbl_page = QLabel("1 / 1")
        self.lbl_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(self.lbl_page)
        self.btn_next = QPushButton(">")
        self.btn_next.setFixedSize(40, 30)
        self.btn_next.clicked.connect(self.next_page)
        nav_layout.addWidget(self.btn_next)
        layout_controls.addLayout(nav_layout)
        
        layout_controls.addStretch()
        main_layout.addWidget(panel_controls)
    
    def showEvent(self, event):
        super().showEvent(event)
        # Ajustar vista inicial cuando se muestra el diálogo
        QTimer.singleShot(50, self.fit_view)
    
    def apply_zoom(self, value):
        self._mostrar_zoom(value)
        self.view.resetTransform()
        self.view.scale(value / 100.0, value / 100.0)
    
    def fit_view(self):
        if hasattr(self, 'page_container'):
            self.view.fitInView(self.page_container, Qt.AspectRatioMode.KeepAspectRatio)
            self._mostrar_zoom(int(self.view.transform().m11() * 100))
    
    def _mostrar_zoom(self, value):
        for control in (self.slider_zoom_view, self.spin_zoom_view):
            control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(False)
    
    def load_current_page(self):
        original = self.fuente.original(self.current_page_index + 1)
        pixmap = pil_a_pixmap(original or pagina_cargando(self.fuente.proporcion))
        self.scene.clear()
        
        # Página real, centrada en 0,0
        w, h = tamano_pagina(pixmap.width(), pixmap.height(), self.fuente.proporcion)
        self.tamano_marco = (w, h)
        pagina = QRectF(-w/2, -h/2, w, h)
        
        self.page_container = QGraphicsRectItem(pagina)
        self.page_container.setBrush(QColor("white"))
        self.page_container.setPen(QPen(Qt.PenStyle.NoPen))
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150))
        shadow.setOffset(0, 0)
        self.page_container.setGraphicsEffect(shadow)
        self.scene.addItem(self.page_container)
        
        # Imagen: es lo único que se mueve con los ajustes
        self.image_item = ImagenMovible(pixmap, self.on_imagen_arrastrada)
        self.image_item.setOffset(-pixmap.width()/2, -pixmap.height()/2)
        self.image_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.scene.addItem(self.image_item)
        
        # Oscurecer lo que sobresale de la página
        afuera = QPainterPath()
        afuera.addRect(QRectF(-w*10, -h*10, w*20, h*20))
        afuera.addRect(pagina)
        self.scene.addPath(afuera, QPen(Qt.PenStyle.NoPen), QColor(64, 64, 64, 190))
        
        pen_marco = QPen(Qt.GlobalColor.red, 2, Qt.PenStyle.DashLine)
        pen_marco.setCosmetic(True)  # Mismo grosor con cualquier zoom
        self.scene.addRect(pagina, pen_marco)
        
        self.view.setSceneRect(QRectF(-w, -h, w*2, h*2))
        self.update_view_transform()
        
        self.lbl_page.setText(f"Página {self.current_page_index + 1} de {self.fuente.total}")
        self.btn_prev.setEnabled(self.current_page_index > 0)
        self.btn_next.setEnabled(self.current_page_index < self.fuente.total - 1)
    
    def update_view_transform(self):
        """Ubica la imagen en la página con la misma cuenta que apply_image_adjustments"""
        if not hasattr(self, 'image_item'):
            return
        
        config = self.panel.config
        pixmap = self.image_item.pixmap()
        escala, dx, dy = ubicar_imagen(pixmap.width(), pixmap.height(), *self.tamano_marco, config)
        
        # Qt aplica primero la escala (con los espejos) y después el giro
        trans = QTransform()
        trans.rotate(config['rotation'])
        trans.scale(-escala if config['flip_h'] else escala, -escala if config['flip_v'] else escala)
        self.image_item.setTransform(trans)
        
        self.ubicando = True
        self.image_item.setPos(dx, dy)
        self.ubicando = False
    
    def on_imagen_arrastrada(self, pos):
        """Pasa al panel la posición elegida con el mouse"""
        if not self.ubicando:
            self.panel.mover(pos.x() / self.tamano_marco[0] * 100, pos.y() / self.tamano_marco[1] * 100)
    
    def pagina_llego(self, numero):
        if numero == self.current_page_index + 1:
            self.load_current_page()
            self.fit_view()
    
    def prev_page(self):
        if self.current_page_index > 0:
            self.current_page_index -= 1
            self.load_current_page()
    
    def next_page(self):
        if self.current_page_index < self.fuente.total - 1:
            self.current_page_index += 1
            self.load_current_page()
    
    def get_config(self):
        return self.panel.config
