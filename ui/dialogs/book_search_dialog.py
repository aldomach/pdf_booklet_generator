"""
Buscar los datos y las imágenes de un libro en internet y elegir cuáles usar
"""
import os

from PySide6.QtCore import QSize, QStandardPaths, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QProgressBar,
    QPushButton, QScrollArea, QVBoxLayout, QWidget
)

from core.book_search import (
    buscar_libros, datos_de_edicion, guardar_imagenes, imagenes_de, nombre_edicion, traer_libro, traer_miniaturas
)
from ui.widgets.custom_widgets import permitir_maximizar

LARGO_MUESTRA = 220
# Empiezan sin marcar: suelen estar en otro idioma o no hacer falta
SIN_MARCAR = ("frase",)
CARAS = {"tapa": "Tapa:", "contratapa": "Contratapa:"}
IMAGENES = {"imagen": "Imagen de la plantilla:", "foto_autor": "Foto del autor:"}
TRABAJOS = ("buscar_libro", "miniaturas_libro")
NO_CAMBIAR, PLANTILLA = "", "plantilla"  # Las demás opciones son la dirección de una imagen


def carpeta_imagenes():
    """Donde se guardan las que se traen: a la vista del usuario, porque el libro las necesita"""
    imagenes = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    return os.path.join(imagenes or os.path.expanduser("~"), "PDF Booklet")


