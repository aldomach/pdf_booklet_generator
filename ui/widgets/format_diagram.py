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
    
    def _hoja(self, p, r, armado):
        """La hoja impresa, con una de sus piezas resaltada"""
        columnas, filas = armado.piezas
        w, h = r.width() / columnas, r.height() / filas
        p.fillRect(r, QColor(PAPEL))
        p.fillRect(QRectF(r.left(), r.top(), w, h), QColor(PIEZA))
        p.setPen(QPen(QColor(BORDE), 1))
        p.drawRect(r)
        p.setPen(self._linea("doblez"))
        if armado.dobla_al_ancho:
            for c in range(columnas):
                x = r.left() + (c + 0.5) * w
                p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        else:
            for f in range(filas):
                y = r.top() + (f + 0.5) * h
                p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        p.setPen(self._linea("corte"))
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
