"""
Modo lectura: las dos pestañas de la vista previa en una ventana grande o en pantalla completa
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget


class ReadingWindow(QWidget):
    """
    Toma prestada la vista previa de la ventana principal, y al cerrarse la devuelve. Así es
    siempre la misma: página, calidad, hojas ya armadas y edición.
    """
    cerrada = Signal()
    
    def __init__(self, seccion, parent=None):
        """
        Args:
            seccion: PreviewSection de la ventana principal
        """
        super().__init__(parent, Qt.WindowType.Window)
        # Tapa a la principal: mientras tanto le falta la vista
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Modo lectura")
        self.resize(1100, 750)
        self.seccion = seccion
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self.btn_pantalla = QPushButton()
        self.btn_pantalla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pantalla.clicked.connect(self.alternar_pantalla_completa)
        seccion.prestar(layout, self.btn_pantalla)
        seccion.volver_pedido.connect(self.close)
        seccion.pantalla_pedida.connect(self.alternar_pantalla_completa)
        for tecla, funcion in (("F11", self.alternar_pantalla_completa), ("Escape", self.salir)):
            QShortcut(QKeySequence(tecla), self).activated.connect(funcion)
        self.actualizar_boton()
    
    def alternar_pantalla_completa(self):
        # Cambiar solo ese estado: al salir vuelve a estar maximizada o no, como antes
        self.setWindowState(self.windowState() ^ Qt.WindowState.WindowFullScreen)
        self.actualizar_boton()
    
    def actualizar_boton(self):
        self.btn_pantalla.setText("Salir de pantalla completa" if self.isFullScreen() else "Pantalla completa")
        self.btn_pantalla.setToolTip("F11")
        self.seccion.set_pantalla_completa(self.isFullScreen())
    
    def salir(self):
        """Escape: primero sale de la pantalla completa, y después cierra"""
        if self.isFullScreen():
            self.alternar_pantalla_completa()
        else:
            self.close()
    
    def resizeEvent(self, evento):
        if self.seccion:
            self.seccion.set_ancho(evento.size().width())
        super().resizeEvent(evento)
    
    def closeEvent(self, evento):
        if self.seccion:
            self.seccion.volver_pedido.disconnect(self.close)
            self.seccion.pantalla_pedida.disconnect(self.alternar_pantalla_completa)
            self.seccion.recuperar(self.btn_pantalla)
            self.seccion = None
            self.cerrada.emit()
        super().closeEvent(evento)