class BookSearchDialog(QDialog):
    """
    Al aceptar deja en self.result los datos elegidos, {campo: texto o ruta de imagen}, y en
    self.caras cómo hacer cada cara: {cara: "plantilla" o ruta de una imagen}, solo las que cambian.
    Si self.libro_nuevo, lo que no esté en self.result se borra.
    """
    
    def __init__(self, trabajos, etiquetas, actuales, parent=None, caras_propias=None, recuerdo=None):
        """
        Args:
            trabajos: Trabajos donde correr las consultas
            etiquetas: Nombre de cada campo, en el orden en que se muestran
            actuales: Lo que ya está cargado; no se reemplaza salvo que se marque
            caras_propias: {cara: "archivo" o "desactivada"}, las que no cambian salvo que se elija
            recuerdo: Diccionario donde queda la búsqueda al cerrar, para seguir desde ahí la próxima vez
        """
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Buscar datos del libro")
        self.resize(780, 760)
        self.trabajos, self.etiquetas, self.actuales = trabajos, etiquetas, actuales
        self.libros, self.libro, self.datos, self.casillas, self.result = [], None, {}, {}, {}
        self.caras, self.caras_propias, self.miniaturas, self.mostrado = {}, caras_propias or {}, {}, (None, False)
        self.libro_nuevo = False
        self.contenidos = {}  # Lo que ya se descargó: {dirección: contenido}
        self.recuerdo = {} if recuerdo is None else recuerdo
        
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
        
        # El avance va acá: el de la ventana principal queda tapado
        self.progreso = QWidget()
        politica = self.progreso.sizePolicy()
        politica.setRetainSizeWhenHidden(True)  # Que la ventana no salte cada vez que aparece
        self.progreso.setSizePolicy(politica)
        fila = QHBoxLayout(self.progreso)
        fila.setContentsMargins(0, 0, 0, 0)
        self.texto_progreso, self.barra = QLabel(), QProgressBar()
        self.barra.setRange(0, 0)  # No se sabe cuánto falta: solo muestra que está trabajando
        self.barra.setTextVisible(False)
        fila.addWidget(self.texto_progreso)
        fila.addWidget(self.barra, 1)
        self.progreso.hide()
        layout.addWidget(self.progreso)
        self.trabajos.empezo.connect(self.on_empezo)
        self.trabajos.termino.connect(self.on_termino)
        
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
        
        fila = QHBoxLayout()
        self.check_nuevo = QCheckBox("Es otro libro: borrar los datos que ya cargué")
        self.check_nuevo.setToolTip("Lo que no se encuentre o no marques queda vacío. El diseño y los colores no cambian")
        self.check_nuevo.setVisible(any(valor and valor.strip() for valor in actuales.values()))
        self.check_nuevo.toggled.connect(self.on_nuevo_cambiado)
        fila.addWidget(self.check_nuevo)
        fila.addStretch()
        self.botones_marcar = []
        for texto, marcar in (("Marcar todo", True), ("Desmarcar todo", False)):
            boton = QPushButton(texto)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, m=marcar: self.marcar_todo(m))
            fila.addWidget(boton)
            self.botones_marcar.append(boton)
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
        self.finished.connect(self.al_cerrar)
        self.vaciar()
        self.retomar()
    
    def al_cerrar(self):
        """Corta lo que esté trayendo y recuerda la búsqueda, se haya usado o no"""
        self.trabajos.empezo.disconnect(self.on_empezo)
        self.trabajos.termino.disconnect(self.on_termino)
        for clave in TRABAJOS:
            self.trabajos.cancelar(clave)
        if self.libros:
            self.recuerdo.update(
                texto=self.buscado, libros=self.libros, libro=self.libro, fila=self.lista.currentRow(),
                edicion=self.combo_edicion.currentIndex(), miniaturas=self.miniaturas
            )
    
    def retomar(self):
        """Vuelve a la última búsqueda, con el mismo libro y la misma edición, sin consultar otra vez"""
        self.buscado = self.recuerdo.get("texto", "")
        if not self.recuerdo:
            return
        self.texto.setText(self.buscado)
        self.miniaturas = dict(self.recuerdo["miniaturas"])
        self.libros = self.recuerdo["libros"]
        self.llenar_lista()
        libro = self.recuerdo["libro"]
        if not libro:
            self.estado.setText("Esta es tu última búsqueda. Elegí el libro de la lista.")
            return
        self.lista.blockSignals(True)
        self.lista.setCurrentRow(self.recuerdo["fila"])
        self.lista.blockSignals(False)
        self.mostrar_libro(libro, self.recuerdo["edicion"])
        self.estado.setText("Esta es tu última búsqueda, con la misma edición. Lo que ya cargaste está sin marcar.")
    
    def on_empezo(self, clave, _texto):
        if clave in TRABAJOS:
            self.mostrar_progreso()
    
    def on_termino(self, clave):
        if clave in TRABAJOS:
            self.mostrar_progreso()
    
    def mostrar_progreso(self):
        """Muestra la barra mientras quede algo por traer"""
        activos = [clave for clave in TRABAJOS if self.trabajos.activo(clave)]
        self.progreso.setVisible(bool(activos))
        if activos:
            self.texto_progreso.setText(
                self.aviso_consulta if activos[0] == "buscar_libro" else "Trayendo las miniaturas..."
            )
    
    def vaciar(self):
        """Saca el libro elegido"""
        self.trabajos.cancelar("miniaturas_libro")
        self.libro = None
        self.combo_edicion.blockSignals(True)
        self.combo_edicion.clear()
        self.combo_edicion.blockSignals(False)
        self.combo_edicion.setEnabled(False)
        self.mostrar_datos()
    
    def marcar_todo(self, marcar):
        for casilla in self.casillas.values():
            casilla.setChecked(marcar)
    
    def on_nuevo_cambiado(self, nuevo):
        """Con otro libro, todo lo encontrado empieza marcado: ya no hay nada que cuidar"""
        self.libro_nuevo = nuevo
        self.mostrar_datos()
    
    def consultar(self, aviso, funcion, al_terminar):
        def fallar(error):
            self.trabar(False)
            self.actualizar()
            self.estado.setText(f"⚠ {error}")
        
        self.aviso_consulta = aviso
        self.estado.setText("Puede tardar unos segundos.")
        self.trabajos.empezar(
            "buscar_libro", "Buscando el libro", lambda _hilo: funcion(), al_terminar,
            fallar,
            lambda: self.estado.setText("Búsqueda cancelada.")
        )
    
    def buscar(self):
        texto = self.texto.text().strip()
        if not texto:
            return
        self.buscado, self.libros = texto, []
        self.llenar_lista()
        self.vaciar()
        self.consultar("Buscando...", lambda: buscar_libros(texto), self.mostrar_libros)
    
    def llenar_lista(self):
        self.lista.blockSignals(True)
        self.lista.clear()
        for libro in self.libros:
            partes = [libro["titulo"], ", ".join(libro["autores"]), str(libro["anio"] or "")]
            if libro["ediciones"] > 1:
                partes.append(f"{libro['ediciones']} ediciones")
            self.lista.addItem(" · ".join(parte for parte in partes if parte))
        self.lista.setCurrentRow(-1)
        self.lista.blockSignals(False)
    
    def mostrar_libros(self, libros):
        self.libros = libros
        self.llenar_lista()
        if not libros:
            self.estado.setText("No se encontró. Si buscaste por ISBN, probá con el título; si no, con menos palabras.")
        elif libros[0]["parecido"]:
            self.estado.setText("No está tal como lo escribiste. Estos son los más parecidos: elegí uno de la lista.")
        elif len(libros) == 1:
            self.lista.setCurrentRow(0)
        else:
            self.estado.setText("Elegí el libro de la lista.")
    
    def elegir_libro(self, fila):
        if 0 <= fila < len(self.libros):
            libro = self.libros[fila]
            self.vaciar()
            self.consultar("Trayendo los datos...", lambda: traer_libro(libro), self.mostrar_libro)
    
    def mostrar_libro(self, libro, indice=0):
        self.libro = libro
        self.combo_edicion.blockSignals(True)
        for edicion in libro["ediciones"]:
            self.combo_edicion.addItem(nombre_edicion(edicion))
        self.combo_edicion.setCurrentIndex(indice if libro["ediciones"] else -1)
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
            valor, actual = self.datos[campo], "" if self.libro_nuevo else self.actuales.get(campo, "").strip()
            fila = QHBoxLayout()
            casilla = QCheckBox(etiqueta)
            casilla.setFixedWidth(120)
            casilla.setChecked(not actual and (self.libro_nuevo or campo not in SIN_MARCAR))
            casilla.toggled.connect(self.actualizar)
            self.casillas[campo] = casilla
            fila.addWidget(casilla, 0, Qt.AlignmentFlag.AlignTop)
            muestra = valor if len(valor) <= LARGO_MUESTRA else valor[:LARGO_MUESTRA].rstrip() + "…"
            if actual:
                igual = " ".join(actual.split()) == " ".join(valor.split())
                muestra += "\n(✔ ya está cargado)" if igual else "\n(reemplaza lo que ya cargaste)"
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
        Llena las listas de imágenes y pide las miniaturas que falten. Mientras sea el mismo libro
        conserva las imágenes elegidas.
        """
        anterior, self.mostrado = self.mostrado, (self.libro, self.libro_nuevo)
        for clave, combo in self.combos.items():
            es_cara, imagenes = clave in CARAS, fotos if clave == "foto_autor" else tapas
            elegida = combo.currentData() or NO_CAMBIAR
            combo.blockSignals(True)
            combo.clear()
            if es_cara:
                combo.addItem("Crear con plantilla", PLANTILLA)
            combo.addItem("Sin imagen" if self.libro_nuevo and not es_cara else "Dejar como está", NO_CAMBIAR)
            for imagen in imagenes:
                nombre = f"Imagen completa: {imagen['nombre'].lower()}" if es_cara else imagen["nombre"]
                combo.addItem(nombre, imagen["grande"])
                combo.setItemData(combo.count() - 1, imagen["chica"], Qt.ItemDataRole.UserRole + 1)
            if es_cara:
                # El archivo que tenía es del libro anterior
                propia = self.caras_propias.get(clave)
                inicial = NO_CAMBIAR if propia == "desactivada" or propia and not self.libro_nuevo else PLANTILLA
            else:
                foto_nueva = clave == "foto_autor" and fotos and (self.libro_nuevo or not self.actuales.get(clave))
                inicial = fotos[0]["grande"] if foto_nueva else NO_CAMBIAR
            conservar = anterior[0] is self.libro and (
                anterior[1] == self.libro_nuevo or elegida not in (NO_CAMBIAR, PLANTILLA)
            )
            if not conservar or combo.findData(elegida) < 0:
                elegida = inicial
            combo.setCurrentIndex(combo.findData(elegida))
            combo.setEnabled(bool(self.libro) and combo.count() > 1)
            combo.blockSignals(False)
        self.poner_miniaturas({})
        # Primero la foto del autor: es lo que más se usa, y así se puede aceptar sin esperar las tapas
        self.pedir_miniaturas([[imagen["chica"] for imagen in lista] for lista in (fotos, tapas)])
    
    def pedir_miniaturas(self, tandas):
        """Trae las miniaturas que falten, una tanda después de la otra"""
        while tandas:
            faltan, tandas = [d for d in tandas[0] if d not in self.miniaturas], tandas[1:]
            if faltan:
                def al_llegar(contenidos, siguientes=tandas):
                    self.poner_miniaturas(contenidos)
                    self.pedir_miniaturas(siguientes)
                
                self.trabajos.empezar(
                    "miniaturas_libro", "Trayendo las imágenes",
                    lambda hilo: traer_miniaturas(faltan, hilo.cancelar.is_set), al_llegar
                )
                return
    
    def poner_miniaturas(self, contenidos):
        self.contenidos.update(contenidos)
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
        for boton in self.botones_marcar:
            boton.setEnabled(bool(self.casillas))
    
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
            self.recuerdo.setdefault("traidas", {}).update(rutas)  # Para no ofrecerlas de nuevo
            self.caras = {clave: rutas.get(valor, valor) for clave, valor in elegidas.items() if clave in CARAS}
            self.result = {**datos, **{clave: rutas[elegidas[clave]] for clave in IMAGENES if clave in elegidas}}
            super(BookSearchDialog, self).accept()
        
        if not nombres:
            terminar({})
            return
        self.trabajos.cancelar("miniaturas_libro")  # Que no demoren a la elegida
        self.trabar(True)
        carpeta = carpeta_imagenes()
        self.consultar(
            "Trayendo las imágenes elegidas...", lambda: guardar_imagenes(nombres, carpeta, self.contenidos), terminar
        )
    
    def trabar(self, trabada):
        """Mientras trae las imágenes elegidas, solo se puede cancelar"""
        for control in (self.texto, self.btn_buscar, self.lista, self.scroll, self.check_nuevo, *self.botones_marcar):
            control.setEnabled(not trabada)
        for combo in (self.combo_edicion, *self.combos.values()):
            combo.setEnabled(bool(self.libro) and not trabada and combo.count() > 1)
        self.btn_usar.setEnabled(not trabada)
