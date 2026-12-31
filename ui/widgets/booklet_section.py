"""
Widget para la sección de opciones de booklet
"""
import math

from PySide6.QtWidgets import QComboBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QStyle, QToolButton, QVBoxLayout
from PySide6.QtCore import QSize, Signal

from core.formatos import ARMADOS, HOJAS_LIBRO, clave_armado, medida_libro, nombre_libro, patrones
from .format_diagram import FormatDiagram


class BookletSection(QGroupBox):
    """Sección de opciones de booklet"""
    
    # Señales
    options_changed = Signal()
    help_requested = Signal()
    comparar_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__("Opciones de Booklet", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout(self)
        
        self.hoja_combo = QComboBox()
        self.hoja_combo.setToolTip("La hoja que vas a poner en la impresora")
        for clave, hoja in HOJAS_LIBRO.items():
            self.hoja_combo.addItem(hoja.nombre, clave)
        self.btn_ayuda = QToolButton()
        self.btn_ayuda.setAutoRaise(True)
        self.btn_ayuda.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxQuestion))
        self.btn_ayuda.setIconSize(QSize(20, 20))
        self.btn_ayuda.setToolTip("Cómo imprimir, cortar y doblar este libro, y todos los tamaños (F1)")
        self.btn_ayuda.setAccessibleName("Ayuda")
        self.btn_ayuda.clicked.connect(self.help_requested.emit)
        self.type_combo = QComboBox()
        self._agregar_fila(layout, "Imprimir en:", self.hoja_combo, QLabel("Libro:"), self.type_combo, self.btn_ayuda)
        
        self.pattern_combo = QComboBox()
        self.btn_comparar = QPushButton("Comparar...")
        self.btn_comparar.setToolTip("Ver cuántas hojas y cuadernillos salen con cada patrón")
        self.btn_comparar.clicked.connect(self.comparar_requested.emit)
        self._agregar_fila(layout, "Patrón:", self.pattern_combo, self.btn_comparar)
        
        self.dibujo = FormatDiagram()
        layout.addWidget(self.dibujo)
        
        # Valores predeterminados: libro A5 en hoja A4, con 8 hojas por cuadernillo
        self._llenar(self.type_combo, [nombre_libro(f) for f in HOJAS_LIBRO["a4"].formatos], 0)
        self.actualizar_opciones_patron(32)
        self.hoja_combo.currentIndexChanged.connect(self.on_hoja_changed)
        self.type_combo.currentIndexChanged.connect(self.on_type_changed)
        self.pattern_combo.currentIndexChanged.connect(self.on_pattern_changed)
        self.formato = self.get_formato()
    
    @staticmethod
    def _agregar_fila(layout, etiqueta, *controles):
        fila = QHBoxLayout()
        label = QLabel(etiqueta)
        label.setMinimumWidth(74)
        fila.addWidget(label)
        # El último desplegable de la fila ocupa el espacio que sobra
        combos = [control for control in controles if isinstance(control, QComboBox)]
        for control in controles:
            fila.addWidget(control, int(control is combos[-1]))
        layout.addLayout(fila)
    
    @staticmethod
    def _llenar(combo, textos, elegido):
        """Cambia las opciones de un combo sin avisar"""
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(textos)
        combo.setCurrentIndex(elegido)
        combo.blockSignals(False)
    
    def on_hoja_changed(self):
        """Ofrece los libros que da la hoja, y mantiene el elegido y su cuadernillo si se puede"""
        formatos, firma = HOJAS_LIBRO[self.get_hoja()].formatos, self.get_firma()
        # Si esa hoja no lo da, el más parecido: primero que esté igual de parado, y después por tamaño
        ancho, alto = medida_libro(self.formato)
        
        def diferencia(i):
            otro_ancho, otro_alto = medida_libro(formatos[i])
            return (otro_ancho > otro_alto) != (ancho > alto), abs(math.log(otro_ancho * otro_alto / (ancho * alto)))
        
        parecido = min(range(len(formatos)), key=diferencia)
        self._llenar(self.type_combo, [nombre_libro(f) for f in formatos], parecido)
        self.actualizar_opciones_patron(firma)
        self._avisar()
    
    def on_type_changed(self):
        """Manejador cuando cambia el libro"""
        self.actualizar_opciones_patron()
        self._avisar()
    
    def on_pattern_changed(self):
        """Manejador cuando cambia el patrón"""
        self._avisar()
    
    def _avisar(self):
        self.formato = self.get_formato()
        self.dibujo.mostrar(self.formato, self.get_hoja())
        self.options_changed.emit()
    
    def actualizar_opciones_patron(self, firma=0):
        """Ofrece los cuadernillos del libro elegido, y elige el más parecido a 'firma' páginas"""
        opciones = self.get_patrones()
        parecido = min(range(len(opciones)), key=lambda i: abs(opciones[i][1] - firma))
        self._llenar(self.pattern_combo, [texto for texto, _ in opciones], parecido)
    
    def get_hoja(self):
        """Retorna la hoja para imprimir: clave de HOJAS_LIBRO"""
        return self.hoja_combo.currentData()
    
    def get_formato(self):
        """Retorna el tamaño del libro: uno de los formatos de la hoja (ver formatos.py)"""
        return HOJAS_LIBRO[self.get_hoja()].formatos[self.type_combo.currentIndex()]
    
    def get_patrones(self):
        """Patrones del formato elegido: lista de (texto, páginas por cuadernillo)"""
        return patrones(self.get_formato(), self.get_hoja())
    
    def get_firma(self):
        """Páginas por cuadernillo del patrón elegido"""
        return self.get_patrones()[self.pattern_combo.currentIndex()][1]
    
    def lleva_corte(self):
        """Indica si hay que cortar la hoja, además de doblarla"""
        return ARMADOS[clave_armado(self.get_formato(), self.get_hoja())].cantidad_piezas > 1
    
    def set_hoja(self, clave):
        """Establece la hoja para imprimir; una desconocida deja A4"""
        self.hoja_combo.setCurrentIndex(max(0, self.hoja_combo.findData(clave)))
    
    def set_type_index(self, index):
        """Establece el tipo por índice"""
        if 0 <= index < self.type_combo.count():
            self.type_combo.setCurrentIndex(index)
    
    def set_pattern_index(self, index):
        """Establece el patrón por índice"""
        if 0 <= index < self.pattern_combo.count():
            self.pattern_combo.setCurrentIndex(index)
    
    def get_type_index(self):
        """Retorna el índice del tipo"""
        return self.type_combo.currentIndex()
    
    def get_pattern_index(self):
        """Retorna el índice del patrón"""
        return self.pattern_combo.currentIndex()
