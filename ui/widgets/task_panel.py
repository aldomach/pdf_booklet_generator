"""
Avisos de los trabajos en curso: qué se está haciendo, cuánto falta y un botón para cancelar
"""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QWidget
from PySide6.QtCore import QTimer, Signal


class TaskPanel(QWidget):
    """Franja de alto fijo, debajo de la vista previa: así nada se corre al aparecer un aviso"""
    
    cancelar = Signal(str)
    DEMORA = 400  # ms: lo que termina antes no se anuncia, para que no parpadee
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.filas = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        self.setFixedHeight(28)
        
        # Resultado del último trabajo; se borra solo
        self.aviso = QLabel()
        layout.addWidget(self.aviso)
        self.borrar_aviso = QTimer(self)
        self.borrar_aviso.setSingleShot(True)
        self.borrar_aviso.setInterval(20000)
        self.borrar_aviso.timeout.connect(self.aviso.clear)
    
    def avisar(self, texto):
        """Muestra un resultado por unos segundos"""
        self.aviso.setText(texto)
        self.aviso.setToolTip(texto)
        self.borrar_aviso.start()
    
    def empezar(self, clave, texto):
        self.terminar(clave)
        if clave == "generar":
            self.aviso.clear()
        fila = QWidget()
        layout = QHBoxLayout(fila)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel(f"⏳ {texto}"))
        barra = QProgressBar()
        barra.setRange(0, 0)  # Animación continua hasta conocer el total
        layout.addWidget(barra, 1)
        boton = QPushButton("Cancelar")
        boton.clicked.connect(lambda: self.cancelar.emit(clave))
        layout.addWidget(boton)
        self.layout().addWidget(fila)
        self.filas[clave] = (fila, barra)
        fila.hide()
        QTimer.singleShot(self.DEMORA, lambda: self._mostrar(clave, fila))
    
    def _mostrar(self, clave, fila):
        if clave in self.filas and self.filas[clave][0] is fila:
            fila.show()
    
    def avanzar(self, clave, hecho, total):
        if clave in self.filas and total:
            barra = self.filas[clave][1]
            barra.setRange(0, total)
            barra.setValue(hecho)
    
    def terminar(self, clave):
        if clave in self.filas:
            fila = self.filas.pop(clave)[0]
            self.layout().removeWidget(fila)
            fila.deleteLater()
