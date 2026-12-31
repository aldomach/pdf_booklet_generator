"""
Ventana única de tapa, contratapa y lomo: usar una imagen o PDF, o crearlos con una plantilla
"""
import copy
import logging
import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout, QGroupBox, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QCheckBox, QRadioButton, QComboBox, QFontComboBox, QSpinBox, QColorDialog, QMenu,
    QDialogButtonBox, QDoubleSpinBox, QFileDialog, QMessageBox, QScrollArea, QSplitter, QTabBar, QWidget, QFrame
)
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QImageReader, QPixmap
from PIL import Image, ImageOps

from config.blank_insertion import ANTERIORES, IMAGENES_PLANTILLA, LOMO_INICIAL, imagenes_de_caras, libro_de, usa_plantilla
from config.partes import hay_datos, recortar
from config.project_config import ArchivoIncompatible, ProjectConfig, buscar_archivo
from core.barcodes import normalizar_isbn
from core.book_search import guardar_imagenes, imagenes_de
from core.cover_sheet import (
    ESCALA_FORMATO, GROSOR_PAPEL, anchos_lomo, ancho_lomo_activo, opciones_de_hoja
)
from core.cover_templates import (
    CAMPOS, COLORES, LETRA_COMUN, LETRAS, PLANTILLAS, ERRORES_PLANTILLAS, abrir_imagen, cargar_plantillas, colores_de_imagen,
    completar_datos, componer_cara, componer_lomo, datos_de, datos_sin_lugar, elemento_imagen, letras_de, lugares_posibles,
    transformacion_imagen
)
from core.formatos import medida_cara
from core.image_transform_utils import apply_image_adjustments
from core.image_utils import abrir_pagina_pdf, contar_paginas_pdf, pisa_alguno
from ui import preferencias
from ui.background import Trabajos
from ui.cover_output import SalidaTapas
from ui.dialogs.book_search_dialog import BookSearchDialog, carpeta_imagenes
from ui.messages import confirmar_restablecer
from ui.file_dialogs import carpeta_inicial, filtro, guardar_como
from ui.widgets.cover_faces_view import CoverFacesView
from ui.widgets.custom_widgets import pil_a_pixmap, permitir_maximizar, resaltar_pestanas, tono_de_imagen
from ui.widgets.image_adjust_panel import ImageAdjustPanel
from ui.widgets.output_section import llenar_combo_hojas
from ui.widgets.palette_picker import PalettePicker

CARAS = ("tapa", "contratapa")
PARTES = (*CARAS, "lomo")  # Lo que se elige dentro de la segunda pestaña; la primera es "libro"

# Claves de la configuración que cambian de nombre según la cara
BLANCOS = {
    "tapa": ("pagina_blanco_despues", "cantidad_blancos_despues", "Agregar página/s en blanco después"),
    "contratapa": ("pagina_blanco_antes", "cantidad_blancos_antes", "Agregar página/s en blanco antes")
}

# Datos del libro por grupos: (clave, etiqueta, ejemplo, alto). El alto es None si va en un
# renglón, e IMAGEN si es un archivo
IMAGEN = "imagen"
GRUPOS_LIBRO = (
    ("El libro", (
        ("titulo", "Título", "", None), ("subtitulo", "Subtítulo", "", None),
        ("tomo", "Tomo", "Tomo 1", None), ("coleccion", "Colección", "nombre de la serie", None),
        ("imagen", "Imagen", "", IMAGEN)
    )),
    ("Quiénes lo hicieron", (
        ("autor", "Autor", "", None), ("colaboradores", "Colaboran", "Ilustraciones de… Traducción de…", None),
        ("biografia", "Biografía", "Quién es el autor", 64), ("foto_autor", "Foto autor", "", IMAGEN)
    )),
    ("Textos", (
        ("frase", "Frase", "Una cita del libro o una crítica", 46), ("texto_contratapa", "Sinopsis", "", 90)
    )),
    ("Edición", (
        ("editorial", "Editorial", "editorial o sello", None), ("edicion", "Edición", "2.ª edición", None),
        ("lugar_fecha", "Lugar y año", "Buenos Aires, 2026", None),
        ("creditos", "Créditos", "Diseño, corrección, derechos…", 46), ("web", "Web o redes", "www.ejemplo.com", None),
        ("precio", "Precio", "", None), ("qr", "Código QR", "dirección web o texto", None),
        ("isbn", "ISBN", "10 o 13 dígitos", None)
    ))
)

TEXTO_LEGIBLE_PT = 6
MEDIDA_VISTA = 1600
PUNTOS_MINIMOS = 100  # Por pulgada: con menos, una imagen impresa se ve borrosa
SIN_DATOS = {**dict.fromkeys((*CAMPOS, *IMAGENES_PLANTILLA), ""), **{clave: [] for clave in ANTERIORES.values()}, "imagenes_caras": {}}
MAXIMO_RECORDADOS = 8  # Imágenes anteriores que guarda cada cara
# Lo que comparten las tres caras, separado en lo que es del libro y lo que es del diseño
DEL_LIBRO = (*CAMPOS, *IMAGENES_PLANTILLA, *ANTERIORES.values(), "ajuste_imagen", "imagen_entera", "imagenes_caras", "lugares")
DEL_ESTILO = ("plantilla", *COLORES, *LETRAS, "tamano_texto")


def cara_inicial(cara):
    """Configuración de una de PARTES antes de tocar nada"""
    if cara == "lomo":
        return {**LOMO_INICIAL, "origen": "plantilla"}
    activar, cantidad, _ = BLANCOS[cara]
    return {
        "agregar": True, "archivo": None, "page_number": 1, "adjustment": {}, activar: True, cantidad: 1,
        "otros_archivos": [], "origen": "archivo"
    }


