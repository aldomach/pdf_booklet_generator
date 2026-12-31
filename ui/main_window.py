"""
Ventana principal de la aplicación
"""
import os
import json
import copy
from contextlib import contextmanager
from PIL import Image
from reportlab.lib.units import mm
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QGridLayout, 
    QFileDialog, QMessageBox, QApplication, QTabWidget
)
from PySide6.QtGui import QDesktopServices, QAction, QActionGroup, QGuiApplication, QPalette
from PySide6.QtCore import QUrl, Qt, QTimer

from config import PageNumberingConfig, BlankInsertionConfig, ProjectConfig, PagesExclusionConfig
from config.blank_insertion import libro_de
from config.page_numbering import CON_NUMERO, OCULTO, SIN_CONTAR
from config.partes import PARTES, PROPIAS_DEL_LIBRO, combinar, es_proyecto, hay_datos, partes_de, recortar
from config.project_config import ArchivoIncompatible, buscar_archivo
from core.booklet_builder import (
    CALIDADES, OpcionesLibro, SalidaLibro, VistaHojas, comparar_patrones, contar_paginas, guardar_libro, preparar_numeracion,
    preparar_paginas
)
from core.cover_sheet import ancho_lomo_activo, anchos_lomo, imagen_lomo, opciones_de_hoja
from core.image_utils import pisa_alguno, se_puede_abrir
from core.image_transform_utils import SIN_AJUSTES, limpiar_ajuste
from core.formatos import HOJAS_LIBRO, medida_cara, medida_libro, proporcion
from core.page_ranges import escribir_rangos, leer_rangos
from core.pdf_loader import SEPARACION, Documento, PaginaPdf
from core.pdf_utils import crear_cara, normalizar_modulo, poner_estado_modulo, reemplazar_entre_restantes
from ui import messages, preferencias
from ui.background import Trabajos
from ui.cover_output import SalidaTapas
from ui.file_dialogs import carpeta_inicial, guardar_como
from ui.page_source import ColaVisible, FuentePaginas
from ui.dialogs.parts_dialog import PartsDialog
from ui.dialogs.page_order_dialog import PageOrderDialog
from ui.dialogs.pattern_dialog import PatternDialog
from ui.dialogs.modules_dialog import ModulesDialog, elegir_archivo_a_insertar, paginas_de_modulo
from ui.dialogs import PageNumberingDialog, BlankInsertionDialog, PagesExclusionDialog, BookletHelpDialog
from ui.viewers import ReadingWindow
from ui.widgets.custom_widgets import ColumnaDesplazable
from ui.viewers.sheet_viewer import PAGINAS_DE_PRUEBA, comprimir_hoja
from ui.viewers.simulated_sheet import HojasSimuladas
from ui.widgets import (
    PDFSection, BookletSection, OutputSection,
    PagesSection, PreviewSection
)


TITULO = "Generador de Booklet PDF"
VERSION = "2.0.0"  # La misma que en CHANGELOG.md


