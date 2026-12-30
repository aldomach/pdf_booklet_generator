"""
Buscar los datos de un libro en internet y elegir cuáles usar
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QScrollArea, QVBoxLayout, QWidget
)

from core.book_search import buscar_libros, datos_de_edicion, nombre_edicion, traer_libro

LARGO_MUESTRA = 220


class BookSearchDialog(QDialog):
    """Al aceptar, deja en self.result los datos elegidos: {campo: texto}"""
    
    def __init__(self, trabajos, etiquetas, actuales, parent=None):
        """
        Args:
            trabajos: Trabajos donde correr las consultas
            etiquetas: Nombre de cada campo, en el orden en que se muestran
            actuales: Lo que ya está cargado; no se reemplaza salvo que se marque
        """
        super().__init__(parent)
        self.setWindowTitle("Buscar datos del libro")
        self.resize(760, 620)
        self.trabajos, self.etiquetas, self.actuales = trabajos, etiquetas, actuales
        self.libros, self.libro, self.datos, self.casillas, self.result = [], None, {}, {}, {}
        
        layout = QVBoxLayout(self)
        fila = QHBoxLayout()
        self.texto = QLineEdit(actuales.get("isbn") or f"{actuales.get('titulo', '')} {actuales.get('autor', '')}".strip())
        self.texto.setPlaceholderText("ISBN, o título y autor")
        fila.addWidget(self.texto, 1)
        self.btn_buscar = QPushButton("Buscar")
        self.btn_buscar.setDefault(True)
        self.btn_buscar.clicked.connect(self.buscar)
        fila.addWidget(self.btn_buscar)
        layout.addLayout(fila)
        
        self.estado = QLabel("Busca en Open Library, un catálogo abierto. Con el ISBN se encuentra la edición exacta.")
        self.estado.setWordWrap(True)
        layout.addWidget(self.estado)
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self.elegir_libro)
        layout.addWidget(self.lista, 2)
        
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Edición:"))
        self.combo_edicion = QComboBox()
        self.combo_edicion.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_edicion.setEnabled(False)
        self.combo_edicion.currentIndexChanged.connect(self.mostrar_datos)
        fila.addWidget(self.combo_edicion, 1)
        layout.addLayout(fila)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll, 3)
        
        botones = QDialogButtonBox()
        self.btn_usar = botones.addButton("Usar lo marcado", QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_usar.setAutoDefault(False)
        cancelar = botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        cancelar.setAutoDefault(False)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.finished.connect(lambda: self.trabajos.cancelar("buscar_libro"))
        self.vaciar()
    
    def vaciar(self):
        """Saca el libro elegido"""
        self.libro = None
        self.combo_edicion.blockSignals(True)
        self.combo_edicion.clear()
        self.combo_edicion.blockSignals(False)
        self.combo_edicion.setEnabled(False)
        self.mostrar_datos()
    
    def consultar(self, aviso, funcion, al_terminar):
        self.estado.setText(aviso)
        self.trabajos.empezar(
            "buscar_libro", "Buscando el libro", lambda _hilo: funcion(), al_terminar,
            lambda error: self.estado.setText(f"⚠ {error}"),
            lambda: self.estado.setText("Búsqueda cancelada.")
        )
    
    def buscar(self):
        texto = self.texto.text().strip()
        if not texto:
            return
        self.lista.blockSignals(True)
        self.lista.clear()
        self.lista.blockSignals(False)
        self.vaciar()
        self.consultar("Buscando...", lambda: buscar_libros(texto), self.mostrar_libros)
    
    def mostrar_libros(self, libros):
        self.libros = libros
        self.lista.blockSignals(True)
        for libro in libros:
            partes = [libro["titulo"], ", ".join(libro["autores"]), str(libro["anio"] or "")]
            if libro["ediciones"] > 1:
                partes.append(f"{libro['ediciones']} ediciones")
            self.lista.addItem(" · ".join(parte for parte in partes if parte))
        self.lista.setCurrentRow(-1)
        self.lista.blockSignals(False)
        if not libros:
            self.estado.setText("No se encontró. Probá con menos palabras, o solo con el título.")
        elif len(libros) == 1:
            self.lista.setCurrentRow(0)
        else:
            self.estado.setText("Elegí el libro de la lista.")
    
    def elegir_libro(self, fila):
        if 0 <= fila < len(self.libros):
            libro = self.libros[fila]
            self.vaciar()
            self.consultar("Trayendo los datos...", lambda: traer_libro(libro), self.mostrar_libro)
    
    def mostrar_libro(self, libro):
        self.libro = libro
        self.combo_edicion.blockSignals(True)
        for edicion in libro["ediciones"]:
            self.combo_edicion.addItem(nombre_edicion(edicion))
        self.combo_edicion.blockSignals(False)
        self.combo_edicion.setEnabled(len(libro["ediciones"]) > 1)
        self.estado.setText("Marcá lo que quieras usar. Los textos pueden estar en otro idioma: después se pueden editar.")
        self.mostrar_datos()
    
    def mostrar_datos(self):
        """Muestra lo que se encontró de la edición elegida"""
        self.datos, self.casillas = {}, {}
        if self.libro:
            ediciones = self.libro["ediciones"]
            edicion = ediciones[self.combo_edicion.currentIndex()] if ediciones else {}
            self.datos = datos_de_edicion(self.libro, edicion)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        for campo, etiqueta in self.etiquetas.items():
            if campo not in self.datos:
                continue
            valor, actual = self.datos[campo], self.actuales.get(campo, "").strip()
            fila = QHBoxLayout()
            casilla = QCheckBox(etiqueta)
            casilla.setFixedWidth(120)
            casilla.setChecked(not actual)
            casilla.toggled.connect(self.actualizar)
            self.casillas[campo] = casilla
            fila.addWidget(casilla, 0, Qt.AlignmentFlag.AlignTop)
            muestra = valor if len(valor) <= LARGO_MUESTRA else valor[:LARGO_MUESTRA].rstrip() + "…"
            if actual and actual != valor:
                muestra += "\n(reemplaza lo que ya cargaste)"
            texto = QLabel()
            texto.setTextFormat(Qt.TextFormat.PlainText)  # Viene de internet: que no se interprete
            texto.setText(muestra)
            texto.setWordWrap(True)
            fila.addWidget(texto, 1)
            layout.addLayout(fila)
        layout.addStretch()
        self.scroll.setWidget(panel)
        self.actualizar()
    
    def actualizar(self):
        self.btn_usar.setEnabled(any(casilla.isChecked() for casilla in self.casillas.values()))
    
    def accept(self):
        self.result = {campo: self.datos[campo] for campo, casilla in self.casillas.items() if casilla.isChecked()}
        super().accept()
