"""
Buscar los datos y las imágenes de un libro en internet y elegir cuáles usar
"""
import os

from PySide6.QtCore import QSize, QStandardPaths, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QScrollArea, QVBoxLayout, QWidget
)

from core.book_search import (
    buscar_libros, datos_de_edicion, guardar_imagenes, imagenes_de, nombre_edicion, traer_libro, traer_miniaturas
)

LARGO_MUESTRA = 220
# Empiezan sin marcar: suelen estar en otro idioma o no hacer falta
SIN_MARCAR = ("frase",)
CARAS = {"tapa": "Tapa:", "contratapa": "Contratapa:"}
IMAGENES = {"imagen": "Imagen de la plantilla:", "foto_autor": "Foto del autor:"}
NO_CAMBIAR, PLANTILLA = "", "plantilla"  # Las demás opciones son la dirección de una imagen


def carpeta_imagenes():
    """Donde se guardan las que se traen: a la vista del usuario, porque el libro las necesita"""
    imagenes = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    return os.path.join(imagenes or os.path.expanduser("~"), "PDF Booklet")


class BookSearchDialog(QDialog):
    """
    Al aceptar deja en self.result los datos elegidos, {campo: texto o ruta de imagen}, y en
    self.caras cómo hacer cada cara: {cara: "plantilla" o ruta de una imagen}, solo las que cambian.
    """
    
    def __init__(self, trabajos, etiquetas, actuales, parent=None, caras_propias=()):
        """
        Args:
            trabajos: Trabajos donde correr las consultas
            etiquetas: Nombre de cada campo, en el orden en que se muestran
            actuales: Lo que ya está cargado; no se reemplaza salvo que se marque
            caras_propias: Las que ya tienen un archivo o no se usan; no cambian salvo que se elija
        """
        super().__init__(parent)
        self.setWindowTitle("Buscar datos del libro")
        self.resize(780, 760)
        self.trabajos, self.etiquetas, self.actuales = trabajos, etiquetas, actuales
        self.libros, self.libro, self.datos, self.casillas, self.result = [], None, {}, {}, {}
        self.caras, self.caras_propias, self.miniaturas, self.mostrado = {}, caras_propias, {}, None
        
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
        
        grilla = QGridLayout()
        self.combos = {}
        for i, (clave, etiqueta) in enumerate({**CARAS, **IMAGENES}.items()):
            grilla.addWidget(QLabel(etiqueta), i // 2, i % 2 * 2)
            combo = QComboBox()
            combo.setIconSize(QSize(48, 64))
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.currentIndexChanged.connect(self.actualizar)
            grilla.addWidget(combo, i // 2, i % 2 * 2 + 1)
            grilla.setColumnStretch(i % 2 * 2 + 1, 1)
            self.combos[clave] = combo
        layout.addLayout(grilla)
        
        botones = QDialogButtonBox()
        self.btn_usar = botones.addButton("Usar lo marcado", QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_usar.setAutoDefault(False)
        cancelar = botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        cancelar.setAutoDefault(False)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.finished.connect(lambda: [self.trabajos.cancelar(c) for c in ("buscar_libro", "miniaturas_libro")])
        self.vaciar()
    
    def vaciar(self):
        """Saca el libro elegido"""
        self.trabajos.cancelar("miniaturas_libro")
        self.libro = None
        self.combo_edicion.blockSignals(True)
        self.combo_edicion.clear()
        self.combo_edicion.blockSignals(False)
        self.combo_edicion.setEnabled(False)
        self.mostrar_datos()
    
    def consultar(self, aviso, funcion, al_terminar):
        def fallar(error):
            self.trabar(False)
            self.actualizar()
            self.estado.setText(f"⚠ {error}")
        
        self.estado.setText(aviso)
        self.trabajos.empezar(
            "buscar_libro", "Buscando el libro", lambda _hilo: funcion(), al_terminar,
            fallar,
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
        tapas = fotos = ()
        if self.libro:
            ediciones = self.libro["ediciones"]
            edicion = ediciones[self.combo_edicion.currentIndex()] if ediciones else {}
            self.datos = datos_de_edicion(self.libro, edicion)
            tapas, fotos = imagenes_de(self.libro, edicion)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        for campo, etiqueta in self.etiquetas.items():
            if campo not in self.datos:
                continue
            valor, actual = self.datos[campo], self.actuales.get(campo, "").strip()
            fila = QHBoxLayout()
            casilla = QCheckBox(etiqueta)
            casilla.setFixedWidth(120)
            casilla.setChecked(not actual and campo not in SIN_MARCAR)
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
        self.mostrar_imagenes(tapas, fotos)
        self.actualizar()
    
    def mostrar_imagenes(self, tapas, fotos):
        """
        Llena las listas de imágenes y pide las miniaturas que falten. Al cambiar solo de edición
        conserva lo elegido.
        """
        mismo_libro, self.mostrado = self.libro is self.mostrado, self.libro
        for clave, combo in self.combos.items():
            es_cara, imagenes = clave in CARAS, fotos if clave == "foto_autor" else tapas
            elegida = combo.currentData() or NO_CAMBIAR
            combo.blockSignals(True)
            combo.clear()
            if es_cara:
                combo.addItem("Crear con plantilla", PLANTILLA)
            combo.addItem("Dejar como está", NO_CAMBIAR)
            for imagen in imagenes:
                nombre = f"Imagen completa: {imagen['nombre'].lower()}" if es_cara else imagen["nombre"]
                combo.addItem(nombre, imagen["grande"])
                combo.setItemData(combo.count() - 1, imagen["chica"], Qt.ItemDataRole.UserRole + 1)
            if es_cara:
                inicial = NO_CAMBIAR if clave in self.caras_propias else PLANTILLA
            else:
                foto_nueva = clave == "foto_autor" and fotos and not self.actuales.get(clave)
                inicial = fotos[0]["grande"] if foto_nueva else NO_CAMBIAR
            if not mismo_libro or combo.findData(elegida) < 0:
                elegida = inicial
            combo.setCurrentIndex(combo.findData(elegida))
            combo.setEnabled(bool(self.libro) and combo.count() > 1)
            combo.blockSignals(False)
        self.poner_miniaturas({})
        faltan = [imagen["chica"] for imagen in (*tapas, *fotos) if imagen["chica"] not in self.miniaturas]
        if faltan:
            self.trabajos.empezar(
                "miniaturas_libro", "Trayendo las imágenes", lambda _hilo: traer_miniaturas(faltan), self.poner_miniaturas
            )
    
    def poner_miniaturas(self, contenidos):
        for direccion, contenido in contenidos.items():
            pixmap = QPixmap()
            if pixmap.loadFromData(contenido):
                self.miniaturas[direccion] = QIcon(pixmap)
        for combo in self.combos.values():
            for i in range(combo.count()):
                icono = self.miniaturas.get(combo.itemData(i, Qt.ItemDataRole.UserRole + 1))
                if icono:
                    combo.setItemIcon(i, icono)
    
    def actualizar(self):
        marcadas = any(casilla.isChecked() for casilla in self.casillas.values())
        elegidas = any(combo.currentData() != NO_CAMBIAR for combo in self.combos.values())
        self.btn_usar.setEnabled(bool(self.libro) and (marcadas or elegidas))
    
    def accept(self):
        """Trae las imágenes elegidas antes de cerrar; si no se puede, la ventana queda abierta"""
        datos = {campo: self.datos[campo] for campo, casilla in self.casillas.items() if casilla.isChecked()}
        elegidas = {clave: combo.currentData() for clave, combo in self.combos.items() if combo.currentData() != NO_CAMBIAR}
        titulo = self.datos.get("titulo") or "Libro"
        nombres = {
            valor: f"{titulo} - {'autor' if clave == 'foto_autor' else 'tapa'}"
            for clave, valor in elegidas.items() if valor != PLANTILLA
        }
        
        def terminar(rutas):
            self.caras = {clave: rutas.get(valor, valor) for clave, valor in elegidas.items() if clave in CARAS}
            self.result = {**datos, **{clave: rutas[elegidas[clave]] for clave in IMAGENES if clave in elegidas}}
            super(BookSearchDialog, self).accept()
        
        if not nombres:
            terminar({})
            return
        self.trabar(True)
        carpeta = carpeta_imagenes()
        self.consultar(
            "Trayendo las imágenes elegidas...", lambda: guardar_imagenes(nombres, carpeta), terminar
        )
    
    def trabar(self, trabada):
        """Mientras trae las imágenes elegidas, solo se puede cancelar"""
        for control in (self.texto, self.btn_buscar, self.lista, self.scroll):
            control.setEnabled(not trabada)
        for combo in (self.combo_edicion, *self.combos.values()):
            combo.setEnabled(bool(self.libro) and not trabada and combo.count() > 1)
        self.btn_usar.setEnabled(not trabada)
