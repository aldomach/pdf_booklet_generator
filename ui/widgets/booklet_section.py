"""
Widget para la sección de opciones de booklet
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton
from PySide6.QtCore import Signal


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
        layout = QVBoxLayout()
        
        help_button = QPushButton("Ayuda")
        help_button.setMaximumWidth(60)
        help_button.setMaximumHeight(25)
        help_button.setStyleSheet("""
            QPushButton {
                background-color: #0066cc;
                color: white;
                font-weight: bold;
                border-radius: 4px;
                font-size: 11px;
                padding: 4px;
            }
            QPushButton:hover {
                background-color: #0052a3;
            }
        """)
        help_button.clicked.connect(self.help_requested.emit)
        # Fila Tipo: etiqueta a la izquierda del combo
        row_type = QHBoxLayout()
        self.type_label = QLabel("Tipo:")
        self.type_label.setMinimumWidth(60)
        row_type.addWidget(self.type_label)
        
        self.type_combo = QComboBox()
        self.type_combo.addItems([
            "Libro (A5) (14,8 × 21 cm)",
            "Libro (A6) (10,5 × 14,8 cm)",
            "Pocket (A7) (7,4 × 10,5 cm)",
            "Mini (A8) (5,2 × 7,4 cm)"
        ])
        self.type_combo.currentIndexChanged.connect(self.on_type_changed)
        row_type.addWidget(self.type_combo, 1)
        row_type.addWidget(help_button)
        
        layout.addLayout(row_type)
        
        # Fila Patrón: etiqueta a la izquierda del combo
        row_pattern = QHBoxLayout()
        self.pattern_label = QLabel("Patrón:")
        self.pattern_label.setMinimumWidth(60)
        row_pattern.addWidget(self.pattern_label)
        
        self.pattern_combo = QComboBox()
        self.pattern_combo.currentIndexChanged.connect(self.on_pattern_changed)
        row_pattern.addWidget(self.pattern_combo, 1)
        self.btn_comparar = QPushButton("Comparar...")
        self.btn_comparar.setToolTip("Ver cuántas hojas y cuadernillos salen con cada patrón")
        self.btn_comparar.clicked.connect(self.comparar_requested.emit)
        row_pattern.addWidget(self.btn_comparar)
        
        layout.addLayout(row_pattern)
        
        self.setLayout(layout)
        
        # Inicializar opciones - VALORES PREDETERMINADOS
        self.type_combo.setCurrentIndex(0)  # "Libro (A5)"
        self.actualizar_opciones_patron()
        self.pattern_combo.setCurrentIndex(7)  # "8 hojas A4 (32 páginas)"
    
    def on_type_changed(self):
        """Manejador cuando cambia el tipo"""
        self.actualizar_opciones_patron()
        self.options_changed.emit()
    
    def on_pattern_changed(self):
        """Manejador cuando cambia el patrón"""
        self.options_changed.emit()
    
    def actualizar_opciones_patron(self):
        """Actualiza las opciones de patrón según el tipo seleccionado"""
        modo = self.type_combo.currentText()
        self.pattern_combo.clear()
        
        # Desconectar temporalmente la señal
        try:
            self.pattern_combo.currentIndexChanged.disconnect(self.on_pattern_changed)
        except:
            pass
        
        if "Libro (A6)" in modo:
            self.pattern_combo.addItems([
                "1 hoja A4 (8 páginas)",
                "2 hojas A4 (16 páginas)",
                "3 hojas A4 (24 páginas)",
                "4 hojas A4 (32 páginas)"
            ])
        elif "Libro (A5)" in modo:
            self.pattern_combo.addItems([
                "1 hoja A4 (4 páginas)",
                "2 hojas A4 (8 páginas)",
                "3 hojas A4 (12 páginas)",
                "4 hojas A4 (16 páginas)",
                "5 hojas A4 (20 páginas)",
                "6 hojas A4 (24 páginas)",
                "7 hojas A4 (28 páginas)",
                "8 hojas A4 (32 páginas)"
            ])
        elif "Pocket (A7)" in modo:
            self.pattern_combo.addItems([
                "1 hoja A4 (16 páginas)",
                "2 hojas A4 (32 páginas)"
            ])
        elif "Mini (A8)" in modo:
            self.pattern_combo.addItems([
                "1 hoja A4 (32 páginas)"
            ])
        
        self.pattern_combo.setCurrentIndex(0)
        
        # Reconectar la señal
        self.pattern_combo.currentIndexChanged.connect(self.on_pattern_changed)
    
    def get_type(self):
        """Retorna el tipo seleccionado"""
        return self.type_combo.currentText()
    
    def get_formato(self):
        """Retorna el formato corto seleccionado: A5, A6, A7 o A8"""
        return self.type_combo.currentText().split('(')[1].split(')')[0]
    
    def get_pattern_text(self):
        """Retorna el texto del patrón seleccionado"""
        return self.pattern_combo.currentText()
    
    def get_patrones(self):
        """Patrones del formato elegido: lista de (texto, páginas por cuadernillo)"""
        textos = [self.pattern_combo.itemText(i) for i in range(self.pattern_combo.count())]
        return [(texto, int(texto.split('(')[1].split()[0])) for texto in textos]
    
    def get_firma_size(self):
        """Obtiene el tamaño de firma desde el combo de patrón"""
        current_option = self.pattern_combo.currentText()
        if "8" in current_option:
            return 8
        elif "16" in current_option:
            return 16
        elif "24" in current_option:
            return 24
        elif "32" in current_option:
            return 32
        elif "64" in current_option:
            return 64
        else:
            return 8
    
    def get_candidato(self):
        """Obtiene el candidato desde el combo de patrón"""
        try:
            return int(self.pattern_combo.currentText().split('(')[1].split()[0])
        except:
            return 4
    
    def set_type_index(self, index):
        """Establece el tipo por índice"""
        self.type_combo.setCurrentIndex(index)
    
    def set_pattern_index(self, index):
        """Establece el patrón por índice"""
        self.pattern_combo.setCurrentIndex(index)
    
    def get_type_index(self):
        """Retorna el índice del tipo"""
        return self.type_combo.currentIndex()
    
    def get_pattern_index(self):
        """Retorna el índice del patrón"""
        return self.pattern_combo.currentIndex()

    def get_doc_capacity(self):
        """
        Retorna la capacidad nominal del patrón seleccionado (ej: 32).
        Útil para generar páginas ficticias si no hay un PDF cargado.
        """
        txt = self.pattern_combo.currentText()
        try:
            start = txt.find('(')
            if start != -1:
                sub = txt[start+1:] # "32 páginas)"
                parts = sub.split() # ["32", "páginas)"]
                # Sometimes it might be "4 páginas" or "X páginas"
                # Check parts[0] is digit
                val = parts[0]
                if val.isdigit():
                    return int(val)
        except:
            pass
        return 16 # Default fallback