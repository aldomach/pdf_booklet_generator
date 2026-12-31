"""
Franja de miniaturas de páginas que se ordenan arrastrándolas, también de una franja a otra
"""
from PySide6.QtCore import QMimeData, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPen, QTransform
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate

from ui.widgets.custom_widgets import pil_a_pixmap

PAGINA = Qt.ItemDataRole.UserRole
CELDA = QSize(112, 156)
# Uno por archivo, para reconocer de dónde viene cada página
COLORES = ("#2b88d8", "#e07b00", "#3a9d4a", "#a64ac9", "#c9302c", "#00a3a3", "#b59a00", "#d6568b")


def color_de(archivo):
    return QColor(COLORES[archivo % len(COLORES)])


class _Dibujo(QStyledItemDelegate):
    """Miniatura, y debajo el lugar que ocupa y de dónde viene"""
    
    def sizeHint(self, _opcion, _indice):
        return CELDA
    
    def paint(self, p, opcion, indice):
        franja, (archivo, numero, giro) = self.parent(), indice.data(PAGINA)
        elegida = bool(opcion.state & QStyle.StateFlag.State_Selected)
        celda = opcion.rect.adjusted(3, 3, -3, -3)
        p.save()
        if elegida:
            p.fillRect(celda, opcion.palette.highlight())
        lugar = QRect(celda.left() + 5, celda.top() + 5, celda.width() - 10, celda.height() - 27)
        imagen = franja.miniatura(archivo, numero)
        medida = QSize(70, 99)
        if imagen:
            pixmap = pil_a_pixmap(imagen)
            pixmap = pixmap.transformed(QTransform().rotate(giro)) if giro else pixmap
            medida = pixmap.size()
        hoja = QRect(QPoint(0, 0), medida.scaled(lugar.size(), Qt.AspectRatioMode.KeepAspectRatio))
        hoja.moveCenter(lugar.center())
        if imagen:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(hoja, pixmap)
        else:
            p.fillRect(hoja, Qt.GlobalColor.white)
        p.setPen(QPen(Qt.GlobalColor.gray, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(hoja)
        p.fillRect(QRect(hoja.left(), hoja.bottom() - 3, hoja.width() + 1, 4), color_de(archivo))
        p.setPen(opcion.palette.highlightedText().color() if elegida else opcion.palette.text().color())
        pie = QRect(celda.left(), celda.bottom() - 19, celda.width(), 18)
        p.drawText(pie, Qt.AlignmentFlag.AlignCenter, franja.texto(indice.row()))
        p.restore()


class FranjaPaginas(QListWidget):
    """
    Lista de páginas: cada una es (archivo, número, giro). No cambia sola: avisa lo que pide el
    usuario, y la ventana le pasa cómo queda con mostrar().
    """
    soltadas = Signal(object, list, int)  # franja de donde vienen, filas, lugar donde van
    quitar_pedido = Signal()
    
    def __init__(self, miniatura, en_renglones=False, parent=None):
        """
        Args:
            miniatura: Función (archivo, número) -> imagen, o None si todavía no está
            en_renglones: True si sigue abajo cuando no entran; False para un solo renglón
        """
        super().__init__(parent)
        self.miniatura, self.en_renglones = miniatura, en_renglones
        self.marca = None  # Lugar donde caería lo que se está arrastrando
        self.vacia = ""
        self.setItemDelegate(_Dibujo(self))
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(en_renglones)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDropIndicatorShown(False)  # Se dibuja la propia, entre dos páginas
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        if en_renglones:
            self.setMinimumHeight(CELDA.height() + 8)
        else:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            self.setFixedHeight(CELDA.height() + self.horizontalScrollBar().sizeHint().height() + 6)
    
    def paginas(self):
        return [self.item(i).data(PAGINA) for i in range(self.count())]
    
    def mostrar(self, paginas, elegidas=None):
        """Muestra esas páginas sin perder el lugar; 'elegidas' son las filas que quedan seleccionadas"""
        while self.count() > len(paginas):
            self.takeItem(self.count() - 1)
        for i, pagina in enumerate(paginas):
            if i == self.count():
                self.addItem(QListWidgetItem())
            if self.item(i).data(PAGINA) != pagina:
                self.item(i).setData(PAGINA, pagina)
        if elegidas is not None:
            self.clearSelection()
            for fila in elegidas:
                self.item(fila).setSelected(True)
        self.viewport().update()
    
    def elegidas(self):
        """Filas seleccionadas, en orden"""
        return sorted(indice.row() for indice in self.selectedIndexes())
    
    def texto(self, fila):
        numero = self.item(fila).data(PAGINA)[1]
        return f"{fila + 1}  (pág. {numero})" if self.en_renglones else str(numero)
    
    # Arrastrar
    def lugar_en(self, punto):
        """Entre qué páginas cae un punto: el lugar que tendría la primera que se suelte ahí"""
        filas = [(self.visualRect(self.model().index(i, 0)), i) for i in range(self.count())]
        renglon = [(r, i) for r, i in filas if r.top() <= punto.y() <= r.bottom()] if self.en_renglones else filas
        for r, i in renglon:
            if punto.x() < r.center().x():
                return i
        if renglon:
            return renglon[-1][1] + 1
        return 0 if filas and punto.y() < filas[0][0].top() else len(filas)
    
    def startDrag(self, _acciones):
        filas = self.elegidas()
        if not filas:
            return
        arrastre, datos = QDrag(self), QMimeData()
        datos.setData("application/x-pdfbooklet-paginas", b"")
        arrastre.setMimeData(datos)
        actual = self.currentRow() if self.currentRow() in filas else filas[0]
        muestra = self.viewport().grab(self.visualRect(self.model().index(actual, 0)))
        if len(filas) > 1:
            p = QPainter(muestra)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setBrush(QColor("#c9302c"))
            p.setPen(Qt.GlobalColor.white)
            circulo = QRect(6, 6, 32, 32)
            p.drawEllipse(circulo)
            p.drawText(circulo, Qt.AlignmentFlag.AlignCenter, str(len(filas)))
            p.end()
        arrastre.setPixmap(muestra)
        arrastre.setHotSpot(QPoint(CELDA.width() // 2, CELDA.height() // 2))
        arrastre.exec(Qt.DropAction.CopyAction)
    
    @staticmethod
    def _origen(evento):
        return evento.source()
    
    def dragEnterEvent(self, evento):
        self._aceptar(evento)
    
    def dragMoveEvent(self, evento):
        super().dragMoveEvent(evento)  # Se desplaza sola al llegar a un borde
        self._aceptar(evento)
    
    def _aceptar(self, evento):
        if not isinstance(self._origen(evento), FranjaPaginas):
            evento.ignore()
            return
        self._marcar(self.lugar_en(evento.position().toPoint()))
        evento.setDropAction(Qt.DropAction.CopyAction)
        evento.accept()
    
    def dragLeaveEvent(self, evento):
        self._marcar(None)
        super().dragLeaveEvent(evento)
    
    def dropEvent(self, evento):
        origen, lugar = self._origen(evento), self.lugar_en(evento.position().toPoint())
        self._marcar(None)
        self.stopAutoScroll()
        self.setState(QAbstractItemView.State.NoState)
        if isinstance(origen, FranjaPaginas):
            evento.setDropAction(Qt.DropAction.CopyAction)
            evento.accept()
            self.soltadas.emit(origen, origen.elegidas(), lugar)
    
    def _marcar(self, lugar):
        self.marca = lugar
        self.viewport().update()
    
    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.quitar_pedido.emit()
        else:
            super().keyPressEvent(evento)
    
    def wheelEvent(self, evento):
        """La rueda recorre también las franjas de un solo renglón; al llegar a la punta, sigue la ventana"""
        barra, paso = self.horizontalScrollBar(), evento.angleDelta().y()
        if self.en_renglones or not paso:
            super().wheelEvent(evento)
            return
        antes = barra.value()
        barra.setValue(antes - paso)
        evento.setAccepted(barra.value() != antes)
    
    def paintEvent(self, evento):
        super().paintEvent(evento)
        p = QPainter(self.viewport())
        if not self.count() and self.vacia:
            p.setPen(self.palette().text().color())
            p.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.vacia)
        if self.marca is not None:
            if not self.count():
                r, x = QRect(4, 0, 4, CELDA.height()), 6
            elif self.marca < self.count():
                r = self.visualRect(self.model().index(self.marca, 0))
                x = r.left()
            else:
                r = self.visualRect(self.model().index(self.count() - 1, 0))
                x = r.right()
            p.fillRect(QRect(max(0, x - 2), r.top() + 2, 5, r.height() - 4), self.palette().highlight())
