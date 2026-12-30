"""
Controles para ajustar una imagen dentro de su página: giro, espejos, escala y posición
"""
from PySide6.QtWidgets import (
    QWidget, QGridLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox, QDoubleSpinBox
)
from PySide6.QtCore import Qt, Signal

from core.image_transform_utils import escala_para
from .custom_widgets import ResetSlider

SIN_AJUSTES = {'rotation': 0, 'flip_h': False, 'flip_v': False, 'scale': 1.0, 'x': 0, 'y': 0}


class ImageAdjustPanel(QWidget):
    """Edita un diccionario de ajustes (ver apply_image_adjustments)"""
    
    cambiado = Signal()
    
    def __init__(self, config=None, parent=None):
        super().__init__(parent)
        self.config = {**SIN_AJUSTES, **(config or {})}
        # Función que retorna (ancho, alto, ancho y alto del marco, cubrir) de la imagen, o None
        self.medidas = lambda: None
        self.init_ui()
        self._mostrar_config()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Deslizador y número para cada valor continuo: clave, nombre, rango, sufijo, pasos por unidad
        self.controles = {}
        for fila, (clave, nombre, minimo, maximo, sufijo, pasos, decimales) in enumerate((
            ('rotation', "Giro:", -180, 180, "°", 1, 1),
            ('scale', "Escala:", 0.1, 5, "x", 100, 2)
        )):
            deslizador = ResetSlider(Qt.Orientation.Horizontal, default_value=int(SIN_AJUSTES[clave] * pasos))
            deslizador.setRange(int(minimo * pasos), int(maximo * pasos))
            deslizador.setToolTip("Clic derecho: volver al valor inicial")
            deslizador.valueChanged.connect(lambda v, c=clave, p=pasos: self._cambiar(c, v / p))
            numero = QDoubleSpinBox()
            numero.setRange(minimo, maximo)
            numero.setDecimals(decimales)
            numero.setSingleStep(1 if pasos == 1 else 0.05)
            numero.setSuffix(sufijo)
            numero.valueChanged.connect(lambda v, c=clave: self._cambiar(c, v))
            layout.addWidget(QLabel(nombre), fila, 0)
            layout.addWidget(deslizador, fila, 1)
            layout.addWidget(numero, fila, 2)
            self.controles[clave] = (deslizador, numero, pasos)
        
        layout.addWidget(QLabel("Espejo:"), 2, 0)
        espejos = QHBoxLayout()
        self.espejos = {}
        for clave, nombre in (('flip_h', "Horizontal"), ('flip_v', "Vertical")):
            check = QCheckBox(nombre)
            check.toggled.connect(lambda v, c=clave: self._cambiar(c, v))
            espejos.addWidget(check)
            self.espejos[clave] = check
        layout.addLayout(espejos, 2, 1, 1, 2)
        
        layout.addWidget(QLabel("Posición:"), 3, 0)
        posicion = QHBoxLayout()
        self.posicion = {}
        for eje, ayuda in (('x', "Positivo: a la derecha"), ('y', "Positivo: hacia abajo")):
            numero = QDoubleSpinBox()
            numero.setRange(-100, 100)
            numero.setDecimals(1)
            numero.setPrefix(f"{eje.upper()}: ")
            numero.setSuffix(" %")
            numero.setToolTip(ayuda)
            numero.valueChanged.connect(lambda v, c=eje: self._cambiar(c, v))
            posicion.addWidget(numero)
            self.posicion[eje] = numero
        layout.addLayout(posicion, 3, 1, 1, 2)
        
        layout.addWidget(QLabel("Ajustar:"), 4, 0)
        modos = QHBoxLayout()
        self.botones_modo = {}
        for modo, nombre, ayuda in (
            ("encajar", "Encajar", "La imagen entra completa"),
            ("cubrir", "Cubrir", "La imagen llena la página; lo que sobra se recorta"),
            ("ancho", "Al ancho", "Ocupa todo el ancho"), ("alto", "Al alto", "Ocupa todo el alto")
        ):
            boton = QPushButton(nombre)
            boton.setToolTip(ayuda)
            boton.setMinimumWidth(40)
            boton.clicked.connect(lambda _, m=modo: self.ajustar(m))
            modos.addWidget(boton)
            self.botones_modo[modo] = boton
        layout.addLayout(modos, 4, 1, 1, 2)
        
        botones = QHBoxLayout()
        self.btn_centrar = QPushButton("Centrar")
        self.btn_centrar.clicked.connect(lambda: self.mover(0, 0))
        botones.addWidget(self.btn_centrar)
        self.btn_restablecer = QPushButton("Restablecer todo")
        self.btn_restablecer.clicked.connect(self.restablecer)
        botones.addWidget(self.btn_restablecer)
        layout.addLayout(botones, 5, 1, 1, 2)
        layout.setColumnStretch(1, 1)
    
    def set_config(self, config):
        """Muestra otros ajustes, sin emitir la señal"""
        self.config = {**SIN_AJUSTES, **(config or {})}
        self._mostrar_config()
    
    def mover(self, x, y):
        """Cambia la posición, en % de la página; se limita al rango de los controles"""
        self.config['x'] = round(max(-100, min(100, x)), 1)
        self.config['y'] = round(max(-100, min(100, y)), 1)
        self._mostrar_config()
        self.cambiado.emit()
    
    def ajustar(self, modo):
        """Centra la imagen y le da el tamaño del modo elegido (ver escala_para)"""
        medidas = self.medidas()
        if medidas:
            *tamanos, cubrir = medidas
            escala = escala_para(modo, *tamanos, giro=self.config['rotation'], cubrir=cubrir)
            self.config['scale'] = max(0.1, min(5, escala))
            self.mover(0, 0)
    
    def restablecer(self):
        """Vuelve a los valores iniciales"""
        self.set_config(None)
        self.cambiado.emit()
    
    def _cambiar(self, clave, valor):
        self.config[clave] = valor
        self._mostrar_config()
        self.cambiado.emit()
    
    def _mostrar_config(self):
        """Pasa la configuración a los controles"""
        valores = []
        for clave, (deslizador, numero, pasos) in self.controles.items():
            valores += [(deslizador, round(self.config[clave] * pasos)), (numero, self.config[clave])]
        valores += [(self.posicion[eje], self.config[eje]) for eje in self.posicion]
        for control, valor in valores:
            control.blockSignals(True)
            control.setValue(valor)
            control.blockSignals(False)
        for clave, check in self.espejos.items():
            check.blockSignals(True)
            check.setChecked(self.config[clave])
            check.blockSignals(False)
