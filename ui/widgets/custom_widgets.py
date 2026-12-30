from PySide6.QtWidgets import QSlider
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

from core.image_transform_utils import aplanar

class ResetSlider(QSlider):
    """
    QSlider personalizado que vuelve a un valor por defecto al hacer clic derecho.
    """
    def __init__(self, orientation, default_value=0, parent=None):
        super().__init__(orientation, parent)
        self.default_value = default_value
        
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.setValue(self.default_value)
        else:
            super().mousePressEvent(event)


def resaltar_pestanas(pestanas):
    """
    Pinta la pestaña elegida: las del sistema se distinguen por un gris apenas distinto, que en
    una pantalla mala no se ve. Recibe un QTabWidget o un QTabBar
    """
    barra = pestanas.tabBar() if hasattr(pestanas, "tabBar") else pestanas
    barra.setStyleSheet(
        "QTabBar::tab { background: palette(button); color: palette(button-text); padding: 5px 14px;"
        " border: 1px solid gray; border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px; }"
        "QTabBar::tab:selected { background: palette(highlight); color: palette(highlighted-text);"
        " border-color: palette(highlight); }"
        "QTabBar::tab:!selected:hover { border-color: palette(highlight); }"
    )


def permitir_maximizar(dialogo):
    """Agrega el botón de maximizar, que las ventanas de diálogo no traen"""
    dialogo.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)


def pil_a_pixmap(imagen):
    """Convierte una imagen PIL a QPixmap; lo transparente queda blanco"""
    imagen = aplanar(imagen)
    qimage = QImage(
        imagen.tobytes(), imagen.width, imagen.height, imagen.width * 3, QImage.Format.Format_RGB888
    )
    return QPixmap.fromImage(qimage)
