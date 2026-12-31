"""
Dibujo que muestra, a escala, cómo se pasa de la hoja impresa al libro terminado
"""
from PySide6.QtWidgets import QSizePolicy, QWidget
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from core.formatos import ARMADOS, HOJAS_LIBRO, clave_armado, pasos, texto_medidas, tipo_libro
from core.pdf_utils import COLORES_LINEAS

PAPEL, BORDE, PIEZA = "#ffffff", "#808080", "#cfe2ff"


class FormatDiagram(QWidget):
    """Tres dibujos: la hoja con sus líneas, una pieza abriéndose y el libro cerrado"""
    
    def __init__(self, formato="A5", hoja="a4", parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.mostrar(formato, hoja)
    
    def sizeHint(self):
        return QSize(400, 66 + 3 * self.fontMetrics().height())
    
    minimumSizeHint = sizeHint
    
    def mostrar(self, formato, hoja):
        self.formato, self.hoja = formato, hoja
        self.setAccessibleDescription(". ".join(pasos(formato, hoja)))
        self.update()
    
    def paintEvent(self, _event):
        armado, papel = ARMADOS[clave_armado(self.formato, self.hoja)], HOJAS_LIBRO[self.hoja]
        voltear, cortar, doblar = pasos(self.formato, self.hoja)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        renglon = self.fontMetrics().height()
        columna, alto = self.width() / 3, self.height() - 3 * renglon - 6
        # Todo a la misma escala; la hoja más larga es la A3
        ancho_hoja, alto_hoja = papel.medidas[::-1] if armado.apaisada else papel.medidas
        escala = min((columna - 24) / ancho_hoja, (alto - 4) / alto_hoja)
        ancho_hoja, alto_hoja = ancho_hoja * escala, alto_hoja * escala
        columnas, filas = armado.piezas
        ancho_pieza, alto_pieza = ancho_hoja / columnas, alto_hoja / filas
        # La pieza abierta, parada como se lee
        abierta = (ancho_pieza, alto_pieza) if armado.dobla_al_ancho else (alto_pieza, ancho_pieza)
        
        self._hoja(p, QRectF(columna / 2 - ancho_hoja / 2, alto / 2 - alto_hoja / 2, ancho_hoja, alto_hoja), armado)
        self._abierto(p, QPointF(columna * 1.5, alto / 2), *abierta)
        self._libro(p, QPointF(columna * 2.5, alto / 2), abierta[0] / 2, abierta[1])
        p.setPen(self.palette().windowText().color())
        for x in (columna, columna * 2):
            self._flecha(p, x, alto / 2)
        
        for i, textos in enumerate((
            (f"1 hoja {papel.nombre}", f"{armado.paginas_por_hoja} páginas"), (cortar, doblar),
            (
                # "Libro A5"; con un nombre largo, solo el nombre
                f"{tipo_libro(self.formato)} {self.formato}" if len(self.formato) < 10 else self.formato,
                texto_medidas(self.formato)
            )
        )):
            p.drawText(
                QRectF(i * columna, alto + 4, columna, 2 * renglon), Qt.AlignmentFlag.AlignCenter, "\n".join(textos)
            )
        p.drawText(QRectF(0, alto + 4 + 2 * renglon, self.width(), renglon), Qt.AlignmentFlag.AlignCenter, voltear)
    
    @staticmethod
    def _hoja(p, r, armado):
        """La hoja impresa, con una de sus piezas resaltada"""
        columnas, filas = armado.piezas
        w, h = r.width() / columnas, r.height() / filas
        p.fillRect(r, QColor(PAPEL))
        p.fillRect(QRectF(r.left(), r.top(), w, h), QColor(PIEZA))
        p.setPen(QPen(QColor(BORDE), 1))
        p.drawRect(r)
        p.setPen(FormatDiagram._linea("doblez"))
        if armado.dobla_al_ancho:
            for c in range(columnas):
                x = r.left() + (c + 0.5) * w
                p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        else:
            for f in range(filas):
                y = r.top() + (f + 0.5) * h
                p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        p.setPen(FormatDiagram._linea("corte"))
        for c in range(1, columnas):
            p.drawLine(QPointF(r.left() + c * w, r.top()), QPointF(r.left() + c * w, r.bottom()))
        for f in range(1, filas):
            p.drawLine(QPointF(r.left(), r.top() + f * h), QPointF(r.right(), r.top() + f * h))
    
    @staticmethod
    def _linea(tipo):
        return QPen(QColor(COLORES_LINEAS[tipo]), 1.5, Qt.PenStyle.DashLine)
    
    @staticmethod
    def _abierto(p, centro, ancho, alto):
        """Una pieza a medio doblar"""
        x, y, sube = ancho / 2 * 0.85, alto / 2, min(6, alto * 0.12)
        p.setPen(QPen(QColor(BORDE), 1))
        p.setBrush(QColor(PIEZA))
        for lado in (-1, 1):
            p.drawPolygon(QPolygonF([
                centro + QPointF(0, -y + sube), centro + QPointF(lado * x, -y),
                centro + QPointF(lado * x, y - sube), centro + QPointF(0, y)
            ]))
        p.setPen(FormatDiagram._linea("doblez"))
        p.drawLine(centro + QPointF(0, -y + sube), centro + QPointF(0, y))
        p.setBrush(Qt.BrushStyle.NoBrush)
    
    @staticmethod
    def _libro(p, centro, ancho, alto):
        """El libro cerrado, con el canto de las hojas a la vista"""
        tapa = QRectF(centro.x() - ancho / 2, centro.y() - alto / 2, ancho, alto)
        p.setPen(QPen(QColor(BORDE), 1))
        for corrido in (4, 2):
            p.fillRect(tapa.translated(corrido, corrido), QColor(PAPEL))
            p.drawRect(tapa.translated(corrido, corrido))
        p.fillRect(tapa, QColor(PIEZA))
        p.drawRect(tapa)
        p.setPen(QPen(QColor(COLORES_LINEAS["doblez"]), 2))
        p.drawLine(tapa.topLeft(), tapa.bottomLeft())
    
    @staticmethod
    def _flecha(p, x, y):
        p.drawLine(QPointF(x - 8, y), QPointF(x + 8, y))
        p.drawLine(QPointF(x + 8, y), QPointF(x + 3, y - 4))
        p.drawLine(QPointF(x + 8, y), QPointF(x + 3, y + 4))


class StackDiagram(QWidget):
    """En qué orden se apilan las partes: la hoja con ellas numeradas, y el montón que forman"""
    
    def __init__(self, formato, hoja, parent=None):
        super().__init__(parent)
        self.armado, self.papel = ARMADOS[clave_armado(formato, hoja)], HOJAS_LIBRO[hoja]
        self.setMinimumSize(340, 230)
        self.setAccessibleDescription("Las partes se apilan de izquierda a derecha y de arriba a abajo, la primera encima")
    
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        columnas, filas = self.armado.piezas
        ancho, alto = self.papel.medidas[::-1] if self.armado.apaisada else self.papel.medidas
        renglon = self.fontMetrics().height() + 6
        escala = min((self.width() * 0.5 - 20) / ancho, (self.height() - renglon - 10) / alto)
        w, h = ancho * escala / columnas, alto * escala / filas
        x, y = (self.width() * 0.5 - ancho * escala) / 2, (self.height() - renglon - alto * escala) / 2
        FormatDiagram._hoja(p, QRectF(x, y, ancho * escala, alto * escala), self.armado)
        letra = p.font()
        letra.setBold(True)
        letra.setPixelSize(max(13, round(min(w, h) * 0.45)))
        p.setFont(letra)
        p.setPen(QColor("black"))
        for i in range(columnas * filas):
            fila, columna = divmod(i, columnas)
            lugar = QRectF(x + columna * w, y + fila * h, w, h)
            # Un círculo tapa la línea de doblez, para que el número se lea
            lado = letra.pixelSize() * 1.3
            circulo = QRectF(lugar.center().x() - lado / 2, lugar.center().y() - lado / 2, lado, lado)
            p.setBrush(QColor(PAPEL))
            p.setPen(QPen(QColor(BORDE), 1))
            p.drawEllipse(circulo)
            p.setPen(QColor("black"))
            p.drawText(circulo, Qt.AlignmentFlag.AlignCenter, str(i + 1))
        
        # El montón, visto un poco de arriba: de la última, abajo, a la primera
        cantidad, corrido = columnas * filas, 9
        ancho_parte = min(w * 1.3, self.width() * 0.5 - 30 - corrido * cantidad)
        alto_parte = ancho_parte * h / w
        izquierda = self.width() * 0.5 + (self.width() * 0.5 - ancho_parte - corrido * (cantidad - 1)) / 2
        arriba = (self.height() - renglon - alto_parte - corrido * (cantidad - 1)) / 2
        letra.setPixelSize(13)
        for i in reversed(range(cantidad)):
            parte = QRectF(izquierda + i * corrido, arriba + i * corrido, ancho_parte, alto_parte)
            p.setBrush(QColor(PIEZA if i == 0 else PAPEL))
            p.setPen(QPen(QColor(BORDE), 1))
            p.drawRect(parte)
        letra.setPixelSize(max(13, round(min(ancho_parte, alto_parte) * 0.45)))
        p.setFont(letra)
        p.setPen(QColor("black"))
        p.drawText(QRectF(izquierda, arriba, ancho_parte, alto_parte), Qt.AlignmentFlag.AlignCenter, "1")
        p.setFont(self.font())
        p.setPen(self.palette().windowText().color())
        FormatDiagram._flecha(p, self.width() * 0.5, (self.height() - renglon) / 2)
        for i, texto in enumerate(("Partes de cada hoja", "Apiladas: la 1, encima")):
            p.drawText(
                QRectF(i * self.width() / 2, self.height() - renglon, self.width() / 2, renglon),
                Qt.AlignmentFlag.AlignCenter, texto
            )
