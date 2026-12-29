"""
Widget para la sección de creación de PDF
"""
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QCheckBox, QPushButton, QLabel
from PySide6.QtCore import Signal


class OutputSection(QGroupBox):
    """Sección de creación de PDF"""
    
    # Señales
    generate_requested = Signal()
    lines_changed = Signal()
    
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
        self.anverso_reverso_checkbox = QCheckBox("Anverso y Reverso por separado")
        self.anverso_reverso_checkbox.setChecked(False)
        self.anverso_reverso_checkbox.toggled.connect(self.on_anverso_reverso_toggled)
        layout.addWidget(self.anverso_reverso_checkbox)
        
        # Fila 3: Checkbox Reverso Inverso
        self.reverso_inverso_checkbox = QCheckBox("Reverso en orden inversa")
        self.reverso_inverso_checkbox.setChecked(False)
        self.reverso_inverso_checkbox.setEnabled(False)
        layout.addWidget(self.reverso_inverso_checkbox)
        
        # Fila 4: Abrir PDF + Botón Generar
        row_bottom = QHBoxLayout()
        
        self.open_checkbox = QCheckBox("Abrir PDF")
        self.open_checkbox.setChecked(True)
        row_bottom.addWidget(self.open_checkbox)
        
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
        """)
        row_bottom.addWidget(self.process_button)
        layout.addLayout(row_bottom)
         
        self.setLayout(layout)
    
    def on_anverso_reverso_toggled(self, checked):
        """Manejador cuando se activa/desactiva anverso/reverso"""
        self.reverso_inverso_checkbox.setEnabled(checked)
    
    def on_generate_clicked(self):
        """Manejador cuando se hace clic en generar"""
        self.generate_requested.emit()
    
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
        return self.reverso_inverso_checkbox.isChecked()
    
    def should_open_pdf(self):
        """Retorna si se debe abrir el PDF al finalizar"""
        return self.open_checkbox.isChecked()
    
    def set_split_enabled(self, enabled):
        """Establece el estado de división anverso/reverso"""
        self.anverso_reverso_checkbox.setChecked(enabled)
    
    def set_open_pdf(self, enabled):
        """Establece si se debe abrir el PDF"""
        self.open_checkbox.setChecked(enabled)