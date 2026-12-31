"""
Hojas de la vista de impresión en modo simulación, dibujadas directo en pantalla: no hace falta
crear un PDF ni convertirlo, así que son inmediatas
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap

from core.pdf_utils import COLORES_LINEAS
from core.simulation_utils import ETIQUETAS


class HojasSimuladas:
    """Como ColaVisible, pero todo está listo desde el principio"""
    
    def __init__(self, vista):
        self.caras = vista.caras_simuladas()
    
    def obtener(self, indice):
        return self.caras[indice * 2:indice * 2 + 2]
    
    def cerrar(self):
        pass


def dibujar_cara(cara, ancho, puntos=1.0):
    """
    Dibuja una cara de una hoja, con el número de cada página en su lugar y con su sentido.
    
    Args:
        cara: CaraSimulada
        ancho: En píxeles de la pantalla
        puntos: Puntos físicos por píxel (pantallas con el texto agrandado)
    """
    escala = ancho / cara.ancho
    alto = round(cara.alto * escala)
    pixmap = QPixmap(QSize(round(ancho * puntos), round(alto * puntos)))
    pixmap.setDevicePixelRatio(puntos)
    pixmap.fill(QColor("white"))
    p = QPainter(pixmap)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.scale(escala, escala)
    
    letra = QFont("Arial")
    letra.setStyleHint(QFont.StyleHint.SansSerif)
    for pagina in cara.paginas:
        etiqueta, fondo = ETIQUETAS.get(pagina.tipo, (None, "white"))
        p.save()
        # En el PDF se cuenta desde abajo, y los giros son al revés que en pantalla
        p.translate(pagina.x + pagina.ancho / 2, cara.alto - pagina.y - pagina.alto / 2)
        p.rotate(-pagina.giro)
        w, h = (pagina.alto, pagina.ancho) if pagina.giro % 180 else (pagina.ancho, pagina.alto)
        lugar = QRectF(-w / 2, -h / 2, w, h)
        p.fillRect(lugar, QColor(fondo))
        p.setPen(QPen(QColor("black"), 0.8))
        p.drawRect(lugar)
        lado = min(w, h * 210 / 297)  # En una apaisada manda el alto
        letra.setPixelSize(max(1, round(lado * 0.34)))
        p.setFont(letra)
        p.drawText(lugar, Qt.AlignmentFlag.AlignCenter, str(pagina.numero))
        if etiqueta:
            letra.setPixelSize(max(1, round(lado * 0.13)))
            p.setFont(letra)
            p.drawText(lugar.adjusted(0, h * 0.5, 0, 0), Qt.AlignmentFlag.AlignCenter, etiqueta)
        if pagina.impreso:
            texto, x, y = pagina.impreso
            letra.setPixelSize(max(1, round(lado * 0.07)))
            p.setFont(letra)
            p.setPen(QColor("#c03030"))
            renglon = QRectF(-w / 2, h / 2 - y - lado * 0.05, w, lado * 0.1)
            lado_texto = Qt.AlignmentFlag.AlignLeft if x < w / 3 else Qt.AlignmentFlag.AlignRight if x > w * 2 / 3 else Qt.AlignmentFlag.AlignHCenter
            p.drawText(renglon.adjusted(6, 0, -6, 0), lado_texto | Qt.AlignmentFlag.AlignVCenter, texto)
        p.restore()
    
    for tipo, x1, y1, x2, y2 in cara.lineas:
        p.setPen(QPen(QColor(COLORES_LINEAS[tipo]), 2.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x1, cara.alto - y1), QPointF(x2, cara.alto - y2))
    p.end()
    return pixmap
