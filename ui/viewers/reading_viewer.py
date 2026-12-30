"""
Modo lectura: el libro abierto en una ventana grande o en pantalla completa, que se hojea.

Es el mismo visor de la ventana principal (AdvancedViewer), con el libro dibujado en un solo
lienzo para poder animar la hoja que se da vuelta.
"""
import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSizeF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QKeySequence, QLinearGradient, QPainter, QShortcut
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ui.widgets.custom_widgets import pil_a_pixmap
from .advanced_viewer import AdvancedViewer

MESA = "#3b3a38"
DURACION = 650  # Milisegundos que tarda una hoja en darse vuelta
FRANJAS = 60  # En cuántas tiras se dibuja la hoja para que se vea curva
CURVA = 0.75  # Cuánto se adelanta el borde de la hoja respecto del lomo, en radianes
DISTANCIA = 4.5  # Desde dónde se mira, en anchos de página: menos es más perspectiva
MARGEN = 34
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
        self.anteriores = None
        self.escaladas.clear()
        self.update()
    
    def esta_animando(self):
        return self.animacion.state() == QVariantAnimation.State.Running
    
    def acomodar(self, disponible, zoom, proporcion):
        """Calcula el tamaño de las páginas para que el libro entre en ese lugar"""
        self.disponible, self.zoom, self.proporcion = QSizeF(disponible), zoom, proporcion
        self.escaladas.clear()
        ancho, alto = self.pagina()
        self.setMinimumSize(round(2 * ancho + 2 * MARGEN), round(alto + 2 * MARGEN))
        self.update()
    
    def pagina(self):
        """Ancho y alto de una página en pantalla"""
        alto = min(
            self.disponible.height() - 2 * MARGEN, (self.disponible.width() - 2 * MARGEN) / 2 * self.proporcion
        )
        alto = max(80, alto) * self.zoom
        return alto / self.proporcion, alto
    
    # Dibujo
    def _a_medida(self, pixmap, ancho, alto):
        """La página al tamaño exacto de la pantalla: achicarla de una vez se lee mejor"""
        if pixmap.cacheKey() not in self.escaladas:
            puntos = self.devicePixelRatioF()
            chica = pixmap.scaled(
                max(1, round(ancho * puntos)), max(1, round(alto * puntos)),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self.escaladas[pixmap.cacheKey()] = chica
        return self.escaladas[pixmap.cacheKey()]
    
    def _corrimiento(self, izquierda, derecha, ancho):
        """Con el libro cerrado se ve una sola tapa: esa queda en el centro"""
        return (izquierda is not None) * ancho / 2 - (derecha is not None) * ancho / 2
    
    def paintEvent(self, _evento):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(MESA))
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
    
    # Mouse
    def mousePressEvent(self, evento):
        self.setFocus()
        if evento.button() == Qt.MouseButton.LeftButton:
            ancho = self.pagina()[0]
            lomo = self.width() / 2 + self._corrimiento(self.izquierda, self.derecha, ancho)
            self.pedida.emit(1 if evento.position().x() >= lomo else -1)
    
    def wheelEvent(self, evento):
        pasos = evento.angleDelta().y()
        if evento.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_pedido.emit(10 if pasos > 0 else -10)
        elif self.height() > self.disponible.height() + 1:
            evento.ignore()  # Está agrandado: la rueda desplaza
            return
        elif pasos and not self.esta_animando():
            self.pedida.emit(1 if pasos < 0 else -1)
        evento.accept()


class ReadingViewer(AdvancedViewer):
    """El visor del libro, con hojas que se dan vuelta"""
    
    def init_ui(self):
        super().init_ui()
        self.btn_leer.hide()
        self.slider_zoom.setRange(30, 300)
        # Que las flechas del teclado pasen las hojas, y no muevan el zoom ni recorran los botones
        for control in (*self.toolbar_frame.findChildren(QPushButton), self.slider_zoom):
            control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    
    def crear_area_libro(self):
        self.lienzo = LienzoLibro()
        self.lienzo.pedida.connect(lambda sentido: self.go_next() if sentido > 0 else self.go_previous())
        self.lienzo.zoom_pedido.connect(lambda cambio: self.slider_zoom.setValue(self.slider_zoom.value() + cambio))
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(f"QScrollArea {{ background-color: {MESA}; border: none; }}")
        self.scroll_area.setWidget(self.lienzo)
        return self.scroll_area
    
    def aplicar_zoom(self):
        ancho, alto = self.pages[0].size if self.pages else (210, 297)
        self.lienzo.acomodar(self.scroll_area.maximumViewportSize(), self.zoom_level, alto / ancho)
    
    def _adjust_page_heights(self):
        self.aplicar_zoom()
    
    def animar(self, adelante):
        self.lienzo.preparar(adelante)
    
    def poner_imagenes(self, izquierda, derecha, falta_izquierda, falta_derecha):
        self.lienzo.poner(
            *(pil_a_pixmap(imagen) if imagen else None for imagen in (izquierda, derecha)),
            self.current_spread / max(1, self.total_spreads - 1)
        )
    
    def on_ir_a(self):
        super().on_ir_a()
        self.lienzo.setFocus()


class ReadingWindow(QWidget):
    """Ventana del modo lectura. Tapa a la principal hasta que se cierra"""
    
    cerrada = Signal()
    
    def __init__(self, parent=None, calidades=None):
        """
        Args:
            calidades: QComboBox de la ventana principal, para cambiar desde acá la calidad de la vista
        """
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Modo lectura")
        self.resize(1100, 750)
        self.visor = ReadingViewer()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.visor)
        
        barra = self.visor.toolbar_layout
        if calidades:
            combo = QComboBox()
            combo.setModel(calidades.model())
            combo.setCurrentIndex(calidades.currentIndex())
            combo.currentIndexChanged.connect(calidades.setCurrentIndex)
            combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            combo.setToolTip("Calidad de la vista. En una pantalla grande conviene Alta")
            barra.addWidget(QLabel("Calidad:"))
            barra.addWidget(combo)
        self.btn_pantalla = QPushButton()
        self.btn_pantalla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pantalla.setStyleSheet("font-size: 9pt; padding: 3px 8px;")
        self.btn_pantalla.clicked.connect(self.alternar_pantalla_completa)
        barra.addWidget(self.btn_pantalla)
        
        visor = self.visor
        for teclas, funcion in (
            (("Right", "PgDown", "Space", "Down"), visor.go_next), (("Left", "PgUp", "Backspace", "Up"), visor.go_previous),
            (("Home",), visor.go_first), (("End",), visor.go_last),
            (("F11",), self.alternar_pantalla_completa), (("Escape",), self.salir)
        ):
            for tecla in teclas:
                QShortcut(QKeySequence(tecla), self).activated.connect(funcion)
        self.actualizar_boton()
        visor.lienzo.setFocus()
    
    def alternar_pantalla_completa(self):
        # Cambiar solo ese estado: al salir vuelve a estar maximizada o no, como antes
        self.setWindowState(self.windowState() ^ Qt.WindowState.WindowFullScreen)
        self.actualizar_boton()
    
    def actualizar_boton(self):
        self.btn_pantalla.setText("Salir de pantalla completa" if self.isFullScreen() else "Pantalla completa")
        self.btn_pantalla.setToolTip("F11")
    
    def salir(self):
        """Escape: primero sale de la pantalla completa, y después cierra"""
        if self.isFullScreen():
            self.alternar_pantalla_completa()
        else:
            self.close()
    
    def closeEvent(self, evento):
        self.cerrada.emit()
        super().closeEvent(evento)
