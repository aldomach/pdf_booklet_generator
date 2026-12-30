"""
Diálogo de configuración de módulos de inserción de páginas blancas
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton,
    QComboBox, QSpinBox, QDialogButtonBox, QScrollArea, QWidget, QFrame
)
from PySide6.QtCore import Qt, Signal

from core.pdf_utils import normalizar_modulo, posicion_de_modulo


class ModuloWidget(QFrame):
    """Un módulo: cuántas páginas agregar y dónde"""
    
    eliminar = Signal(object)
    
    def __init__(self, modulo, total, parent=None):
        super().__init__(parent)
        self.total = total
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        fila = QHBoxLayout()
        
        self.spin_cantidad = QSpinBox()
        self.spin_cantidad.setRange(1, 999)
        self.combo_lado = QComboBox()
        self.combo_lado.addItem("antes", "antes")
        self.combo_lado.addItem("después", "despues")
        self.spin_pagina = QSpinBox()
        self.spin_pagina.setRange(1, 9999)
        self.combo_desde = QComboBox()
        self.combo_desde.addItem("contando desde el inicio", False)
        self.combo_desde.addItem("contando desde el final", True)
        btn_eliminar = QPushButton("Eliminar")
        btn_eliminar.clicked.connect(lambda: self.eliminar.emit(self))
        
        for parte in (
            "Agregar", self.spin_cantidad, "en blanco", self.combo_lado, "de la página",
            self.spin_pagina, self.combo_desde
        ):
            fila.addWidget(QLabel(parte) if isinstance(parte, str) else parte)
        fila.addStretch()
        fila.addWidget(btn_eliminar)
        layout.addLayout(fila)
        
        self.label_resultado = QLabel()
        layout.addWidget(self.label_resultado)
        
        self.spin_cantidad.setValue(modulo["cantidad"])
        self.spin_pagina.setValue(modulo["pagina"])
        self.combo_lado.setCurrentIndex(self.combo_lado.findData(modulo["lado"]))
        self.combo_desde.setCurrentIndex(self.combo_desde.findData(modulo["inversa"]))
        self.spin_cantidad.valueChanged.connect(self.describir)
        self.spin_pagina.valueChanged.connect(self.describir)
        self.combo_lado.currentIndexChanged.connect(self.describir)
        self.combo_desde.currentIndexChanged.connect(self.describir)
        self.describir()
    
    def get_modulo(self):
        return {
            "cantidad": self.spin_cantidad.value(),
            "pagina": self.spin_pagina.value(),
            "lado": self.combo_lado.currentData(),
            "inversa": self.combo_desde.currentData()
        }
    
    def describir(self):
        """Explica dónde van a quedar, según las páginas del PDF abierto"""
        if not self.total:
            self.label_resultado.hide()
            return
        modulo = self.get_modulo()
        lugar = posicion_de_modulo(modulo, self.total)
        if lugar == 0:
            texto = "Quedan al principio, antes de la página 1."
        elif lugar == self.total:
            texto = f"Quedan al final, después de la página {self.total}."
        else:
            texto = f"Quedan entre las páginas {lugar} y {lugar + 1}."
        if modulo["pagina"] > self.total:
            texto = f"⚠ El PDF tiene {self.total} páginas. {texto}"
        self.label_resultado.setText(texto)


class ModulesDialog(QDialog):
    """Diálogo para configurar las páginas en blanco que se insertan en el libro"""
    
    def __init__(self, current_config=None, parent=None, total_paginas=0):
        """
        Args:
            total_paginas: Páginas del PDF abierto, para explicar dónde queda cada módulo
        """
        super().__init__(parent)
        self.setWindowTitle("Insertar Páginas Blancas")
        self.setMinimumSize(760, 400)
        self.original_config = current_config or {}
        self.total_paginas = total_paginas
        self.modulos = []
        self.init_ui()
        
        # Sin módulos todavía, ofrecer uno para completar
        for modulo in self.original_config.get("modules", []) or [{}]:
            self.agregar_modulo(modulo)
    
    def init_ui(self):
        """Inicializa la interfaz del diálogo"""
        main_layout = QVBoxLayout(self)
        
        info_label = QLabel(
            "Las páginas se cuentan sobre el PDF original, y se insertan antes de numerar: "
            "las blancas también cuentan y llevan número."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("background-color: #f0f8ff; color: black; padding: 10px; border: 1px solid #4682b4;")
        main_layout.addWidget(info_label)
        
        grupo = QGroupBox("Módulos de Inserción")
        layout_grupo = QVBoxLayout(grupo)
        contenedor = QWidget()
        self.layout_modulos = QVBoxLayout(contenedor)
        self.layout_modulos.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(contenedor)
        layout_grupo.addWidget(scroll)
        btn_agregar = QPushButton("➕ Agregar Módulo")
        btn_agregar.clicked.connect(lambda: self.agregar_modulo({}))
        layout_grupo.addWidget(btn_agregar)
        main_layout.addWidget(grupo)
        
        self.button_box = QDialogButtonBox()
        self.button_box.addButton("Aceptar", QDialogButtonBox.ButtonRole.AcceptRole)
        self.button_box.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
    
    def agregar_modulo(self, modulo):
        """Agrega un módulo a la lista"""
        widget = ModuloWidget(normalizar_modulo(modulo), self.total_paginas)
        widget.eliminar.connect(self.eliminar_modulo)
        self.layout_modulos.addWidget(widget)
        self.modulos.append(widget)
    
    def eliminar_modulo(self, widget):
        """Elimina un módulo de la lista"""
        self.modulos.remove(widget)
        self.layout_modulos.removeWidget(widget)
        widget.deleteLater()
    
    def accept(self):
        """Guarda la configuración y acepta"""
        self.result = {**self.original_config, "modules": [widget.get_modulo() for widget in self.modulos]}
        super().accept()
    
    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()
