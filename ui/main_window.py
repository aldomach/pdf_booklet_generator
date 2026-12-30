"""
Ventana principal de la aplicación - ACTUALIZADO con vista previa de booklet final
"""
import os
import json
import logging
import copy
import tempfile
import uuid
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QGridLayout, 
    QFileDialog, QMessageBox, QApplication
)
from PySide6.QtGui import QDesktopServices, QAction, QActionGroup, QGuiApplication
from PySide6.QtCore import QUrl, Qt, QSettings, QTimer

from config import PageNumberingConfig, BlankInsertionConfig, ProjectConfig, PagesExclusionConfig
from core import pdf_to_images, BookletA5, BookletA4, BookletA7, BookletA8
from core.pdf_utils import (
    apply_module_insertions, add_cover_pages, calculate_numbering_range,
    apply_pages_exclusion, pagina_blanca, COLORES_LINEAS
)
from core.cover_sheet import (
    agregar_hoja_lomo, ancho_lomo_activo, crear_pliego_tapa, opciones_de_hoja
)
from core.simulation_utils import generate_simulated_pages
from ui.dialogs import PageNumberingDialog, BlankInsertionDialog, PagesExclusionDialog, BookletHelpDialog
from ui.widgets import (
    PDFSection, BookletSection, OutputSection,
    PagesSection, PreviewSection
)


