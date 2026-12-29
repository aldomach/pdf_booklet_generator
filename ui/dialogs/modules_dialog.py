"""
Diálogo de configuración de módulos de inserción de páginas blancas
"""
import copy
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton,
    QCheckBox, QSpinBox, QDialogButtonBox, QScrollArea, QWidget, QFrame
)
from PySide6.QtCore import Qt


class ModulesDialog(QDialog):
    """Diálogo simplificado para configurar solo módulos de inserción"""
    
    def __init__(self, current_config=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar Módulos de Inserción")
        self.setMinimumSize(700, 400)
        
        # Guardar configuración
        if current_config is not None:
            self.original_config = current_config
            self.config = copy.deepcopy(current_config)
        else:
            self.original_config = {}
            self.config = {"modules": []}
        
        # CRÍTICO: Limpiar referencias de widgets de la configuración
        # Solo mantener los datos puros (sin referencias a widgets Qt)
        clean_modules = []
        for m in self.config.get("modules", []):
            clean_modules.append({
                "despues_de": m.get("despues_de", 0),
                "cantidad": m.get("cantidad", 1),
                "inversa": m.get("inversa", False)
            })
        
        self.modules = []  # Lista temporal de módulos con widgets
        self.modules_data = clean_modules  # Datos limpios
        
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz del diálogo"""
        main_layout = QVBoxLayout(self)
        
        # Información
        info_label = QLabel(
            "Los módulos permiten insertar páginas en blanco en posiciones específicas del documento.\n"
            "Estas páginas SÍ serán numeradas."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("background-color: #f0f8ff; color: black; padding: 10px; border: 1px solid #4682b4;")
        main_layout.addWidget(info_label)
        
        # Grupo Módulos
        modules_group = QGroupBox("Módulos de Inserción")
        modules_layout = QVBoxLayout()
        
        self.modules_container = QWidget()
        self.modules_container_layout = QVBoxLayout()
        self.modules_container_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.modules_container.setLayout(self.modules_container_layout)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.modules_container)
        modules_layout.addWidget(scroll)
        
        btn_add_module = QPushButton("➕ Agregar Módulo")
        btn_add_module.clicked.connect(self.agregar_modulo)
        modules_layout.addWidget(btn_add_module)
        
        modules_group.setLayout(modules_layout)
        main_layout.addWidget(modules_group)
        
        # Cargar módulos existentes (solo datos limpios)
        for mod_data in self.modules_data:
            self.agregar_modulo_existente(mod_data)
        
        # Botones Aceptar/Cancelar
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
        
        self.setLayout(main_layout)
    
    def agregar_modulo(self):
        """Agrega un nuevo módulo de inserción"""
        self.agregar_modulo_existente({
            "despues_de": 0,
            "cantidad": 1,
            "inversa": False
        })
    
    def agregar_modulo_existente(self, modulo_data):
        """Agrega un módulo existente a la UI"""
        modulo_widget = QFrame()
        modulo_widget.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QHBoxLayout()
        
        lbl_despues = QLabel("Después de la página:")
        spin_despues = QSpinBox()
        spin_despues.setRange(0, 9999)
        spin_despues.setValue(modulo_data.get("despues_de", 0))
        
        lbl_cantidad = QLabel("Agregar:")
        spin_cantidad = QSpinBox()
        spin_cantidad.setRange(1, 999)
        spin_cantidad.setValue(modulo_data.get("cantidad", 1))
        
        lbl_paginas = QLabel("página(s) en blanco")
        
        check_inversa = QCheckBox("Contar inversa")
        check_inversa.setChecked(modulo_data.get("inversa", False))
        
        btn_eliminar = QPushButton("🗑️ Eliminar")
        btn_eliminar.clicked.connect(lambda: self.eliminar_modulo(modulo_widget))
        
        layout.addWidget(lbl_despues)
        layout.addWidget(spin_despues)
        layout.addWidget(lbl_cantidad)
        layout.addWidget(spin_cantidad)
        layout.addWidget(lbl_paginas)
        layout.addWidget(check_inversa)
        layout.addWidget(btn_eliminar)
        modulo_widget.setLayout(layout)
        
        # Crear un diccionario temporal solo para este diálogo
        modulo_temp = {
            "widget": modulo_widget,
            "spin_despues": spin_despues,
            "spin_cantidad": spin_cantidad,
            "check_inversa": check_inversa
        }
        
        self.modules_container_layout.addWidget(modulo_widget)
        self.modules.append(modulo_temp)
    
    def eliminar_modulo(self, widget):
        """Elimina un módulo de la lista"""
        for modulo in self.modules:
            if modulo["widget"] == widget:
                self.modules_container_layout.removeWidget(widget)
                widget.deleteLater()
                self.modules.remove(modulo)
                break
    
    def accept(self):
        """Guarda la configuración y acepta"""
        # Extraer solo los datos limpios (sin referencias a widgets)
        final_modules = []
        for m in self.modules:
            final_modules.append({
                "despues_de": m["spin_despues"].value(),
                "cantidad": m["spin_cantidad"].value(),
                "inversa": m["check_inversa"].isChecked()
            })
        
        self.config["modules"] = final_modules
        self.result = self.config
        super().accept()
    
    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()