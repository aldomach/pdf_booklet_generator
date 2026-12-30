"""
Diálogo para insertar páginas en blanco o de otros archivos
"""
import logging
import os

from PIL import Image
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton,
    QComboBox, QFileDialog, QLineEdit, QSpinBox, QDialogButtonBox, QScrollArea, QWidget, QFrame
)
from PySide6.QtCore import Qt, Signal

from core.image_utils import contar_paginas_pdf
from core.page_ranges import leer_rangos
from core.pdf_utils import normalizar_modulo, posicion_de_modulo


def elegir_archivo_a_insertar(parent):
    """Pregunta de qué archivo insertar páginas. Retorna "" si se cancela"""
    return QFileDialog.getOpenFileName(
        parent, "Insertar páginas de un archivo", "", "PDF/Imágenes (*.pdf *.png *.jpg *.jpeg *.bmp *.webp)"
    )[0]


def paginas_de_modulo(modulo):
    """Páginas que se insertan del archivo de un módulo: (números, errores para mostrar)"""
    try:
        archivo = modulo["archivo"]
        if archivo.lower().endswith(".pdf"):
            total = contar_paginas_pdf(archivo)
        else:
            with Image.open(archivo):
                total = 1
    except Exception as e:
        logging.error(f"Error al abrir {modulo['archivo']}: {e}")
        return [], ["No se pudo abrir el archivo."]
    texto = modulo.get("paginas", "")
    return leer_rangos(texto, total) if texto.strip() else (list(range(1, total + 1)), [])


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
        
        self.archivo = modulo.get("archivo")
        self.combo_tipo = QComboBox()
        self.combo_tipo.addItem("en blanco", False)
        self.combo_tipo.addItem("de un archivo", True)
        self.combo_tipo.setCurrentIndex(1 if self.archivo else 0)
        self.combo_tipo.currentIndexChanged.connect(self.on_tipo_cambiado)
        self.label_paginas = QLabel("páginas")
        
        for parte in (
            "Agregar", self.spin_cantidad, self.label_paginas, self.combo_tipo, self.combo_lado, "de la página",
            self.spin_pagina, self.combo_desde
        ):
            fila.addWidget(QLabel(parte) if isinstance(parte, str) else parte)
        fila.addStretch()
        fila.addWidget(btn_eliminar)
        layout.addLayout(fila)
        
        self.fila_archivo = QWidget()
        fila = QHBoxLayout(self.fila_archivo)
        fila.setContentsMargins(0, 0, 0, 0)
        self.btn_archivo = QPushButton()
        self.btn_archivo.clicked.connect(self.seleccionar_archivo)
        fila.addWidget(self.btn_archivo, 1)
        fila.addWidget(QLabel("Páginas:"))
        self.texto_paginas = QLineEdit(modulo.get("paginas", ""))
        self.texto_paginas.setPlaceholderText("todas (o por ejemplo 1-3, 8, -1)")
        self.texto_paginas.textChanged.connect(self.describir)
        fila.addWidget(self.texto_paginas, 1)
        layout.addWidget(self.fila_archivo)
        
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
        modulo = {
            "cantidad": self.spin_cantidad.value(),
            "pagina": self.spin_pagina.value(),
            "lado": self.combo_lado.currentData(),
            "inversa": self.combo_desde.currentData()
        }
        if self.combo_tipo.currentData():
            modulo.update(archivo=self.archivo, paginas=self.texto_paginas.text().strip())
        return modulo
    
    def on_tipo_cambiado(self):
        if self.combo_tipo.currentData() and not self.archivo:
            self.seleccionar_archivo()
        self.describir()
    
    def seleccionar_archivo(self):
        self.archivo = elegir_archivo_a_insertar(self) or self.archivo
        self.describir()
    
    def describir(self):
        """Explica qué se agrega y dónde va a quedar, según las páginas del PDF abierto"""
        modulo, partes = self.get_modulo(), []
        de_archivo = "archivo" in modulo
        self.spin_cantidad.setVisible(not de_archivo)
        self.fila_archivo.setVisible(de_archivo)
        self.btn_archivo.setText(os.path.basename(self.archivo) if self.archivo else "Seleccionar archivo...")
        if de_archivo and self.archivo:
            paginas, errores = paginas_de_modulo(modulo)
            partes += [f"⚠ {error}" for error in errores] + [f"Se agregan {len(paginas)} páginas."]
        elif de_archivo:
            partes.append("⚠ Falta elegir el archivo.")
        
        if self.total:
            lugar = posicion_de_modulo(modulo, self.total)
            if modulo["pagina"] > self.total:
                partes.append(f"⚠ El PDF tiene {self.total} páginas.")
            if lugar == 0:
                partes.append("Quedan al principio, antes de la página 1.")
            elif lugar == self.total:
                partes.append(f"Quedan al final, después de la página {self.total}.")
            else:
                partes.append(f"Quedan entre las páginas {lugar} y {lugar + 1}.")
        self.label_resultado.setText(" ".join(partes))
        self.label_resultado.setVisible(bool(partes))


class ModulesDialog(QDialog):
    """Diálogo para configurar las páginas que se insertan en el libro"""
    
    def __init__(self, current_config=None, parent=None, total_paginas=0):
        """
        Args:
            total_paginas: Páginas del PDF abierto, para explicar dónde queda cada módulo
        """
        super().__init__(parent)
        self.setWindowTitle("Insertar Páginas")
        self.setMinimumSize(920, 440)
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
            "las agregadas también cuentan y llevan número."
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
        self.result = {**self.original_config, "modules": [
            modulo for modulo in (widget.get_modulo() for widget in self.modulos)
            if modulo.get("archivo", True)  # Sin archivo elegido no hay nada que agregar
        ]}
        super().accept()
    
    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()