class MainWindow(QMainWindow):
    """Ventana principal del generador de booklets"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Generador de Booklet PDF")
        self.resize(900, 900)
        self.setMinimumSize(900, 900)
        
        # Estado de la aplicación
        self.file_path = ""
        self.blank_insertion_config = BlankInsertionConfig()
        self.page_numbering_config = PageNumberingConfig()
        self.pages_exclusion_config = PagesExclusionConfig()
        self.total_paginas_original = 0
        self.current_pages_images = [] # Adjusted images used for preview/display
        self.original_pages_images = [] # Raw images from PDF
        
        # Configuración de ajustes (Rotación, Scale, Flip)
        self.adjustment_config = {
            'rotation': 0,
            'flip_h': False,
            'flip_v': False,
            'scale': 1.0
        }
        
        # Crear menú
        self.crear_menu()
        
        # Crear UI
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz de usuario con cuadrícula 2x2"""
        full_layout = QVBoxLayout()
        
        grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(10)
        grid_layout.setVerticalSpacing(10)
        
        # FILA 0
        # Columna 0: Abrir PDF
        self.pdf_section = PDFSection()
        self.pdf_section.file_selected.connect(self.on_file_selected)
        self.pdf_section.adjustment_requested.connect(self.on_adjustment_requested)
        grid_layout.addWidget(self.pdf_section, 0, 0)

        self.booklet_section = BookletSection()
        self.booklet_section.options_changed.connect(self.on_booklet_options_changed)
        self.booklet_section.help_requested.connect(self.show_booklet_help)
        grid_layout.addWidget(self.booklet_section, 0, 1)
        
        # FILA 1
        # Columna 0: Páginas (consolidado)
        self.pages_section = PagesSection()
        self.pages_section.exclusion_changed.connect(self.on_exclusion_changed)
        self.pages_section.modules_changed.connect(self.on_modules_changed)
        self.pages_section.covers_changed.connect(self.on_covers_changed)
        self.pages_section.numbering_changed.connect(self.on_numbering_changed)
        self.pages_section.exclusion_config_requested.connect(self.abrir_config_exclusion)
        self.pages_section.modules_config_requested.connect(self.abrir_config_modulos)
        self.pages_section.covers_config_requested.connect(self.abrir_config_tapas)
        self.pages_section.numbering_config_requested.connect(self.abrir_config_numeracion)
        grid_layout.addWidget(self.pages_section, 1, 0)
        
        # Columna 1: Crear PDF
        self.output_section = OutputSection()
        self.output_section.generate_requested.connect(self.procesar_pdf)
        self.output_section.update_for_booklet_type(self.booklet_section.get_type())
        self.output_section.lines_changed.connect(self.on_lines_changed)
        self.output_section.tapas_changed.connect(self.update_preview)
        self.output_section.hoja_changed.connect(self.on_hoja_changed)
        grid_layout.addWidget(self.output_section, 1, 1)
        
        # Distribución equitativa de columnas
        grid_layout.setColumnStretch(0, 1)
        grid_layout.setColumnStretch(1, 1)
        
        full_layout.addLayout(grid_layout)
        
        # VISTA PREVIA (ancho completo)
        self.preview_section = PreviewSection()
        self.preview_section.page_exclusion_requested.connect(self.on_exclusion_from_preview)
        self.preview_section.sheet_preview_requested.connect(self.on_sheet_preview_requested)
        self.preview_section.page_count_changed.connect(self.on_manual_page_count_changed)
        self.preview_section.sheet_viewer.opciones_cambiadas.connect(self.revisar_vista_hojas)
        full_layout.addWidget(self.preview_section)
        
        container = QWidget()
        container.setLayout(full_layout)
        self.setCentralWidget(container)
        
        self.estado_hojas_mostrado = None  # Todavía no se generó ninguna vista de impresión
        self.revisar_vista_hojas()
    
    def crear_menu(self):
        """Crea el menú de la aplicación"""
        menu_bar = self.menuBar()
        
        menu_archivo = menu_bar.addMenu("Archivo")
        
        accion_guardar = QAction("Guardar Configuración", self)
        accion_guardar.triggered.connect(self.guardar_configuracion)
        menu_archivo.addAction(accion_guardar)
        
        accion_abrir = QAction("Abrir Configuración", self)
        accion_abrir.triggered.connect(self.abrir_configuracion)
        menu_archivo.addAction(accion_abrir)
        
        menu_ayuda = menu_bar.addMenu("Ayuda")
        
        accion_acerca = QAction("Acerca de", self)
        accion_acerca.triggered.connect(self.mostrar_acerca_de)
        menu_ayuda.addAction(accion_acerca)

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
        
        menu_ver.addSeparator()
        self.crear_menu_tema(menu_ver)
    
    def crear_menu_tema(self, menu_ver):
        """Agrega las opciones de tema y aplica el elegido en la sesión anterior"""
        self.acciones_tema = {}
        grupo = QActionGroup(self)
        menu_tema = menu_ver.addMenu("Tema")
        for clave, texto in (
            ("sistema", "Igual que Windows"), ("claro", "Claro"), ("oscuro", "Oscuro")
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
        self.aplicar_tema(QSettings("aldo.net.ar", "PDF Booklet").value("tema", "sistema"))
    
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
        QSettings("aldo.net.ar", "PDF Booklet").setValue("tema", tema)
    
    def refrescar_estilos(self):
        """Reaplica los estilos propios: Qt no recalcula sus colores al cambiar el tema"""
        # Recargar el estilo: al volver a oscuro, Qt deja el color de resalte igual al fondo
        QApplication.setStyle(QApplication.style().objectName())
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
        self.total_paginas_original = total_pages
        
        # Resetear configuración de ajustes
        self.adjustment_config = {
            'rotation': 0,
            'flip_h': False,
            'flip_v': False,
            'scale': 1.0
        }
        
        try:
            # Cargar imágenes originales
            self.original_pages_images = pdf_to_images(file_path, dpi=100)
            
            # Aplicar ajustes (inicialmente neutros)
            self.apply_current_adjustments()
            
            logging.info(f"Imágenes cargadas para preview: {len(self.current_pages_images)}")
            
            # Actualizar estado de SheetViewer
            self.preview_section.sheet_viewer.set_file_status(True, len(self.current_pages_images))
            
        except Exception as e:
            logging.error(f"Error al cargar imágenes: {e}")
            self.original_pages_images = []
            self.current_pages_images = []
            self.preview_section.sheet_viewer.set_file_status(False)
        
        self.actualizar_contador_paginas()
        self.update_preview()
        
    def on_adjustment_requested(self):
        """Abre el diálogo de ajustes de PDF"""
        if not self.original_pages_images:
            return
            
        from ui.dialogs.pdf_adjustment_dialog import PDFAdjustmentDialog
        
        dlg = PDFAdjustmentDialog(self.original_pages_images, self.adjustment_config, self)
        if dlg.exec():
            # Guardar nueva config
            self.adjustment_config = dlg.get_config()
            # Re-aplicar ajustes
            self.apply_current_adjustments()
            # Actualizar UI
            self.update_preview()
            
    def apply_current_adjustments(self):
        """Aplica la configuración actual a las imágenes originales"""
        from core.image_transform_utils import apply_image_adjustments
        
        if not self.original_pages_images:
            self.current_pages_images = []
            return
            
        self.current_pages_images = [
            apply_image_adjustments(img, self.adjustment_config) 
            for img in self.original_pages_images
        ]
    
    def on_exclusion_changed(self, enabled):
        """Manejador cuando cambia la exclusión de páginas"""
        self.pages_exclusion_config.enabled = enabled
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_exclusion_from_preview(self, page_number):
        """Manejador cuando se excluye una página desde la vista previa"""
        excluded_pages = set(self.pages_exclusion_config.excluded_pages)
        
        if page_number in excluded_pages:
            excluded_pages.remove(page_number)
        else:
            excluded_pages.add(page_number)
        
        self.pages_exclusion_config.excluded_pages = sorted(list(excluded_pages))
        
        self.pages_exclusion_config.exclusion_text = self._build_exclusion_text(
            self.pages_exclusion_config.excluded_pages
        )
        
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def _build_exclusion_text(self, pages):
        """Construye el texto de exclusión desde una lista de páginas"""
        if not pages:
            return ""
        
        ranges = []
        i = 0
        
        while i < len(pages):
            start = pages[i]
            end = start
            
            while i + 1 < len(pages) and pages[i + 1] == pages[i] + 1:
                i += 1
                end = pages[i]
            
            if start == end:
                ranges.append(str(start))
            else:
                ranges.append(f"{start}-{end}")
            
            i += 1
        
        return ", ".join(ranges)
    
    def update_preview(self):
        """Actualiza la vista previa avanzada y los contadores"""
        self.actualizar_opciones_tapas()
        self.actualizar_contador_paginas()
        self.revisar_vista_hojas()
        
        # Si no hay PDF cargado, solo mostrar preview si hay tapas/contratapas con archivos
        if not self.current_pages_images:
            # Verificar si hay tapas o contratapas con archivos
            if self.tapas_en_libro():
                has_cover_files = self.blank_insertion_config.tiene_contenido_propio()
                
                if has_cover_files:
                    # Preparar páginas solo con tapas/contratapas
                    pages_for_preview, _ = self.prepare_pages_for_booklet()
                    if pages_for_preview:
                        logging.info(f"Preview (solo tapas): {len(pages_for_preview)} páginas")
                        self.preview_section.load_pages(pages_for_preview, [])
                        return
            
            # Si no hay tapas con archivos, limpiar la vista previa
            self.preview_section.load_pages([], [])
            return
        
        pages_for_preview, _ = self.prepare_pages_for_booklet()
        
        if not pages_for_preview:
            return
            
        logging.info(f"Preview: Total final de páginas: {len(pages_for_preview)}")
        
        # Cargar en preview
        self.preview_section.load_pages(
            pages_for_preview,
            self.pages_exclusion_config.excluded_pages
        )
        
        
        # Si la pestaña de hojas está activa, NO actualizarla automáticamente.
        # El usuario debe presionar "Actualizar Vista" para evitar lentitud.
        # if self.preview_section.is_enabled() and hasattr(self.preview_section, "tabs") and self.preview_section.tabs.currentIndex() == 1:
        #      is_sim = self.preview_section.sheet_viewer.is_simulation_active()
        #      self.on_sheet_preview_requested(is_sim)

    
    def tapas_en_libro(self):
        """Indica si la tapa y la contratapa van dentro del libro (y no en un pliego aparte)"""
        return self.pages_section.is_covers_enabled() and not self.output_section.son_tapas_aparte()
    
    def actualizar_opciones_tapas(self):
        """Muestra en "Crear PDF" las opciones que corresponden a las tapas configuradas"""
        config = self.blank_insertion_config.get_config_dict()
        self.output_section.actualizar_tapas(
            self.pages_section.is_covers_enabled(), config["lomo"]["agregar"],
            opciones_de_hoja(self.booklet_section.get_formato(), ancho_lomo_activo(config)),
            config["lomo"]["hoja"]
        )
    
    def on_hoja_changed(self, hoja):
        """Manejador cuando se elige la hoja del pliego de tapa"""
        self.blank_insertion_config.lomo["hoja"] = hoja
    
    def on_modules_changed(self, enabled):
        """Manejador cuando cambian los módulos"""
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_covers_changed(self, enabled):
        """Manejador cuando cambian las tapas"""
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_numbering_changed(self, enabled):
        """Manejador cuando cambia la numeración"""
        self.page_numbering_config.enabled = enabled
        self.revisar_vista_hojas()
    
    def on_booklet_options_changed(self):
        """Manejador cuando cambian las opciones de booklet"""
        self.output_section.update_for_booklet_type(self.booklet_section.get_type())
        self.actualizar_contador_paginas()
        self.update_preview()
    
    def on_lines_changed(self):
        """Manejador cuando cambian las líneas de corte/doblado"""
        self.revisar_vista_hojas()
    
    # Diálogos de configuración
    def abrir_config_exclusion(self):
        """Abre el diálogo de configuración de exclusión de páginas"""
        dlg = PagesExclusionDialog(
            self.pages_exclusion_config.to_dict(),
            self.total_paginas_original,
            self.current_pages_images,
            self
        )
        if dlg.exec():
            self.pages_exclusion_config.from_dict(dlg.result)
            self.actualizar_contador_paginas()
            self.update_preview()
    
    def abrir_config_numeracion(self):
        """Abre el diálogo de configuración de numeración"""
        dlg = PageNumberingDialog(self.page_numbering_config, self)
        if dlg.exec():
            self.page_numbering_config.enabled = True
        else:
            if not self.pages_section.is_numbering_enabled():
                self.page_numbering_config.enabled = False
        self.revisar_vista_hojas()
    
    def abrir_config_modulos(self):
        """Abre el diálogo de configuración de módulos"""
        config_temp = {
            "modules": self.blank_insertion_config.modules.copy()
        }
        
        from ui.dialogs.modules_dialog import ModulesDialog
        dlg = ModulesDialog(config_temp, self)
        if dlg.exec():
            self.blank_insertion_config.modules = dlg.result.get("modules", [])
            self.actualizar_contador_paginas()
            self.update_preview()
    
    def abrir_config_tapas(self):
        """Abre el diálogo de configuración de tapas"""
        dlg = BlankInsertionDialog(
            self.blank_insertion_config.get_config_dict(), 
            self,
            formato=self.booklet_section.get_formato(),
            paginas=len(self.prepare_pages_for_booklet()[0]) if self.current_pages_images else 0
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
            return
        
        total_despues_exclusion = self.total_paginas_original
        if self.pages_section.is_exclusion_enabled():
            excluded_count = len(self.pages_exclusion_config.excluded_pages)
            total_despues_exclusion = self.total_paginas_original - excluded_count
        
        paginas_usuario = 0
        
        if self.pages_section.is_modules_enabled():
            config_dict = self.blank_insertion_config.get_config_dict()
            for module in config_dict.get("modules", []):
                paginas_usuario += module.get("cantidad", 0)
        
        if self.tapas_en_libro():
            config_dict = self.blank_insertion_config.get_config_dict()
            
            if config_dict.get("tapa", {}).get("agregar", False):
                paginas_usuario += 1
                if config_dict["tapa"].get("pagina_blanco_despues", False):
                    paginas_usuario += config_dict["tapa"].get("cantidad_blancos_despues", 1)
            
            if config_dict.get("contratapa", {}).get("agregar", False):
                paginas_usuario += 1
                if config_dict["contratapa"].get("pagina_blanco_antes", False):
                    paginas_usuario += config_dict["contratapa"].get("cantidad_blancos_antes", 1)
        
        total_con_usuario = total_despues_exclusion + paginas_usuario
        
        modo = self.booklet_section.get_type()
        if "Libro (A6)" in modo:
            total_final = BookletA5.calcular_paginacion(total_con_usuario, self.booklet_section.get_firma_size())
        elif "Pocket (A7)" in modo:
            total_final = BookletA7.calcular_paginacion(total_con_usuario, self.booklet_section.get_firma_size())
        elif "Mini (A8)" in modo:
            total_final = BookletA8.calcular_paginacion(total_con_usuario, self.booklet_section.get_firma_size())
        else:
            total_final = BookletA4.calcular_paginacion(total_con_usuario, self.booklet_section.get_candidato())
        
        paginas_automaticas = total_final - total_con_usuario
        
        self.pages_section.update_counters(paginas_automaticas, paginas_usuario, total_final)
    
    # Procesamiento de PDF
    def procesar_pdf(self):
        """Procesa el PDF y genera el booklet"""
        if not self.file_path:
            QMessageBox.information(self, "Información", "Primero selecciona un archivo PDF.")
            return
        
        output_pdf = os.path.splitext(self.file_path)[0] + "_booklet.pdf"
        dibujar_linea_corte = self.output_section.is_cut_enabled()
        dibujar_linea_doblar = self.output_section.is_fold_enabled()
        modo = self.booklet_section.get_type()
        
        try:
            logging.info("PASO 1: Cargando PDF original...")
            paginas = pdf_to_images(self.file_path, dpi=150)
            original_len = len(paginas)
            
            # APLICAR AJUSTES DE PRE-IMPORTACIÓN
            from core.image_transform_utils import apply_image_adjustments
            paginas = [apply_image_adjustments(p, self.adjustment_config) for p in paginas]
            
            total_original = len(paginas)
            logging.info(f"PDF original: {total_original} páginas")
            
            if self.pages_section.is_exclusion_enabled():
                logging.info("PASO 2: Aplicando exclusión de páginas...")
                paginas = apply_pages_exclusion(paginas, self.pages_exclusion_config)
                logging.info(f"Páginas después de exclusión: {len(paginas)}")
            
            if self.pages_section.is_modules_enabled():
                modules = self.blank_insertion_config.modules
                if modules:
                    logging.info("PASO 3: Aplicando módulos de inserción...")
                    paginas = apply_module_insertions(paginas, modules)
                    logging.info(f"Páginas después de inserciones: {len(paginas)}")
            
            logging.info("PASO 4: Calculando rango de numeración...")
            if self.tapas_en_libro():
                config_dict = self.blank_insertion_config.get_config_dict()
                omit_first_auto, omit_last_auto = calculate_numbering_range(
                    config_dict.get("tapa", {}),
                    config_dict.get("contratapa", {})
                )
            else:
                omit_first_auto = 0
                omit_last_auto = 0
            
            omit_first_manual = self.page_numbering_config.omit_first
            omit_last_manual = self.page_numbering_config.omit_last
            omit_first_total = omit_first_auto + omit_first_manual
            omit_last_total = omit_last_auto + omit_last_manual
            
            logging.info(f"Omisiones: {omit_first_total} primeras, {omit_last_total} últimas")
            
            numbering_config_temp = copy.deepcopy(self.page_numbering_config)
            numbering_config_temp.omit_first = omit_first_total
            numbering_config_temp.omit_last = omit_last_total
            
            total_real_pages = len(paginas)
            logging.info(f"Total de páginas reales antes de ajuste: {total_real_pages}")
            
            if self.tapas_en_libro():
                config_dict = self.blank_insertion_config.get_config_dict()
                logging.info("PASO 5: Agregando tapa y contratapa...")
                paginas = add_cover_pages(
                    paginas,
                    config_dict.get("tapa", {}),
                    config_dict.get("contratapa", {})
                )
                logging.info(f"Páginas totales después de tapas: {len(paginas)}")
            
            # Actualizar total de páginas reales (incluyendo tapas, sin relleno)
            total_real_pages = len(paginas)

            # PASO 5.5: Agregar páginas de ajuste automático (padding)
            # para asegurar que la contratapa quede al final
            total_con_usuario = len(paginas)
            
            if "Libro (A6)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                total_final = BookletA5.calcular_paginacion(total_con_usuario, tam_firma)
            elif "Libro (A5)" in modo:
                candidato = self.booklet_section.get_candidato()
                total_final = BookletA4.calcular_paginacion(total_con_usuario, candidato)
            elif "Pocket (A7)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                total_final = BookletA7.calcular_paginacion(total_con_usuario, tam_firma)
            elif "Mini (A8)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                total_final = BookletA8.calcular_paginacion(total_con_usuario, tam_firma)
            else:
                # Fallback genérico (asumir A6/A5 Logic base)
                # Si no matchea nada, usar lógica básica de múltiplo de 4
                if total_con_usuario % 4 != 0:
                    total_final = total_con_usuario + (4 - (total_con_usuario % 4))
                else:
                    total_final = total_con_usuario

            # Agregar páginas en blanco de ajuste
            paginas_ajuste = total_final - len(paginas)
            if paginas_ajuste > 0:
                logging.info(f"PASO 5.5: Agregando {paginas_ajuste} páginas de ajuste (Smart Padding)...")
                from PIL import Image
                size = paginas[0].size if paginas else (595, 842)
                
                # Si hay contratapa habilitada, insertar ANTES de la última página (la contratapa)
                if self.tapas_en_libro():
                    config_dict = self.blank_insertion_config.get_config_dict()
                    has_back_cover = config_dict.get("contratapa", {}).get("agregar", False)
                    
                    if has_back_cover and len(paginas) > 0:
                        # Insertar antes de la última página (contratapa)
                        insert_pos = len(paginas) - 1
                        for _ in range(paginas_ajuste):
                            paginas.insert(insert_pos, Image.new("RGB", size, "white"))
                    else:
                        paginas.append(Image.new("RGB", size, "white"))
                        for _ in range(paginas_ajuste - 1):
                            paginas.append(Image.new("RGB", size, "white"))
                else:
                    for _ in range(paginas_ajuste):
                        paginas.append(Image.new("RGB", size, "white"))

            logging.info("PASO 6: Generando booklet...")
            
            dibujar_bordes = self.output_section.border_checkbox.isChecked()
            
            if "Libro (A6)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA5.crear_pdf(
                    self.file_path, output_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, paginas, total_real_pages
                )
            elif "Libro (A5)" in modo:
                candidato = self.booklet_section.get_candidato()
                BookletA4.crear_pdf(
                    self.file_path, output_pdf, candidato,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, paginas, total_real_pages
                )
            elif "Pocket (A7)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA7.crear_pdf(
                    self.file_path, output_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, paginas, total_real_pages
                )
            elif "Mini (A8)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA8.crear_pdf(
                    self.file_path, output_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, paginas, total_real_pages
                )
            
            aviso_tapas = self.guardar_tapas(output_pdf)
            
            if self.output_section.is_split_enabled():
                self.split_anverso_reverso(output_pdf, aviso_tapas)
            else:
                QMessageBox.information(
                    self, "Completado",
                    f"Booklet creado: {os.path.basename(output_pdf)}{aviso_tapas}"
                )
                if self.output_section.should_open_pdf():
                    QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(output_pdf)))
        
        except Exception as e:
            logging.error(f"Error al procesar PDF: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Error al procesar el PDF:\n{e}")
    
    def guardar_tapas(self, output_pdf):
        """
        Guarda el pliego de tapa aparte o suma la hoja del lomo al libro, según lo elegido.
        
        Returns:
            Texto para agregar al aviso final, o "" si no hubo nada que guardar
        """
        config = self.blank_insertion_config.get_config_dict()
        formato = self.booklet_section.get_formato()
        if self.output_section.va_lomo_al_final():
            agregar_hoja_lomo(output_pdf, config, formato)
            return "\nEl lomo está en la última hoja."
        if self.output_section.son_tapas_aparte():
            pliego = os.path.splitext(self.file_path)[0] + "_tapa.pdf"
            hoja = crear_pliego_tapa(config, formato, pliego)
            return (
                f"\nPliego de tapa: {os.path.basename(pliego)}\n"
                f"Imprimilo en hoja {hoja}, horizontal, al 100 % (sin ajustar a la página)."
            )
        return ""
    
    def split_anverso_reverso(self, full_pdf, aviso_extra=""):
        """Divide el PDF en anverso y reverso"""
        try:
            import PyPDF2
        except ImportError:
            QMessageBox.critical(
                self, "Error",
                "PyPDF2 no está instalado. Por favor instálalo para esta función."
            )
            return
        
        with open(full_pdf, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            anverso_writer = PyPDF2.PdfWriter()
            reverso_writer = PyPDF2.PdfWriter()
            num_pages = len(reader.pages)
            
            for i in range(num_pages):
                if i % 2 == 0:
                    anverso_writer.add_page(reader.pages[i])
                else:
                    reverso_writer.add_page(reader.pages[i])
            
            if self.output_section.is_reverse_order_enabled():
                reversed_pages = list(reversed(reverso_writer.pages))
                reverso_writer = PyPDF2.PdfWriter()
                for page in reversed_pages:
                    reverso_writer.add_page(page)
            
            anverso_pdf = os.path.splitext(self.file_path)[0] + "_anverso.pdf"
            reverso_pdf = os.path.splitext(self.file_path)[0] + "_reverso.pdf"
            
            with open(anverso_pdf, "wb") as f_out:
                anverso_writer.write(f_out)
            with open(reverso_pdf, "wb") as f_out:
                reverso_writer.write(f_out)
            
        # Eliminar solo con el archivo ya cerrado: Windows no permite borrar archivos abiertos
        os.remove(full_pdf)
        
        QMessageBox.information(
            self, "Completado",
            f"Booklets creados: {os.path.basename(anverso_pdf)} y {os.path.basename(reverso_pdf)}{aviso_extra}"
        )
    
    # Guardar/Cargar configuración
    def guardar_configuracion(self):
        """Guarda la configuración actual"""
        fname, _ = QFileDialog.getSaveFileName(
            self, "Guardar Configuración", "", "Config JSON (*.json)"
        )
        if not fname:
            return
        
        data = {
            "tipo": self.booklet_section.get_type_index(),
            "patron": self.booklet_section.get_pattern_index(),
            "cut_line": self.output_section.get_cut_preference(),
            "fold_line": self.output_section.is_fold_enabled(),
            "modules_enabled": self.pages_section.is_modules_enabled(),
            "covers_enabled": self.pages_section.is_covers_enabled(),
            "salida_tapas": self.output_section.get_opciones_tapas(),
            "exclusion_enabled": self.pages_section.is_exclusion_enabled(),
            "blank_insertion": self.blank_insertion_config.to_dict(include_files=False),
            "numbering": self.page_numbering_config.to_dict(),
            "pages_exclusion": self.pages_exclusion_config.to_dict()
        }
        
        try:
            ProjectConfig.save_config(fname, data)
            QMessageBox.information(self, "Guardar Config", "Configuración guardada con éxito.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
    
    def abrir_configuracion(self):
        """Abre una configuración guardada"""
        fname, _ = QFileDialog.getOpenFileName(
            self, "Abrir Configuración", "", "Config JSON (*.json)"
        )
        if not fname:
            return
        
        try:
            data = ProjectConfig.load_config(fname)
            
            self.booklet_section.set_type_index(data.get("tipo", 0))
            self.booklet_section.set_pattern_index(data.get("patron", 0))
            self.output_section.set_cut_enabled(data.get("cut_line", True))
            self.output_section.set_fold_enabled(data.get("fold_line", True))
            self.pages_section.set_modules_enabled(data.get("modules_enabled", False))
            self.pages_section.set_covers_enabled(data.get("covers_enabled", False))
            self.output_section.set_opciones_tapas(data.get("salida_tapas", {}))
            self.pages_section.set_exclusion_enabled(data.get("exclusion_enabled", False))
            
            if "blank_insertion" in data:
                self.blank_insertion_config.from_dict(data["blank_insertion"])
            
            if "numbering" in data:
                self.page_numbering_config.from_dict(data["numbering"])
            
            if "pages_exclusion" in data:
                self.pages_exclusion_config.from_dict(data["pages_exclusion"])
            
            self.actualizar_contador_paginas()
            self.update_preview()
            QMessageBox.information(self, "Abrir Config", "Configuración cargada con éxito.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
    
    def show_booklet_help(self):
        """Muestra el diálogo de ayuda de formatos de booklet"""
        dialog = BookletHelpDialog(self)
        dialog.exec()
    
    def mostrar_acerca_de(self):
        """Muestra el diálogo Acerca de"""
        QMessageBox.information(
            self, "Acerca de",
            "Generador de Booklet PDF\nWeb del autor: https://www.aldo.net.ar"
        )

    # Control de vista previa
    def toggle_preview_visibility(self, checked):
        """Muestra u oculta la vista previa"""
        self.preview_section.set_preview_enabled(checked)

    def prepare_pages_for_booklet(self):
        """Prepara las páginas (incluso ajuste) para visualización o generación"""
        pages_for_preview = []
        is_dummy = False
        
        if not self.current_pages_images:
            # Si hay tapas/contratapas con archivos, no generar páginas ficticias
            # Solo mostrar las tapas y sus páginas en blanco
            if self.tapas_en_libro():
                has_cover_files = self.blank_insertion_config.tiene_contenido_propio()
                
                if has_cover_files:
                    # Empezar con lista vacía, las tapas se agregarán en PASO 3
                    pages_for_preview = []
                else:
                    # No hay tapas con archivos, generar páginas ficticias para simulación
                    capacidad = self.preview_section.sheet_viewer.get_manual_page_count()
                    if capacidad <= 0: capacidad = 32
                    pages_for_preview = generate_simulated_pages(capacidad, 595, 842)
                    is_dummy = True
            else:
                # No hay tapas habilitadas, generar páginas ficticias para simulación
                capacidad = self.preview_section.sheet_viewer.get_manual_page_count()
                if capacidad <= 0: capacidad = 32
                pages_for_preview = generate_simulated_pages(capacidad, 595, 842)
                is_dummy = True
        else:
            # Construir el booklet final exactamente como se guardará
            pages_for_preview = self.current_pages_images.copy()
        
        # PASO 1: Aplicar exclusiones
        if not is_dummy and self.pages_section.is_exclusion_enabled():
            excluded_set = set(self.pages_exclusion_config.excluded_pages)
            pages_for_preview = [
                page for i, page in enumerate(pages_for_preview)
                if (i + 1) not in excluded_set
            ]
        
        # PASO 2: Aplicar módulos de inserción
        if self.pages_section.is_modules_enabled():
            modules = self.blank_insertion_config.modules
            if modules:
                pages_for_preview = apply_module_insertions(pages_for_preview, modules)
        
        # PASO 3: Agregar tapa y contratapa
        if self.tapas_en_libro():
            config_dict = self.blank_insertion_config.get_config_dict()
            pages_for_preview = add_cover_pages(
                pages_for_preview,
                config_dict.get("tapa", {}),
                config_dict.get("contratapa", {})
            )
        
        # PASO 4: Agregar páginas de ajuste automático
        # PASO 4: Agregar páginas de ajuste automático
        modo = self.booklet_section.get_type()
        total_con_usuario = len(pages_for_preview)
        
        if "Libro (A6)" in modo:
            tam_firma = self.booklet_section.get_firma_size()
            total_final = BookletA5.calcular_paginacion(total_con_usuario, tam_firma)
        elif "Libro (A5)" in modo:
            candidato = self.booklet_section.get_candidato()
            total_final = BookletA4.calcular_paginacion(total_con_usuario, candidato)
        elif "Pocket (A7)" in modo:
            tam_firma = self.booklet_section.get_firma_size()
            total_final = BookletA7.calcular_paginacion(total_con_usuario, tam_firma)
        elif "Mini (A8)" in modo:
            tam_firma = self.booklet_section.get_firma_size()
            total_final = BookletA8.calcular_paginacion(total_con_usuario, tam_firma)
        else:
            # Fallback (incluyendo legacy "Cortar Hojas A4 a la mitad")
            if total_con_usuario % 4 != 0:
                total_final = total_con_usuario + (4 - (total_con_usuario % 4))
            else:
                total_final = total_con_usuario
        
        # Calcular total de páginas reales antes del ajuste automático
        # Esto es necesario para que la numeración no incluya las páginas de ajuste
        total_real_pages = len(pages_for_preview)
        
        # Agregar páginas en blanco de ajuste
        paginas_ajuste = total_final - len(pages_for_preview)
        if paginas_ajuste > 0:
            size = pages_for_preview[0].size if pages_for_preview else (595, 842)
            
            # Si hay contratapa habilitada, insertar ANTES de la última página (la contratapa)
            # para asegurar que la contratapa siempre sea la última
            if self.tapas_en_libro():
                config_dict = self.blank_insertion_config.get_config_dict()
                has_back_cover = config_dict.get("contratapa", {}).get("agregar", False)
                
                if has_back_cover and len(pages_for_preview) > 0:
                    # Insertar antes de la última página (contratapa)
                    insert_pos = len(pages_for_preview) - 1
                    for _ in range(paginas_ajuste):
                        pages_for_preview.insert(insert_pos, pagina_blanca(size, "relleno"))
                else:
                    # No hay contratapa, agregar al final
                    for _ in range(paginas_ajuste):
                        pages_for_preview.append(pagina_blanca(size, "relleno"))
            else:
                # No hay tapas habilitadas, agregar al final
                for _ in range(paginas_ajuste):
                    pages_for_preview.append(pagina_blanca(size, "relleno"))
                
        return pages_for_preview, total_real_pages

    def on_sheet_preview_requested(self, is_simulated):
        """Genera la vista previa de las hojas (imposición)"""
        final_pages, total_real_pages = self.prepare_pages_for_booklet()
        # if not final_pages: return # Allow empty if just init
            
        if is_simulated:
             num_pages = len(final_pages) if final_pages else 32
             # Default size A4 (common) or source
             w, h = (595, 842)
             if not final_pages:
                 total_real_pages = num_pages
             
             tipos = [pagina.info.get("tipo_pagina") for pagina in final_pages]
             # Tomar el tamaño de una página del libro: la tapa puede tener otra forma
             del_libro = [p for p, tipo in zip(final_pages, tipos) if tipo is None]
             if del_libro:
                 w, h = del_libro[0].size
             
             final_pages = generate_simulated_pages(num_pages, w, h, tipos)
             
        # Generate Temp PDF
        temp_dir = tempfile.gettempdir()
        temp_pdf = os.path.join(temp_dir, f"preview_sheets_{uuid.uuid4()}.pdf")
        
        modo = self.booklet_section.get_type()
        
        # Num config
        if self.tapas_en_libro():
            config_dict = self.blank_insertion_config.get_config_dict()
            omit_first_auto, omit_last_auto = calculate_numbering_range(
                config_dict.get("tapa", {}),
                config_dict.get("contratapa", {})
            )
        else:
            omit_first_auto = 0
            omit_last_auto = 0
            
        omit_first_total = omit_first_auto + self.page_numbering_config.omit_first
        omit_last_total = omit_last_auto + self.page_numbering_config.omit_last
        
        numbering_config_temp = copy.deepcopy(self.page_numbering_config)
        numbering_config_temp.omit_first = omit_first_total
        numbering_config_temp.omit_last = omit_last_total
        
        # Options
        dibujar_bordes = self.output_section.border_checkbox.isChecked()
        dibujar_linea_corte = self.output_section.is_cut_enabled()
        dibujar_linea_doblar = self.output_section.is_fold_enabled()
        
        try:
            logging.info(f"Generando Sheet Preview (Simulated={is_simulated})...")
            if "Libro (A6)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA5.crear_pdf(
                    None, temp_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, final_pages, total_real_pages=total_real_pages,
                    colores_lineas=COLORES_LINEAS
                )
            elif "Libro (A5)" in modo:
                candidato = self.booklet_section.get_candidato()
                BookletA4.crear_pdf(
                     None, temp_pdf, candidato,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, final_pages, total_real_pages=total_real_pages,
                    colores_lineas=COLORES_LINEAS
                )
            elif "Pocket (A7)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA7.crear_pdf(
                     None, temp_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, final_pages, total_real_pages=total_real_pages,
                    colores_lineas=COLORES_LINEAS
                )
            elif "Mini (A8)" in modo:
                tam_firma = self.booklet_section.get_firma_size()
                BookletA8.crear_pdf(
                     None, temp_pdf, tam_firma,
                    dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes,
                    numbering_config_temp, final_pages, total_real_pages=total_real_pages,
                    colores_lineas=COLORES_LINEAS
                )
                
            # Convert to images
            if os.path.exists(temp_pdf):
                sheet_images = pdf_to_images(temp_pdf, dpi=72)
                self.preview_section.load_sheets(sheet_images)
                self.estado_hojas_mostrado = self.estado_hojas()
                self.revisar_vista_hojas()
            else:
                logging.error("Temp PDF not created")
            
        except Exception as e:
            logging.error(f"Error generando preview de hojas: {e}", exc_info=True)
            QMessageBox.warning(self, "Error Preview", str(e))
        finally:
            if os.path.exists(temp_pdf):
                try: os.remove(temp_pdf)
                except: pass

    def estado_hojas(self):
        """Resume todo lo que influye en la vista de impresión, para saber si quedó vieja"""
        visor = self.preview_section.sheet_viewer
        return json.dumps([
            self.file_path, self.adjustment_config,
            visor.is_simulation_active(), visor.get_manual_page_count(),
            self.booklet_section.get_type_index(), self.booklet_section.get_pattern_index(),
            self.output_section.is_cut_enabled(), self.output_section.is_fold_enabled(),
            self.output_section.border_checkbox.isChecked(),
            self.pages_section.is_exclusion_enabled() and self.pages_exclusion_config.excluded_pages,
            self.pages_section.is_modules_enabled() and self.blank_insertion_config.modules,
            self.tapas_en_libro()
            and [self.blank_insertion_config.tapa, self.blank_insertion_config.contratapa],
            self.page_numbering_config.enabled and self.page_numbering_config.to_dict()
        ])
    
    def revisar_vista_hojas(self):
        """Avisa en el botón si la vista de impresión no refleja la configuración actual"""
        self.preview_section.sheet_viewer.set_desactualizada(
            self.estado_hojas() != self.estado_hojas_mostrado
        )

    def on_manual_page_count_changed(self, value):
        """Re-genera la vista previa cuando cambia el contador manual"""
        if not self.current_pages_images:
            self.update_preview()