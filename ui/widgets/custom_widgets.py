from PySide6.QtWidgets import QSlider
from PySide6.QtCore import Qt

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
