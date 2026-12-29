"""
Diálogo para generar tapa y contratapa con plantillas
"""
import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QComboBox, QFontComboBox, QSpinBox, QCheckBox, QColorDialog,
    QDialogButtonBox, QFileDialog, QWidget
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPixmap

from core.cover_templates import (
    PLANTILLAS, completar_datos, componer_tapa, componer_contratapa, cargar_imagen
)

# Reducción de cada formato respecto de una A4
ESCALA_FORMATO = {"A5": 0.707, "A6": 0.5, "A7": 0.354, "A8": 0.25}
TEXTO_LEGIBLE_PT = 6


class CoverGeneratorDialog(QDialog):
    """Formulario con vista previa. Al aceptar, deja los datos en self.result"""

    def __init__(self, datos=None, formato="A5", usar_tapa=True, usar_contratapa=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Crear tapa y contratapa con plantilla")
        self.resize(1050, 680)

        self.datos = completar_datos(datos)
        self.formato = formato
        self.result = None

        # Esperar a que el usuario deje de escribir antes de redibujar
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.actualizar_vista)

        self.init_ui(usar_tapa, usar_contratapa)
        self.actualizar_vista()

    def init_ui(self, usar_tapa, usar_contratapa):
        """Inicializa la interfaz"""
        main_layout = QVBoxLayout(self)
        columnas = QHBoxLayout()

        panel = QWidget()
        panel.setFixedWidth(400)
        form = QFormLayout(panel)

        self.combo_plantilla = QComboBox()
        for clave, plantilla in PLANTILLAS.items():
            self.combo_plantilla.addItem(plantilla["nombre"], clave)
        self.combo_plantilla.setCurrentIndex(self.combo_plantilla.findData(self.datos["plantilla"]))
        self.combo_plantilla.currentIndexChanged.connect(self.on_plantilla_cambiada)
        form.addRow("Plantilla:", self.combo_plantilla)

        self.campos = {}
        for clave, etiqueta in (("titulo", "Título:"), ("subtitulo", "Subtítulo:"), ("autor", "Autor:")):
            campo = QLineEdit(self.datos[clave])
            campo.textChanged.connect(self.timer.start)
            self.campos[clave] = campo
            form.addRow(etiqueta, campo)

        fila_imagen = QHBoxLayout()
        self.btn_imagen = QPushButton()
        self.btn_imagen.clicked.connect(self.seleccionar_imagen)
        fila_imagen.addWidget(self.btn_imagen, 1)
        self.btn_quitar_imagen = QPushButton("Quitar")
        self.btn_quitar_imagen.clicked.connect(lambda: self.set_imagen(None))
        fila_imagen.addWidget(self.btn_quitar_imagen)
        form.addRow("Imagen:", fila_imagen)

        for clave, etiqueta, alto in (
            ("texto_contratapa", "Contratapa:", 110), ("creditos", "Créditos:", 55)
        ):
            campo = QPlainTextEdit(self.datos[clave])
            campo.setFixedHeight(alto)
            campo.setTabChangesFocus(True)
            campo.textChanged.connect(self.timer.start)
            self.campos[clave] = campo
            form.addRow(etiqueta, campo)

        self.fuentes = {}
        for clave, etiqueta in (("fuente_titulo", "Letra del título:"), ("fuente_texto", "Letra del texto:")):
            combo = QFontComboBox()
            combo.setCurrentFont(QFont(self.datos[clave]))
            combo.currentFontChanged.connect(self.timer.start)
            self.fuentes[clave] = combo
            form.addRow(etiqueta, combo)

        self.spin_tamano = QSpinBox()
        self.spin_tamano.setRange(8, 60)
        self.spin_tamano.setSuffix(" pt")
        self.spin_tamano.setToolTip("Medido sobre una hoja A4; se reduce con el formato del booklet")
        self.spin_tamano.setValue(self.datos["tamano_texto"])
        self.spin_tamano.valueChanged.connect(self.timer.start)
        form.addRow("Tamaño contratapa:", self.spin_tamano)

        fila_colores = QHBoxLayout()
        self.botones_color = {}
        for clave, texto in (("color_fondo", "Fondo"), ("color_texto", "Texto"), ("color_acento", "Acento")):
            boton = QPushButton(texto)
            boton.clicked.connect(lambda _, c=clave: self.elegir_color(c))
            self.botones_color[clave] = boton
            fila_colores.addWidget(boton)
        form.addRow("Colores:", fila_colores)

        fila_usar = QHBoxLayout()
        self.check_tapa = QCheckBox("Tapa")
        self.check_tapa.setChecked(usar_tapa)
        self.check_contratapa = QCheckBox("Contratapa")
        self.check_contratapa.setChecked(usar_contratapa)
        for check in (self.check_tapa, self.check_contratapa):
            check.toggled.connect(self.actualizar_vista)
            fila_usar.addWidget(check)
        form.addRow("Usar en:", fila_usar)
        columnas.addWidget(panel)

        # Vista previa: contratapa a la izquierda y tapa a la derecha, como el libro abierto
        self.vista_contratapa = QLabel()
        self.vista_tapa = QLabel()
        vistas = QHBoxLayout()
        for titulo, vista in (("Contratapa", self.vista_contratapa), ("Tapa", self.vista_tapa)):
            columna = QVBoxLayout()
            etiqueta = QLabel(titulo)
            etiqueta.setAlignment(Qt.AlignmentFlag.AlignCenter)
            columna.addWidget(etiqueta)
            vista.setFixedSize(300, 424)
            columna.addWidget(vista)
            vistas.addLayout(columna)

        lado_derecho = QVBoxLayout()
        lado_derecho.addLayout(vistas)
        self.label_aviso = QLabel()
        self.label_aviso.setWordWrap(True)
        self.label_aviso.setMinimumHeight(50)
        lado_derecho.addWidget(self.label_aviso)
        lado_derecho.addStretch()
        columnas.addLayout(lado_derecho, 1)
        main_layout.addLayout(columnas)

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def on_plantilla_cambiada(self):
        """Cambia la plantilla; trae sus colores si el usuario no los había personalizado"""
        anterior = PLANTILLAS[self.datos["plantilla"]]["colores"]
        self.datos["plantilla"] = self.combo_plantilla.currentData()
        if all(self.datos[clave] == color for clave, color in anterior.items()):
            self.datos.update(PLANTILLAS[self.datos["plantilla"]]["colores"])
        self.actualizar_vista()

    def seleccionar_imagen(self):
        """Selecciona la imagen de tapa"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if archivo:
            self.set_imagen(archivo)

    def set_imagen(self, archivo):
        self.datos["imagen"] = archivo
        self.actualizar_vista()

    def elegir_color(self, clave):
        """Abre el selector de color"""
        color = QColorDialog.getColor(QColor(self.datos[clave]), self, "Seleccionar color")
        if color.isValid():
            self.datos[clave] = color.name()
            self.actualizar_vista()

    def leer_campos(self):
        """Pasa los valores del formulario a self.datos"""
        for clave, campo in self.campos.items():
            self.datos[clave] = campo.text() if isinstance(campo, QLineEdit) else campo.toPlainText()
        for clave, combo in self.fuentes.items():
            self.datos[clave] = combo.currentFont().family()
        self.datos["tamano_texto"] = self.spin_tamano.value()

    def actualizar_vista(self):
        """Redibuja las dos caras y los avisos"""
        self.timer.stop()
        self.leer_campos()

        contratapa, tamano, entra = componer_contratapa(self.datos)
        for vista, imagen, usar in (
            (self.vista_tapa, componer_tapa(self.datos), self.check_tapa.isChecked()),
            (self.vista_contratapa, contratapa, self.check_contratapa.isChecked())
        ):
            vista.setPixmap(QPixmap.fromImage(imagen).scaled(
                vista.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
            vista.setEnabled(usar)

        usa_imagen = PLANTILLAS[self.datos["plantilla"]]["usa_imagen"]
        archivo = self.datos["imagen"]
        self.btn_imagen.setText(os.path.basename(archivo) if archivo else "Seleccionar...")
        self.btn_imagen.setEnabled(usa_imagen)
        self.btn_quitar_imagen.setEnabled(usa_imagen and bool(archivo))

        for clave, boton in self.botones_color.items():
            color = QColor(self.datos[clave])
            letra = "black" if color.lightness() > 127 else "white"
            boton.setStyleSheet(
                f"background-color: {color.name()}; color: {letra}; border: 1px solid gray; padding: 5px;"
            )

        self.label_aviso.setText("\n".join(self._avisos(tamano, entra, usa_imagen)))
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            self.check_tapa.isChecked() or self.check_contratapa.isChecked()
        )

    def _avisos(self, tamano, entra, usa_imagen):
        """Arma los avisos sobre la imagen y la legibilidad de la contratapa"""
        avisos = []
        archivo = self.datos["imagen"]
        if usa_imagen and archivo and not (
            os.path.exists(archivo) and cargar_imagen(archivo, os.path.getmtime(archivo))
        ):
            avisos.append("⚠ No se pudo abrir la imagen.")

        if self.check_contratapa.isChecked():
            impreso = tamano * ESCALA_FORMATO.get(self.formato, 1)
            if not entra:
                avisos.append("⚠ El texto de contratapa no entra completo. Acortalo.")
            elif self.datos["texto_contratapa"].strip() and impreso < TEXTO_LEGIBLE_PT:
                avisos.append(
                    f"⚠ En {self.formato} el texto de contratapa se imprime a {impreso:.1f} pt: "
                    "cuesta leerlo. Agrandalo o acortalo."
                )
        return avisos

    def accept(self):
        """Guarda los datos y acepta"""
        self.leer_campos()
        self.result = {
            "datos": self.datos,
            "tapa": self.check_tapa.isChecked(),
            "contratapa": self.check_contratapa.isChecked()
        }
        super().accept()
