"""
Dibujo del libro abierto, con la hoja que se da vuelta; de las tapas desplegadas, y del libro en 3D
"""
import math

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, QSizeF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from .book_3d import INCLINACION_MAXIMA, dibujar_libro

MESA = "#3b3a38"
DURACION = 650  # Milisegundos que tarda una hoja en darse vuelta
FRANJAS = 60  # En cuántas tiras se dibuja la hoja para que se vea curva
CURVA = 0.75  # Cuánto se adelanta el borde de la hoja respecto del lomo, en radianes
DISTANCIA = 4.5  # Desde dónde se mira, en anchos de página: menos es más perspectiva
MARGEN_MINIMO, MARGEN_MAXIMO = 10, 34  # Según el alto disponible
# Cómo aparece el libro en 3D: de frente se ven la tapa y el lomo; de atrás, la contratapa y el lomo
ANGULOS, ANGULOS_ATRAS = (32, 14), (148, 14)
GROSOR = 9  # Píxeles que ocupa, a los costados, el canto de las demás hojas


def curvar_hoja(angulo, franjas=FRANJAS):
    """
    Forma de una hoja a medio dar vuelta, vista desde arriba.
    
    Args:
        angulo: 0 si está apoyada a la derecha, pi si está apoyada a la izquierda
    
    Returns:
        Lista de (x, altura, inclinación) desde el lomo hasta el borde, en anchos de página.
        Mientras el coseno de la inclinación es positivo se ve el frente de la hoja
    """
    puntos, x, z = [(0.0, 0.0, angulo)], 0.0, 0.0
    for i in range(franjas):
        lugar = (i + 0.5) / franjas
        inclinacion = max(0.0, min(math.pi, angulo + CURVA * math.sin(angulo) * (2 * lugar - 1)))
        x += math.cos(inclinacion) / franjas
        z += math.sin(inclinacion) / franjas
        puntos.append((x, z, inclinacion))
    return puntos


