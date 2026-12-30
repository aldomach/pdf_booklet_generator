"""
Widget para la sección de creación de PDF
"""
from PySide6.QtWidgets import (
    QBoxLayout, QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel, QComboBox, QSizePolicy, QSpinBox, QWidget
)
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
        # Cada fila son dos mitades: al lado, o una debajo de la otra (ver set_angosta)
        self.filas = [QBoxLayout(QBoxLayout.Direction.LeftToRight) for _ in range(3)]
        for fila in self.filas:
            layout.addLayout(fila)
        
        # Fila 1: Líneas de corte y doblado
        row_lines = QHBoxLayout()
        row_lines.addWidget(QLabel("Líneas:"))
        self.fold_checkbox = QCheckBox("Doblado")
        self.fold_checkbox.setChecked(True)
        self.fold_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.fold_checkbox)
        
        self.cut_checkbox = QCheckBox("Corte")
        self.cut_checkbox.setChecked(True)
        self._corte_preferido = True  # Se restaura al salir de un libro que no usa corte
        self.cut_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.cut_checkbox)
        
        self.border_checkbox = QCheckBox("Bordes pág.")
        self.border_checkbox.setChecked(False)
        self.border_checkbox.toggled.connect(lambda _: self.lines_changed.emit())
        row_lines.addWidget(self.border_checkbox)

        row_lines.addStretch()
        self.filas[0].addLayout(row_lines)
        self.filas[0].addSpacing(20)
        row_lines = QHBoxLayout()
        
        # Caras por separado
        self.anverso_reverso_checkbox = QCheckBox("Anverso y reverso por separado")
        self.anverso_reverso_checkbox.setChecked(False)
        self.anverso_reverso_checkbox.toggled.connect(self.on_anverso_reverso_toggled)
        row_lines.addWidget(self.anverso_reverso_checkbox)
        self.reverso_inverso_checkbox = QCheckBox("Reverso en orden inverso")
        self.reverso_inverso_checkbox.setChecked(True)  # Solo cuenta si se separan las caras
        self.reverso_inverso_checkbox.setEnabled(False)
        row_lines.addWidget(self.reverso_inverso_checkbox)
        row_lines.addStretch()
        self.filas[0].addLayout(row_lines, 1)
        
        # Fila 2, tapas: dónde se guardan. Cada opción se muestra solo cuando hace falta
        self.fila_tapas = QWidget()
        row_tapas = QHBoxLayout(self.fila_tapas)
        row_tapas.setContentsMargins(0, 0, 0, 0)
        row_tapas.addWidget(QLabel("Tapas:"))
        self.combo_tapas = QComboBox()
        self.combo_tapas.addItem("Dentro del libro, como una página más", "libro")
        self.combo_tapas.addItem("En un PDF aparte, abiertas en un pliego", "aparte")
        self.combo_tapas.setToolTip(
            "Dentro del libro: la tapa es la primera página y la contratapa la última, en las mismas hojas y\n"
            "con el mismo papel que el resto. El lomo no entra ahí: se imprime aparte, si lo marcás.\n"
            "En un pliego: contratapa, lomo (si lo agregaste) y tapa en una sola hoja, para otro papel."
        )
        achicable(self.combo_tapas)
        self.combo_tapas.currentIndexChanged.connect(self.on_tapas_changed)
        row_tapas.addWidget(self.combo_tapas, 1)
        self.filas[1].addWidget(self.fila_tapas, 1)
        linea_tapas = QHBoxLayout()
        
        self.check_lomo = QCheckBox("Imprimir el lomo:")
        self.check_lomo.setToolTip("Solo, a tamaño real y con marcas de corte, en una hoja como las del libro")
        self.combo_lomo = QComboBox()
        self.combo_lomo.addItem("en otro PDF", True)
        self.combo_lomo.addItem("al final del mismo PDF", False)
        self.combo_lomo.setEnabled(False)
        self.check_lomo.toggled.connect(self.combo_lomo.setEnabled)
        linea_tapas.addWidget(self.check_lomo)
        linea_tapas.addWidget(self.combo_lomo)
        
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
        achicable(self.combo_hoja)
        linea_tapas.addWidget(self.fila_hoja, 1)
        
        self.btn_tapas = QPushButton("Solo las tapas")
        self.btn_tapas.setToolTip(
            "Imprimir o guardar tapa, contratapa y lomo sin crear el libro: se elige la impresora y la hoja"
        )
        self.btn_tapas.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        linea_tapas.addWidget(self.btn_tapas)
        linea_tapas.addStretch()
        self.filas[1].addLayout(linea_tapas)
        
        # Fila 3: PDF para gráfica, otras opciones y botón Generar
        row_bottom = QHBoxLayout()
        self.check_grafica = QCheckBox("Además, PDF para gráfica")
        self.check_grafica.setToolTip(
            "Las páginas sueltas y en orden, a tamaño final, con sangrado y marcas de corte"
        )
        row_bottom.addWidget(self.check_grafica)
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
        row_bottom.addWidget(self.medidas_grafica)
        self.filas[2].addLayout(row_bottom)
        row_bottom = QHBoxLayout()
        self.hay_tapas = self.hay_lomo = False
        self._mostrar_filas_tapas()
        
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
        self.filas[2].addLayout(row_bottom, 1)
         
        self.setLayout(layout)
    
    def set_angosta(self, angosta):
        """Parte cada fila en dos, para que la sección entre en una columna"""
        direccion = QBoxLayout.Direction.TopToBottom if angosta else QBoxLayout.Direction.LeftToRight
        for fila in self.filas:
            fila.setDirection(direccion)
        self.filas[0].itemAt(1).spacerItem().changeSize(0 if angosta else 20, 0)
        self.filas[0].invalidate()
    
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
        self.btn_tapas.setVisible(self.hay_tapas)
        for control in (self.check_lomo, self.combo_lomo):
            control.setVisible(self.hay_tapas and self.hay_lomo and not self.son_tapas_aparte())
        self.fila_hoja.setVisible(self.son_tapas_aparte())
        # La hoja del pliego tiene un nombre largo: que comparta el ancho con las tapas
        self.filas[1].setStretch(1, int(self.son_tapas_aparte()))
    
    def son_tapas_aparte(self):
        """Retorna si las tapas van en un pliego aparte y no dentro del libro"""
        return self.hay_tapas and self.combo_tapas.currentData() == "aparte"
    
    def va_lomo_al_final(self):
        """Retorna si el lomo va solo en una hoja al final del libro"""
        return self._va_lomo_solo() and not self.combo_lomo.currentData()
    
    def va_lomo_aparte(self):
        """Retorna si el lomo va solo en otro PDF"""
        return self._va_lomo_solo() and self.combo_lomo.currentData()
    
    def _va_lomo_solo(self):
        return self.hay_tapas and self.hay_lomo and not self.son_tapas_aparte() and self.check_lomo.isChecked()
    
    def get_opciones_tapas(self):
        """Opciones para guardar en la configuración"""
        marcado, aparte = self.check_lomo.isChecked(), self.combo_lomo.currentData()
        return {
            "tapas": self.combo_tapas.currentData(), "lomo_al_final": marcado and not aparte, "lomo_aparte": marcado and aparte
        }
    
    def set_opciones_tapas(self, opciones):
        self.combo_tapas.setCurrentIndex(max(0, self.combo_tapas.findData(opciones.get("tapas", "libro"))))
        al_final = opciones.get("lomo_al_final", False)
        self.check_lomo.setChecked(al_final or opciones.get("lomo_aparte", False))
        self.combo_lomo.setCurrentIndex(self.combo_lomo.findData(not al_final))
    
    # Métodos de líneas
    def set_lleva_corte(self, lleva):
        """Apaga la línea de corte si la hoja solo se dobla"""
        if not lleva:
            if self.cut_checkbox.isEnabled():
                self._corte_preferido = self.cut_checkbox.isChecked()
            self.cut_checkbox.setEnabled(False)
            self.cut_checkbox.setChecked(False)
        elif not self.cut_checkbox.isEnabled():
            self.cut_checkbox.setEnabled(True)
            self.cut_checkbox.setChecked(self._corte_preferido)
    
    def is_cut_enabled(self):
        """Retorna si la línea de corte está habilitada"""
        return self.cut_checkbox.isChecked()
    
    def get_cut_preference(self):
        """Retorna la preferencia de corte del usuario, aunque el tipo de libro la tenga deshabilitada"""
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


def achicable(combo):
    """Que un combo con textos largos se corte antes que agrandar la ventana"""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(12)


def llenar_combo_hojas(combo, hojas, elegida):
    """Carga las hojas posibles en un combo, sin emitir señales. Si la elegida no está, usa la primera"""
    combo.blockSignals(True)
    combo.clear()
    for clave, nombre in hojas:
        combo.addItem(nombre, clave)
    combo.setCurrentIndex(max(0, combo.findData(elegida)))
    combo.blockSignals(False)
