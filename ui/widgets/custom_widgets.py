from PySide6.QtWidgets import QFrame, QPushButton, QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap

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


def tono_de_imagen(boton):
    """Un celeste suave para los botones que eligen una imagen. Es transparente: sirve en claro y en oscuro"""
    boton.setStyleSheet(
        "QPushButton { background: rgba(60, 140, 200, 45); border: 1px solid rgba(60, 140, 200, 130);"
        " border-radius: 4px; padding: 4px 10px; }"
        "QPushButton:hover { background: rgba(60, 140, 200, 80); }"
        "QPushButton:pressed { background: rgba(60, 140, 200, 115); }"
        "QPushButton:disabled { background: transparent; border-color: rgba(128, 128, 128, 90); color: gray; }"
    )


def permitir_maximizar(dialogo):
    """Agrega el botón de maximizar, que las ventanas de diálogo no traen"""
    dialogo.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)


class BotonFlotante(QPushButton):
    """Ícono fijo arriba a la derecha de un QScrollArea, sobre lo que muestra"""
    LADO, MARGEN = 34, 10
    AGRANDAR, ACHICAR, VOLVER = range(3)  # Esquinas hacia afuera, hacia adentro, o una ventana chica en una grande
    
    def __init__(self, area, dibujo, ayuda, lugar=0):
        """
        Args:
            lugar: 0 en la esquina, 1 a su izquierda
        """
        super().__init__(area)
        self.area, self.lugar = area, lugar
        self.mostrar_como(dibujo, ayuda)
        self.setFixedSize(self.LADO, self.LADO)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        area.viewport().installEventFilter(self)
        self.ubicar()
    
    def mostrar_como(self, dibujo, ayuda):
        self.dibujo = dibujo
        self.setToolTip(ayuda)
        self.setAccessibleName(ayuda)
        self.update()
    
    def ubicar(self):
        visible = self.area.viewport().geometry()  # Sin la barra para desplazarse
        corrido = self.lugar * (self.LADO + 6)
        self.move(visible.right() + 1 - self.LADO - self.MARGEN - corrido, visible.top() + self.MARGEN)
        self.raise_()
    
    def eventFilter(self, objeto, evento):
        if evento.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
            self.ubicar()
        return super().eventFilter(objeto, evento)
    
    def paintEvent(self, evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Oscuro con borde claro: se distingue sobre la mesa, sobre una hoja y en los dos temas
        p.setPen(QPen(QColor(255, 255, 255, 150), 1))
        p.setBrush(self.palette().highlight() if self.underMouse() else QColor(25, 25, 25, 215))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)
        p.setPen(QPen(Qt.GlobalColor.white, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        centro = self.LADO / 2
        if self.dibujo == self.VOLVER:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(centro - 9, centro - 7.5, 18, 15), 1.5, 1.5)
            p.fillRect(QRectF(centro, centro, 6.5, 5), Qt.GlobalColor.white)
            return
        vertice, punta = (8, 3) if self.dibujo == self.AGRANDAR else (3, 8)
        for x in (-1, 1):
            for y in (-1, 1):
                p.drawPolyline([
                    QPointF(centro + x * punta, centro + y * vertice), QPointF(centro + x * vertice, centro + y * vertice),
                    QPointF(centro + x * vertice, centro + y * punta)
                ])


class ColumnaDesplazable(QScrollArea):
    """Columna de paneles que ocupa solo su ancho, y se desplaza si no entra a lo alto"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Maximum)
        contenido = QWidget()
        self.paneles = QVBoxLayout(contenido)
        self.paneles.setContentsMargins(0, 0, 0, 0)
        self.setWidget(contenido)
    
    def minimumSizeHint(self):
        barra = self.verticalScrollBar().sizeHint().width()
        return QSize(self.widget().minimumSizeHint().width() + barra + 4, 200)
    
    def sizeHint(self):
        return QSize(self.minimumSizeHint().width(), self.widget().sizeHint().height())
    
    def eventFilter(self, objeto, evento):
        if evento.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()  # Un panel cambió: puede necesitar otro ancho
        return super().eventFilter(objeto, evento)


def pil_a_pixmap(imagen):
    """Convierte una imagen PIL a QPixmap; lo transparente queda blanco"""
    imagen = aplanar(imagen)
    qimage = QImage(
        imagen.tobytes(), imagen.width, imagen.height, imagen.width * 3, QImage.Format.Format_RGB888
    )
    return QPixmap.fromImage(qimage)
