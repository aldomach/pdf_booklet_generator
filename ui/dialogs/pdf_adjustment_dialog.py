from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton
)
from core.image_transform_utils import SIN_AJUSTES
from ui.messages import crear_boton_restablecer
from ui.widgets.pdf_adjustment_widget import PDFAdjustmentWidget
from ui.widgets.custom_widgets import permitir_maximizar

class PDFAdjustmentDialog(QDialog):
    """
    Diálogo Wrapper para PDFAdjustmentWidget.
    Mantiene la compatibilidad con el código existente.
    """
    def __init__(self, fuente, current_config=None, parent=None):
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Ajustar PDF")
        self.resize(1200, 800)
        self.setModal(True)
        
        layout = QVBoxLayout(self)
        
        # Widget de Ajuste
        self.widget = PDFAdjustmentWidget(fuente, current_config)
        layout.addWidget(self.widget)
        
        # Botones de Acción Global (Aceptar/Cancelar)
        layout_btns = QHBoxLayout()
        layout_btns.addWidget(crear_boton_restablecer(
            self, "Se quitan los ajustes de todas las páginas, también los de las elegidas, pares e impares.",
            lambda: self.get_config() != SIN_AJUSTES, self.widget.restablecer, "Restablecer todas las páginas"
        ))
        layout_btns.addStretch()
        
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        layout_btns.addWidget(btn_cancel)
        
        btn_apply = QPushButton("Aplicar Cambios")
        btn_apply.clicked.connect(self.accept)
        btn_apply.setStyleSheet("background-color: #0066cc; color: white; font-weight: bold;")
        btn_apply.setFixedHeight(40)
        btn_apply.setMinimumWidth(120)
        layout_btns.addWidget(btn_apply)
        
        layout.addLayout(layout_btns)
        
    def get_config(self):
        """Retorna la configuración del widget"""
        return self.widget.get_config()
