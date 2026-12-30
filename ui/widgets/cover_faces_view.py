"""
Vista de la contratapa, el lomo y la tapa juntos, como el libro abierto boca abajo
"""
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QTransform

from core.cover_templates import MEDIDA_A4

TITULOS = {"contratapa": "Contratapa", "lomo": "Lomo", "tapa": "Tapa"}  # De izquierda a derecha
SEPARACION = 12  # mm entre las caras cuando no hay lomo
ALTO_TITULO = 20


class CoverFacesView(QGraphicsView):
    """Muestra las caras terminadas. Clic: elegir una. Arrastrar: mover su imagen"""
    
    cara_elegida = Signal(str)
    imagen_arrastrada = Signal(str, float, float)  # cara y distancia en mm desde que se apretó
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setBackgroundBrush(QColor("#404040"))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumSize(260, 330)
        
        self.marcos = {}
        self.arrastre = None
    
    def mostrar(self, caras, elegida, medida=MEDIDA_A4):
        """
        Redibuja la vista.
        
        Args:
            caras: Diccionario cara -> {"imagen": QPixmap o None, "activa": bool,
                   "sobrante": None o (QPixmap, QTransform en mm dentro de la cara)}.
                   El lomo es opcional y trae además "ancho" en mm, a escala de una A4
            elegida: Cara que se está editando
            medida: Forma de la página (ver formatos.medida_cara)
        """
        self.scene().clear()
        self.marcos = {}
        x = 0
        for cara in TITULOS:
            if cara in caras:
                ancho = caras[cara].get("ancho", medida[0])
                self.marcos[cara] = QRectF(x, 0, ancho, medida[1])
                x += ancho
            else:
                x += SEPARACION
        area = QRectF(-10, -ALTO_TITULO - 5, x + 20, medida[1] + ALTO_TITULO + 15)
        if area != self.sceneRect():
            self.setSceneRect(area)
            self.fitInView(area, Qt.AspectRatioMode.KeepAspectRatio)
        
        for cara, marco in self.marcos.items():
            datos, titulo = caras[cara], TITULOS[cara]
            
            # Lo que sobresale de la página se ve apagado, por detrás de las dos caras
            if cara == elegida and datos["sobrante"]:
                pixmap, trans = datos["sobrante"]
                fantasma = self.scene().addPixmap(pixmap)
                fantasma.setOffset(-pixmap.width() / 2, -pixmap.height() / 2)
                fantasma.setTransform(trans)
                fantasma.setPos(marco.topLeft())
                fantasma.setOpacity(0.25)
                fantasma.setZValue(-1)
            
            papel = self.scene().addRect(marco, QPen(Qt.PenStyle.NoPen), QColor("white"))
            opacidad = 1 if datos["activa"] else 0.2
            papel.setOpacity(opacidad)
            if datos["imagen"]:
                pagina = self.scene().addPixmap(datos["imagen"])
                pagina.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
                pagina.setPos(marco.topLeft())
                pagina.setTransform(QTransform.fromScale(
                    marco.width() / datos["imagen"].width(), marco.height() / datos["imagen"].height()
                ))
                pagina.setOpacity(opacidad)
            
            lapiz = QPen(QColor("#ff3030" if cara == elegida else "#909090"), 2)
            lapiz.setCosmetic(True)
            self.scene().addRect(marco, lapiz).setZValue(1)
            
            if not datos["activa"]:
                titulo += " (no se agrega)"
            elif not datos["imagen"]:
                titulo += " (en blanco)"
            if cara == "lomo":
                titulo = "Lomo" if marco.width() > 30 else "↓"
            texto = self.scene().addSimpleText(titulo)
            texto.setBrush(QColor("white"))
            texto.setScale(12 / texto.boundingRect().height())
            texto.setPos(marco.center().x() - texto.sceneBoundingRect().width() / 2, -ALTO_TITULO)
    
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
    
    def mousePressEvent(self, event):
        punto = self.mapToScene(event.position().toPoint())
        for cara, marco in self.marcos.items():
            if event.button() == Qt.MouseButton.LeftButton and marco.contains(punto):
                self.cara_elegida.emit(cara)
                self.arrastre = (cara, QPointF(punto))
                self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
    
    def mouseMoveEvent(self, event):
        punto = self.mapToScene(event.position().toPoint())
        if self.arrastre:
            cara, inicio = self.arrastre
            self.imagen_arrastrada.emit(cara, punto.x() - inicio.x(), punto.y() - inicio.y())
        else:
            encima = any(marco.contains(punto) for marco in self.marcos.values())
            self.viewport().setCursor(
                Qt.CursorShape.OpenHandCursor if encima else Qt.CursorShape.ArrowCursor
            )
    
    def mouseReleaseEvent(self, event):
        self.arrastre = None
        self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
