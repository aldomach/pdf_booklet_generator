from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QSlider, QCheckBox, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QFrame, QSpinBox, QGraphicsRectItem, QGraphicsDropShadowEffect,
    QDoubleSpinBox
)
from PySide6.QtCore import Qt, Signal, QRectF, QTimer
from PySide6.QtGui import QImage, QPixmap, QTransform, QIcon, QAction, QColor, QPen
from PIL import Image
from .custom_widgets import ResetSlider


class PDFAdjustmentWidget(QWidget):
    """
    Diálogo para ajustar las páginas del PDF (Rotación, Espejo, Escala).
    Proporciona vista previa en tiempo real.
    """
    def __init__(self, pages=None, current_config=None, parent=None):
        super().__init__(parent)
        
        # Datos
        self.pages = pages if pages else []
        self.current_page_index = 0
        
        # Configuración inicial
        if current_config:
            self.config = current_config.copy()
        else:
            self.config = {
                'rotation': 0,
                'flip_h': False,
                'flip_v': False,
                'scale': 1.0
            }
            
        self.init_ui()
        self.load_current_page()
        
    def init_ui(self):
        main_layout = QHBoxLayout()
        
        # --- VISTA PREVIA (IZQUIERDA/CENTRO) ---
        viewport_layout = QVBoxLayout()
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QColor("#404040")) # Dark Gray Background
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        viewport_layout.addWidget(self.view)
        
        main_layout.addLayout(viewport_layout, stretch=1)
        
        # --- PANEL DERECHO (CONTROLES) ---
        panel_controls = QFrame()
        panel_controls.setFrameShape(QFrame.Shape.StyledPanel)
        panel_controls.setFixedWidth(300)
        layout_controls = QVBoxLayout(panel_controls)
        
        # Titulo
        lbl_title = QLabel("Ajustes de Página")
        lbl_title.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout_controls.addWidget(lbl_title)
        layout_controls.addSpacing(15)
        
        # 1. Rotación
        layout_controls.addWidget(QLabel("Rotación:"))
        self.slider_rotation = ResetSlider(Qt.Orientation.Horizontal, default_value=0)
        self.slider_rotation.setRange(-180, 180) 
        self.slider_rotation.setValue(0)
        self.slider_rotation.valueChanged.connect(self.on_rotation_slider_changed)
        layout_controls.addWidget(self.slider_rotation)
        
        self.spin_rotation = QDoubleSpinBox()
        self.spin_rotation.setRange(-180.0, 180.0)
        self.spin_rotation.setSingleStep(1.0)
        self.spin_rotation.setDecimals(1)
        self.spin_rotation.setSuffix("°")
        self.spin_rotation.setValue(0.0)
        self.spin_rotation.valueChanged.connect(self.on_rotation_spin_changed)
        layout_controls.addWidget(self.spin_rotation)
        layout_controls.addSpacing(10)
        
        # 2. Espejo
        layout_controls.addWidget(QLabel("Espejo:"))
        flip_layout = QHBoxLayout()
        self.check_flip_h = QCheckBox("Horizontal")
        self.check_flip_h.toggled.connect(self.on_transform_changed)
        flip_layout.addWidget(self.check_flip_h)
        
        self.check_flip_v = QCheckBox("Vertical")
        self.check_flip_v.toggled.connect(self.on_transform_changed)
        flip_layout.addWidget(self.check_flip_v)
        layout_controls.addLayout(flip_layout)
        layout_controls.addSpacing(10)
        
        # 3. Escala
        layout_controls.addWidget(QLabel("Escala:"))
        self.slider_scale = ResetSlider(Qt.Orientation.Horizontal, default_value=100)
        self.slider_scale.setRange(10, 500)
        self.slider_scale.setValue(100)
        self.slider_scale.valueChanged.connect(self.on_scale_slider_changed)
        layout_controls.addWidget(self.slider_scale)
        
        self.spin_scale = QDoubleSpinBox()
        self.spin_scale.setRange(0.10, 5.00)
        self.spin_scale.setSingleStep(0.10)
        self.spin_scale.setDecimals(2)
        self.spin_scale.setSuffix("x")
        self.spin_scale.setValue(1.00)
        self.spin_scale.valueChanged.connect(self.on_scale_spin_changed)
        layout_controls.addWidget(self.spin_scale)
        layout_controls.addSpacing(15)
        
        # 4. Restablecer
        btn_reset = QPushButton("Restablecer")
        btn_reset.clicked.connect(self.reset_controls)
        layout_controls.addWidget(btn_reset)
        
        # DIVIDER
        layout_controls.addSpacing(15)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout_controls.addWidget(line)
        layout_controls.addSpacing(15)
        
        # 5. Zoom Vista
        layout_controls.addWidget(QLabel("Zoom Vista:"))
        self.slider_zoom_view = ResetSlider(Qt.Orientation.Horizontal, default_value=100)
        self.slider_zoom_view.setRange(10, 500)
        self.slider_zoom_view.setValue(100)
        self.slider_zoom_view.valueChanged.connect(self.on_zoom_slider_changed)
        layout_controls.addWidget(self.slider_zoom_view)
        
        self.spin_zoom_view = QSpinBox()
        self.spin_zoom_view.setRange(10, 500)
        self.spin_zoom_view.setSingleStep(10)
        self.spin_zoom_view.setSuffix("%")
        self.spin_zoom_view.setValue(100)
        self.spin_zoom_view.valueChanged.connect(self.on_zoom_spin_changed)
        layout_controls.addWidget(self.spin_zoom_view)
        
        btn_fit = QPushButton("Ajustar a Pantalla")
        btn_fit.clicked.connect(self.fit_view)
        layout_controls.addWidget(btn_fit)
        
        layout_controls.addSpacing(20)
        
        # 6. Navegación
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
        
        self.setLayout(main_layout)
        
        # Inicializar controles con config
        self.update_controls_from_config()

    def showEvent(self, event):
        super().showEvent(event)
        # Ajustar vista inicial cuando se muestra el diálogo
        QTimer.singleShot(50, self.fit_view)

    def on_zoom_slider_changed(self, value):
        self.spin_zoom_view.blockSignals(True)
        self.spin_zoom_view.setValue(value)
        self.spin_zoom_view.blockSignals(False)
        self.apply_zoom(value)

    def on_zoom_spin_changed(self, value):
        self.slider_zoom_view.blockSignals(True)
        self.slider_zoom_view.setValue(value)
        self.slider_zoom_view.blockSignals(False)
        self.apply_zoom(value)

    def apply_zoom(self, value):
        factor = value / 100.0
        self.view.resetTransform()
        self.view.scale(factor, factor)

    def fit_view(self):
        if hasattr(self, 'page_container'):
            self.view.fitInView(self.page_container, Qt.AspectRatioMode.KeepAspectRatio)
            # Sincronizar slider
            current_scale = self.view.transform().m11()
            val = int(current_scale * 100)
            
            self.spin_zoom_view.blockSignals(True)
            self.slider_zoom_view.blockSignals(True)
            
            self.spin_zoom_view.setValue(val)
            self.slider_zoom_view.setValue(val)
            
            self.spin_zoom_view.blockSignals(False)
            self.slider_zoom_view.blockSignals(False)

    def update_controls_from_config(self):
        # Rotation
        self.spin_rotation.blockSignals(True)
        self.slider_rotation.blockSignals(True)
        
        val = self.config.get('rotation', 0)
        self.spin_rotation.setValue(val)
        self.slider_rotation.setValue(int(val))
        
        self.spin_rotation.blockSignals(False)
        self.slider_rotation.blockSignals(False)
        
        # Flip
        # Leer ambos antes: el primer setChecked emite toggled y pisa la configuración
        flip_h, flip_v = self.config['flip_h'], self.config['flip_v']
        self.check_flip_h.setChecked(flip_h)
        self.check_flip_v.setChecked(flip_v)
        
        # Scale
        self.spin_scale.blockSignals(True)
        self.slider_scale.blockSignals(True)
        self.spin_scale.setValue(self.config['scale'])
        self.slider_scale.setValue(int(self.config['scale'] * 100))
        self.spin_scale.blockSignals(False)
        self.slider_scale.blockSignals(False)

    def reset_controls(self):
        self.config = {
            'rotation': 0,
            'flip_h': False,
            'flip_v': False,
            'scale': 1.0
        }
        self.update_controls_from_config()
        self.load_current_page() # Refresh view

    def on_rotation_slider_changed(self, value):
        self.spin_rotation.blockSignals(True)
        self.spin_rotation.setValue(float(value))
        self.spin_rotation.blockSignals(False)
        self.config['rotation'] = float(value)
        self.update_view_transform()

    def on_rotation_spin_changed(self, value):
        self.slider_rotation.blockSignals(True)
        self.slider_rotation.setValue(int(value))
        self.slider_rotation.blockSignals(False)
        self.config['rotation'] = value
        self.update_view_transform()

    def on_scale_slider_changed(self, value):
        scale = value / 100.0
        self.spin_scale.blockSignals(True)
        self.spin_scale.setValue(scale)
        self.spin_scale.blockSignals(False)
        self.config['scale'] = scale
        self.update_view_transform()

    def on_scale_spin_changed(self, value):
        slider_val = int(value * 100)
        self.slider_scale.blockSignals(True)
        self.slider_scale.setValue(slider_val)
        self.slider_scale.blockSignals(False)
        self.config['scale'] = value
        self.update_view_transform()

    def on_transform_changed(self):
        self.config['flip_h'] = self.check_flip_h.isChecked()
        self.config['flip_v'] = self.check_flip_v.isChecked()
        self.update_view_transform()

    def load_current_page(self):
        if not self.pages:
            return
            
        pil_img = self.pages[self.current_page_index]
        
        # Convert PIL to QPixmap
        # Ensure RGB
        if pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
            
        data = pil_img.tobytes("raw", "RGB")
        width, height = pil_img.width, pil_img.height
        bytes_per_line = width * 3  # RGB888 is 3 bytes per pixel
        
        # Create QImage with explicit bytesPerLine to avoid alignment crashes
        # Then .copy() creates a deep copy, decoupling from 'data' and ensuring memory safety
        qimage = QImage(data, width, height, bytes_per_line, QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimage)
        
        self.scene.clear()
        
        # Dimensions
        w = pixmap.width()
        h = pixmap.height()
        
        # 1. Reference Frame (Original Page Outline) - Static
        # Represents the original page size/position before transformation
        # Centered at 0,0
        self.ref_rect_item = QGraphicsRectItem(QRectF(-w/2, -h/2, w, h))
        pen_ref = QPen(Qt.GlobalColor.red) # Red
        pen_ref.setStyle(Qt.PenStyle.DashLine)
        pen_ref.setWidth(2)
        self.ref_rect_item.setPen(pen_ref)
        self.ref_rect_item.setZValue(10) # In front of everything
        self.scene.addItem(self.ref_rect_item)
        
        # 2. Page Container (The "Paper") - Dynamic (Transformed)
        # Represents the sheet of paper being transformed (Rotated/Scaled)
        self.page_container = QGraphicsRectItem(QRectF(-w/2, -h/2, w, h))
        self.page_container.setBrush(QColor("white"))
        self.page_container.setPen(QPen(Qt.GlobalColor.black, 1))
        
        # Shadow Effect to distinguish from background
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150))
        shadow.setOffset(0, 0)
        self.page_container.setGraphicsEffect(shadow)
        
        self.scene.addItem(self.page_container)
        
        # 3. Image Content (The PDF Page Image)
        # Placed inside the container
        pixmap_item = QGraphicsPixmapItem(pixmap, parent=self.page_container)
        pixmap_item.setPos(-w/2, -h/2) # Relative to container
        
        # Track item for transformation (we transform the container now)
        self.curr_transform_item = self.page_container
        
        # Center view initial with margin
        self.view.setSceneRect(QRectF(-w, -h, w*2, h*2))
        
        # Apply current transforms visually
        self.update_view_transform()
        
        # Update Nav Labels
        self.lbl_page.setText(f"Página {self.current_page_index + 1} de {len(self.pages)}")
        self.btn_prev.setEnabled(self.current_page_index > 0)
        self.btn_next.setEnabled(self.current_page_index < len(self.pages) - 1)

    def update_view_transform(self):
        if not hasattr(self, 'curr_transform_item'):
            return
            
        # Get config
        rot = self.config['rotation']
        flip_h = self.config['flip_h']
        flip_v = self.config['flip_v']
        scale = self.config['scale']
        
        # Build transform
        # Pivot is (0,0) because our item is centered there.
        
        # Reset transform
        self.curr_transform_item.setTransform(QTransform())
        
        trans = QTransform()
        
        # Since item center is 0,0, no need to translate origin.
        
        # Rotate (QTransform rotates CW for positive angles)
        trans.rotate(rot)
        
        # Scale (includes Flip)
        sx = -scale if flip_h else scale
        sy = -scale if flip_v else scale
        trans.scale(sx, sy)
        
        self.curr_transform_item.setTransform(trans)
        
        # Fit view (optional, might disrupt user zoom)
        # self.view.fitInView(self.curr_pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)

    def prev_page(self):
        if self.current_page_index > 0:
            self.current_page_index -= 1
            self.load_current_page()

    def next_page(self):
        if self.current_page_index < len(self.pages) - 1:
            self.current_page_index += 1
            self.load_current_page()
    
    def get_config(self):
        return self.config

    def set_pages(self, pages, page_index=0):
        """Establece las páginas y muestra la indicada (limitada al rango disponible)"""
        self.pages = pages
        self.current_page_index = max(0, min(page_index, len(pages) - 1))
        
        if not pages:
            # Vaciar la vista y olvidar los elementos que la escena acaba de destruir
            self.scene.clear()
            for nombre in ("ref_rect_item", "page_container", "curr_transform_item"):
                if hasattr(self, nombre):
                    delattr(self, nombre)
            self.lbl_page.setText("1 / 1")
            return
        
        self.load_current_page()
        
        # Ajustar zoom automáticamente después de cargar
        QTimer.singleShot(100, self.fit_view)

    def set_config(self, config):
        """Establece la configuración y actualiza controles"""
        if config:
            self.config = config.copy()
        else:
            self.config = {
                'rotation': 0,
                'flip_h': False,
                'flip_v': False,
                'scale': 1.0
            }
        self.update_controls_from_config()
        self.update_view_transform()
