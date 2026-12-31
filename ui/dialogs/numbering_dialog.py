"""
Diálogo de configuración de numeración de páginas
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QFormLayout,
    QLineEdit, QSpinBox, QRadioButton, QPushButton, QLabel,
    QDialogButtonBox, QGridLayout, QColorDialog, QTextEdit, QMessageBox
)
from core.page_ranges import escribir_rangos, leer_rangos
from config.page_numbering import PageNumberingConfig
from ui.messages import agregar_restablecer
from ui.widgets.custom_widgets import permitir_maximizar


class PageNumberingDialog(QDialog):
    """Diálogo para configurar la numeración de páginas"""
    
    def __init__(self, config, parent=None, total=0):
        """
        Args:
            total: Páginas del PDF abierto, para elegir algunas; 0 si no hay
        """
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Configurar Numeración de Página")
        self.config, self.total = config, total
        
        self.color = self.config.color
        main_layout = QVBoxLayout()
        
        # Nota informativa
        info_box = QTextEdit()
        info_box.setReadOnly(True)
        info_box.setMaximumHeight(80)
        info_box.setStyleSheet("background-color: #f0f8ff; color: black; border: 1px solid #4682b4;")
        info_text = (
            "<b>ℹ️ Nota:</b> Las páginas agregadas de tapa y contratapa se omiten automáticamente. "
            "Use 'Omitir Primeras/Últimas' solo para omitir páginas del arcivo original"
        )
        info_box.setHtml(info_text)
        main_layout.addWidget(info_box)
        
        # Grupo: Formato Básico
        group_format = QGroupBox("Formato Básico")
        form_layout = QFormLayout()
        
        self.pattern_edit = QLineEdit(self.config.pattern)
        self.pattern_edit.setToolTip("{NUM} es el número y {COUNT} el último. Por ejemplo: {NUM}/{COUNT} o - {NUM} -")
        form_layout.addRow("Patrón ({NUM}, {COUNT}):", self.pattern_edit)
        
        self.font_edit = QLineEdit(self.config.font_name)
        form_layout.addRow("Fuente:", self.font_edit)
        
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(1, 200)
        self.font_size_spin.setValue(self.config.font_size)
        form_layout.addRow("Tamaño de Fuente:", self.font_size_spin)
        
        self.angle_spin = QSpinBox()
        self.angle_spin.setRange(0, 360)
        self.angle_spin.setValue(self.config.angle)
        form_layout.addRow("Ángulo (grados):", self.angle_spin)
        
        group_format.setLayout(form_layout)
        main_layout.addWidget(group_format)
        
        # Grupo: Rango de Páginas
        group_range = QGroupBox("Rango de Páginas (Omisiones Adicionales)")
        range_layout = QFormLayout()
        
        self.omit_first_spin = QSpinBox()
        self.omit_first_spin.setRange(0, 9999)
        self.omit_first_spin.setValue(self.config.omit_first)
        range_layout.addRow("Omitir Primeras:", self.omit_first_spin)
        
        self.omit_last_spin = QSpinBox()
        self.omit_last_spin.setRange(0, 9999)
        self.omit_last_spin.setValue(self.config.omit_last)
        range_layout.addRow("Omitir Últimas:", self.omit_last_spin)
        
        self.start_number_spin = QSpinBox()
        self.start_number_spin.setRange(1, 9999)
        self.start_number_spin.setValue(self.config.start_number)
        range_layout.addRow("Empezar a contar desde:", self.start_number_spin)
        
        self.edit_ocultas, self.edit_sin_contar = (QLineEdit(escribir_rangos(paginas)) for paginas in (
            config.ocultas, config.sin_contar
        ))
        for texto, campo, ayuda in (
            ("Cuentan, sin imprimirlo:", self.edit_ocultas, "Lo común en portadas, comienzos de capítulo y páginas en blanco"),
            ("Ni se imprime ni cuentan:", self.edit_sin_contar, "Para láminas u hojas agregadas que no son parte del texto")
        ):
            campo.setPlaceholderText("Páginas del PDF, por ejemplo: 1-3, 8")
            campo.setToolTip(ayuda + ".\nTambién se elige en la vista del libro, con «Editar acá» o el clic derecho")
            campo.setEnabled(total > 0)
            range_layout.addRow(texto, campo)
        
        # Agregar nota explicativa
        note_label = QLabel(
            "<small><i>Nota: Estas omisiones se suman a las de tapa/contratapa</i></small>"
        )
        note_label.setWordWrap(True)
        range_layout.addRow(note_label)
        
        group_range.setLayout(range_layout)
        main_layout.addWidget(group_range)
        
        # Grupo: Posición
        group_position = QGroupBox("Posición en la mini-página")
        pos_layout = QVBoxLayout()
        
        margin_layout = QFormLayout()
        self.margin_spin = QSpinBox()
        self.margin_spin.setRange(0, 200)
        self.margin_spin.setValue(self.config.margin)
        margin_layout.addRow("Margen:", self.margin_spin)
        pos_layout.addLayout(margin_layout)
        
        grid = QGridLayout()
        self.pos_buttons = []
        labels_3x3 = [
            "0 (Arriba-Izq)", "1 (Arriba-Centro)", "2 (Arriba-Der)",
            "3 (Medio-Izq)",  "4 (Medio-Centro)",  "5 (Medio-Der)",
            "6 (Abajo-Izq)",  "7 (Abajo-Centro)",  "8 (Abajo-Der)"
        ]
        
        for i in range(3):
            for j in range(3):
                idx = i * 3 + j
                rb = QRadioButton(labels_3x3[idx])
                self.pos_buttons.append(rb)
                grid.addWidget(rb, i, j)
        
        pos_layout.addLayout(grid)
        
        if 0 <= self.config.pos_mode < 9:
            self.pos_buttons[self.config.pos_mode].setChecked(True)
        else:
            self.pos_buttons[7].setChecked(True)
        
        group_position.setLayout(pos_layout)
        main_layout.addWidget(group_position)
        
        # Grupo: Color
        group_color = QGroupBox("Color de Numeración")
        color_layout = QHBoxLayout()
        
        self.color_button = QPushButton("Seleccionar Color")
        self.color_button.clicked.connect(self.select_color)
        self.color_label = QLabel()
        self.color_label.setFixedSize(60, 25)
        self.update_color_label()
        
        color_layout.addWidget(self.color_button)
        color_layout.addWidget(self.color_label)
        group_color.setLayout(color_layout)
        main_layout.addWidget(group_color)
        
        # Botones Aceptar/Cancelar
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        agregar_restablecer(
            self.button_box, self, "La numeración vuelve a como viene al principio, y ninguna página queda sin número.",
            lambda: self.leer() != self.valores_de(PageNumberingConfig()), self.restablecer
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
        
        self.setLayout(main_layout)
        self.resize(450, 600)
    
    @staticmethod
    def valores_de(config):
        """Lo que muestran los controles con esa configuración"""
        return [
            config.pattern, config.font_name, config.font_size, config.angle, config.omit_first, config.omit_last,
            config.start_number, config.margin, config.color.rgba(), config.pos_mode,
            escribir_rangos(config.ocultas), escribir_rangos(config.sin_contar)
        ]
    
    def leer(self):
        """Lo que muestran ahora, en el orden de valores_de"""
        return [
            self.pattern_edit.text(), self.font_edit.text(), self.font_size_spin.value(), self.angle_spin.value(),
            self.omit_first_spin.value(), self.omit_last_spin.value(), self.start_number_spin.value(),
            self.margin_spin.value(), self.color.rgba(),
            next(i for i, boton in enumerate(self.pos_buttons) if boton.isChecked()),
            self.edit_ocultas.text(), self.edit_sin_contar.text()
        ]
    
    def restablecer(self):
        """Pone en los controles los valores iniciales"""
        inicial = PageNumberingConfig()
        self.pattern_edit.setText(inicial.pattern)
        self.font_edit.setText(inicial.font_name)
        for control, valor in (
            (self.font_size_spin, inicial.font_size), (self.angle_spin, inicial.angle),
            (self.omit_first_spin, inicial.omit_first), (self.omit_last_spin, inicial.omit_last),
            (self.start_number_spin, inicial.start_number), (self.margin_spin, inicial.margin)
        ):
            control.setValue(valor)
        self.color = inicial.color
        self.update_color_label()
        self.pos_buttons[inicial.pos_mode].setChecked(True)
        self.edit_ocultas.clear()
        self.edit_sin_contar.clear()
    
    def select_color(self):
        """Abre el diálogo de selección de color"""
        color = QColorDialog.getColor(self.color, self, "Seleccionar color de numeración")
        if color.isValid():
            self.color = color
            self.update_color_label()
    
    def update_color_label(self):
        """Actualiza la etiqueta de vista previa del color"""
        c = self.color
        self.color_label.setStyleSheet(
            f"background-color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()});"
        )
    
    def accept(self):
        """Guarda los valores y acepta el diálogo"""
        if self.total:
            (ocultas, errores), (sin_contar, otros) = (
                leer_rangos(campo.text(), self.total) for campo in (self.edit_ocultas, self.edit_sin_contar)
            )
            if errores or otros:
                QMessageBox.warning(self, "Páginas", "\n".join(errores + otros))
                return
            self.config.sin_contar = sin_contar
            self.config.ocultas = [n for n in ocultas if n not in sin_contar]
        self.config.pattern = self.pattern_edit.text()
        self.config.font_name = self.font_edit.text()
        self.config.font_size = self.font_size_spin.value()
        self.config.angle = self.angle_spin.value()
        self.config.omit_first = self.omit_first_spin.value()
        self.config.omit_last = self.omit_last_spin.value()
        self.config.start_number = self.start_number_spin.value()
        self.config.margin = self.margin_spin.value()
        self.config.color = self.color
        
        for idx, rb in enumerate(self.pos_buttons):
            if rb.isChecked():
                self.config.pos_mode = idx
                break
        
        super().accept()