class MainWindow(QMainWindow):
    """Ventana principal del generador de booklets"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITULO)
        
        # Estado de la aplicación
        self.lectura = None  # ReadingWindow, mientras está abierta
        self.espera_hojas = QTimer(self)
        self.espera_hojas.setSingleShot(True)
        self.espera_hojas.timeout.connect(self.actualizar_hojas_solas)
        self.file_path = ""
        self.blank_insertion_config = BlankInsertionConfig()
        self.page_numbering_config = PageNumberingConfig()
        self.pages_exclusion_config = PagesExclusionConfig()
        self.total_paginas_original = 0
        self.fuente = None  # FuentePaginas del PDF abierto
        
        # Configuración de ajustes (Rotación, Scale, Flip)
        self.adjustment_config = dict(SIN_AJUSTES)
        self.ruta_proyecto = None
        self.partes_proyecto = list(PARTES)  # Lo que se guarda con Ctrl+S
        self.pdf_faltante = None  # El del proyecto abierto, si no se encontró
        self.archivos_extra = []  # De donde se insertan páginas (ver pdf_loader.Documento)
        self.total_paginas_final = 0
        self.tapas_recordadas = {}
        self.ultima_busqueda = {}  # Del libro en internet; se olvida al cerrar la aplicación
        self.trabajos = Trabajos(self)
        self.calidad = preferencias.abrir().value("calidad_vista", "normal")
        if self.calidad not in CALIDADES:
            self.calidad = "normal"
        
        # Cambios de páginas que se pueden deshacer: (nombre, cómo estaba antes)
        self.hechos, self.deshechos = [], []
        self.en_cambio = True  # Mientras se arma la ventana no se anota nada
        
        # Crear menú
        self.crear_menu()
        
        # Crear UI
        self.init_ui()
        self.preview_section.viewer.accion_deshacer = self.accion_deshacer
        self.en_cambio = False
        self.olvidar_cambios()
        self.opciones_iniciales = self.reunir_opciones(True)
        
        # Alta, para que la vista previa se vea bien, pero sin pasarse de la pantalla. En una grande
        # empieza con lugar para las dos columnas. El mínimo lo pone el contenido.
        pantalla = self.screen().availableGeometry()
        grande = pantalla.width() >= self.ancho_dos_columnas() + 60
        self.resize(
            min(1600, pantalla.width() - 60) if grande else 900, max(600, min(900, pantalla.height() - 60))
        )
    
    def init_ui(self):
        """Inicializa la interfaz: de arriba a abajo, en el orden en que se usa"""
        self.dos_columnas = None
        self.columna = ColumnaDesplazable()
        self.columna.paneles.setSpacing(10)
        self.columna.paneles.addStretch()
        self.grilla = grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(10)
        grid_layout.setVerticalSpacing(10)
        
        # Abrir PDF
        self.pdf_section = PDFSection()
        self.pdf_section.file_selected.connect(self.on_file_selected)
        self.pdf_section.adjustment_requested.connect(self.on_adjustment_requested)
        self.pdf_section.guardado_pedido.connect(self.abrir_guardado)
        self.pdf_section.ordenar_pedido.connect(self.ordenar_paginas)
        
        # Opciones de Booklet
        self.booklet_section = BookletSection()
        self.booklet_section.options_changed.connect(self.on_booklet_options_changed)
        self.booklet_section.help_requested.connect(self.show_booklet_help)
        self.booklet_section.comparar_requested.connect(self.comparar_patrones)
        
        # Páginas (consolidado)
        self.pages_section = PagesSection()
        self.pages_section.exclusion_changed.connect(self.on_exclusion_changed)
        self.pages_section.modules_changed.connect(self.on_modules_changed)
        self.pages_section.covers_changed.connect(self.on_covers_changed)
        self.pages_section.numbering_changed.connect(self.on_numbering_changed)
        self.pages_section.exclusion_config_requested.connect(self.abrir_config_exclusion)
        self.pages_section.modules_config_requested.connect(self.abrir_config_modulos)
        self.pages_section.covers_config_requested.connect(self.abrir_config_tapas)
        self.pages_section.numbering_config_requested.connect(self.abrir_config_numeracion)
        
        # Crear PDF
        self.output_section = OutputSection()
        self.output_section.generate_requested.connect(self.procesar_pdf)
        self.output_section.set_lleva_corte(self.booklet_section.lleva_corte())
        self.output_section.lines_changed.connect(self.on_lines_changed)
        self.output_section.tapas_changed.connect(self.update_preview)
        self.output_section.hoja_changed.connect(self.on_hoja_changed)
        self.salida_tapas = SalidaTapas(
            self, self.blank_insertion_config.get_config_dict, self.booklet_section.get_formato, self.elegir_destino_tapas
        )
        self.output_section.btn_tapas.setMenu(self.salida_tapas.crear_menu(self.output_section.btn_tapas))
        
        # Vista previa
        self.preview_section = PreviewSection()
        panel = self.preview_section.trabajos
        self.trabajos.empezo.connect(panel.empezar)
        self.trabajos.avanzo.connect(panel.avanzar)
        self.trabajos.termino.connect(panel.terminar)
        panel.cancelar.connect(self.trabajos.cancelar)
        self.trabajos.fallo.connect(self.on_trabajo_fallido)
        self.preview_section.set_calidad(self.calidad)
        self.preview_section.calidad_changed.connect(self.on_calidad_changed)
        self.preview_section.page_exclusion_requested.connect(self.on_exclusion_from_preview)
        self.preview_section.viewer.lectura_pedida.connect(self.abrir_lectura)
        self.preview_section.viewer.insercion_pedida.connect(self.on_insercion_desde_vista)
        self.preview_section.viewer.reemplazo_pedido.connect(self.on_reemplazo_desde_vista)
        self.preview_section.viewer.numero_pedido.connect(self.on_numero_desde_vista)
        self.preview_section.sheet_preview_requested.connect(self.on_sheet_preview_requested)
        self.preview_section.page_count_changed.connect(self.on_manual_page_count_changed)
        self.preview_section.sheet_viewer.opciones_cambiadas.connect(self.revisar_vista_hojas)
        
        container = QWidget()
        container.setLayout(grid_layout)
        self.acomodar_paneles(0)  # Al mostrarse, resizeEvent elige según el ancho
        self.setCentralWidget(container)
        
        self.estado_hojas_mostrado = None  # Todavía no se generó ninguna vista de impresión
        self.revisar_vista_hojas()
    
    # Disposición según el ancho de la ventana
    def ancho_dos_columnas(self):
        """Desde qué ancho entran los controles a la izquierda y la vista previa a la derecha"""
        # A la vista le alcanza con dos tercios de lo que piden sus barras: las parte en dos renglones
        return self.booklet_section.minimumSizeHint().width() + round(self.preview_section.ancho_barras * 0.65) + 70
    
    def acomodar_paneles(self, ancho):
        """
        Angosta: PDF; páginas y opciones; crear; y la vista previa abajo.
        Ancha: todos esos en una columna, y la vista previa a la derecha, a todo lo alto.
        """
        dos_columnas = ancho >= self.ancho_dos_columnas()
        cambio, self.dos_columnas = dos_columnas != self.dos_columnas, dos_columnas
        if cambio:
            # Lo que van a pedir al volver a la disposición angosta, donde ocupan todo el ancho
            minimo = max(self.preview_section.ancho_barras, *(
                seccion.minimumSizeHint().width() for seccion in (self.pdf_section, self.output_section)
            )) + 30
            for seccion in (self.pdf_section, self.output_section):
                seccion.set_angosta(dos_columnas)
        if not self.lectura:
            # Lo que mide la columna, contado por sus paneles: ella todavía puede no tenerlos
            columna = max(panel.minimumSizeHint().width() for panel in (
                self.pdf_section, self.pages_section, self.booklet_section, self.output_section
            )) + 30 if dos_columnas else 0
            self.preview_section.set_ancho(ancho - columna - 20 if ancho else self.preview_section.ancho_barras)
        if not cambio:
            return
        controles = (self.pdf_section, self.pages_section, self.booklet_section)
        self.columna.setVisible(dos_columnas)
        for panel in (self.output_section, self.preview_section):
            self.grilla.removeWidget(panel)
        if dos_columnas:
            for i, panel in enumerate(controles):
                self.columna.paneles.insertWidget(i, panel)
            # "Crear PDF" queda afuera de lo que se desplaza: su botón tiene que estar siempre a la vista
            self.grilla.addWidget(self.columna, 0, 0)
            self.grilla.addWidget(self.output_section, 1, 0)
            self.grilla.addWidget(self.preview_section, 0, 1, 3, 1)
        else:
            self.grilla.removeWidget(self.columna)
            for panel, lugar in zip(controles, ((0, 0, 1, 2), (1, 0, 1, 1), (1, 1, 1, 1))):
                self.grilla.addWidget(panel, *lugar)
            self.grilla.addWidget(self.output_section, 2, 0, 1, 2)
            self.grilla.addWidget(self.preview_section, 3, 0, 1, 2)
        for columna, peso in enumerate((0, 1) if dos_columnas else (1, 1)):
            self.grilla.setColumnStretch(columna, peso)
        for fila in range(4):
            self.grilla.setRowStretch(fila, int(fila == (2 if dos_columnas else 3)))
        # Con dos columnas el contenido pide mucho ancho, y no dejaría achicar la ventana para volver
        self.setMinimumWidth(minimo if dos_columnas else 0)
    
    def resizeEvent(self, evento):
        self.acomodar_paneles(evento.size().width())
        super().resizeEvent(evento)
    
    def crear_menu(self):
        """Crea el menú de la aplicación"""
        menu_bar = self.menuBar()
        
        menu_archivo = menu_bar.addMenu("Archivo")
        
        for accion in (
            ("Nuevo", "Ctrl+N", lambda: self.nuevo()),
            None,
            ("Abrir PDF...", "Ctrl+O", lambda: self.pdf_section.seleccionar_archivo()),
            ("Ordenar páginas...", "", lambda: self.ordenar_paginas()),
            None,
            ("Generar PDF Booklet", "Ctrl+G", lambda: self.procesar_pdf()),
            ("Generar PDF (sobrescribir)", "Ctrl+Shift+G", lambda: self.procesar_pdf(sobrescribir=True)),
            None,
            ("Abrir Guardado...", "Ctrl+Shift+O", lambda: self.abrir_guardado()),
            ("Guardar Proyecto", "Ctrl+S", lambda: self.guardar_proyecto()),
            ("Guardar Proyecto Como...", "Ctrl+Shift+S", lambda: self.guardar_proyecto_como()),
            None,
            ("Guardar Configuración...", "", lambda: self.guardar_configuracion()),
            None,
            ("Salir", "Ctrl+Q", lambda: self.close())
        ):
            if accion is None:
                menu_archivo.addSeparator()
                continue
            texto, atajo, funcion = accion
            entrada = QAction(texto, self)
            entrada.setShortcut(atajo)
            entrada.triggered.connect(funcion)
            menu_archivo.addAction(entrada)
        
        menu_edicion = menu_bar.addMenu("Edición")
        self.accion_deshacer = QAction(self)
        self.accion_deshacer.setShortcut("Ctrl+Z")
        self.accion_deshacer.triggered.connect(lambda: self.volver_a(self.hechos, self.deshechos))
        self.accion_rehacer = QAction(self)
        self.accion_rehacer.setShortcut("Ctrl+Y")
        self.accion_rehacer.triggered.connect(lambda: self.volver_a(self.deshechos, self.hechos))
        menu_edicion.addActions([self.accion_deshacer, self.accion_rehacer])
        
        # Menú Ver
        menu_ver = menu_bar.addMenu("Ver")
        
        self.accion_vista_previa = QAction("Vista Previa", self, checkable=True)
        self.accion_vista_previa.setChecked(True)
        self.accion_vista_previa.triggered.connect(self.toggle_preview_visibility)
        menu_ver.addAction(self.accion_vista_previa)
        
        self.accion_actualizar = QAction("Actualizar Vista", self)
        self.accion_actualizar.setShortcut("F5")
        self.accion_actualizar.triggered.connect(self.update_preview)
        menu_ver.addAction(self.accion_actualizar)
        
        accion_leer = QAction("Modo lectura", self)
        accion_leer.setShortcut("F11")
        accion_leer.triggered.connect(self.abrir_lectura)
        menu_ver.addAction(accion_leer)
        
        menu_ver.addSeparator()
        self.crear_menu_tema(menu_ver)
        
        self.crear_menu_configuracion(menu_bar.addMenu("Configuración"))
        
        menu_ayuda = menu_bar.addMenu("Ayuda")
        
        accion_armar = QAction("Cómo imprimir y armar el libro...", self)
        accion_armar.setShortcut("F1")
        accion_armar.triggered.connect(lambda: self.show_booklet_help())
        menu_ayuda.addAction(accion_armar)
        accion_acerca = QAction("Acerca de", self)
        accion_acerca.triggered.connect(self.mostrar_acerca_de)
        menu_ayuda.addAction(accion_acerca)
    
    def crear_menu_configuracion(self, menu):
        """Preferencias de esta computadora: valen para todos los libros"""
        submenu, grupo = menu.addMenu("Número de las páginas en blanco que inserte"), QActionGroup(self)
        self.acciones_blancas = {}
        for clave, texto in (
            (CON_NUMERO, "Cuentan, y se imprime"), (OCULTO, "Cuentan, pero no se imprime"),
            (SIN_CONTAR, "No cuentan ni se imprime")
        ):
            accion = QAction(texto, self, checkable=True)
            accion.setChecked(clave == preferencias.numero_blancas())
            accion.triggered.connect(lambda _, c=clave: preferencias.abrir().setValue("numero_blancas", c))
            grupo.addAction(accion)
            submenu.addAction(accion)
            self.acciones_blancas[clave] = accion
        submenu.addSeparator()
        submenu.addAction("Vale para las nuevas; cada una se cambia con «Editar acá»").setEnabled(False)
    
    def crear_menu_tema(self, menu_ver):
        """Agrega las opciones de tema y aplica el elegido en la sesión anterior"""
        self.acciones_tema = {}
        grupo = QActionGroup(self)
        menu_tema = menu_ver.addMenu("Tema")
        for clave, texto in (
            ("sistema", "Igual que el sistema"), ("claro", "Claro"), ("oscuro", "Oscuro")
        ):
            accion = QAction(texto, self, checkable=True)
            accion.triggered.connect(lambda _, c=clave: self.aplicar_tema(c))
            grupo.addAction(accion)
            menu_tema.addAction(accion)
            self.acciones_tema[clave] = accion
        
        accion_alternar = QAction("Cambiar entre claro y oscuro", self)
        accion_alternar.setShortcut("Ctrl+T")
        accion_alternar.triggered.connect(self.alternar_tema)
        menu_ver.addAction(accion_alternar)
        
        # Diferido: la paleta nueva recién está disponible después de la señal
        QGuiApplication.styleHints().colorSchemeChanged.connect(
            lambda _: QTimer.singleShot(0, self.refrescar_estilos)
        )
        self.aplicar_tema(preferencias.abrir().value("tema", "sistema"))
    
    def aplicar_tema(self, tema):
        """Aplica y recuerda el tema: 'sistema', 'claro' u 'oscuro'"""
        esquemas = {
            "sistema": Qt.ColorScheme.Unknown,
            "claro": Qt.ColorScheme.Light,
            "oscuro": Qt.ColorScheme.Dark
        }
        if tema not in esquemas:
            tema = "sistema"
        QGuiApplication.styleHints().setColorScheme(esquemas[tema])
        self.acciones_tema[tema].setChecked(True)
        preferencias.abrir().setValue("tema", tema)
    
    def refrescar_estilos(self):
        """Reaplica los estilos propios: Qt no recalcula sus colores al cambiar el tema"""
        # Recargar el estilo: al volver a oscuro, Qt deja el color de resalte igual al fondo
        QApplication.setStyle(QApplication.style().objectName())
        # Con pestañas de estilo propio, Qt no les avisa a los colores de lo que tienen adentro
        for pestanas in self.findChildren(QTabWidget):
            pestanas.setPalette(QApplication.palette())
            pestanas.setPalette(QPalette())
        for widget in self.findChildren(QWidget):
            estilo = widget.styleSheet()
            if estilo:
                widget.setStyleSheet("")
                widget.setStyleSheet(estilo)
    
    def alternar_tema(self):
        """Cambia al tema opuesto del que se está viendo"""
        es_oscuro = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        self.aplicar_tema("claro" if es_oscuro else "oscuro")
    
    # Manejadores de señales
    def on_file_selected(self, file_path, total_pages):
        """Manejador cuando se selecciona un archivo"""
        self.file_path = file_path
        self.pdf_faltante = None
        self.total_paginas_original = total_pages
        self.releer_exclusion()
        self.adjustment_config = dict(SIN_AJUSTES)
        self.page_numbering_config.ocultas, self.page_numbering_config.sin_contar = [], []  # Eran del otro PDF
        
        # Nada se convierte todavía: cada vista pide lo que muestra
        if self.fuente:
            self.fuente.cerrar()
            self.fuente.deleteLater()
        self.fuente = FuentePaginas(
            self.trabajos, Documento(file_path, self.archivos_extra), total_pages, CALIDADES[self.calidad].dpi_paginas,
            self.adjustment_config, self, self.proporcion_pagina()
        )
        visor = self.preview_section.viewer
        visor.fuente = self.fuente
        visor.current_spread = 0
        self.fuente.llego.connect(visor.pagina_llego)
        self.preview_section.sheet_viewer.set_file_status(True, total_pages)
        self.update_preview()
        self.olvidar_cambios()
    
    def nuevo(self):
        """Empieza de cero, como al abrir la aplicación. Antes ofrece guardar lo que haya"""
        if self.reunir_opciones(True) != self.opciones_iniciales:
            respuesta = messages.preguntar(
                self, "Nuevo",
                "Se cierra el PDF y todas las opciones vuelven al principio: páginas, numeración, tapas y datos del libro.\n\n"
                "No se borra ningún archivo. ¿Guardar el proyecto antes?", "Guardar y empezar", "Empezar sin guardar"
            )
            if respuesta is None or respuesta == "Guardar y empezar" and not self.guardar_proyecto():
                return
        self.cerrar_pdf()
        self.pdf_faltante, self.archivos_extra = None, []
        self.tapas_recordadas.clear()
        self.ultima_busqueda.clear()
        self.preview_section.viewer.current_spread = 0
        self.preview_section.sheet_viewer.spin_pages.setValue(PAGINAS_DE_PRUEBA)
        self.aplicar_opciones(copy.deepcopy(self.opciones_iniciales))
        self.ruta_proyecto, self.partes_proyecto = None, list(PARTES)
        self.setWindowTitle(TITULO)
    
    def cerrar_pdf(self):
        """Deja la ventana sin PDF abierto"""
        self.pdf_section.cerrar()
        self.file_path, self.total_paginas_original = "", 0
        if self.fuente:
            self.fuente.cerrar()
            self.fuente.deleteLater()
        self.fuente = self.preview_section.viewer.fuente = None
        self.preview_section.sheet_viewer.set_file_status(False)
    
    def releer_exclusion(self):
        """Vuelve a calcular las páginas excluidas: "-1" es la última del PDF que está abierto"""
        exclusion = self.pages_exclusion_config
        if self.total_paginas_original and exclusion.exclusion_text.strip():
            exclusion.excluded_pages = leer_rangos(exclusion.exclusion_text, self.total_paginas_original)[0]
    
    # Deshacer
    def estado_paginas(self):
        """Copia de lo que se puede deshacer: páginas excluidas, insertadas y las que no llevan número"""
        exclusion, insercion = self.pages_exclusion_config, self.blank_insertion_config
        return {
            "excluir": self.pages_section.is_exclusion_enabled(),
            "texto": exclusion.exclusion_text, "excluidas": list(exclusion.excluded_pages),
            "insertar": self.pages_section.is_modules_enabled(),
            "modulos": [normalizar_modulo(modulo) for modulo in insercion.modules], "sobre": insercion.modulos_sobre,
            "ocultas": list(self.page_numbering_config.ocultas), "sin_contar": list(self.page_numbering_config.sin_contar)
        }
    
    @contextmanager
    def cambio_de_paginas(self, nombre):
        """Anota como un solo paso, para deshacer, todo lo que cambie adentro"""
        if self.en_cambio:
            yield
            return
        self.en_cambio = True
        try:
            yield
        finally:
            self.en_cambio = False
        actual = self.estado_paginas()
        if actual != self.ultimo_estado:
            self.hechos.append((nombre, self.ultimo_estado))
            self.deshechos.clear()
            self.ultimo_estado = actual
            self.actualizar_deshacer()
    
    def volver_a(self, origen, destino):
        """Pasa al estado anterior (o al siguiente), y guarda el actual para poder volver"""
        if not origen:
            return
        nombre, estado = origen.pop()
        destino.append((nombre, self.ultimo_estado))
        exclusion, insercion = self.pages_exclusion_config, self.blank_insertion_config
        self.en_cambio = True
        try:
            exclusion.exclusion_text, exclusion.excluded_pages = estado["texto"], list(estado["excluidas"])
            insercion.modules, insercion.modulos_sobre = copy.deepcopy(estado["modulos"]), estado["sobre"]
            self.page_numbering_config.ocultas = list(estado["ocultas"])
            self.page_numbering_config.sin_contar = list(estado["sin_contar"])
            self.pages_section.set_exclusion_enabled(estado["excluir"])
            self.pages_section.set_modules_enabled(estado["insertar"])
            self.update_preview()
        finally:
            self.en_cambio = False
        self.ultimo_estado = estado
        self.actualizar_deshacer()
    
    def olvidar_cambios(self):
        """Empieza de cero, por ejemplo al abrir otro PDF: lo anterior ya no corresponde"""
        self.hechos.clear()
        self.deshechos.clear()
        self.ultimo_estado = self.estado_paginas()
        self.actualizar_deshacer()
    
    def actualizar_deshacer(self):
        for accion, texto, pasos in (
            (self.accion_deshacer, "Deshacer", self.hechos), (self.accion_rehacer, "Rehacer", self.deshechos)
        ):
            accion.setText(f"{texto}: {pasos[-1][0]}" if pasos else texto)
            accion.setEnabled(bool(pasos))
    
    def on_calidad_changed(self, calidad):
        """Cambia la calidad de las vistas. Lo anterior se ve hasta que llega lo nuevo"""
        self.calidad = calidad
        preferencias.abrir().setValue("calidad_vista", calidad)
        if self.fuente:
            self.fuente.set_dpi(CALIDADES[calidad].dpi_paginas)
            self.preview_section.viewer.update_display()
        self.revisar_vista_hojas()
    
    def on_trabajo_fallido(self, que, error):
        """Avisa que no se pudo preparar una vista"""
        QMessageBox.warning(self, "Advertencia", f"{que}: no se pudo.\n{error}")
    
    def on_adjustment_requested(self):
        """Abre el diálogo de ajustes de PDF"""
        if not self.fuente:
            return
            
        from ui.dialogs.pdf_adjustment_dialog import PDFAdjustmentDialog
        
        dlg = PDFAdjustmentDialog(self.fuente, self.adjustment_config, self)
        if dlg.exec():
            self.adjustment_config = limpiar_ajuste(dlg.get_config())
            self.apply_current_adjustments()
    
    def apply_current_adjustments(self):
        """Aplica los ajustes a las vistas previas"""
        self.fuente.set_ajuste(self.adjustment_config)
        self.preview_section.viewer.update_display()
        self.revisar_vista_hojas()
    
    def on_exclusion_changed(self, enabled):
        """Manejador cuando cambia la exclusión de páginas"""
        with self.cambio_de_paginas("exclusión activada" if enabled else "exclusión desactivada"):
            self.pages_exclusion_config.enabled = enabled
            self.actualizar_contador_paginas()
            self.update_preview()
    
    def excluidas(self):
        """Páginas del PDF que se excluyen, o ninguna si la exclusión está apagada"""
        if not self.pages_section.is_exclusion_enabled():
            return []
        return list(self.pages_exclusion_config.excluded_pages)
    
    def on_exclusion_from_preview(self, page_number):
        """Excluye una página desde la vista previa"""
        with self.cambio_de_paginas(f"excluir la página {page_number}"):
            excluidas = sorted({*self.excluidas(), page_number})
            self.pages_exclusion_config.excluded_pages = excluidas
            self.pages_exclusion_config.exclusion_text = escribir_rangos(excluidas)
            self.pages_section.set_exclusion_enabled(True)
            self.update_preview()
    
    def on_reemplazo_desde_vista(self, pagina):
        """Cambia una página del PDF por una en blanco"""
        with self.cambio_de_paginas(f"reemplazar la página {pagina}"):
            config = self.blank_insertion_config
            if config.modulos_sobre == "restantes":
                quedan = [n for n in range(1, self.total_paginas_original + 1) if n not in self.excluidas()]
                anteriores = config.modules if self.pages_section.is_modules_enabled() else []
                blanca = {}
                poner_estado_modulo(blanca, preferencias.numero_blancas())
                config.modules = reemplazar_entre_restantes(anteriores, quedan.index(pagina), len(quedan), blanca)
                self.pages_section.set_modules_enabled(True)
                self.on_exclusion_from_preview(pagina)
            else:
                self.on_exclusion_from_preview(pagina)
                self.on_insercion_desde_vista({"pagina": pagina, "lado": "antes"}, False)
    
    def on_numero_desde_vista(self, cual, estado):
        """Cambia si el número de una página se imprime y si cuenta (ver AdvancedViewer.numero_pedido)"""
        with self.cambio_de_paginas("cambiar el número de una página"):
            if "modulo" in cual:
                poner_estado_modulo(self.blank_insertion_config.modules[cual["modulo"]], estado)
            else:
                self.page_numbering_config.poner_estado(cual["pagina"], estado)
        self.mostrar_paginas()
        self.revisar_vista_hojas()
    
    def on_insercion_desde_vista(self, lugar, con_archivo, cantidad=1):
        """Inserta páginas en un lugar del libro (ver AdvancedViewer.lugar_entre)"""
        with self.cambio_de_paginas("insertar una hoja" if cantidad == 2 else "insertar páginas"):
            modulos, lado = self.blank_insertion_config.modules, lugar["lado"]
            vecino, donde = None, len(modulos)
            if "modulo" in lugar:
                # Pegado a algo ya insertado: el mismo lugar que eso, antes o después en la lista
                donde = lugar["modulo"] + (lado == "despues")
                vecino = normalizar_modulo(modulos[lugar["modulo"]])
                pagina, lado = vecino["pagina"], vecino["lado"]
            else:
                pagina = lugar["pagina"]
            if not vecino and self.blank_insertion_config.modulos_sobre == "restantes":
                # Pasar de la página del PDF a su lugar entre las que quedan
                anteriores = [n for n in range(1, pagina + (lado == "despues")) if n not in self.excluidas()]
                pagina, lado = (len(anteriores), "despues") if anteriores else (1, "antes")
            modulo = {"cantidad": cantidad, "pagina": pagina, "lado": lado, "inversa": bool(vecino and vecino["inversa"])}
            poner_estado_modulo(modulo, CON_NUMERO if con_archivo else preferencias.numero_blancas())
            if con_archivo:
                modulo["archivo"] = elegir_archivo_a_insertar(self.lectura or self)
                if not modulo["archivo"]:
                    return
            if not self.pages_section.is_modules_enabled():
                self.blank_insertion_config.modules = []  # Estaban apagados: no revivir los de antes
                donde = 0
            self.blank_insertion_config.modules.insert(donde, modulo)
            self.pages_section.set_modules_enabled(True)
            self.update_preview()
    
    def update_preview(self):
        """Actualiza la vista previa avanzada y los contadores"""
        self.actualizar_opciones_tapas()
        self.actualizar_contador_paginas()
        self.revisar_vista_hojas()
        
        self.mostrar_paginas()
    
    def mostrar_paginas(self):
        """Muestra el libro en la vista previa"""
        # Sin PDF, mostrar solo las tapas, si tienen contenido
        if not self.fuente and not (
            self.tapas_en_libro() and self.blank_insertion_config.tiene_contenido_propio()
        ):
            self.preview_section.viewer.set_tapas(self.tapas_para_vista())
            self.preview_section.load_pages([], [])
            return
        
        excluidas = self.pages_exclusion_config.excluded_pages if self.fuente else []
        paginas, reales = self.prepare_pages_for_booklet()
        visor, opciones = self.preview_section.viewer, self.opciones_libro()
        visor.set_numeracion(preparar_numeracion(opciones, paginas), reales, medida_libro(opciones.formato)[1])
        medidas = tuple(medida / mm for medida in medida_libro(opciones.formato))
        visor.set_medidas(medidas, anchos_lomo(len(paginas), self.blank_insertion_config.lomo["papel"])[0])
        visor.set_tapas(self.tapas_para_vista())
        self.preview_section.load_pages(paginas, excluidas)
    
    def abrir_lectura(self):
        """Pasa la vista previa a una ventana grande, en el lugar que se estaba mirando"""
        if self.lectura:
            return
        self.lectura = ReadingWindow(self.preview_section, self)
        # Los atajos de deshacer también tienen que andar en esta ventana
        self.lectura.addActions([self.accion_deshacer, self.accion_rehacer])
        self.lectura.cerrada.connect(self.on_lectura_cerrada)
        self.lectura.showMaximized()
    
    def on_lectura_cerrada(self):
        self.lectura = None
        self.acomodar_paneles(self.width())  # Sus barras quedaron para la ventana grande
    
    def tapas_para_vista(self):
        """Tapas y lomo como se van a ver por fuera (ver AdvancedViewer.set_tapas), o None"""
        config = self.blank_insertion_config.get_config_dict()
        if not self.pages_section.is_covers_enabled() or not self.blank_insertion_config.tiene_contenido_propio():
            return None
        formato, tamano = self.booklet_section.get_formato(), (420, round(420 * self.proporcion_pagina()))
        tapas = {cara: self.crear_cara_recordada(config[cara], cara, tamano) for cara in ("tapa", "contratapa")}
        ancho = ancho_lomo_activo(config)
        lomo = self.recordar("lomo", [config, formato], lambda: imagen_lomo(config, formato)) if ancho else None
        return {
            **tapas, "lomo": lomo, "ancho_lomo": ancho * mm / medida_libro(formato)[0]
        }
    
    def tapas_en_libro(self):
        """Indica si la tapa y la contratapa van dentro del libro (y no en un pliego aparte)"""
        return self.pages_section.is_covers_enabled() and not self.output_section.son_tapas_aparte()
    
    def actualizar_opciones_tapas(self):
        """Muestra en "Crear PDF" las opciones que corresponden a las tapas configuradas"""
        config = self.blank_insertion_config.get_config_dict()
        self.output_section.actualizar_tapas(
            self.pages_section.is_covers_enabled(), config["lomo"]["agregar"],
            opciones_de_hoja(
                self.booklet_section.get_formato(), ancho_lomo_activo(config), config["lomo"]["borde"]
            ),
            config["lomo"]["hoja"]
        )
    
    def on_hoja_changed(self, hoja):
        """Manejador cuando se elige la hoja del pliego de tapa"""
        self.blank_insertion_config.lomo["hoja"] = hoja
    
    def on_modules_changed(self, enabled):
        """Manejador cuando cambian los módulos"""
        with self.cambio_de_paginas("inserción activada" if enabled else "inserción desactivada"):
            self.actualizar_contador_paginas()
            self.update_preview()
    
    def on_covers_changed(self, enabled):
        """Manejador cuando cambian las tapas"""
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_numbering_changed(self, enabled):
        """Manejador cuando cambia la numeración"""
        self.page_numbering_config.enabled = enabled
        self.mostrar_paginas()
        self.revisar_vista_hojas()
    
    def on_booklet_options_changed(self):
        """Manejador cuando cambian las opciones de booklet"""
        if self.fuente:
            self.fuente.set_proporcion(self.proporcion_pagina())
        self.output_section.set_lleva_corte(self.booklet_section.lleva_corte())
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_lines_changed(self):
        """Manejador cuando cambian las líneas de corte/doblado"""
        self.revisar_vista_hojas()
    
    # Diálogos de configuración
    def ordenar_paginas(self):
        """Arma la base del libro con páginas de uno o varios PDF. El resultado es otro PDF, que queda abierto"""
        exclusion, insercion = self.pages_exclusion_config, self.blank_insertion_config
        numeros = self.page_numbering_config
        quedan = ["las páginas excluidas"] * bool(exclusion.exclusion_text.strip())
        quedan += ["las páginas insertadas"] * bool(insercion.modules)
        se_borran = ["los ajustes de «Ajustar PDF»"] * (self.adjustment_config != SIN_AJUSTES)
        se_borran += ["los números quitados en cada página"] * bool(numeros.ocultas or numeros.sin_contar)
        dlg = PageOrderDialog(self.trabajos, self.file_path, self.archivos_protegidos(), quedan, se_borran, self)
        if not dlg.exec() or not self.pdf_section.abrir(dlg.ruta) or not dlg.borrar:
            return
        exclusion.from_dict({})
        insercion.modules = []
        self.pages_section.set_exclusion_enabled(False)
        self.pages_section.set_modules_enabled(False)
        self.actualizar_contador_paginas()
        self.update_preview()
        self.olvidar_cambios()  # Eran del otro PDF
    
    def abrir_config_exclusion(self):
        """Abre el diálogo de configuración de exclusión de páginas"""
        with self.cambio_de_paginas("cambios en la exclusión"):
            dlg = PagesExclusionDialog(
                self.pages_exclusion_config.to_dict(),
                self.total_paginas_original,
                self.fuente.miniaturas if self.fuente else None,
                self
            )
            if dlg.exec():
                self.pages_exclusion_config.from_dict(dlg.result)
                self.actualizar_contador_paginas()
                self.update_preview()
    
    def abrir_config_numeracion(self):
        """Abre el diálogo de configuración de numeración"""
        with self.cambio_de_paginas("cambios en la numeración"):
            PageNumberingDialog(self.page_numbering_config, self, self.total_paginas_original).exec()
        self.mostrar_paginas()
        self.revisar_vista_hojas()
    
    def abrir_config_modulos(self):
        """Abre el diálogo de configuración de módulos"""
        with self.cambio_de_paginas("cambios en los módulos"):
            config = self.blank_insertion_config
            dlg = ModulesDialog(
                {"modules": config.modules, "modulos_sobre": config.modulos_sobre}, self, self.total_paginas_original,
                self.excluidas()
            )
            if dlg.exec():
                config.modules, config.modulos_sobre = dlg.result["modules"], dlg.result["modulos_sobre"]
                self.update_preview()
    
    def abrir_config_tapas(self):
        """Abre el diálogo de configuración de tapas"""
        dlg = BlankInsertionDialog(
            self.blank_insertion_config.get_config_dict(), 
            self,
            formato=self.booklet_section.get_formato(),
            paginas=self.total_paginas_final,
            protegidos=self.archivos_protegidos(),
            trabajos=self.trabajos,
            busqueda=self.ultima_busqueda
        )
        if dlg.exec():
            self.blank_insertion_config.from_dict(dlg.result)
            self.actualizar_contador_paginas()
            self.update_preview()
    
    # Actualización de contadores
    def actualizar_contador_paginas(self):
        """Actualiza los contadores de páginas"""
        if self.total_paginas_original == 0:
            self.pages_section.reset_counters()
            self.total_paginas_final = 0
            return
        
        agregadas, relleno, total = contar_paginas(self.total_paginas_original, self.opciones_libro())
        self.total_paginas_final = total
        self.pages_section.update_counters(relleno, agregadas, total)
    
    # Procesamiento de PDF
    def resolver_modulos(self):
        """Copia los módulos, con las páginas de cada archivo insertado ya numeradas"""
        # Sin un PDF abierto solo tienen sentido las blancas
        modulos = copy.deepcopy([
            m for m in self.blank_insertion_config.modules if self.fuente or not m.get("archivo")
        ])
        for modulo in modulos:
            archivo = modulo.get("archivo")
            if archivo:
                if archivo not in self.archivos_extra:
                    self.archivos_extra.append(archivo)
                base = SEPARACION * (self.archivos_extra.index(archivo) + 1)
                modulo["numeros"] = [base + n for n in paginas_de_modulo(modulo)[0]]
        return modulos
    
    def opciones_libro(self):
        """Copia todo lo elegido que influye en el libro, para usarlo en segundo plano"""
        modulos = self.pages_section.is_modules_enabled()
        return OpcionesLibro(
            formato=self.booklet_section.get_formato(),
            firma=self.booklet_section.get_firma(),
            hoja=self.booklet_section.get_hoja(),
            excluidas=self.excluidas(),
            modulos=self.resolver_modulos() if modulos else [],
            modulos_tras_excluir=self.blank_insertion_config.modulos_sobre == "restantes",
            tapas=copy.deepcopy(self.blank_insertion_config.get_config_dict()) if self.tapas_en_libro() else None,
            numeracion=copy.deepcopy(self.page_numbering_config),
            linea_corte=self.output_section.is_cut_enabled(),
            linea_doblez=self.output_section.is_fold_enabled(),
            bordes=self.output_section.border_checkbox.isChecked()
        )
    
    def procesar_pdf(self, sobrescribir=False):
        """
        Genera el libro en segundo plano. Los cambios posteriores no lo afectan.
        
        Args:
            sobrescribir: False para preguntar dónde guardar si el archivo ya existe
        """
        if self.trabajos.activo("generar"):
            return
        if not self.file_path:
            QMessageBox.information(self, "Información", "Primero selecciona un archivo PDF.")
            return
        
        seccion = self.output_section
        salida = SalidaLibro(
            libro=os.path.splitext(self.file_path)[0] + "_booklet.pdf",
            pliego=seccion.son_tapas_aparte(), lomo_al_final=seccion.va_lomo_al_final(),
            lomo_aparte=seccion.va_lomo_aparte(),
            separar=seccion.is_split_enabled(), reverso_al_reves=seccion.is_reverse_order_enabled(),
            grafica=seccion.get_grafica(), nitido=seccion.check_nitido.isChecked()
        )
        if not self.confirmar_faltantes():
            return
        # Aunque se pida sobrescribir, los archivos que usa el libro no se tocan
        preguntar = not sobrescribir or pisa_alguno(salida.archivos(), self.archivos_protegidos())
        if preguntar and not self.elegir_salida(salida):
            return
        
        abrir = seccion.should_open_pdf()
        opciones = self.opciones_libro()
        argumentos = (
            Documento(self.file_path, list(self.archivos_extra)), dict(self.adjustment_config), opciones,
            copy.deepcopy(self.blank_insertion_config.get_config_dict()), salida
        )
        
        def terminar(mensaje):
            seccion.set_generando(False)
            self.preview_section.trabajos.avisar("✔ " + mensaje.replace("\n", " · ") + " · Cómo armarlo: F1")
            if abrir:
                # Al abrirse ya se ve que terminó: no hace falta otro aviso
                for ruta in salida.archivos():
                    QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(ruta)))
            else:
                QMessageBox.information(self, "Completado", mensaje + "\n\nCómo imprimirlo y armarlo: menú Ayuda, o F1.")
        
        def fallar(error):
            seccion.set_generando(False)
            QMessageBox.critical(self, "Error", f"Error al procesar el PDF:\n{error}")
        
        seccion.set_generando(True)
        self.trabajos.empezar(
            "generar", "Generando el libro", lambda hilo: guardar_libro(*argumentos, hilo.informar),
            terminar, fallar, al_cancelar=lambda: seccion.set_generando(False)
        )
    
    def elegir_destino_tapas(self, titulo, sugerido):
        """Dónde guardar las tapas: al principio, al lado del PDF y con su nombre. "" si se cancela"""
        if self.file_path:
            sugerido = f"{os.path.splitext(self.file_path)[0]}_{sugerido}"
        else:
            sugerido = os.path.join(carpeta_inicial("", False), sugerido)
        ruta = guardar_como(self, titulo, sugerido, "Archivos PDF", "pdf")
        if ruta and pisa_alguno([ruta], self.archivos_protegidos()):
            QMessageBox.warning(self, "Advertencia", "Ese archivo lo usa el libro. Elegí otro nombre.")
            return ""
        return ruta
    
    def archivos_protegidos(self):
        """Los que usa el libro, aunque estén desactivados: nunca se escriben"""
        return [self.file_path, *(lugar[clave] for lugar, clave in self.blank_insertion_config.archivos())]
    
    def confirmar_faltantes(self):
        """Si falta algún archivo del libro, pregunta si generarlo igual. Retorna False para no seguir"""
        faltan = [ruta for ruta in self.blank_insertion_config.archivos_del_libro(
            self.pages_section.is_covers_enabled(), self.pages_section.is_modules_enabled()
        ) if not se_puede_abrir(ruta)]
        if not faltan:
            return True
        return QMessageBox.question(
            self, "Faltan archivos",
            "No se pueden abrir estos archivos:\n" + "\n".join(faltan) + "\n\n¿Generar el libro igual, sin ellos?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        ) == QMessageBox.StandardButton.Yes
    
    def elegir_salida(self, salida):
        """
        Si alguno de los archivos ya existe, pregunta con qué nombre guardar el libro; los demás
        toman el mismo nombre. Retorna False si el usuario canceló.
        """
        if not any(os.path.exists(ruta) for ruta in salida.archivos()):
            return True
        
        # Proponer el primer nombre libre
        base, numero = os.path.splitext(salida.libro)[0], 2
        while any(os.path.exists(ruta) for ruta in salida.archivos()):
            salida.libro = f"{base} ({numero}).pdf"
            numero += 1
        elegido, _ = QFileDialog.getSaveFileName(
            self, "El libro ya existe: guardar como", salida.libro, "Archivos PDF (*.pdf)"
        )
        if not elegido:
            return False
        salida.libro = elegido if elegido.lower().endswith(".pdf") else elegido + ".pdf"
        # El original nunca se toca
        if pisa_alguno([salida.libro, *salida.archivos()], self.archivos_protegidos()):
            QMessageBox.warning(self, "Advertencia", "Se reemplazaría un archivo que usa el libro. Elegí otro nombre.")
            return False
        # Por el nombre elegido ya preguntó el sistema; por los que lo acompañan, no
        existen = [os.path.basename(r) for r in salida.archivos() if r != salida.libro and os.path.exists(r)]
        return not existen or QMessageBox.question(
            self, "Ya existen", "Con ese nombre también se reemplazan:\n" + "\n".join(existen) + "\n\n¿Reemplazarlos?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        ) == QMessageBox.StandardButton.Yes
    
    # Guardar y abrir configuraciones y proyectos
    def reunir_opciones(self, con_archivos):
        """Todo lo elegido en la ventana. Un proyecto lleva además las rutas de los archivos"""
        datos = {
            "hoja": self.booklet_section.get_hoja(),
            "tipo": self.booklet_section.get_type_index(),
            "patron": self.booklet_section.get_pattern_index(),
            "modules_enabled": self.pages_section.is_modules_enabled(),
            "covers_enabled": self.pages_section.is_covers_enabled(),
            "exclusion_enabled": self.pages_section.is_exclusion_enabled(),
            **self.output_section.get_opciones(),
            "ajuste": dict(self.adjustment_config),
            "blank_insertion": self.blank_insertion_config.to_dict(include_files=con_archivos),
            "numbering": self.page_numbering_config.to_dict(),
            "pages_exclusion": self.pages_exclusion_config.to_dict()
        }
        if con_archivos and (self.file_path or self.pdf_faltante):
            datos["archivo"] = os.path.abspath(self.file_path) if self.file_path else self.pdf_faltante
        return datos
    
    def aplicar_opciones(self, datos):
        """Restaura en la ventana lo que guardó reunir_opciones"""
        self.booklet_section.set_hoja(datos.get("hoja", "a4"))
        self.booklet_section.set_type_index(datos.get("tipo", 0))
        self.booklet_section.set_pattern_index(datos.get("patron", 0))
        self.blank_insertion_config.from_dict(datos.get("blank_insertion", {}))
        self.page_numbering_config.from_dict(datos.get("numbering", {}))
        self.pages_exclusion_config.from_dict(datos.get("pages_exclusion", {}))
        self.releer_exclusion()
        self.pages_section.set_modules_enabled(datos.get("modules_enabled", False))
        self.pages_section.set_covers_enabled(datos.get("covers_enabled", False))
        self.pages_section.set_exclusion_enabled(datos.get("exclusion_enabled", False))
        self.pages_section.set_numbering_enabled(self.page_numbering_config.enabled)
        self.output_section.set_opciones(datos)
        self.adjustment_config = limpiar_ajuste(datos.get("ajuste", {}))
        if self.fuente:
            self.apply_current_adjustments()
        self.update_preview()
        self.olvidar_cambios()
    
    def elegir_partes(self, titulo, datos, partes, sin_marcar=(), modos=()):
        """Pregunta qué partes guardar o abrir. Retorna la lista, o None si se cancela"""
        detalles = {"datos": "" if hay_datos(datos) else "vacíos"}
        libro = libro_de(datos.get("blank_insertion", {})) or {}
        if libro.get("titulo"):
            detalles["datos"] = f"«{libro['titulo']}»"
        if datos.get("archivo"):
            detalles["pdf"] = os.path.basename(datos["archivo"])
        dialogo = PartsDialog(titulo, [
            (parte, PARTES[parte][0], detalles.get(parte, ""), parte not in sin_marcar) for parte in partes
        ], self, modos)
        return dialogo.elegidas() if dialogo.exec() else None
    
    def guardar_en(self, ruta, partes):
        """Guarda y avisa. Retorna True si se pudo"""
        if pisa_alguno([ruta], self.archivos_protegidos()):
            QMessageBox.warning(self, "Advertencia", "Ese archivo lo usa el libro. Elegí otro nombre.")
            return False
        try:
            ProjectConfig.save_config(ruta, recortar(self.reunir_opciones(True), partes))
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar:\n{e}")
            return False
        faltan = len(PARTES) - len(partes)
        self.preview_section.trabajos.avisar(
            f"✔ Guardado: {os.path.basename(ruta)}" + (f" ({len(partes)} de {len(PARTES)} partes)" if faltan else "")
        )
        return True
    
    def leer_opciones(self, ruta):
        """
        Lee un archivo guardado. Si no sirve, avisa; si sirve en parte, pregunta si continuar.
        Retorna los datos o None.
        """
        try:
            datos, problemas = ProjectConfig.load_config(ruta)
        except ArchivoIncompatible as e:
            QMessageBox.warning(self, "Archivo incompatible", str(e))
            return None
        if problemas:
            respuesta = QMessageBox.question(
                self, "Archivo parcialmente incompatible",
                "No se puede cargar: " + ", ".join(problemas) + ".\n¿Cargar el resto?",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
            if respuesta != QMessageBox.StandardButton.Ok:
                return None
        return datos
    
    def guardar_configuracion(self):
        """Guarda las partes que se elijan; al principio, todo menos los archivos"""
        partes = self.elegir_partes(
            "Guardar configuración", self.reunir_opciones(True), PARTES, sin_marcar=("archivos", "pdf")
        )
        if partes:
            ruta = guardar_como(self, "Guardar Configuración", "", "Config JSON", "json")
            if ruta:
                self.guardar_en(ruta, partes)
    
    def guardar_proyecto(self):
        """Guarda el proyecto abierto, con las mismas partes; si es nuevo, pregunta dónde. Retorna si se guardó"""
        if self.ruta_proyecto:
            return self.guardar_en(self.ruta_proyecto, self.partes_proyecto)
        return self.guardar_proyecto_como()
    
    def guardar_proyecto_como(self):
        """Guarda las partes que se elijan; al principio, todo. Retorna si se guardó"""
        sin_marcar = set(PARTES) - set(self.partes_proyecto)
        partes = self.elegir_partes("Guardar proyecto", self.reunir_opciones(True), PARTES, sin_marcar)
        if not partes:
            return False
        sugerida = os.path.splitext(self.file_path)[0] + "_proyecto.json" if self.file_path else ""
        ruta = guardar_como(self, "Guardar Proyecto", sugerida, "Proyecto JSON", "json")
        if not ruta or not self.guardar_en(ruta, partes):
            return False
        self.set_ruta_proyecto(ruta, partes)
        return True
    
    def set_ruta_proyecto(self, ruta, partes):
        self.ruta_proyecto, self.partes_proyecto = ruta, list(partes)
        self.setWindowTitle(f"{os.path.basename(ruta)} - {TITULO}")
    
    def abrir_guardado(self):
        """
        Abre un proyecto o una configuración: son el mismo tipo de archivo. Si trae un PDF pregunta
        si se quiere seguir con ese libro o solo usar sus opciones; siempre se eligen las partes.
        """
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Abrir guardado", self.pdf_section.carpeta_inicial(), "Proyecto o configuración (*.json)"
        )
        datos = self.leer_opciones(ruta) if ruta else None
        if datos is None:
            return
        disponibles, sin_marcar, modos = partes_de(datos), (), ()
        if "pdf" in disponibles:
            en_otro = "en el libro que tengo abierto" if self.file_path else "en otro libro"
            modos = (
                ("Seguir con ese libro", disponibles),
                (f"Usar solo sus opciones, {en_otro}", [p for p in disponibles if p not in PROPIAS_DEL_LIBRO])
            )
        elif not hay_datos(datos):
            sin_marcar = ("datos",)
        partes = self.elegir_partes("Abrir guardado", datos, disponibles, sin_marcar, modos)
        if not partes:
            return
        seguir = es_proyecto(datos) and partes == [p for p in disponibles if p not in sin_marcar]
        if seguir:
            self.pdf_faltante = None
        faltan = self.abrir_partes(ruta, datos, partes)
        if seguir:
            # Si se abrió solo una parte, guardar encima borraría el resto del proyecto
            self.set_ruta_proyecto(ruta, [p for p in PARTES if p in datos.get("partes", PARTES)])
        if faltan:
            QMessageBox.warning(
                self, "Faltan archivos", "No se encontraron estos archivos:\n" + "\n".join(sorted(set(faltan)))
            )
        que = "Proyecto abierto" if seguir else "Opciones cargadas"
        self.preview_section.trabajos.avisar(f"✔ {que}: {os.path.basename(ruta)}")
    
    def abrir_partes(self, ruta, datos, partes):
        """Aplica las partes elegidas de un archivo guardado. Retorna los archivos que no se encontraron"""
        carpeta, faltan = os.path.dirname(os.path.abspath(ruta)), []
        anteriores = copy.deepcopy(self.blank_insertion_config)
        if "pdf" in partes:
            self.pdf_faltante = None
            pdf = buscar_archivo(datos["archivo"], carpeta)
            if not pdf or not self.pdf_section.abrir(pdf):
                faltan.append(datos["archivo"])
                self.cerrar_pdf()  # Que no parezca que el proyecto es del PDF que estaba abierto
                self.pdf_faltante = datos["archivo"]
        if "datos" in partes:
            self.ultima_busqueda.clear()  # Era de otro libro
        propias = list(self.page_numbering_config.ocultas), list(self.page_numbering_config.sin_contar)
        self.aplicar_opciones(combinar(self.reunir_opciones(True), datos, partes))
        if "pdf" not in partes:
            # Las del archivo son de las páginas de otro PDF
            self.page_numbering_config.ocultas, self.page_numbering_config.sin_contar = propias
        if "archivos" in partes:
            for lugar, clave in self.blank_insertion_config.archivos():
                encontrado = buscar_archivo(lugar[clave], carpeta)
                if encontrado:
                    lugar[clave] = encontrado
                elif not self.blank_insertion_config.es_de_reserva(lugar):
                    faltan.append(lugar[clave])  # La ruta queda: así no se pierde al guardar el proyecto
        else:
            self.blank_insertion_config.conservar_archivos(anteriores, con_modulos="paginas" in partes)
        self.update_preview()
        self.olvidar_cambios()
        return faltan
    
    def comparar_patrones(self):
        """Muestra cómo queda el libro con cada patrón, y aplica el elegido"""
        if not self.total_paginas_original:
            QMessageBox.information(self, "Información", "Primero selecciona un archivo PDF.")
            return
        patrones = self.booklet_section.get_patrones()
        resumen = comparar_patrones(self.total_paginas_original, self.opciones_libro(), [n for _, n in patrones])
        dlg = PatternDialog(
            [nombre for nombre, _ in patrones], resumen, self.booklet_section.get_pattern_index(), self,
            HOJAS_LIBRO[self.booklet_section.get_hoja()].nombre
        )
        if dlg.exec():
            self.booklet_section.set_pattern_index(dlg.result)
    
    def show_booklet_help(self):
        """Muestra cómo imprimir y armar el libro elegido"""
        dialog = BookletHelpDialog(
            self, self.booklet_section.get_hoja(), self.booklet_section.get_formato(), self.booklet_section.get_firma(),
            paginas=self.total_paginas_final, separadas=self.output_section.is_split_enabled(),
            tapas_aparte=self.output_section.son_tapas_aparte()
        )
        dialog.exec()
    
    def mostrar_acerca_de(self):
        """Muestra el diálogo Acerca de"""
        QMessageBox.information(
            self, "Acerca de",
            f"{TITULO}\nVersión {VERSION}\nWeb del autor: https://www.aldo.net.ar"
        )

    # Control de vista previa
    def toggle_preview_visibility(self, checked):
        """Muestra u oculta la vista previa"""
        self.preview_section.set_preview_enabled(checked)

    def proporcion_pagina(self):
        """Forma de las páginas del libro elegido: alto / ancho"""
        return proporcion(self.booklet_section.get_formato())
    
    def paginas_base(self):
        """Páginas del libro original; sin PDF, páginas vacías o ninguna si solo hay tapas"""
        tamano = (420, round(420 * self.proporcion_pagina()))
        if self.fuente:
            return [PaginaPdf(i, tamano) for i in range(1, self.fuente.total + 1)]
        if self.tapas_en_libro() and self.blank_insertion_config.tiene_contenido_propio():
            return []
        cantidad = self.preview_section.sheet_viewer.get_manual_page_count()
        return [Image.new("RGB", tamano, "white") for _ in range(cantidad)]
    
    def prepare_pages_for_booklet(self):
        """Arma el libro completo para las vistas. Retorna (páginas, cantidad sin el relleno)"""
        return preparar_paginas(self.paginas_base(), self.opciones_libro(), self.crear_cara_recordada)
    
    def crear_cara_recordada(self, config, cara, size):
        """Genera una tapa, o reusa la anterior si no cambió nada"""
        medida = medida_cara(self.booklet_section.get_formato())
        return self.recordar(cara, [config, size, medida], lambda: crear_cara(config, cara, size, medida))
    
    def recordar(self, parte, depende_de, crear):
        """Retorna la parte de las tapas ya creada, salvo que cambie algo de lo que depende"""
        archivos = [lugar[clave] for lugar, clave in self.blank_insertion_config.archivos()]
        clave = json.dumps([depende_de, [os.path.getmtime(a) if os.path.exists(a) else None for a in archivos]])
        if self.tapas_recordadas.get(parte, (None,))[0] != clave:
            self.tapas_recordadas[parte] = (clave, crear())
        return self.tapas_recordadas[parte][1]
    
    def on_sheet_preview_requested(self, is_simulated):
        """Prepara la vista de impresión con lo elegido ahora; cada hoja se arma al quedar a la vista"""
        opciones = self.opciones_libro()
        vista = VistaHojas(
            Documento(self.file_path, list(self.archivos_extra)), dict(self.adjustment_config),
            self.paginas_base(), opciones,
            is_simulated, CALIDADES[self.calidad], self.crear_cara_recordada
        )
        if is_simulated:
            hojas = HojasSimuladas(vista)
        else:
            hojas = ColaVisible(
                self.trabajos, "hojas", "Armando las hojas",
                lambda indices: {i: comprimir_hoja(vista.crear(i)) for i in indices}, por_tanda=2, parent=self
            )
        self.preview_section.sheet_viewer.mostrar_hojas(hojas, vista.cantidad, vista.forma_hoja)
        self.estado_hojas_mostrado = self.estado_hojas()
        self.revisar_vista_hojas()
    
    def closeEvent(self, event):
        """Corta los trabajos en curso antes de cerrar"""
        self.trabajos.cerrar()
        super().closeEvent(event)
    
    def estado_hojas(self):
        """Resume todo lo que influye en la vista de impresión, para saber si quedó vieja"""
        visor = self.preview_section.sheet_viewer
        return json.dumps([
            self.file_path, self.adjustment_config, self.calidad,
            visor.is_simulation_active(), visor.get_manual_page_count(),
            self.booklet_section.get_hoja(), self.booklet_section.get_type_index(), self.booklet_section.get_pattern_index(),
            self.output_section.is_cut_enabled(), self.output_section.is_fold_enabled(),
            self.output_section.border_checkbox.isChecked(),
            self.pages_section.is_exclusion_enabled() and self.pages_exclusion_config.excluded_pages,
            self.pages_section.is_modules_enabled()
            and [self.blank_insertion_config.modules, self.blank_insertion_config.modulos_sobre],
            self.tapas_en_libro()
            and [self.blank_insertion_config.tapa, self.blank_insertion_config.contratapa],
            self.page_numbering_config.enabled and self.page_numbering_config.to_dict()
        ])
    
    def revisar_vista_hojas(self):
        """Si la vista de impresión no refleja la configuración actual, la rehace o avisa en el botón"""
        visor, vieja = self.preview_section.sheet_viewer, self.estado_hojas() != self.estado_hojas_mostrado
        visor.set_desactualizada(vieja)
        if vieja and visor.se_actualiza_sola():
            # Con cada cambio empieza de nuevo: se rehace al terminar de elegir. La simulación es inmediata
            self.espera_hojas.start(20 if visor.is_simulation_active() else 400)
    
    def actualizar_hojas_solas(self):
        visor = self.preview_section.sheet_viewer
        if visor.se_actualiza_sola() and self.estado_hojas() != self.estado_hojas_mostrado:
            self.on_sheet_preview_requested(visor.is_simulation_active())

    def on_manual_page_count_changed(self, value):
        """Re-genera la vista previa cuando cambia el contador manual"""
        if not self.fuente:
            self.update_preview()