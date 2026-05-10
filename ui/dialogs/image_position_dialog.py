"""
Diálogo para ajustar posición, escala y rotación de imágenes
"""
import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QFormLayout,
    QLabel, QPushButton, QSpinBox, QSlider, QComboBox, QFileDialog,
    QMessageBox, QFrame
)
from PySide6.QtGui import QPixmap, QTransform, QPainter
from PySide6.QtCore import Qt
from PIL import Image
from PIL.ImageQt import ImageQt
from pdf2image import convert_from_path
from ui.widgets.custom_widgets import ResetSlider


class ImagePositionDialog(QDialog):
    """Diálogo para ajustar posición, escala y rotación de imágenes/PDFs"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor de Imágenes")
        self.setMinimumSize(800, 500)
        
        self.original_pixmap = None
        
        main_layout = QHBoxLayout(self)
        
        # Panel de controles
        controls_frame = QFrame()
        controls_layout = QVBoxLayout(controls_frame)
        
        # Botón cargar (opcional)
        self.btn_load = QPushButton("Cargar Imagen/PDF")
        self.btn_load.clicked.connect(self.on_click_load)
        controls_layout.addWidget(self.btn_load)
        
        # Grupo Posicionamiento
        group_pos = QGroupBox("Posicionamiento")
        form_pos = QFormLayout()
        
        self.spin_x = QSpinBox()
        self.spin_x.setRange(-9999, 9999)
        self.spin_x.setValue(0)
        self.spin_x.valueChanged.connect(self.update_preview)
        form_pos.addRow("Posición X:", self.spin_x)
        
        self.spin_y = QSpinBox()
        self.spin_y.setRange(-9999, 9999)
        self.spin_y.setValue(0)
        self.spin_y.valueChanged.connect(self.update_preview)
        form_pos.addRow("Posición Y:", self.spin_y)
        
        group_pos.setLayout(form_pos)
        controls_layout.addWidget(group_pos)
        
        # Grupo Modo de Ajuste
        group_mode = QGroupBox("Modo de Ajuste")
        form_mode = QFormLayout()
        
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Centrar", "Ajustar", "Rellenar"])
        self.combo_mode.currentIndexChanged.connect(self.update_preview)
        form_mode.addRow("Modo:", self.combo_mode)
        
        group_mode.setLayout(form_mode)
        controls_layout.addWidget(group_mode)
        
        # Escala
        self.scale_label = QLabel("Escala\n100%")
        self.scale_slider = ResetSlider(Qt.Orientation.Horizontal, default_value=100)
        self.scale_slider.setRange(10, 300)
        self.scale_slider.setValue(100)
        self.scale_slider.valueChanged.connect(self.update_preview)
        controls_layout.addWidget(self.scale_label)
        controls_layout.addWidget(self.scale_slider)
        
        # Rotación
        self.rotation_label = QLabel("Rotación\n0°")
        self.rotation_slider = ResetSlider(Qt.Orientation.Horizontal, default_value=0)
        self.rotation_slider.setRange(0, 360)
        self.rotation_slider.setValue(0)
        self.rotation_slider.valueChanged.connect(self.update_preview)
        controls_layout.addWidget(self.rotation_label)
        controls_layout.addWidget(self.rotation_slider)
        
        # Botón Restablecer
        self.btn_reset = QPushButton("Restablecer")
        self.btn_reset.clicked.connect(self.reset_values)
        controls_layout.addWidget(self.btn_reset)
        
        controls_layout.addStretch()
        controls_frame.setLayout(controls_layout)
        main_layout.addWidget(controls_frame, 0)
        
        # Vista previa
        self.preview_label = QLabel()
        self.preview_label.setStyleSheet("background-color: white; border: 1px solid gray;")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.preview_label, 1)
        
        self.setLayout(main_layout)
    
    def pil_to_pixmap(self, pil_image):
        """Convierte imagen PIL a QPixmap"""
        image_qt = ImageQt(pil_image)
        return QPixmap.fromImage(image_qt)
    
    def load_file(self, file_path, page_num=1):
        """Carga un archivo (imagen o PDF)"""
        if not os.path.exists(file_path):
            QMessageBox.warning(self, "Archivo no encontrado", f"No existe: {file_path}")
            return
        
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            try:
                pages = convert_from_path(file_path, dpi=100)
                if not pages:
                    QMessageBox.warning(self, "PDF vacío", "No se encontró ninguna página en el PDF.")
                    return
                page_index = min(max(page_num - 1, 0), len(pages) - 1)
                pil_img = pages[page_index]
                self.original_pixmap = self.pil_to_pixmap(pil_img)
            except Exception as e:
                QMessageBox.critical(self, "Error al cargar PDF", str(e))
                return
        else:
            try:
                pil_img = Image.open(file_path)
                self.original_pixmap = self.pil_to_pixmap(pil_img)
            except Exception as e:
                QMessageBox.critical(self, "Error al cargar imagen", str(e))
                return
        
        self.reset_values()
        self.update_preview()
    
    def get_transform_data(self):
        """Retorna los datos de transformación"""
        return {
            "pos_x": self.spin_x.value(),
            "pos_y": self.spin_y.value(),
            "scale": self.scale_slider.value(),
            "rotation": self.rotation_slider.value(),
            "mode": self.combo_mode.currentText()
        }
    
    def on_click_load(self):
        """Carga archivo manualmente"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen/PDF", "",
            "Imágenes/PDF (*.png *.jpg *.jpeg *.bmp *.pdf)"
        )
        if file_name:
            self.load_file(file_name, page_num=1)
    
    def reset_values(self):
        """Restaura valores por defecto"""
        self.spin_x.setValue(0)
        self.spin_y.setValue(0)
        self.scale_slider.setValue(100)
        self.rotation_slider.setValue(0)
        self.combo_mode.setCurrentIndex(0)
        self.update_preview()
    
    def update_preview(self):
        """Actualiza la vista previa"""
        self.scale_label.setText(f"Escala\n{self.scale_slider.value()}%")
        self.rotation_label.setText(f"Rotación\n{self.rotation_slider.value()}°")
        
        if not self.original_pixmap:
            self.preview_label.setText("No hay imagen cargada")
            return
        
        # Crear transformación
        transform = QTransform()
        transform.rotate(self.rotation_slider.value())
        scale_factor = self.scale_slider.value() / 100.0
        transform.scale(scale_factor, scale_factor)
        
        # Aplicar transformación
        transformed_pixmap = self.original_pixmap.transformed(
            transform,
            Qt.TransformationMode.SmoothTransformation
        )
        
        # Crear lienzo
        w = self.preview_label.width()
        h = self.preview_label.height()
        canvas = QPixmap(w, h)
        canvas.fill(Qt.GlobalColor.white)
        
        # Calcular posición
        pos_x = self.spin_x.value()
        pos_y = self.spin_y.value()
        
        mode = self.combo_mode.currentText()
        if mode == "Centrar":
            pos_x = (w - transformed_pixmap.width()) // 2 + pos_x
            pos_y = (h - transformed_pixmap.height()) // 2 + pos_y
        elif mode == "Ajustar":
            from copy import deepcopy
            pm_copy = deepcopy(self.original_pixmap)
            ratio_w = w / pm_copy.width()
            ratio_h = h / pm_copy.height()
            ratio = min(ratio_w, ratio_h)
            transform2 = QTransform()
            transform2.scale(ratio, ratio)
            pm_adjusted = pm_copy.transformed(
                transform2,
                Qt.TransformationMode.SmoothTransformation
            )
            pos_x = (w - pm_adjusted.width()) // 2
            pos_y = (h - pm_adjusted.height()) // 2
            transformed_pixmap = pm_adjusted
        
        # Pintar
        painter = QPainter(canvas)
        painter.drawPixmap(pos_x, pos_y, transformed_pixmap)
        painter.end()
        
        self.preview_label.setPixmap(canvas)
