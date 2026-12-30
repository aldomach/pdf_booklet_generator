"""
Widget para la sección de creación de PDF
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel, QComboBox, QSpinBox, QWidget
from PySide6.QtCore import Signal


class OutputSection(QGroupBox):
    """Sección de creación de PDF"""
    
    # Señales
    generate_requested = Signal()
    lines_changed = Signal()
    tapas_changed = Signal()
    hoja_changed = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__("Crear PDF", parent)
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        
        # Fila 1: Líneas de corte y doblado
        row_lines = QHBoxLayout()
        row_lines.addWidget(QLabel("Líneas:"))
        self.fold_checkbox = QCheckBox("Doblado")
        self.fold_checkbox.setChecked(True)
        self.fold_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.fold_checkbox)
        
        self.cut_checkbox = QCheckBox("Corte")
        self.cut_checkbox.setChecked(True)
        self._corte_preferido = True  # Se restaura al salir de A5, que no usa corte
        self.cut_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.cut_checkbox)
        
        self.border_checkbox = QCheckBox("Bordes pág.")
        self.border_checkbox.setChecked(False)
        self.border_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.border_checkbox)

        row_lines.addStretch()
        layout.addLayout(row_lines)
        
        # Fila 2: Checkbox Anverso/Reverso
        self.anverso_reverso_checkbox = QCheckBox("Anverso y reverso por separado")
        self.anverso_reverso_checkbox.setChecked(False)
        self.anverso_reverso_checkbox.toggled.connect(self.on_anverso_reverso_toggled)
        fila_caras = QHBoxLayout()
        fila_caras.addWidget(self.anverso_reverso_checkbox)
        
        # Fila 3: Checkbox Reverso Inverso
        self.reverso_inverso_checkbox = QCheckBox("Reverso en orden inverso")
        self.reverso_inverso_checkbox.setChecked(True)  # Solo cuenta si se separan las caras
        self.reverso_inverso_checkbox.setEnabled(False)
        fila_caras.addWidget(self.reverso_inverso_checkbox)
        fila_caras.addStretch()
        layout.addLayout(fila_caras)
        
        # Tapas: dónde se guardan. Las filas se muestran solo cuando hacen falta
        self.fila_tapas = QWidget()
        row_tapas = QHBoxLayout(self.fila_tapas)
        row_tapas.setContentsMargins(0, 0, 0, 0)
        row_tapas.addWidget(QLabel("Tapas:"))
        self.combo_tapas = QComboBox()
        self.combo_tapas.addItem("Dentro del libro", "libro")
        self.combo_tapas.addItem("En un PDF aparte, abiertas en un pliego", "aparte")
        self.combo_tapas.setToolTip("El pliego lleva contratapa, lomo (si lo agregaste) y tapa en una sola hoja")
        self.combo_tapas.currentIndexChanged.connect(self.on_tapas_changed)
        row_tapas.addWidget(self.combo_tapas, 1)
        layout.addWidget(self.fila_tapas)
        
        self.check_lomo = QCheckBox("Lomo solo, en una hoja al final del mismo PDF")
        layout.addWidget(self.check_lomo)
        
        self.fila_hoja = QWidget()
        row_hoja = QHBoxLayout(self.fila_hoja)
        row_hoja.setContentsMargins(0, 0, 0, 0)
        row_hoja.addWidget(QLabel("Hoja del pliego:"))
        self.combo_hoja = QComboBox()
        self.combo_hoja.setToolTip("Una hoja más grande deja borde para doblar y pegar")
        self.combo_hoja.currentIndexChanged.connect(
            lambda: self.hoja_changed.emit(self.combo_hoja.currentData())
        )
        row_hoja.addWidget(self.combo_hoja, 1)
        layout.addWidget(self.fila_hoja)
        # PDF para gráfica
        fila_grafica = QHBoxLayout()
        self.check_grafica = QCheckBox("Además, PDF para gráfica")
        self.check_grafica.setToolTip(
            "Las páginas sueltas y en orden, a tamaño final, con sangrado y marcas de corte"
        )
        fila_grafica.addWidget(self.check_grafica)
        fila_grafica.addStretch()
        self.medidas_grafica = QWidget()
        fila_medidas = QHBoxLayout(self.medidas_grafica)
        fila_medidas.setContentsMargins(0, 0, 0, 0)
        self.spin_sangrado, self.spin_margen = QSpinBox(), QSpinBox()
        for nombre, spin, valor, maximo, ayuda in (
            ("Sangrado:", self.spin_sangrado, 3, 10, "Cuánto sigue el dibujo más allá del corte"),
            ("Margen:", self.spin_margen, 0, 20, "Margen de seguridad: aleja el texto del corte. No achica las tapas")
        ):
            spin.setRange(0, maximo)
            spin.setValue(valor)
            spin.setSuffix(" mm")
            spin.setToolTip(ayuda)
            fila_medidas.addWidget(QLabel(nombre))
            fila_medidas.addWidget(spin)
        self.medidas_grafica.hide()
        self.check_grafica.toggled.connect(self.medidas_grafica.setVisible)
        fila_grafica.addWidget(self.medidas_grafica)
        layout.addLayout(fila_grafica)
        self.hay_tapas = self.hay_lomo = False
        self._mostrar_filas_tapas()
        
        # Fila 4: Abrir PDF + Botón Generar
        row_bottom = QHBoxLayout()
        
        self.open_checkbox = QCheckBox("Abrir PDF")
        self.open_checkbox.setChecked(True)
        row_bottom.addWidget(self.open_checkbox)
        
        self.check_nitido = QCheckBox("Texto nítido")
        self.check_nitido.setToolTip(
            "Usa las páginas originales en lugar de convertirlas en imagen: el texto sale nítido a\n"
            "cualquier tamaño, y el archivo es mucho más liviano y rápido de crear.\n"
            "Si un PDF no lo permite, se guarda como imagen."
        )
        row_bottom.addWidget(self.check_nitido)
        row_bottom.addStretch()
        
        self.process_button = QPushButton("Generar PDF Booklet")
        self.process_button.clicked.connect(self.on_generate_clicked)
        self.process_button.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                font-weight: bold;
                padding: 8px 20px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
            QPushButton:disabled {
                background-color: #95a5a6;
            }
        """)
        row_bottom.addWidget(self.process_button)
        layout.addLayout(row_bottom)
         
        self.setLayout(layout)
    
    def on_anverso_reverso_toggled(self, checked):
        """Manejador cuando se activa/desactiva anverso/reverso"""
        self.reverso_inverso_checkbox.setEnabled(checked)
    
    def set_generando(self, generando):
        """Deshabilita el botón mientras se genera un libro"""
        self.process_button.setEnabled(not generando)
        self.process_button.setText("Generando..." if generando else "Generar PDF Booklet")
    
    def on_generate_clicked(self):
        """Manejador cuando se hace clic en generar"""
        self.generate_requested.emit()
    
    # Configuración
    def get_opciones(self):
        """Opciones de esta sección, para guardar en la configuración"""
        return {
            "cut_line": self.get_cut_preference(),
            "fold_line": self.is_fold_enabled(),
            "bordes": self.border_checkbox.isChecked(),
            "separar_caras": self.is_split_enabled(),
            "reverso_al_reves": self.reverso_inverso_checkbox.isChecked(),
            "abrir_pdf": self.should_open_pdf(),
            "nitido": self.check_nitido.isChecked(),
            "salida_tapas": self.get_opciones_tapas(),
            "grafica": {
                "crear": self.check_grafica.isChecked(),
                "sangrado": self.spin_sangrado.value(), "margen": self.spin_margen.value()
            }
        }
    
    def set_opciones(self, opciones):
        """Restaura las opciones; las que faltan vuelven a su valor inicial"""
        self.set_cut_enabled(opciones.get("cut_line", True))
        self.set_fold_enabled(opciones.get("fold_line", True))
        self.border_checkbox.setChecked(opciones.get("bordes", False))
        self.set_split_enabled(opciones.get("separar_caras", False))
        self.reverso_inverso_checkbox.setChecked(opciones.get("reverso_al_reves", True))
        self.set_open_pdf(opciones.get("abrir_pdf", True))
        self.check_nitido.setChecked(opciones.get("nitido", False))
        self.set_opciones_tapas(opciones.get("salida_tapas", {}))
        grafica = opciones.get("grafica", {})
        self.check_grafica.setChecked(grafica.get("crear", False))
        self.spin_sangrado.setValue(grafica.get("sangrado", 3))
        self.spin_margen.setValue(grafica.get("margen", 0))
    
    def get_grafica(self):
        """Retorna (sangrado, margen) en mm, o None si no se quiere el PDF para gráfica"""
        return (self.spin_sangrado.value(), self.spin_margen.value()) if self.check_grafica.isChecked() else None
    
    # Métodos de tapas
    def on_tapas_changed(self):
        self._mostrar_filas_tapas()
        self.tapas_changed.emit()
    
    def actualizar_tapas(self, hay_tapas, hay_lomo, hojas, hoja_elegida):
        """
        Muestra las opciones que corresponden a las tapas configuradas.
        
        Args:
            hojas: Lista de (clave, nombre) para el combo de hojas del pliego
        """
        self.hay_tapas, self.hay_lomo = hay_tapas, hay_lomo
        llenar_combo_hojas(self.combo_hoja, hojas, hoja_elegida)
        self._mostrar_filas_tapas()
    
    def _mostrar_filas_tapas(self):
        self.fila_tapas.setVisible(self.hay_tapas)
        self.check_lomo.setVisible(self.hay_tapas and self.hay_lomo and not self.son_tapas_aparte())
        self.fila_hoja.setVisible(self.son_tapas_aparte())
    
    def son_tapas_aparte(self):
        """Retorna si las tapas van en un pliego aparte y no dentro del libro"""
        return self.hay_tapas and self.combo_tapas.currentData() == "aparte"
    
    def va_lomo_al_final(self):
        """Retorna si el lomo va solo en una hoja al final del libro"""
        return self.hay_tapas and self.hay_lomo and not self.son_tapas_aparte() and self.check_lomo.isChecked()
    
    def get_opciones_tapas(self):
        """Opciones para guardar en la configuración"""
        return {"tapas": self.combo_tapas.currentData(), "lomo_al_final": self.check_lomo.isChecked()}
    
    def set_opciones_tapas(self, opciones):
        self.combo_tapas.setCurrentIndex(max(0, self.combo_tapas.findData(opciones.get("tapas", "libro"))))
        self.check_lomo.setChecked(opciones.get("lomo_al_final", False))
    
    # Métodos de líneas
    def update_for_booklet_type(self, booklet_type):
        """Actualiza la visibilidad de las líneas según el tipo de booklet"""
        if "Libro (A5)" in booklet_type:
            # Para Doblar A4: solo línea de doblado, sin corte
            if self.cut_checkbox.isEnabled():
                self._corte_preferido = self.cut_checkbox.isChecked()
            self.cut_checkbox.setEnabled(False)
            self.cut_checkbox.setChecked(False)
        elif not self.cut_checkbox.isEnabled():
            # Para otros tipos: ambas líneas disponibles
            self.cut_checkbox.setEnabled(True)
            self.cut_checkbox.setChecked(self._corte_preferido)
    
    def is_cut_enabled(self):
        """Retorna si la línea de corte está habilitada"""
        return self.cut_checkbox.isChecked()
    
    def get_cut_preference(self):
        """Retorna la preferencia de corte del usuario, aunque A5 la tenga deshabilitada"""
        if self.cut_checkbox.isEnabled():
            return self.cut_checkbox.isChecked()
        return self._corte_preferido
    
    def is_fold_enabled(self):
        """Retorna si la línea de doblado está habilitada"""
        return self.fold_checkbox.isChecked()
    
    def set_cut_enabled(self, enabled):
        """Establece el estado de línea de corte"""
        self._corte_preferido = enabled
        if self.cut_checkbox.isEnabled():
            self.cut_checkbox.setChecked(enabled)
    
    def set_fold_enabled(self, enabled):
        """Establece el estado de línea de doblado"""
        self.fold_checkbox.setChecked(enabled)
    
    # Métodos de división
    def is_split_enabled(self):
        """Retorna si está habilitada la división en anverso/reverso"""
        return self.anverso_reverso_checkbox.isChecked()
    
    def is_reverse_order_enabled(self):
        """Retorna si está habilitado el orden inverso del reverso"""
        return self.is_split_enabled() and self.reverso_inverso_checkbox.isChecked()
    
    def should_open_pdf(self):
        """Retorna si se debe abrir el PDF al finalizar"""
        return self.open_checkbox.isChecked()
    
    def set_split_enabled(self, enabled):
        """Establece el estado de división anverso/reverso"""
        self.anverso_reverso_checkbox.setChecked(enabled)
    
    def set_open_pdf(self, enabled):
        """Establece si se debe abrir el PDF"""
        self.open_checkbox.setChecked(enabled)


def llenar_combo_hojas(combo, hojas, elegida):
    """Carga las hojas posibles en un combo, sin emitir señales. Si la elegida no está, usa la primera"""
    combo.blockSignals(True)
    combo.clear()
    for clave, nombre in hojas:
        combo.addItem(nombre, clave)
    combo.setCurrentIndex(max(0, combo.findData(elegida)))
    combo.blockSignals(False)