class LienzoLibro(QWidget):
    """Dibuja el libro abierto y la hoja que se está dando vuelta"""
    
    pedida = Signal(int)  # 1 para pasar la hoja, -1 para volver
    mesa_apretada = Signal()  # Clic al lado del libro cerrado, donde no hay página
    clic_en_3d = Signal()  # Sin arrastrar
    menu_pedido = Signal(str, QPoint)  # Clic derecho: "izquierda" o "derecha", y dónde
    extremo_pedido = Signal(int)  # -1 para ir a la tapa, 1 a la contratapa
    zoom_pedido = Signal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.izquierda = self.derecha = None
        self.anteriores = None  # (izquierda, derecha) antes de pasar la hoja
        self.adelante = True
        self.va_a_animar = False
        self.leido = 0.0  # Qué parte del libro quedó a la izquierda, de 0 a 1
        self.leido_antes = 0.0
        self.zoom, self.proporcion = 1.0, 297 / 210
        self.disponible = QSizeF(800, 600)
        self.escaladas = {}
        self.lomo, self.ancho_lomo = None, 0  # El ancho, en anchos de página
        self.afuera = None  # (contratapa, tapa) si se están viendo las tapas desplegadas
        self.caras_3d, self.medidas_3d, self.texto_3d = None, (148, 210, 5), ""
        self.angulos = ANGULOS  # Giro e inclinación
        self.ignorar_doble = False
        self.agarre = None
        self.animacion = QVariantAnimation(self)
        self.animacion.setDuration(DURACION)
        self.animacion.setStartValue(0.0)
        self.animacion.setEndValue(1.0)
        self.animacion.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.animacion.valueChanged.connect(lambda _: self.update())
        self.animacion.finished.connect(self.terminar)
    
    # Qué mostrar
    def preparar(self, adelante):
        """Recuerda lo que se ve, para dar vuelta esa hoja cuando lleguen las páginas nuevas"""
        self.animacion.stop()
        self.anteriores, self.adelante, self.va_a_animar = (self.izquierda, self.derecha), adelante, True
        self.leido_antes = self.leido
    
    def poner(self, izquierda, derecha, leido):
        """Cambia las páginas. Si llegan mejores a mitad de la vuelta, la hoja sigue donde estaba"""
        self.izquierda, self.derecha, self.leido = izquierda, derecha, leido
        self.escaladas.clear()
        if self.va_a_animar:
            self.va_a_animar = False
            self.animacion.start()
        self.update()
    
    def terminar(self):
        self.animacion.stop()
        self.anteriores = None
        self.escaladas.clear()
        self.update()
    
    def esta_animando(self):
        return self.animacion.state() == QVariantAnimation.State.Running
    
    def poner_lomo(self, lomo, ancho):
        """El lomo que se ve entre las tapas desplegadas, o None"""
        self.lomo, self.ancho_lomo = lomo, ancho if lomo else 0
        self.update()
    
    def mostrar_afuera(self, tapas):
        """Muestra las tapas desplegadas, (contratapa, tapa); con None vuelve al libro"""
        self.afuera = tapas
        self.terminar()
    
    def mostrar_3d(self, caras, medidas=None, texto=""):
        """
        Muestra el libro en tres dimensiones; con None vuelve al libro abierto.
        
        Args:
            caras: Diccionario con "tapa", "contratapa" y "lomo" (este puede ser None)
            medidas: (ancho, alto, grosor) en mm
            texto: Lo que se escribe al pie
        """
        if caras:
            self.medidas_3d, self.texto_3d = medidas, texto
        self.caras_3d = caras
        self.setCursor(Qt.CursorShape.OpenHandCursor if caras else Qt.CursorShape.PointingHandCursor)
        self.terminar()
    
    def se_ve_la_tapa(self):
        """En 3D, si está más de frente la tapa que la contratapa"""
        return math.cos(math.radians(self.angulos[0])) > 0
    
    def margen(self):
        return max(MARGEN_MINIMO, min(MARGEN_MAXIMO, self.disponible.height() * 0.045))
    
    def acomodar(self, disponible, zoom, proporcion):
        """Calcula el tamaño de las páginas para que el libro entre en ese lugar"""
        self.disponible, self.zoom, self.proporcion = QSizeF(disponible), zoom, proporcion
        self.escaladas.clear()
        ancho, alto = self.pagina()
        margen = self.margen()
        self.setMinimumSize(int(2 * ancho + 2 * margen), int(alto + 2 * margen))
        self.update()
    
    def pagina(self):
        """Ancho y alto de una página en pantalla"""
        margen = self.margen()
        alto = min(
            self.disponible.height() - 2 * margen, (self.disponible.width() - 2 * margen) / 2 * self.proporcion
        )
        alto = max(80, alto) * self.zoom
        return alto / self.proporcion, alto
    
    # Dibujo
    def _a_medida(self, pixmap, ancho, alto):
        """La página al tamaño exacto de la pantalla: achicarla de una vez se lee mejor"""
        clave = pixmap.cacheKey(), round(ancho, 1), round(alto, 1)
        if clave not in self.escaladas:
            puntos = self.devicePixelRatioF()
            chica = pixmap.scaled(
                max(1, round(ancho * puntos)), max(1, round(alto * puntos)),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self.escaladas[clave] = chica
        return self.escaladas[clave]
    
    def _corrimiento(self, izquierda, derecha, ancho):
        """Con el libro cerrado se ve una sola tapa: esa queda en el centro"""
        return (izquierda is not None) * ancho / 2 - (derecha is not None) * ancho / 2
    
    def paintEvent(self, _evento):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(MESA))
        if self.caras_3d:
            self._dibujar_3d(p)
            return
        if self.afuera:
            self._dibujar_afuera(p)
            return
        if self.izquierda is None and self.derecha is None:
            return
        ancho, alto = self.pagina()
        arriba = (self.height() - alto) / 2
        corrimiento, leido = self._corrimiento(self.izquierda, self.derecha, ancho), self.leido
        avance = self.animacion.currentValue() if self.anteriores and self.esta_animando() else None
        if avance is None:
            fondo_izquierdo, fondo_derecho = self.izquierda, self.derecha
        else:
            corrimiento_antes = self._corrimiento(*self.anteriores, ancho)
            corrimiento = corrimiento_antes + (corrimiento - corrimiento_antes) * avance
            leido = self.leido_antes + (leido - self.leido_antes) * avance
            if self.adelante:
                fondo_izquierdo, fondo_derecho = self.anteriores[0], self.derecha
                frente, dorso, angulo = self.anteriores[1], self.izquierda, avance * math.pi
            else:
                fondo_izquierdo, fondo_derecho = self.izquierda, self.anteriores[1]
                frente, dorso, angulo = self.derecha, self.anteriores[0], (1 - avance) * math.pi
        lomo = self.width() / 2 + corrimiento
        
        lados = [
            lado for lado in ((fondo_izquierdo, -1, leido), (fondo_derecho, 1, 1 - leido)) if lado[0] is not None
        ]
        for dibujar in (self._dibujar_canto, self._dibujar_pagina):  # Primero lo de abajo, de los dos lados
            for pixmap, lado, hojas in lados:
                dibujar(p, pixmap, lado, lomo, arriba, ancho, alto, hojas)
        if avance is not None:
            self._dibujar_hoja(p, frente, dorso, angulo, lomo, arriba, ancho, alto, fondo_izquierdo, fondo_derecho)
    
    def _dibujar_afuera(self, p):
        """Contratapa, lomo y tapa desplegados, como envuelven al libro"""
        ancho, alto = self.pagina()
        entra = (self.width() - 2 * self.margen()) / (ancho * (2 + self.ancho_lomo))
        ancho, alto = ancho * min(1, entra), alto * min(1, entra)
        lomo = self.ancho_lomo * ancho
        izquierda, arriba = (self.width() - 2 * ancho - lomo) / 2, (self.height() - alto) / 2
        for i in range(3, 0, -1):
            p.fillRect(
                QRectF(izquierda - 3 * i, arriba + 2 * i, 2 * ancho + lomo + 6 * i, alto + 2 * i), QColor(0, 0, 0, 22)
            )
        contratapa, tapa = self.afuera
        for pixmap, x in ((contratapa, izquierda), (tapa, izquierda + ancho + lomo)):
            imagen = self._a_medida(pixmap, ancho, alto)
            p.drawPixmap(QRectF(x, arriba, ancho, alto), imagen, QRectF(imagen.rect()))
            # El doblez junto al lomo
            borde, lado = (x + ancho, -1) if x == izquierda else (x, 1)
            self._sombra(p, QRectF(x, arriba, ancho, alto), borde, lado * ancho * 0.03, 60)
        self._dibujar_lomo(p, QRectF(izquierda + ancho, arriba, lomo, alto))
    
    def _dibujar_lomo(self, p, lugar):
        """El lomo, más oscuro hacia los costados: así se ve redondeado"""
        if not self.lomo or lugar.width() < 0.5:
            return
        imagen = self._a_medida(self.lomo, self.ancho_lomo * self.pagina()[0], lugar.height())
        p.drawPixmap(lugar, imagen, QRectF(imagen.rect()))
        degrade = QLinearGradient(lugar.topLeft(), lugar.topRight())
        for donde, fuerza in ((0, 80), (0.35, 0), (0.65, 0), (1, 80)):
            degrade.setColorAt(donde, QColor(0, 0, 0, fuerza))
        p.fillRect(lugar, degrade)
    
    def _dibujar_3d(self, p):
        """El libro cerrado, que se gira arrastrándolo, y sus medidas al pie"""
        ancho, alto, _ = self.medidas_3d
        pagina_ancho, pagina_alto = self.pagina()
        caras = {
            nombre: self._a_medida(pixmap, *((pagina_ancho, pagina_alto) if nombre != "lomo" else (
                pagina_alto * self.medidas_3d[2] / alto, pagina_alto
            ))) if pixmap else None for nombre, pixmap in self.caras_3d.items()
        }
        renglon = self.fontMetrics().height() + 8
        # Se dibuja en lo que se ve: agrandado, el libro se pasa de los bordes sin mover la ventana
        dibujar_libro(
            p, QRectF(self.rect()).adjusted(10, 10, -10, -10 - renglon), caras, self.medidas_3d, *self.angulos, self.zoom
        )
        p.setPen(QColor("#d8d5ce"))
        p.drawText(
            self.rect().adjusted(6, 0, -6, -6), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom), self.texto_3d
        )
    
    def _dibujar_canto(self, p, _pixmap, lado, lomo, arriba, ancho, alto, hojas):
        """El canto de las hojas que hay debajo de una página, y la sombra sobre la mesa"""
        canto = GROSOR * hojas
        for i in range(3, 0, -1):
            largo = ancho + canto + 3 * i
            p.fillRect(QRectF(lomo if lado > 0 else lomo - largo, arriba + 2 * i, largo, alto + 2 * i), QColor(0, 0, 0, 22))
        borde, paso = lomo + lado * ancho, 1.5
        for i in range(int(canto / paso), 0, -1):
            p.fillRect(
                QRectF(borde + (i - 1) * paso if lado > 0 else borde - i * paso, arriba + i * 0.5, paso, alto),
                QColor("#d9d5cb" if i % 2 else "#b9b4a8")
            )
    
    def _dibujar_pagina(self, p, pixmap, lado, lomo, arriba, ancho, alto, _hojas):
        """Una página apoyada, con la sombra del lomo"""
        pagina = QRectF(lomo if lado > 0 else lomo - ancho, arriba, ancho, alto)
        imagen = self._a_medida(pixmap, ancho, alto)
        p.drawPixmap(pagina, imagen, QRectF(imagen.rect()))
        self._sombra(p, pagina, lomo, lado * ancho * 0.12, 70)
    
    def _sombra(self, p, zona, desde, largo, fuerza):
        """Oscurece desde un lugar hacia un costado, cada vez menos"""
        degrade = QLinearGradient(QPointF(desde, 0), QPointF(desde + largo, 0))
        degrade.setColorAt(0, QColor(0, 0, 0, round(fuerza)))
        degrade.setColorAt(0.3, QColor(0, 0, 0, round(fuerza * 0.35)))
        degrade.setColorAt(1, QColor(0, 0, 0, 0))
        franja = QRectF(min(desde, desde + largo), zona.top(), abs(largo), zona.height())
        p.fillRect(franja.intersected(zona), degrade)
    
    def _dibujar_hoja(self, p, frente, dorso, angulo, lomo, arriba, ancho, alto, fondo_izquierdo, fondo_derecho):
        """La hoja en el aire, en tiras: cada una con su altura, su cara y su luz"""
        puntos = curvar_hoja(angulo)
        medio = arriba + alto / 2
        
        # Sombra que proyecta sobre la página de abajo
        punta = puntos[-1][0]
        lado = 1 if punta >= 0 else -1
        if (fondo_derecho if lado > 0 else fondo_izquierdo) is not None:
            abajo = QRectF(lomo if lado > 0 else lomo - ancho, arriba, ancho, alto)
            self._sombra(p, abajo, lomo + punta * ancho, lado * ancho * 0.35, 90 * math.sin(angulo))
        
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)  # Si no, se notan las uniones
        for i in range(len(puntos) - 1):
            (x1, z1, _), (x2, z2, inclinacion) = puntos[i], puntos[i + 1]
            cerca1, cerca2 = DISTANCIA / (DISTANCIA - z1), DISTANCIA / (DISTANCIA - z2)
            desde, hasta = lomo + x1 * cerca1 * ancho, lomo + x2 * cerca2 * ancho
            if abs(hasta - desde) < 0.05:
                continue
            de_frente = math.cos(inclinacion) > 0
            pixmap = frente if de_frente else dorso
            alto_tira = alto * (cerca1 + cerca2) / 2
            # Un poco más ancha, para que no quede una línea entre tira y tira
            tira = QRectF(min(desde, hasta) - 0.6, medio - alto_tira / 2, abs(hasta - desde) + 1.2, alto_tira)
            if pixmap is None:
                p.fillRect(tira, QColor("white"))
            else:
                pagina = self._a_medida(pixmap, ancho, alto)
                largo = pagina.width() / (len(puntos) - 1)
                origen = i * largo if de_frente else pagina.width() - (i + 1) * largo
                p.drawPixmap(tira, pagina, QRectF(origen, 0, largo, pagina.height()))
            oscuro = 120 * (1 - abs(math.cos(inclinacion))) ** 1.2 * (0.7 if de_frente else 1)
            p.fillRect(tira, QColor(0, 0, 0, round(oscuro)))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
    
    # Teclado y mouse
    def keyPressEvent(self, evento):
        tecla = evento.key()
        if tecla in (Qt.Key.Key_Right, Qt.Key.Key_PageDown, Qt.Key.Key_Space, Qt.Key.Key_Down):
            self.pedida.emit(1)
        elif tecla in (Qt.Key.Key_Left, Qt.Key.Key_PageUp, Qt.Key.Key_Backspace, Qt.Key.Key_Up):
            self.pedida.emit(-1)
        elif tecla in (Qt.Key.Key_Home, Qt.Key.Key_End):
            self.extremo_pedido.emit(-1 if tecla == Qt.Key.Key_Home else 1)
        else:
            super().keyPressEvent(evento)
    
    def mousePressEvent(self, evento):
        self.setFocus()
        self.ignorar_doble = False
        if evento.button() != Qt.MouseButton.LeftButton:
            return
        if self.caras_3d:
            self.agarre = evento.position(), self.angulos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        derecha = self._es_derecha(evento.position().x())
        hay_libro = self.izquierda is not None or self.derecha is not None
        if hay_libro and not self.afuera and (self.derecha if derecha else self.izquierda) is None:
            self.mesa_apretada.emit()
            self.ignorar_doble = True
        else:
            self.pedida.emit(1 if derecha else -1)
    
    def _es_derecha(self, x):
        """Si un punto está a la derecha del lomo"""
        return x >= self.width() / 2 + self._corrimiento(self.izquierda, self.derecha, self.pagina()[0])
    
    def contextMenuEvent(self, evento):
        if self.caras_3d or self.afuera or (self.izquierda is None and self.derecha is None):
            return
        derecha = self._es_derecha(evento.pos().x())
        if (self.derecha if derecha else self.izquierda) is None:
            derecha = not derecha  # Con el libro cerrado hay una sola página
        self.menu_pedido.emit("derecha" if derecha else "izquierda", evento.globalPos())
    
    def mouseMoveEvent(self, evento):
        if self.agarre:
            desde, (giro, inclinacion) = self.agarre
            movido = evento.position() - desde
            inclinacion = max(-INCLINACION_MAXIMA, min(INCLINACION_MAXIMA, inclinacion + movido.y() * 0.4))
            self.angulos = (giro + movido.x() * 0.4) % 360, inclinacion
            self.update()
    
    def mouseReleaseEvent(self, evento):
        if self.agarre:
            movido = (evento.position() - self.agarre[0]).manhattanLength()
            self.agarre = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if movido < QApplication.startDragDistance():
                self.clic_en_3d.emit()
                self.ignorar_doble = True
    
    def mouseDoubleClickEvent(self, evento):
        # Dos clics rápidos pasan dos hojas; pero si el primero entró o salió del 3D, el segundo sobra
        if not self.ignorar_doble:
            self.mousePressEvent(evento)
    
    def wheelEvent(self, evento):
        pasos = evento.angleDelta().y()
        if self.caras_3d or evento.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_pedido.emit(10 if pasos > 0 else -10)
        elif self.height() > self.disponible.height() + 1:
            evento.ignore()  # Está agrandado: la rueda desplaza
            return
        elif pasos and not self.esta_animando():
            self.pedida.emit(1 if pasos < 0 else -1)
        evento.accept()
