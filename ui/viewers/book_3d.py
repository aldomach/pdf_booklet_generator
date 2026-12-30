"""
El libro cerrado en tres dimensiones, con sus medidas reales
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygonF, QRadialGradient, QTransform

DISTANCIA = 4.2  # Desde dónde se mira, en altos de libro
INCLINACION_MAXIMA = 80


def vertices(ancho, alto, grosor):
    """
    Las seis caras de un libro parado de frente, con el lomo a la izquierda.
    
    Returns:
        Diccionario nombre -> cuatro puntos (x, y, z), desde arriba a la izquierda y como giran
        las agujas del reloj, vista esa cara desde afuera. y crece hacia arriba y z hacia quien mira
    """
    x, y, z = ancho / 2, alto / 2, grosor / 2
    return {
        "tapa": ((-x, y, z), (x, y, z), (x, -y, z), (-x, -y, z)),
        "contratapa": ((x, y, -z), (-x, y, -z), (-x, -y, -z), (x, -y, -z)),
        "lomo": ((-x, y, -z), (-x, y, z), (-x, -y, z), (-x, -y, -z)),
        "canto": ((x, y, z), (x, y, -z), (x, -y, -z), (x, -y, z)),
        "arriba": ((-x, y, -z), (x, y, -z), (x, y, z), (-x, y, z)),
        "abajo": ((-x, -y, z), (x, -y, z), (x, -y, -z), (-x, -y, -z))
    }


def girar(punto, giro, inclinacion):
    """Gira un punto alrededor del eje vertical y después lo inclina hacia quien mira, en grados"""
    x, y, z = punto
    a, b = math.radians(giro), math.radians(inclinacion)
    x, z = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a)
    return x, y * math.cos(b) - z * math.sin(b), z * math.cos(b) + y * math.sin(b)


def caras_visibles(ancho, alto, grosor, giro, inclinacion):
    """
    Lista de (nombre, cuatro puntos en pantalla, luz de 0 a 1) de las caras que se ven, con el
    libro centrado en 0,0 y en la misma unidad que las medidas
    """
    lejos, visibles = DISTANCIA * alto, []
    for nombre, puntos in vertices(ancho, alto, grosor).items():
        girados = [girar(p, giro, inclinacion) for p in puntos]
        plano = [(x * lejos / (lejos - z), -y * lejos / (lejos - z)) for x, y, z in girados]
        # En pantalla las que miran para acá quedan en el sentido de las agujas del reloj
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(plano, plano[1:] + plano[:1]))
        if area > 1e-6:
            u = [b - a for a, b in zip(girados[0], girados[1])]
            v = [b - a for a, b in zip(girados[0], girados[3])]
            normal = v[1] * u[0] - v[0] * u[1], math.hypot(*u) * math.hypot(*v)
            visibles.append((nombre, plano, max(0.0, min(1.0, -normal[0] / normal[1]))))
    return visibles


def _papel(vertical):
    """El canto de las hojas: renglones finos, a lo alto o a lo ancho"""
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor("#f3efe4"))
    p = QPainter(pixmap)
    for i in range(0, 64, 3):
        p.fillRect(QRectF(i, 0, 1, 64) if vertical else QRectF(0, i, 64, 1), QColor("#cfc8b8"))
    p.end()
    return pixmap


def dibujar_libro(p, lugar, caras, medidas, giro, inclinacion, zoom=1.0):
    """
    Dibuja el libro centrado en un lugar.
    
    Args:
        caras: Diccionario con "tapa", "contratapa" y "lomo" (QPixmap; el lomo puede ser None)
        medidas: (ancho, alto, grosor) en mm
    """
    ancho, alto, grosor = medidas
    # Que entre entero en cualquier posición, así no cambia de tamaño al girarlo
    diagonal = math.sqrt(ancho ** 2 + alto ** 2 + grosor ** 2)
    escala = min(lugar.height() / (alto * 1.12), lugar.height() / diagonal, lugar.width() / diagonal) * zoom
    centro = lugar.center()
    
    sombra = QRadialGradient(QPointF(0, 0), 1)
    sombra.setColorAt(0, QColor(0, 0, 0, 130))
    sombra.setColorAt(1, QColor(0, 0, 0, 0))
    p.save()
    p.translate(centro.x(), centro.y() + alto * escala * 0.53)
    p.scale(max(ancho, grosor) * escala * 0.75, alto * escala * 0.07)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(sombra)
    p.drawEllipse(QPointF(0, 0), 1, 1)
    p.restore()
    
    texturas = {
        **caras, "canto": _papel(True), "arriba": _papel(False), "abajo": _papel(False)
    }
    if not texturas["lomo"]:
        # Sin lomo diseñado, la tapa da la vuelta: sigue el color de su borde
        tapa = caras["tapa"]
        texturas["lomo"] = tapa.copy(0, 0, max(1, tapa.width() // 200), tapa.height())
    for nombre, plano, luz in caras_visibles(ancho, alto, grosor, giro, inclinacion):
        pixmap = texturas[nombre]
        w, h = pixmap.width(), pixmap.height()
        destino = QPolygonF([QPointF(centro.x() + x * escala, centro.y() + y * escala) for x, y in plano])
        trans = QTransform()
        # Según la versión de PySide retorna la transformación, o la completa y retorna si pudo
        listo = QTransform.quadToQuad(
            QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, h), QPointF(0, h)]), destino, trans
        )
        if not listo:
            continue  # Se ve de canto: no ocupa nada
        p.save()
        p.setTransform(trans, True)
        p.drawPixmap(0, 0, pixmap)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(150 * (1 - luz) ** 1.3)))
        p.restore()