class BlankInsertionDialog(QDialog):
    """Configura la tapa y la contratapa. Al aceptar, deja la configuración en self.result"""

    def __init__(self, current_config=None, parent=None, formato="A5", paginas=0, protegidos=(), trabajos=None,
                 busqueda=None):
        """
        Args:
            protegidos: Archivos que no se pueden pisar al guardar el pliego, como el PDF original
            trabajos: Donde correr la búsqueda en internet
            busqueda: Diccionario con la última búsqueda, para que siga al volver a abrir la ventana
        """
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Tapa, contratapa y lomo")
        self.setMinimumSize(900, 600)
        self.resize(1200, 760)

        cargar_plantillas()  # Para tomar las que se agregaron con la app abierta
        self.formato = formato
        self.medida = medida_cara(formato)  # Forma de la página, a escala de una A4
        self.protegidos = list(protegidos)
        self.trabajos = trabajos or Trabajos(self)
        self.busqueda = {} if busqueda is None else busqueda
        self.cantidad_paginas = paginas
        self.original_config = current_config or {}
        self.config = copy.deepcopy(self.original_config)
        self.caras = {}
        for cara in PARTES:
            self.caras[cara] = {**cara_inicial(cara), **self.config.get(cara, {})}
        for cara in CARAS:
            self.caras[cara]["origen"] = "plantilla" if usa_plantilla(self.caras[cara]) else "archivo"
        self.caras["lomo"]["origen"] = "plantilla"

        # Tapa, contratapa y lomo comparten los datos de la plantilla, para que combinen.
        # Si había datos distintos, valen primero los que están en uso.
        self.datos = completar_datos(copy.deepcopy(libro_de({**self.config, **self.caras})))
        self.datos["imagenes_caras"] = imagenes_de_caras(self.datos)

        # Cantidad de páginas de cada archivo (0 si no hay o no se puede abrir)
        self.imagenes, self.miniaturas = {}, {}
        self.trayendo = set()  # Destinos que esperan una imagen de internet
        self.paginas = {cara: self.abrir_archivo(cara) for cara in CARAS}
        self.cara, self.pestana = "tapa", "libro"
        self.mostrando = False  # True mientras se cargan los controles, para ignorar sus señales
        self.inicio_arrastre = None

        # Junta los cambios seguidos (escribir, arrastrar) en un solo redibujo
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.actualizar_vista)

        self.acomodada = False
        self.init_ui()
        self.elegir_pestana("libro")

    # Interfaz
    def init_ui(self):
        """Inicializa la interfaz del diálogo"""
        main_layout = QVBoxLayout(self)
        self.columnas = QSplitter(Qt.Orientation.Horizontal)
        self.columnas.setChildrenCollapsible(False)
        self.columnas.setHandleWidth(10)
        self.columnas.setStyleSheet(
            "QSplitter::handle { background: gray; margin: 0 3px; border-radius: 2px; }"
            "QSplitter::handle:hover { background: palette(highlight); }"
        )

        lado_izquierdo, lado_derecho = QWidget(), QWidget()
        izquierda = QVBoxLayout(lado_izquierdo)
        izquierda.setContentsMargins(0, 0, 0, 0)
        self.vista = CoverFacesView()
        self.vista.cara_elegida.connect(self.on_cara_apretada)
        self.vista.imagen_arrastrada.connect(self.on_imagen_arrastrada)
        izquierda.addWidget(self.vista, 1)
        ayuda = QLabel("Clic en una cara para editarla. Arrastrá su imagen para ubicarla, o la barra del medio para agrandar un lado.")
        ayuda.setWordWrap(True)
        ayuda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        izquierda.addWidget(ayuda)
        self.label_aviso = QLabel()
        self.label_aviso.setWordWrap(True)
        izquierda.addWidget(self.label_aviso)

        derecha = QVBoxLayout(lado_derecho)
        derecha.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabBar()
        resaltar_pestanas(self.tabs)
        self.tabs.setExpanding(True)
        self.tabs.addTab("Datos del libro")
        self.tabs.addTab("Tapa, contratapa y lomo")
        self.tabs.currentChanged.connect(lambda i: self.elegir_pestana(self.cara if i else "libro"))
        derecha.addWidget(self.tabs)

        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.selector_cara = QTabBar()
        resaltar_pestanas(self.selector_cara)
        self.selector_cara.setExpanding(True)
        self.selector_cara.setDrawBase(False)
        for parte in PARTES:
            self.selector_cara.addTab(parte.capitalize())
        self.selector_cara.currentChanged.connect(lambda i: self.elegir_cara(PARTES[i]))
        layout.addWidget(self.selector_cara)
        self.check_agregar = QCheckBox()
        self.check_agregar.toggled.connect(lambda v: self.guardar("agregar", v))
        layout.addWidget(self.check_agregar)

        self.contenido = QWidget()
        layout_contenido = QVBoxLayout(self.contenido)
        layout_contenido.setContentsMargins(0, 0, 0, 0)
        self.radio_archivo = QRadioButton("Usar una imagen o PDF")
        self.radio_plantilla = QRadioButton("Crear con plantilla")
        self.radio_plantilla.toggled.connect(self.on_origen_cambiado)
        fila_origen = QHBoxLayout()
        fila_origen.addWidget(self.radio_archivo)
        fila_origen.addWidget(self.radio_plantilla)
        fila_origen.addStretch()
        layout_contenido.addLayout(fila_origen)
        # Primero, siempre las imágenes. Después lo que es igual en las tres: así no se mueve al pasar
        # de una cara a otra. Lo propio, debajo
        layout_contenido.addWidget(self.crear_grupo_archivo())
        layout_contenido.addWidget(self.crear_grupo_imagenes())
        self.btn_ir_a_datos = QPushButton("Completar los datos del libro...")
        self.btn_ir_a_datos.clicked.connect(lambda: self.elegir_pestana("libro"))
        layout_contenido.addWidget(self.btn_ir_a_datos)
        layout_contenido.addWidget(self.crear_grupo_estilo())
        layout_contenido.addWidget(self.crear_grupo_lomo())

        self.grupo_ajuste = QGroupBox("Ajuste de la imagen")
        self.ajuste = ImageAdjustPanel()
        self.ajuste.cambiado.connect(self.on_ajuste_cambiado)
        self.ajuste.medidas = self.medidas_imagen
        QVBoxLayout(self.grupo_ajuste).addWidget(self.ajuste)
        layout_contenido.addWidget(self.grupo_ajuste)

        fila_blancos = QHBoxLayout()
        self.check_blancos = QCheckBox()
        self.check_blancos.toggled.connect(lambda v: self.guardar(BLANCOS[self.cara][0], v))
        fila_blancos.addWidget(self.check_blancos, 1)
        self.spin_blancos = QSpinBox()
        self.spin_blancos.setRange(1, 99)
        self.spin_blancos.valueChanged.connect(lambda v: self.guardar(BLANCOS[self.cara][1], v))
        fila_blancos.addWidget(self.spin_blancos)
        layout_contenido.addLayout(fila_blancos)
        layout.addWidget(self.contenido)
        layout.addWidget(self.crear_grupo_plantilla())
        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(panel)
        self.panel, self.scroll = panel, scroll
        derecha.addWidget(scroll, 1)
        self.btn_restablecer = QPushButton("Restablecer")
        self.btn_restablecer.setToolTip("Volver a empezar los datos, el estilo o una de las caras")
        self.btn_restablecer.setMenu(self.crear_menu_restablecer())
        derecha.addWidget(self.btn_restablecer, 0, Qt.AlignmentFlag.AlignLeft)
        for lado in (lado_izquierdo, lado_derecho):
            self.columnas.addWidget(lado)
        self.columnas.setStretchFactor(0, 1)  # Al agrandar la ventana crece la vista
        self.columnas.setStretchFactor(1, 0)
        main_layout.addWidget(self.columnas, 1)

        self.button_box = QDialogButtonBox()
        # La hoja va junto al botón: es la misma que se elige en "Crear PDF"
        fila_pliego = QHBoxLayout()
        fila_pliego.addWidget(QLabel("Hoja del pliego:"))
        self.combo_hoja = QComboBox()
        self.combo_hoja.setToolTip("Una hoja más grande deja borde para doblar y pegar")
        self.combo_hoja.currentIndexChanged.connect(self.on_hoja_elegida)
        fila_pliego.addWidget(self.combo_hoja)
        fila_pliego.addWidget(QLabel("Borde para doblar:"))
        self.spin_borde = QSpinBox()
        self.spin_borde.setRange(0, 30)
        self.spin_borde.setSuffix(" mm")
        self.spin_borde.setToolTip(
            "Para forrar una tapa dura: el diseño sigue más allá del borde (lo común es 15 mm)"
        )
        self.spin_borde.setValue(self.caras["lomo"]["borde"])
        self.spin_borde.valueChanged.connect(self.on_borde_cambiado)
        fila_pliego.addWidget(self.spin_borde)
        self.btn_salida = QPushButton("Imprimir o guardar")
        self.btn_salida.setToolTip("Siempre a tamaño real. No hace falta crear el libro ni aceptar los cambios")
        # Lo que se está viendo, aunque todavía no se haya aceptado
        self.salida = SalidaTapas(self, self.armar_resultado, lambda: self.formato, self.elegir_destino)
        self.btn_salida.setMenu(self.salida.crear_menu(self.btn_salida))
        fila_pliego.addWidget(self.btn_salida)
        self.check_recordar = QCheckBox("Recordar carpetas")
        self.check_recordar.setToolTip(
            "Al abrir y guardar empieza en la última carpeta usada: una para las imágenes, otra para los datos\n"
            "y otra para los PDF. Sin marcar, empieza en Documentos."
        )
        self.check_recordar.setChecked(preferencias.abrir().value("tapas/recordar_carpetas", True, type=bool))
        self.check_recordar.toggled.connect(self.on_recordar_cambiado)
        fila_pliego.addWidget(self.check_recordar)
        fila_pliego.addStretch()
        fila_pliego.addWidget(self.button_box)
        self.button_box.addButton("Aceptar", QDialogButtonBox.ButtonRole.AcceptRole)
        self.button_box.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addLayout(fila_pliego)

    def crear_grupo_lomo(self):
        """Medidas del lomo"""
        self.grupo_lomo = QGroupBox("Lomo")
        form = QFormLayout(self.grupo_lomo)
        self.spin_lomo = QDoubleSpinBox()
        self.spin_lomo.setRange(1, 60)
        self.spin_lomo.setSingleStep(0.5)
        self.spin_lomo.setDecimals(1)
        self.spin_lomo.setSuffix(" mm")
        self.spin_lomo.valueChanged.connect(lambda v: self.guardar("ancho", v))
        form.addRow("Ancho real:", self.spin_lomo)

        self.combo_papel = QComboBox()
        for gramaje in GROSOR_PAPEL:
            self.combo_papel.addItem(f"{gramaje} g", gramaje)
        self.combo_papel.currentIndexChanged.connect(
            lambda: self.guardar("papel", self.combo_papel.currentData())
        )
        form.addRow("Papel del libro:", self.combo_papel)

        self.spin_carton = QDoubleSpinBox()
        self.spin_carton.setRange(0.5, 4)
        self.spin_carton.setSingleStep(0.5)
        self.spin_carton.setDecimals(1)
        self.spin_carton.setSuffix(" mm")
        self.spin_carton.setToolTip("Solo se usa para calcular el máximo, si vas a forrar una tapa dura")
        self.spin_carton.valueChanged.connect(lambda v: self.guardar("carton", v))
        form.addRow("Grosor del cartón:", self.spin_carton)

        self.label_sugerencia = QLabel()
        self.label_sugerencia.setWordWrap(True)
        form.addRow(self.label_sugerencia)
        self.btn_minimo = QPushButton()
        self.btn_minimo.clicked.connect(lambda: self.spin_lomo.setValue(self.rango_lomo()[0]))
        form.addRow(self.btn_minimo)
        self.btn_maximo = QPushButton()
        self.btn_maximo.clicked.connect(lambda: self.spin_lomo.setValue(self.rango_lomo()[1]))
        form.addRow(self.btn_maximo)

        self.combo_sentido = QComboBox()
        self.combo_sentido.addItem("De abajo hacia arriba", "sube")
        self.combo_sentido.addItem("De arriba hacia abajo", "baja")
        self.combo_sentido.currentIndexChanged.connect(
            lambda: self.guardar("sentido", self.combo_sentido.currentData())
        )
        form.addRow("Se lee:", self.combo_sentido)

        nota = QLabel(
            "El lomo sale en el pliego de tapa o en una hoja aparte, para un libro pegado o cosido. "
            "Un cuadernillo abrochado no lleva."
        )
        nota.setWordWrap(True)
        form.addRow(nota)
        return self.grupo_lomo

    def crear_grupo_archivo(self):
        """Controles para que la cara sea una imagen o una página de un PDF"""
        self.grupo_archivo = QGroupBox()
        form = QFormLayout(self.grupo_archivo)
        self.btn_archivo = QPushButton()
        tono_de_imagen(self.btn_archivo)
        self.btn_archivo.clicked.connect(lambda: self.on_elegir_imagen(self.cara, self.btn_archivo))
        form.addRow(self.btn_archivo)
        self.spin_pagina = QSpinBox()
        self.spin_pagina.valueChanged.connect(lambda v: self.guardar("page_number", v))
        form.addRow("Página:", self.spin_pagina)
        return self.grupo_archivo

    def crear_grupo_imagenes(self):
        """Las imágenes de la plantilla en la cara elegida: las del libro, hasta que se cambian acá"""
        self.grupo_imagenes = QGroupBox("Imágenes de la plantilla")
        grilla = QGridLayout(self.grupo_imagenes)
        grilla.setColumnStretch(1, 1)
        self.botones_en_cara, self.casillas_en_cara = {}, {}
        for fila, (clave, etiqueta) in enumerate((("imagen", "Imagen:"), ("foto_autor", "Foto autor:"))):
            grilla.addWidget(QLabel(etiqueta), fila, 0)
            botones, self.botones_en_cara[clave] = self._fila_imagen(clave, en_cara=True)
            grilla.addLayout(botones, fila, 1)
            casilla = self.casillas_en_cara[clave] = QCheckBox("Mostrar en la contratapa")
            casilla.setMinimumWidth(casilla.sizeHint().width())  # El más largo: así no se mueve al cambiar de cara
            casilla.toggled.connect(lambda v, d=clave: self.on_lugar_cambiado(d, self.cara, v))
            grilla.addWidget(casilla, fila, 2)
        return self.grupo_imagenes

    def crear_grupo_estilo(self):
        """Diseño, letras y colores: los comparten las caras que usan plantilla"""
        self.grupo_estilo = QGroupBox("Estilo de la plantilla (el mismo en las tres)")
        form = QFormLayout(self.grupo_estilo)
        self.combo_plantilla = QComboBox()
        for clave, plantilla in PLANTILLAS.items():
            completa = all(lugares_posibles(clave).values())
            self.combo_plantilla.addItem(plantilla["nombre"] + (" (todos los datos)" if completa else ""), clave)
        self.combo_plantilla.setCurrentIndex(self.combo_plantilla.findData(self.datos["plantilla"]))
        self.combo_plantilla.currentIndexChanged.connect(self.on_plantilla_cambiada)
        form.addRow("Diseño:", self.combo_plantilla)
        spin = QSpinBox()
        spin.setRange(8, 60)
        spin.setSuffix(" pt")
        spin.setToolTip("Medido sobre un libro A4; se reduce con el tamaño del libro")
        spin.setValue(self.datos["tamano_texto"])
        spin.valueChanged.connect(lambda v: self.guardar_dato("tamano_texto", v))
        self.spin_texto = spin
        form.addRow("Tamaño sinopsis:", spin)

        self.combos_letra = {}
        for clave, etiqueta in (("fuente_titulo", "Letra título:"), ("fuente_texto", "Letra texto:")):
            combo = QFontComboBox()
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)  # Hay letras de nombre larguísimo
            combo.setCurrentFont(QFont(self.datos[clave]))
            combo.currentFontChanged.connect(lambda f, c=clave: self.guardar_dato(c, f.family()))
            form.addRow(etiqueta, combo)
            self.combos_letra[clave] = combo
        self.btn_letras = QPushButton("Usar las letras del diseño")
        self.btn_letras.clicked.connect(lambda: self.poner_letras(letras_de(self.datos["plantilla"])))
        form.addRow("", self.btn_letras)

        self.paletas = PalettePicker()
        self.paletas.elegida.connect(self.usar_colores)
        form.addRow("Paleta:", self.paletas)

        fila_colores = QHBoxLayout()
        self.botones_color = {}
        for clave, texto in (("color_fondo", "Fondo"), ("color_texto", "Texto"), ("color_acento", "Acento")):
            boton = QPushButton(texto)
            boton.clicked.connect(lambda _, c=clave: self.elegir_color(c))
            self.botones_color[clave] = boton
            fila_colores.addWidget(boton)
        form.addRow("Colores:", fila_colores)
        self.btn_colores = QPushButton("Tomar colores de la imagen")
        self.btn_colores.setToolTip("Elegir una combinación con los colores de la imagen")
        self.btn_colores.clicked.connect(self.tomar_colores)
        form.addRow("", self.btn_colores)
        return self.grupo_estilo

    def crear_grupo_plantilla(self):
        """Datos del libro: se cargan una sola vez, y con las casillas se elige en qué caras van"""
        self.grupo_plantilla = QWidget()
        layout = QVBoxLayout(self.grupo_plantilla)
        layout.setContentsMargins(0, 0, 0, 0)
        
        fila = QHBoxLayout()
        for texto, ayuda, funcion in (
            ("Buscar en internet...", "Traer los datos de un catálogo abierto, por ISBN o por título", self.buscar_datos),
            ("Abrir datos...", "Usar los datos guardados en un archivo, un proyecto o una configuración", self.abrir_datos),
            ("Guardar datos...", "Guardar solo los datos del libro, para usarlos otra vez", self.guardar_datos)
        ):
            boton = QPushButton(texto)
            boton.setToolTip(ayuda)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, f=funcion: f())
            fila.addWidget(boton)
        layout.addLayout(fila)
        
        grupo = QGroupBox("Datos y dónde van")
        grilla = QGridLayout(grupo)
        grilla.setColumnStretch(1, 1)
        for columna, nombre in enumerate(("Tapa", "Contra", "Lomo"), 2):
            grilla.addWidget(QLabel(nombre), 0, columna, Qt.AlignmentFlag.AlignCenter)
        
        self.campos, self.casillas, self.botones_imagen = {}, {}, {}
        filas = [fila for nombre, datos in GRUPOS_LIBRO for fila in (nombre, *datos)]
        for fila, dato in enumerate(filas, 1):
            if isinstance(dato, str):
                grilla.addWidget(QLabel(f"<b>{dato}</b>"), fila, 0, 1, 2)
                continue
            clave, etiqueta, ejemplo, alto = dato
            if alto == IMAGEN:
                botones, self.botones_imagen[clave] = self._fila_imagen(clave)
                self._agregar_dato(grilla, fila, clave, etiqueta, botones)
                continue
            if alto:
                campo = QPlainTextEdit(self.datos[clave])
                campo.setFixedHeight(alto)
                campo.setTabChangesFocus(True)
                campo.textChanged.connect(lambda c=clave, w=campo: self.guardar_dato(c, w.toPlainText()))
            else:
                campo = QLineEdit(self.datos[clave])
                campo.textChanged.connect(lambda v, c=clave: self.guardar_dato(c, v))
            campo.setPlaceholderText(ejemplo)
            self.campos[clave] = campo
            self._agregar_dato(grilla, fila, clave, etiqueta, campo)
        
        layout.addWidget(grupo)
        return self.grupo_plantilla

    def _fila_imagen(self, clave, en_cara=False):
        """Retorna un renglón para elegir y quitar una imagen, y sus dos botones"""
        fila = QHBoxLayout()
        elegir, quitar = QPushButton(), QPushButton("Quitar")
        tono_de_imagen(elegir)
        elegir.clicked.connect(lambda: self.on_elegir_imagen((self.cara, clave) if en_cara else clave, elegir))
        quitar.clicked.connect(lambda: self.set_imagen(None, clave, self.cara if en_cara else None))
        fila.addWidget(elegir, 1)
        fila.addWidget(quitar)
        return fila, (elegir, quitar)

    def _agregar_dato(self, grilla, fila, clave, etiqueta, campo):
        """Agrega un renglón: etiqueta, control y una casilla por cara"""
        grilla.addWidget(QLabel(etiqueta), fila, 0)
        if isinstance(campo, QWidget):
            grilla.addWidget(campo, fila, 1)
        else:
            grilla.addLayout(campo, fila, 1)
        for columna, cara in enumerate(("tapa", "contratapa", "lomo"), 2):
            casilla = QCheckBox()
            casilla.toggled.connect(lambda v, d=clave, c=cara: self.on_lugar_cambiado(d, c, v))
            grilla.addWidget(casilla, fila, columna, Qt.AlignmentFlag.AlignCenter)
            self.casillas[clave, cara] = casilla

    # Volver a los valores iniciales
    def crear_menu_restablecer(self):
        """Una entrada por cada cosa que se puede restablecer; solo se habilitan las que cambiaron"""
        menu = QMenu(self)
        self.restablecibles = {}
        for clave, texto, aviso in (
            ("datos", "Los datos del libro", "Se borran los datos del libro y sus imágenes, y las casillas vuelven a su lugar."),
            ("estilo", "El estilo de la plantilla", "Vuelven el diseño, las letras y los colores del principio."),
            ("tapa", "La tapa", "La tapa vuelve a empezar, sin su archivo ni las imágenes que recordaba."),
            ("contratapa", "La contratapa", "La contratapa vuelve a empezar, sin su archivo ni las imágenes que recordaba."),
            ("lomo", "El lomo", "El lomo vuelve a sus medidas iniciales, sin agregarse al pliego."),
            ("todo", "Todo", "Se borra todo lo de esta ventana: datos, estilo, tapa, contratapa y lomo.")
        ):
            if clave in ("tapa", "todo"):
                menu.addSeparator()
            accion = menu.addAction(texto)
            accion.triggered.connect(
                lambda _, c=clave, a=aviso: confirmar_restablecer(self, f"{a} No se borra ningún archivo.")
                and self.restablecer(c)
            )
            self.restablecibles[clave] = accion
        menu.aboutToShow.connect(self.habilitar_restablecer)
        return menu

    def habilitar_restablecer(self):
        for clave, accion in self.restablecibles.items():
            accion.setEnabled(self.cambio(clave))

    def cambio(self, clave):
        """Indica si algo de crear_menu_restablecer es distinto de como empieza"""
        if clave == "todo":
            return any(self.cambio(otra) for otra in self.restablecibles if otra != "todo")
        if clave in PARTES:
            return bool(self.datos["imagenes_caras"].get(clave)) or any(
                self.caras[clave].get(dato, valor) != valor for dato, valor in cara_inicial(clave).items()
            )
        iniciales = completar_datos()
        return any(self.datos[dato] != iniciales[dato] for dato in (DEL_LIBRO if clave == "datos" else DEL_ESTILO))

    def restablecer(self, clave):
        """Vuelve al principio algo de crear_menu_restablecer"""
        todo, iniciales = clave == "todo", completar_datos()
        if clave == "estilo" or todo:
            self.combo_plantilla.blockSignals(True)
            self.combo_plantilla.setCurrentIndex(self.combo_plantilla.findData(iniciales["plantilla"]))
            self.combo_plantilla.blockSignals(False)
            self.datos.update({dato: iniciales[dato] for dato in DEL_ESTILO})
            self.spin_texto.setValue(iniciales["tamano_texto"])
            self.poner_letras(letras_de(iniciales["plantilla"]))
        for cara in PARTES if todo else [clave] if clave in PARTES else []:
            self.cancelar_imagenes(lambda destino: destino == cara or destino[0] == cara)
            self.caras[cara] = cara_inicial(cara)
            self.datos["imagenes_caras"].pop(cara, None)
            if cara == "lomo":
                self.spin_borde.setValue(self.caras["lomo"]["borde"])
            else:
                self.paginas[cara] = self.abrir_archivo(cara)
        if clave == "datos" or todo:
            self.cancelar_imagenes(lambda destino: destino not in CARAS)  # Eran para los datos que se borran
            self.busqueda.clear()
            self.poner_datos({dato: iniciales[dato] for dato in DEL_LIBRO})
        self.mostrar_controles()
        self.actualizar_vista()

    # Cara elegida
    def elegir_cara(self, cara):
        """Cambia la cara que se está editando"""
        self.cara = cara
        self.elegir_pestana(cara)

    def elegir_pestana(self, pestana):
        """Muestra "libro" (los datos) o los controles de una de PARTES"""
        self.pestana = pestana
        if pestana != "libro":
            self.cara = pestana
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(int(pestana != "libro"))
        self.tabs.blockSignals(False)
        self.selector_cara.blockSignals(True)
        self.selector_cara.setCurrentIndex(PARTES.index(self.cara))
        self.selector_cara.blockSignals(False)
        self.mostrar_controles()
        self.actualizar_vista()

    def mostrar_controles(self):
        """Pasa la configuración de la cara elegida a los controles"""
        self.mostrando = True
        config = self.caras[self.cara]
        es_lomo = self.cara == "lomo"
        con_plantilla = config["origen"] == "plantilla"

        self.check_agregar.setText(f"Agregar {self.cara}")
        self.check_agregar.setChecked(config["agregar"])
        # Lo que se ve en el lomo es compartido, salvo sus medidas: sirve aunque no se agregue
        self.contenido.setEnabled(config["agregar"] or es_lomo)
        self.grupo_lomo.setEnabled(config["agregar"])
        self.radio_plantilla.setChecked(con_plantilla)
        self.radio_archivo.setChecked(not con_plantilla)
        # En el lomo quedan a la vista, para que lo de abajo no se corra
        self.radio_plantilla.setEnabled(bool(PLANTILLAS) and not es_lomo)
        self.radio_archivo.setEnabled(not es_lomo)
        self.radio_archivo.setToolTip("El lomo siempre se hace con la plantilla" if es_lomo else "")
        for control in (self.grupo_ajuste, self.check_blancos, self.spin_blancos):
            control.setVisible(not es_lomo)
        self.grupo_lomo.setVisible(es_lomo)
        self.grupo_archivo.setVisible(not con_plantilla)
        en_datos = self.pestana == "libro"
        self.selector_cara.setVisible(not en_datos)
        self.check_agregar.setVisible(not en_datos)
        self.grupo_estilo.setVisible(con_plantilla)
        self.grupo_imagenes.setVisible(con_plantilla)
        self.contenido.setVisible(not en_datos)
        self.grupo_plantilla.setVisible(en_datos)
        self.btn_ir_a_datos.setVisible(con_plantilla)

        if es_lomo:
            self.spin_lomo.setValue(config["ancho"])
            self.combo_sentido.setCurrentIndex(self.combo_sentido.findData(config["sentido"]))
            self.combo_papel.setCurrentIndex(self.combo_papel.findData(config["papel"]))
            self.spin_carton.setValue(config["carton"])
            self._mostrar_sugerencia()
        else:
            self._mostrar_archivo_y_blancos(config)

        posibles = lugares_posibles(self.datos["plantilla"])
        casillas = [*self.casillas.items(), *(((d, self.cara), c) for d, c in self.casillas_en_cara.items())]
        for (dato, cara), casilla in casillas:
            hay_lugar = cara in posibles[dato]
            casilla.setChecked(hay_lugar and cara in self.datos["lugares"][dato])
            casilla.setEnabled(hay_lugar)
            casilla.setToolTip("" if hay_lugar else "Este diseño no tiene lugar para esto acá")
        for casilla in self.casillas_en_cara.values():
            casilla.setText(f"Mostrar en {'el' if es_lomo else 'la'} {self.cara}")
        de_cara = datos_de(self.datos, self.cara)
        for botones, datos, en_cara in ((self.botones_imagen, self.datos, False), (self.botones_en_cara, de_cara, True)):
            for clave, (elegir, quitar) in botones.items():
                self._mostrar_imagen(elegir, (self.cara, clave) if en_cara else clave, datos[clave], "Seleccionar...")
                quitar.setEnabled(bool(datos[clave]))
        self.btn_colores.setEnabled(bool(de_cara["imagen"]))
        self.btn_letras.setEnabled(any(self.datos[c] != letra for c, letra in letras_de(self.datos["plantilla"]).items()))
        if PLANTILLAS:
            self.paletas.mostrar(self.datos, PLANTILLAS[self.datos["plantilla"]]["colores"])
        for clave, boton in self.botones_color.items():
            color = QColor(self.datos[clave])
            letra = "black" if color.lightness() > 127 else "white"
            boton.setStyleSheet(
                f"background-color: {color.name()}; color: {letra}; border: 1px solid gray; padding: 5px;"
            )

        self.ajuste.set_config(self.ajuste_actual())
        self.grupo_ajuste.setEnabled(self.marco_imagen() is not None)

        self.mostrando = False

    def _mostrar_imagen(self, boton, destino, archivo, vacio):
        """Pone en un botón la imagen que tiene; la flecha avisa que abre una lista"""
        texto = vacio
        if archivo:  # Un nombre larguísimo ensancharía la ventana
            nombre = boton.fontMetrics().elidedText(os.path.basename(archivo), Qt.TextElideMode.ElideMiddle, 170)
            texto = nombre.replace("&", "&&")
        if destino in self.trayendo:
            texto = "Trayendo la imagen..."
        elif self.opciones_imagen(destino):
            texto += "  ▾"
        boton.setText(texto)
        boton.setEnabled(destino not in self.trayendo)
        boton.setToolTip(archivo or "Un archivo, la encontrada en internet o una de las que ya usaste")

    def rango_lomo(self):
        """Ancho mínimo y máximo sugeridos para el lomo, en mm"""
        lomo = self.caras["lomo"]
        return anchos_lomo(self.cantidad_paginas, lomo["papel"], lomo["carton"])

    def _mostrar_sugerencia(self):
        """Muestra el rango sugerido para el lomo"""
        minimo, maximo = self.rango_lomo()
        texto_min, texto_max = (f"{valor:.1f} mm".replace(".", ",") for valor in (minimo, maximo))
        hay_libro = self.cantidad_paginas > 0
        if hay_libro:
            sugerencia = f"Sugerido para {self.cantidad_paginas} páginas: entre {texto_min} y {texto_max}."
        else:
            sugerencia = "Cargá el libro para ver el ancho sugerido."
        self.label_sugerencia.setText(sugerencia)
        self.btn_minimo.setText(f"Usar {texto_min}: tapa blanda")
        self.btn_maximo.setText(f"Usar {texto_max}: tapa dura, forrar cartón")
        self.btn_minimo.setVisible(hay_libro)
        self.btn_minimo.setEnabled(minimo >= self.spin_lomo.minimum())
        self.btn_maximo.setVisible(hay_libro)

    def _mostrar_archivo_y_blancos(self, config):
        activar, cantidad, texto_blancos = BLANCOS[self.cara]
        archivo, paginas = config["archivo"], self.paginas[self.cara]
        self.grupo_archivo.setTitle(f"Imagen de la {self.cara}")
        self._mostrar_imagen(self.btn_archivo, self.cara, archivo, "Seleccionar imagen o PDF...")
        self.spin_pagina.setRange(1, max(1, paginas))
        self.spin_pagina.setSuffix(f" de {max(1, paginas)}")
        self.spin_pagina.setValue(config["page_number"])
        self.spin_pagina.setEnabled(paginas > 1)

        self.check_blancos.setText(texto_blancos)
        self.check_blancos.setChecked(config[activar])
        self.spin_blancos.setValue(config[cantidad])
        self.spin_blancos.setEnabled(config[activar])

    def miniatura(self, ruta):
        """Ícono de una imagen; vacío si es un PDF o no se puede abrir"""
        if ruta not in self.miniaturas:
            lector = QImageReader(ruta)
            lector.setAutoTransform(True)
            medida = lector.size()
            if medida.isValid():
                lector.setScaledSize(medida.scaled(QSize(80, 112), Qt.AspectRatioMode.KeepAspectRatio))
            self.miniaturas[ruta] = QIcon(QPixmap.fromImage(lector.read())) if medida.isValid() else QIcon()
        return self.miniaturas[ruta]

    def ajuste_actual(self):
        """Ajustes de la imagen que se está editando: la del archivo o la de la plantilla"""
        if self.caras[self.cara]["origen"] == "plantilla":
            return datos_de(self.datos, self.cara)["ajuste_imagen"]
        return self.caras[self.cara]["adjustment"]

    def marco_imagen(self):
        """Espacio en mm donde va la imagen de la cara elegida, o None si no hay imagen"""
        if self.caras[self.cara]["origen"] == "archivo":
            return QRectF(0, 0, *self.medida) if self.paginas[self.cara] else None
        elemento = elemento_imagen(self.datos, self.cara, self.medida)
        if elemento and abrir_imagen(datos_de(self.datos, self.cara)["imagen"]):
            return QRectF(*elemento["caja"])
        return None

    def medidas_imagen(self):
        """Tamaño de la imagen y de su marco, para los botones Encajar, Cubrir, etc."""
        marco = self.marco_imagen()
        if marco is None:
            return None
        if self.caras[self.cara]["origen"] == "archivo":
            ancho, alto, cubrir = *self._pagina(self.cara).size, False
        else:
            imagen = abrir_imagen(datos_de(self.datos, self.cara)["imagen"])
            ancho, alto = imagen.width(), imagen.height()
            cubrir = elemento_imagen(self.datos, self.cara, self.medida).get("modo") == "cubrir"
        return ancho, alto, marco.width(), marco.height(), cubrir

    # Carpetas: una por cada clase de archivo ("imagenes", "datos" o "pdf")
    def on_recordar_cambiado(self, recordar):
        recuerdo = preferencias.abrir()
        recuerdo.setValue("tapas/recordar_carpetas", recordar)
        if not recordar:
            for clase in ("imagenes", "datos", "pdf"):
                recuerdo.remove(f"tapas/carpeta_{clase}")

    def carpeta(self, clase, nombre=""):
        """Dónde empezar a abrir o guardar, con el nombre sugerido"""
        return os.path.join(carpeta_inicial(f"tapas/carpeta_{clase}", self.check_recordar.isChecked()), nombre)

    def recordar_carpeta(self, clase, ruta):
        """Anota la carpeta de un archivo elegido. Retorna la misma ruta"""
        if ruta and self.check_recordar.isChecked():
            preferencias.abrir().setValue(f"tapas/carpeta_{clase}", os.path.dirname(os.path.abspath(ruta)))
        return ruta

    # Datos del libro: traerlos y guardarlos
    def poner_datos(self, nuevos):
        """Pasa datos del libro a los controles; los que no vienen quedan como están"""
        for clave in CAMPOS:
            if isinstance(nuevos.get(clave), str):
                campo = self.campos[clave]
                (campo.setPlainText if isinstance(campo, QPlainTextEdit) else campo.setText)(nuevos[clave])
                self.datos[clave] = nuevos[clave]  # Un renglón no admite saltos de línea, pero el dato sí
        for clave, anteriores in ANTERIORES.items():
            if clave in nuevos:
                self.recordar_imagen(nuevos[clave], clave)
                self.datos[clave] = nuevos[clave] or None
                if clave == "imagen":
                    self.olvidar_ajustes()
            if isinstance(nuevos.get(anteriores), list):
                self.datos[anteriores] = [ruta for ruta in nuevos[anteriores] if isinstance(ruta, str)]
        if isinstance(nuevos.get("imagenes_caras"), dict):
            self.datos["imagenes_caras"] = copy.deepcopy(imagenes_de_caras(nuevos))
        for clave in ("ajuste_imagen", "lugares"):
            if isinstance(nuevos.get(clave), dict):
                self.datos[clave] = {**(self.datos[clave] if clave == "lugares" else {}), **nuevos[clave]}
        if isinstance(nuevos.get("imagen_entera"), bool):
            self.datos["imagen_entera"] = nuevos["imagen_entera"]
        self.mostrar_controles()
        self.actualizar_vista()

    def buscar_datos(self):
        """Busca el libro en internet"""
        etiquetas = {clave: etiqueta for _, datos in GRUPOS_LIBRO for clave, etiqueta, *_ in datos}
        actuales = {clave: self.datos[clave] for clave in (*CAMPOS, *IMAGENES_PLANTILLA)}
        propias = {}
        for cara in CARAS:
            if not self.caras[cara]["agregar"]:
                propias[cara] = "desactivada"
            elif self.caras[cara]["origen"] == "archivo" and self.caras[cara]["archivo"]:
                propias[cara] = "archivo"
        dialogo = BookSearchDialog(self.trabajos, etiquetas, actuales, self, propias, self.busqueda)
        if dialogo.exec():
            for cara, eleccion in dialogo.caras.items():
                self.caras[cara]["agregar"] = True
                if eleccion == "plantilla":
                    if dialogo.libro_nuevo:
                        self.poner_archivo(cara, None)  # Era del libro anterior
                    self.caras[cara]["origen"] = "plantilla"
                else:
                    self.poner_archivo(cara, eleccion)
            nuevos = dialogo.result
            if dialogo.libro_nuevo:
                nuevos = {**SIN_DATOS, **nuevos}
            self.poner_datos({**nuevos, "ajuste_imagen": {}, "imagen_entera": True} if "imagen" in nuevos else nuevos)

    def abrir_datos(self):
        """Toma solo los datos del libro de cualquier archivo guardado con la app"""
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Abrir datos del libro", self.carpeta("datos"), "Datos, proyecto o configuración (*.json)"
        )
        if not ruta:
            return
        try:
            datos, _ = ProjectConfig.load_config(ruta)
        except ArchivoIncompatible as e:
            QMessageBox.warning(self, "Archivo incompatible", str(e))
            return
        if not hay_datos(datos):
            QMessageBox.warning(self, "Sin datos", "Ese archivo no tiene datos del libro.")
            return
        self.recordar_carpeta("datos", ruta)
        nuevos = recortar(datos, ("datos", "archivos"))["blank_insertion"]["libro"]
        faltan = []
        for lugar in (nuevos, *imagenes_de_caras(nuevos).values()):
            for clave in IMAGENES_PLANTILLA:
                if lugar.get(clave):
                    encontrada = buscar_archivo(lugar[clave], os.path.dirname(os.path.abspath(ruta)))
                    if not encontrada:
                        faltan.append(lugar[clave])
                    lugar[clave] = encontrada or lugar[clave]
        self.busqueda.clear()
        # Si no, los datos se cargan pero no se ven. Una cara con su propio archivo queda como está
        for cara in CARAS:
            if not self.caras[cara]["archivo"] and PLANTILLAS:
                self.caras[cara]["origen"] = "plantilla"
        # Son de otro libro: lo que no traen queda vacío, para no mezclarlos con los de este
        self.poner_datos({**SIN_DATOS, "imagen_entera": not nuevos.get("imagen"), **nuevos})
        if faltan:
            QMessageBox.warning(self, "Faltan archivos", "No se encontraron estas imágenes:\n" + "\n".join(faltan))

    def guardar_datos(self):
        """Guarda los datos del libro, con sus casillas y dónde están sus imágenes"""
        ruta = guardar_como(
            self, "Guardar datos del libro", self.carpeta("datos", "datos_libro.json"), "Datos JSON", "json"
        )
        if not ruta or self.lo_usa_el_libro(ruta):
            return
        try:
            ProjectConfig.save_config(ruta, recortar({"blank_insertion": {"libro": self.datos}}, ("datos", "archivos")))
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar:\n{e}")
            return
        self.recordar_carpeta("datos", ruta)
        QMessageBox.information(self, "Datos guardados", f"Se guardaron en {os.path.basename(ruta)}.")

    def lo_usa_el_libro(self, ruta):
        """Avisa y retorna True si guardar en esa ruta pisaría un archivo del libro"""
        en_uso = [
            *self.protegidos, *(self.datos[clave] for clave in IMAGENES_PLANTILLA), *self.imagenes_propias(),
            *(ruta for clave in ANTERIORES.values() for ruta in self.datos[clave]),
            *(self.caras[cara]["archivo"] for cara in CARAS),
            *(otro["archivo"] for cara in CARAS for otro in self.caras[cara].get("otros_archivos") or [])
        ]
        if not pisa_alguno([ruta], en_uso):
            return False
        QMessageBox.warning(self, "Advertencia", "Ese archivo lo usa el libro. Elegí otro nombre.")
        return True

    # Cambios del usuario
    def guardar(self, clave, valor):
        """Guarda un valor de la cara elegida"""
        if not self.mostrando:
            self.caras[self.cara][clave] = valor
            self.mostrar_controles()
            self.timer.start()

    def guardar_dato(self, clave, valor):
        """Guarda un dato de la plantilla"""
        self.datos[clave] = valor
        self.timer.start()

    def on_lugar_cambiado(self, dato, cara, va):
        """Pone o saca un dato de una cara"""
        if not self.mostrando:
            otras = [c for c in self.datos["lugares"][dato] if c != cara]
            self.datos["lugares"] = {**self.datos["lugares"], dato: otras + [cara] if va else otras}
            self.mostrar_controles()
            self.timer.start()

    def on_origen_cambiado(self, con_plantilla):
        # El archivo y la plantilla se conservan: solo cambia cuál se usa
        if con_plantilla and not self.mostrando:
            self.trabajos.cancelar(f"traer_{self.cara}")  # Al llegar, volvería a poner el archivo
        self.guardar("origen", "plantilla" if con_plantilla else "archivo")

    def on_plantilla_cambiada(self):
        """Cambia el diseño; trae sus colores y sus letras si el usuario no los había personalizado"""
        anterior = PLANTILLAS[self.datos["plantilla"]]["colores"]
        letras = [self.datos[clave] for clave in LETRAS]
        # Antes todas las plantillas empezaban con la misma letra
        sin_elegir = letras in (list(letras_de(self.datos["plantilla"]).values()), [LETRA_COMUN] * len(LETRAS))
        self.datos["plantilla"] = self.combo_plantilla.currentData()
        if sin_elegir:
            self.poner_letras(letras_de(self.datos["plantilla"]))
        if all(self.datos[clave] == color for clave, color in anterior.items()):
            self.datos.update(PLANTILLAS[self.datos["plantilla"]]["colores"])
        self.mostrar_controles()
        self.actualizar_vista()

    def poner_letras(self, letras):
        for clave, letra in letras.items():
            self.combos_letra[clave].setCurrentFont(QFont(letra))
            self.datos[clave] = letra  # Aunque no esté instalada: puede estarlo en otra computadora
        self.mostrar_controles()
        self.timer.start()

    def on_ajuste_cambiado(self):
        ajuste = dict(self.ajuste.config)
        if self.caras[self.cara]["origen"] == "plantilla":
            propias = self.datos["imagenes_caras"].get(self.cara, {})
            if propias.keys() & {"imagen", "ajuste_imagen"} or self.otras_siguen(self.cara, "imagen", "ajuste_imagen"):
                self.datos["imagenes_caras"][self.cara] = {**propias, "ajuste_imagen": ajuste}
            else:
                self.datos["ajuste_imagen"] = ajuste
        else:
            self.caras[self.cara]["adjustment"] = ajuste
        self.timer.start()

    def on_borde_cambiado(self, borde):
        self.caras["lomo"]["borde"] = borde
        self.actualizar_hojas()

    def actualizar_hojas(self):
        """Ofrece las hojas donde entra el pliego"""
        lomo = self.caras["lomo"]
        llenar_combo_hojas(
            self.combo_hoja,
            opciones_de_hoja(self.formato, ancho_lomo_activo(self.caras), lomo["borde"]), lomo["hoja"]
        )

    def on_hoja_elegida(self):
        self.caras["lomo"]["hoja"] = self.combo_hoja.currentData()

    def on_cara_apretada(self, cara):
        if cara != self.cara and self.pestana == "libro":
            self.cara = cara  # Seguir en los datos: solo cambia qué imagen se arrastra
            self.mostrar_controles()
            self.actualizar_vista()
        elif cara != self.cara:
            self.elegir_cara(cara)
        self.inicio_arrastre = (self.ajuste.config["x"], self.ajuste.config["y"])

    def on_imagen_arrastrada(self, _cara, dx, dy):
        """Mueve la imagen con el mouse; la distancia llega en mm"""
        marco = self.marco_imagen()
        if marco and self.caras[self.cara]["agregar"]:
            x, y = self.inicio_arrastre
            self.ajuste.mover(x + dx / marco.width() * 100, y + dy / marco.height() * 100)

    def seleccionar_archivo(self):
        """Selecciona la imagen o PDF de la cara elegida"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, f"Seleccionar {self.cara}", self.carpeta("imagenes"),
            filtro("PDF/Imágenes", "pdf", "png", "jpg", "jpeg", "bmp", "webp")
        )
        if self.recordar_carpeta("imagenes", archivo):
            self.poner_archivo(self.cara, archivo)
            self.mostrar_controles()
            self.actualizar_vista()

    def poner_archivo(self, cara, archivo):
        """Hace que una cara use un archivo, sin ajustes. El que tenía queda para poder volver"""
        actual = {clave: self.caras[cara][clave] for clave in ("archivo", "page_number", "adjustment")}
        otros = [o for o in self.caras[cara].get("otros_archivos") or [] if o["archivo"] != archivo]
        if actual["archivo"] and actual["archivo"] != archivo:
            otros.insert(0, actual)
        self.caras[cara]["otros_archivos"] = otros[:MAXIMO_RECORDADOS]
        self.caras[cara].update(archivo=archivo, origen="archivo")
        paginas = self.paginas[cara] = self.abrir_archivo(cara)
        # La contratapa suele ser la última página del PDF
        numero = max(1, paginas) if cara == "contratapa" else 1
        self.caras[cara].update(page_number=numero, adjustment={})

    def usar_en_cara(self, cara, ruta):
        """Pone una imagen en una cara. Si ya la había tenido, vuelve con la página y el ajuste de entonces"""
        anterior = next((o for o in self.caras[cara].get("otros_archivos") or [] if o["archivo"] == ruta), None)
        self.poner_archivo(cara, ruta)
        if anterior:
            self.caras[cara].update(copy.deepcopy(anterior))
        self.mostrar_controles()
        self.actualizar_vista()

    # Un "destino" es una imagen del libro ("imagen" o "foto_autor"), la de una sola cara (cara, clave), o
    # una cara, que usa la imagen entera, sin plantilla
    def on_elegir_imagen(self, destino, boton):
        """Ofrece las imágenes que ya están a mano; si no hay ninguna, va directo a buscar un archivo"""
        buscar = self.seleccionar_archivo if destino in CARAS else lambda: self.seleccionar_imagen(*self.partes_de_destino(destino))
        opciones = self.opciones_imagen(destino)
        if not opciones:
            buscar()
            return
        self.menu_imagen = QMenu(self)
        self.menu_imagen.setToolTipsVisible(True)
        for icono, texto, ayuda, usar in opciones:
            accion = self.menu_imagen.addAction(icono, texto.replace("&", "&&"))
            accion.setToolTip(ayuda)
            accion.triggered.connect(lambda _, u=usar: u())
        self.menu_imagen.addSeparator()
        if destino in CARAS and self.caras[destino].get("otros_archivos"):
            olvidar = self.menu_imagen.addAction("Olvidar las otras")
            olvidar.setToolTip("Saca de la lista las que usaste antes en esta cara. No borra los archivos")
            olvidar.triggered.connect(lambda: self.guardar("otros_archivos", []))
        self.menu_imagen.addAction(
            "Elegir un archivo o PDF..." if destino in CARAS else "Elegir un archivo..."
        ).triggered.connect(lambda: buscar())
        self.menu_imagen.popup(boton.mapToGlobal(boton.rect().bottomLeft()))

    def opciones_imagen(self, destino):
        """
        Lo que se puede elegir sin buscar un archivo, con la que está puesta: lista de (ícono, texto, ayuda, función)
        """
        en_cara, (clave, cara) = destino in CARAS, self.partes_de_destino(destino)
        poner = self.usar_en_cara if en_cara else lambda _, ruta: self.set_imagen(ruta, clave, cara)
        datos = datos_de(self.datos, cara) if cara else self.datos
        actual = self.caras[destino]["archivo"] if en_cara else datos[clave]
        opciones, puestas = [], set()

        def agregar(ruta, texto=None):
            if ruta and ruta not in puestas and os.path.isfile(ruta):
                puestas.add(ruta)
                texto = texto or os.path.basename(ruta)
                if ruta == actual:  # Elegirla de nuevo no cambia nada: conserva su ajuste
                    opciones.append((self.miniatura(ruta), f"{texto} (en uso)", ruta, lambda: None))
                else:
                    opciones.append((self.miniatura(ruta), texto, ruta, lambda: poner(destino, ruta)))

        if cara and clave in self.datos["imagenes_caras"].get(cara, {}) and self.datos[clave] != actual:
            ruta = self.datos[clave]
            if ruta and os.path.isfile(ruta):
                puestas.add(ruta)
                opciones.append((
                    self.miniatura(ruta), "La misma que el resto del libro", ruta, lambda: self.volver_al_libro(clave, cara)
                ))
        que = "Foto encontrada" if clave == "foto_autor" else "Portada encontrada"
        for i, internet in enumerate(self.imagenes_de_internet(destino)):
            traida = self.busqueda.get("traidas", {}).get(internet["grande"])
            if traida and os.path.isfile(traida):
                agregar(traida, f"{que} en internet")
            elif i == 0:
                icono = self.busqueda["miniaturas"].get(internet["chica"], QIcon())
                opciones.append((
                    icono, f"{que} en internet", "Se descarga a tu carpeta de imágenes",
                    lambda d=internet["grande"]: self.traer_imagen(d, destino)
                ))
        if en_cara:
            agregar(self.datos["imagen"], "Imagen del libro")
        if clave != "foto_autor":
            agregar(datos["foto_autor"], "Foto del autor")
        agregar(actual)
        for ruta in self.usadas(destino):
            agregar(ruta)
        return opciones[:MAXIMO_RECORDADOS + 3]

    def usadas(self, destino):
        """Las que ya se usaron en un destino, de la última a la primera"""
        if destino in CARAS:
            return [otro["archivo"] for otro in self.caras[destino].get("otros_archivos") or []]
        clave = self.partes_de_destino(destino)[0]
        rutas = [*self.datos[ANTERIORES[clave]], self.datos[clave], *self.imagenes_propias(clave)]
        if clave == "imagen":
            rutas += [ruta for cara in CARAS for ruta in (self.caras[cara]["archivo"], *self.usadas(cara))]
        return [ruta for ruta in rutas if ruta and not ruta.lower().endswith(".pdf")]

    def imagenes_de_internet(self, destino):
        """Las portadas o las fotos del autor del último libro que se buscó"""
        libro = self.busqueda.get("libro")
        if not libro:
            return []
        ediciones, indice = libro["ediciones"], self.busqueda["edicion"]
        tapas, fotos = imagenes_de(libro, ediciones[indice] if 0 <= indice < len(ediciones) else {})
        return fotos if self.partes_de_destino(destino)[0] == "foto_autor" else tapas

    def traer_imagen(self, direccion, destino):
        """Descarga una imagen encontrada y la pone en su destino"""
        titulo = self.datos["titulo"].strip() or "Libro"
        self.trayendo.add(destino)
        self.mostrar_controles()

        def soltar():
            self.trayendo.discard(destino)
            self.mostrar_controles()

        def terminar(rutas):
            self.busqueda.setdefault("traidas", {}).update(rutas)
            self.trayendo.discard(destino)
            if destino in CARAS:
                self.usar_en_cara(destino, rutas[direccion])
            else:
                self.set_imagen(rutas[direccion], *self.partes_de_destino(destino))

        def fallar(error):
            soltar()
            QMessageBox.warning(self, "No se pudo traer", str(error))

        carpeta, nombre = carpeta_imagenes(), f"{titulo} - {'autor' if self.partes_de_destino(destino)[0] == 'foto_autor' else 'tapa'}"
        self.trabajos.empezar(
            f"traer_{destino}", "Trayendo la imagen", lambda _hilo: guardar_imagenes({direccion: nombre}, carpeta),
            terminar, fallar, soltar
        )

    @staticmethod
    def partes_de_destino(destino):
        """(clave de la imagen, cara o None si es la del libro); (None, None) si es una cara entera"""
        if destino in CARAS:
            return None, None
        return (destino[1], destino[0]) if isinstance(destino, tuple) else (destino, None)

    def cancelar_imagenes(self, cuales=lambda destino: True):
        """Abandona las descargas para esos destinos"""
        for destino in list(self.trayendo):
            if cuales(destino):
                self.trabajos.cancelar(f"traer_{destino}")

    def seleccionar_imagen(self, clave="imagen", cara=None):
        """Selecciona una imagen de la plantilla: la principal o la foto del autor"""
        archivo, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen", self.carpeta("imagenes"), filtro("Imágenes", "png", "jpg", "jpeg", "bmp", "webp")
        )
        if self.recordar_carpeta("imagenes", archivo):
            self.set_imagen(archivo, clave, cara)

    def recordar_imagen(self, nueva, clave, cara=None):
        """Antes de cambiar una imagen de la plantilla, guarda la que estaba para poder volver a ella"""
        anteriores = [datos_de(self.datos, cara)[clave], *self.datos[ANTERIORES[clave]]]
        self.datos[ANTERIORES[clave]] = [
            ruta for ruta in dict.fromkeys(anteriores) if ruta and ruta != nueva
        ][:MAXIMO_RECORDADOS]

    # Las tres caras usan las imágenes del libro. Al cambiar algo en una, si otra lo está mostrando, queda
    # solo para esa: "imagenes_caras" tiene lo que cada una hizo distinto
    def imagenes_propias(self, *claves):
        """Rutas de las imágenes que son de una sola cara"""
        propias = self.datos["imagenes_caras"].values()
        return [p[clave] for p in propias for clave in claves or IMAGENES_PLANTILLA if p.get(clave)]

    def otras_siguen(self, esta, clave, *ajustes):
        """Si alguna cara que no sea esta muestra esa imagen del libro, y un cambio ahí la afectaría"""
        posibles = lugares_posibles(self.datos["plantilla"])[clave]
        return bool(self.datos[clave]) and any(
            cara != esta and cara in posibles and cara in self.datos["lugares"][clave]
            and self.caras[cara]["origen"] == "plantilla" and (cara != "lomo" or self.caras[cara]["agregar"])
            and not self.datos["imagenes_caras"].get(cara, {}).keys() & {clave, *ajustes}
            for cara in PARTES
        )

    def olvidar_ajustes(self):
        """Al cambiar la imagen del libro: el ajuste de cada cara era para la anterior"""
        for cara, propias in list(self.datos["imagenes_caras"].items()):
            if "imagen" not in propias:
                self.quitar_propias(cara, "ajuste_imagen", "imagen_entera")

    def quitar_propias(self, cara, *claves):
        propias = {c: v for c, v in self.datos["imagenes_caras"].pop(cara).items() if c not in claves}
        if propias:
            self.datos["imagenes_caras"][cara] = propias

    def volver_al_libro(self, clave, cara):
        """La cara deja de tener su propia imagen"""
        self.recordar_imagen(self.datos[clave], clave, cara)
        self.quitar_propias(cara, clave, *(("ajuste_imagen", "imagen_entera") if clave == "imagen" else ()))
        self.mostrar_controles()
        self.actualizar_vista()

    def set_imagen(self, archivo, clave="imagen", cara=None):
        """Cambia una imagen de la plantilla: la del libro o, con 'cara', la que se ve ahí"""
        self.recordar_imagen(archivo, clave, cara)
        # Empieza encajada, sin recortes
        nuevos = {clave: archivo, **({"ajuste_imagen": {}, "imagen_entera": True} if clave == "imagen" else {})}
        propias = self.datos["imagenes_caras"].get(cara, {})
        if cara and (clave in propias or self.otras_siguen(cara, clave)):
            self.datos["imagenes_caras"][cara] = {**propias, **nuevos}
        else:
            self.datos.update(nuevos)
            if clave == "imagen":
                self.olvidar_ajustes()
        self.mostrar_controles()
        self.actualizar_vista()

    def elegir_color(self, clave):
        """Abre el selector de color"""
        color = QColorDialog.getColor(QColor(self.datos[clave]), self, "Seleccionar color")
        if color.isValid():
            self.datos[clave] = color.name()
            self.mostrar_controles()
            self.actualizar_vista()

    def tomar_colores(self):
        """Usa los colores de la imagen que se ve en la cara elegida"""
        self.usar_colores(colores_de_imagen(datos_de(self.datos, self.cara)["imagen"]) or {})

    def usar_colores(self, colores):
        """Cambia los tres colores a la vez"""
        self.datos.update({clave: colores[clave] for clave in COLORES if clave in colores})
        self.mostrar_controles()
        self.actualizar_vista()

    def abrir_archivo(self, cara):
        """Prepara el archivo de una cara y retorna cuántas páginas tiene"""
        self.imagenes[cara] = None
        archivo = self.caras[cara]["archivo"]
        if not archivo or not os.path.exists(archivo):
            return 0
        try:
            if archivo.lower().endswith(".pdf"):
                return contar_paginas_pdf(archivo)
            with Image.open(archivo) as original:
                imagen = ImageOps.exif_transpose(original)  # Fotos de celular
            imagen.thumbnail((MEDIDA_VISTA, MEDIDA_VISTA))  # Alcanza para la vista; el PDF usa la original
            self.imagenes[cara] = imagen
            return 1
        except Exception as e:
            logging.error(f"Error al cargar {archivo}: {e}")
            return 0

    # Vista
    def actualizar_vista(self):
        """Redibuja las dos caras, tal como van a salir, y los avisos"""
        self.timer.stop()
        caras, avisos = {}, [f"⚠ Plantilla con errores: {e}" for e in ERRORES_PLANTILLAS]
        for cara in CARAS:
            config = self.caras[cara]
            pixmap = sobrante = None
            if config["origen"] == "plantilla":
                imagen, tamano, entra = componer_cara(self.datos, cara, self.medida)
                pixmap = QPixmap.fromImage(imagen)
                if config["agregar"]:
                    avisos += self._avisos_texto(cara, tamano, entra)
            elif self.paginas[cara]:
                pagina = self._pagina(cara)
                pixmap = pil_a_pixmap(
                    apply_image_adjustments(pagina, config["adjustment"], self.medida[1] / self.medida[0])
                )
                if config["agregar"]:
                    avisos += self._aviso_borrosa(cara)
                if cara == self.cara:
                    original = pil_a_pixmap(pagina)
                    sobrante = (original, transformacion_imagen(
                        original.width(), original.height(), QRectF(0, 0, *self.medida), self.ajuste.config
                    ))
            elif config["archivo"]:
                avisos.append(f"⚠ No se pudo abrir el archivo de {cara}: {os.path.basename(config['archivo'])}")
            caras[cara] = {"imagen": pixmap, "sobrante": sobrante, "activa": config["agregar"]}

        lomo = self.caras["lomo"]
        self.actualizar_hojas()
        if lomo["agregar"]:
            ancho = lomo["ancho"] / ESCALA_FORMATO[self.formato]
            imagen, tamano, entra = componer_lomo(self.datos, ancho, lomo["sentido"], self.medida[1])
            caras["lomo"] = {"imagen": QPixmap.fromImage(imagen), "sobrante": None, "activa": True, "ancho": ancho}
            if entra:
                avisos += self._avisos_texto("lomo", tamano, True)
            else:
                avisos.append("⚠ El lomo es demasiado angosto para sus textos: no se dibujan los que no entran.")

        de_cara = datos_de(self.datos, self.cara)
        imagen = de_cara["imagen"]
        if imagen and self.cara != "lomo" and self.caras[self.cara]["origen"] == "plantilla":
            if not abrir_imagen(imagen):
                avisos.append("⚠ No se pudo abrir la imagen de la plantilla.")

        foto = de_cara["foto_autor"]
        if foto and not abrir_imagen(foto):
            avisos.append("⚠ No se pudo abrir la foto del autor.")

        sin_lugar = datos_sin_lugar(self.datos)
        if sin_lugar and any(self.caras[c]["origen"] == "plantilla" and self.caras[c]["agregar"] for c in CARAS):
            etiquetas = {clave: etiqueta for _, datos in GRUPOS_LIBRO for clave, etiqueta, *_ in datos}
            avisos.append(f"El diseño elegido no muestra: {', '.join(etiquetas[dato] for dato in sin_lugar)}.")

        if self.pestana == "libro":
            distintas = [c for c in PARTES if self.datos["imagenes_caras"].get(c, {}).keys() & set(IMAGENES_PLANTILLA)]
            if distintas:
                avisos.append(f"Con imágenes propias: {' y '.join(distintas)}. Se cambian en su pestaña.")
            con_archivo = [c for c in CARAS if self.caras[c]["origen"] == "archivo" and self.caras[c]["agregar"]]
            if con_archivo:
                avisos.append(
                    f"Estos datos no se ven en {' ni en '.join(con_archivo)}: usa un archivo. "
                    "Se cambia en la otra pestaña, con «Crear con plantilla»."
                )
        self.vista.mostrar(caras, self.cara, self.medida)
        self.label_aviso.setText("\n".join(avisos))
        self.label_aviso.setVisible(bool(avisos))

    def _pagina(self, cara):
        """Imagen de la página elegida; de un PDF convierte solo esa"""
        if self.imagenes[cara]:
            return self.imagenes[cara]
        numero = max(1, min(self.caras[cara]["page_number"], self.paginas[cara]))
        return abrir_pagina_pdf(self.caras[cara]["archivo"], numero, dpi=72)

    def _aviso_borrosa(self, cara):
        """Avisa si una imagen es chica para el tamaño del libro"""
        imagen = self.imagenes[cara]  # None si es un PDF
        if imagen and max(imagen.size) < MEDIDA_VISTA:
            impreso = [medida * ESCALA_FORMATO[self.formato] / 25.4 for medida in self.medida]
            escala = self.caras[cara]["adjustment"].get("scale", 1)
            puntos = max(imagen.width / impreso[0], imagen.height / impreso[1]) / escala
            if puntos < PUNTOS_MINIMOS:
                return [f"⚠ La imagen de {cara} es chica: impresa en {self.formato} puede verse borrosa."]
        return []

    def _avisos_texto(self, cara, tamano, entra):
        """Avisa si un texto no entra o si se va a imprimir demasiado chico"""
        if cara == "contratapa" and self.datos["isbn"].strip() and not normalizar_isbn(self.datos["isbn"]):
            return ["⚠ El ISBN está mal escrito: revisá los números. No se dibuja."]
        if not entra:
            return [f"⚠ Hay texto de {cara} que no entra completo. Acortalo."]
        impreso = (tamano or 0) * ESCALA_FORMATO.get(self.formato, 1)
        if tamano and impreso < TEXTO_LEGIBLE_PT:
            return [
                f"⚠ En {self.formato} el texto de {cara} se imprime a {impreso:.1f} pt: "
                "cuesta leerlo. Agrandalo o acortalo."
            ]
        return []

    # Tamaño de la ventana y de sus dos lados
    def ancho_controles(self):
        """Lo que necesitan los controles con la letra de esta computadora, para que ninguno se corte"""
        margen = self.scroll.verticalScrollBar().sizeHint().width() + 2 * self.panel.layout().contentsMargins().left() + 6
        grupos = (
            self.grupo_plantilla, self.grupo_estilo, self.grupo_lomo, self.grupo_archivo, self.grupo_ajuste,
            self.grupo_imagenes, self.check_blancos, self.selector_cara
        )
        return max(grupo.minimumSizeHint().width() for grupo in grupos) + margen

    def ancho_pantalla(self):
        return self.screen().availableGeometry().width()

    def showEvent(self, evento):
        super().showEvent(evento)
        if self.acomodada:
            return
        self.acomodada = True
        recuerdo, necesario = preferencias.abrir(), self.ancho_controles()
        # En una pantalla muy chica no se puede: ahí aparece una barra para desplazarse
        self.scroll.setMinimumWidth(min(necesario, self.ancho_pantalla() - 340))
        geometria, division = recuerdo.value("tapas/ventana"), recuerdo.value("tapas/division")
        if isinstance(geometria, QByteArray):
            self.restoreGeometry(geometria)
        if not isinstance(division, QByteArray) or not self.columnas.restoreState(division):
            ancho = max(560, necesario + 20)
            self.columnas.setSizes([max(260, self.columnas.width() - ancho), ancho])

    def done(self, resultado):
        self.cancelar_imagenes()
        recuerdo = preferencias.abrir()
        if self.acomodada:
            recuerdo.setValue("tapas/ventana", self.saveGeometry())
            recuerdo.setValue("tapas/division", self.columnas.saveState())
        super().done(resultado)

    # Resultado
    def accept(self):
        """Guarda la configuración y acepta"""
        self.result = self.armar_resultado()
        super().accept()

    def armar_resultado(self):
        """Arma la configuración completa con los cambios"""
        resultado = copy.deepcopy(self.config)
        for cara, config in self.caras.items():
            resultado[cara] = copy.deepcopy(config)
            en_uso = config["origen"] == "plantilla" and (cara != "lomo" or config["agregar"])
            if en_uso or config.get("plantilla"):
                resultado[cara]["plantilla"] = copy.deepcopy(self.datos)
        resultado["libro"] = copy.deepcopy(self.datos)  # Aunque ninguna cara los use todavía
        return resultado

    def elegir_destino(self, titulo, sugerido):
        """Pregunta dónde guardar. Retorna "" si se cancela o si pisaría un archivo del libro"""
        archivo = guardar_como(self, titulo, self.carpeta("pdf", sugerido), "Archivos PDF", "pdf")
        if not archivo or self.lo_usa_el_libro(archivo):
            return ""
        return self.recordar_carpeta("pdf", archivo)

    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()
