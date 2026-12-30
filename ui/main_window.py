"""
Ventana principal de la aplicación - ACTUALIZADO con vista previa de booklet final
"""
import os
import json
import copy
from PIL import Image
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QGridLayout, 
    QFileDialog, QMessageBox, QApplication
)
from PySide6.QtGui import QDesktopServices, QAction, QActionGroup, QGuiApplication
from PySide6.QtCore import QUrl, Qt, QSettings, QTimer

from config import PageNumberingConfig, BlankInsertionConfig, ProjectConfig, PagesExclusionConfig
from core.booklet_builder import (
    CALIDADES, OpcionesLibro, SalidaLibro, VistaHojas, guardar_libro, preparar_paginas
)
from core.booklet_a4 import BookletA4
from core.booklet_a5 import BookletA5
from core.booklet_a7 import BookletA7
from core.booklet_a8 import BookletA8
from core.cover_sheet import ancho_lomo_activo, opciones_de_hoja
from core.pdf_loader import PaginaPdf
from core.pdf_utils import crear_cara
from ui.background import Trabajos
from ui.page_source import ColaVisible, FuentePaginas
from ui.dialogs import PageNumberingDialog, BlankInsertionDialog, PagesExclusionDialog, BookletHelpDialog
from ui.widgets.image_adjust_panel import SIN_AJUSTES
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
        self.fuente = None  # FuentePaginas del PDF abierto
        
        # Configuración de ajustes (Rotación, Scale, Flip)
        self.adjustment_config = dict(SIN_AJUSTES)
        self.total_paginas_final = 0
        self.tapas_recordadas = {}
        self.trabajos = Trabajos(self)
        self.calidad = QSettings("aldo.net.ar", "PDF Booklet").value("calidad_vista", "normal")
        if self.calidad not in CALIDADES:
            self.calidad = "normal"
        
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
        panel = self.preview_section.trabajos
        self.trabajos.empezo.connect(panel.empezar)
        self.trabajos.avanzo.connect(panel.avanzar)
        self.trabajos.termino.connect(panel.terminar)
        panel.cancelar.connect(self.trabajos.cancelar)
        self.trabajos.fallo.connect(self.on_trabajo_fallido)
        self.preview_section.set_calidad(self.calidad)
        self.preview_section.calidad_changed.connect(self.on_calidad_changed)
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
        self.adjustment_config = dict(SIN_AJUSTES)
        
        # Nada se convierte todavía: cada vista pide lo que muestra
        if self.fuente:
            self.fuente.cerrar()
            self.fuente.deleteLater()
        self.fuente = FuentePaginas(
            self.trabajos, file_path, total_pages, CALIDADES[self.calidad].dpi_paginas,
            self.adjustment_config, self
        )
        visor = self.preview_section.viewer
        visor.fuente = self.fuente
        self.fuente.llego.connect(visor.pagina_llego)
        self.preview_section.sheet_viewer.set_file_status(True, total_pages)
        self.update_preview()
    
    def on_calidad_changed(self, calidad):
        """Cambia la calidad de las vistas. Lo anterior se ve hasta que llega lo nuevo"""
        self.calidad = calidad
        QSettings("aldo.net.ar", "PDF Booklet").setValue("calidad_vista", calidad)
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
            self.adjustment_config = {**SIN_AJUSTES, **dlg.get_config()}
            self.apply_current_adjustments()
    
    def apply_current_adjustments(self):
        """Aplica los ajustes a las vistas previas"""
        self.fuente.set_ajuste(self.adjustment_config)
        self.preview_section.viewer.update_display()
        self.revisar_vista_hojas()
    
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
        
        self.mostrar_paginas()
    
    def mostrar_paginas(self):
        """Muestra el libro en la vista previa"""
        # Sin PDF, mostrar solo las tapas, si tienen contenido
        if not self.fuente and not (
            self.tapas_en_libro() and self.blank_insertion_config.tiene_contenido_propio()
        ):
            self.preview_section.load_pages([], [])
            return
        
        excluidas = self.pages_exclusion_config.excluded_pages if self.fuente else []
        self.preview_section.load_pages(self.prepare_pages_for_booklet()[0], excluidas)
    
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
            self.fuente.miniaturas if self.fuente else None,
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
            paginas=self.total_paginas_final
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
        self.total_paginas_final = total_final
        
        self.pages_section.update_counters(paginas_automaticas, paginas_usuario, total_final)
    
    # Procesamiento de PDF
    def opciones_libro(self):
        """Copia todo lo elegido que influye en el libro, para usarlo en segundo plano"""
        formato = self.booklet_section.get_formato()
        exclusion, modulos = self.pages_section.is_exclusion_enabled(), self.pages_section.is_modules_enabled()
        return OpcionesLibro(
            formato=formato,
            firma=(
                self.booklet_section.get_candidato() if formato == "A5"
                else self.booklet_section.get_firma_size()
            ),
            excluidas=list(self.pages_exclusion_config.excluded_pages) if exclusion else [],
            modulos=copy.deepcopy(self.blank_insertion_config.modules) if modulos else [],
            tapas=copy.deepcopy(self.blank_insertion_config.get_config_dict()) if self.tapas_en_libro() else None,
            numeracion=copy.deepcopy(self.page_numbering_config),
            linea_corte=self.output_section.is_cut_enabled(),
            linea_doblez=self.output_section.is_fold_enabled(),
            bordes=self.output_section.border_checkbox.isChecked()
        )
    
    def procesar_pdf(self):
        """Genera el libro en segundo plano. Los cambios posteriores no lo afectan"""
        if not self.file_path:
            QMessageBox.information(self, "Información", "Primero selecciona un archivo PDF.")
            return
        
        salida = self.output_section
        abrir = salida.should_open_pdf()
        argumentos = (
            self.file_path, dict(self.adjustment_config), self.opciones_libro(),
            copy.deepcopy(self.blank_insertion_config.get_config_dict()),
            SalidaLibro(
                pliego=salida.son_tapas_aparte(), lomo_al_final=salida.va_lomo_al_final(),
                separar=salida.is_split_enabled(), reverso_al_reves=salida.is_reverse_order_enabled()
            )
        )
        
        def terminar(resultado):
            salida.set_generando(False)
            mensaje, libro = resultado
            QMessageBox.information(self, "Completado", mensaje)
            if libro and abrir:
                QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(libro)))
        
        def fallar(error):
            salida.set_generando(False)
            QMessageBox.critical(self, "Error", f"Error al procesar el PDF:\n{error}")
        
        salida.set_generando(True)
        self.trabajos.empezar(
            "generar", "Generando el libro", lambda hilo: guardar_libro(*argumentos, hilo.informar),
            terminar, fallar, al_cancelar=lambda: salida.set_generando(False)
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

    def paginas_base(self):
        """Páginas del libro original; sin PDF, páginas vacías o ninguna si solo hay tapas"""
        if self.fuente:
            return [PaginaPdf(i, (420, 594)) for i in range(1, self.fuente.total + 1)]
        if self.tapas_en_libro() and self.blank_insertion_config.tiene_contenido_propio():
            return []
        cantidad = self.preview_section.sheet_viewer.get_manual_page_count()
        return [Image.new("RGB", (420, 594), "white") for _ in range(cantidad)]
    
    def prepare_pages_for_booklet(self):
        """Arma el libro completo para las vistas. Retorna (páginas, cantidad sin el relleno)"""
        return preparar_paginas(self.paginas_base(), self.opciones_libro(), self.crear_cara_recordada)
    
    def crear_cara_recordada(self, config, cara, size):
        """Genera una tapa, o reusa la anterior si no cambió nada"""
        archivos = [config.get("archivo"), (config.get("plantilla") or {}).get("imagen")]
        clave = json.dumps([
            config, size, [os.path.getmtime(a) if a and os.path.exists(a) else None for a in archivos]
        ])
        if self.tapas_recordadas.get(cara, (None,))[0] != clave:
            self.tapas_recordadas[cara] = (clave, crear_cara(config, cara, size))
        return self.tapas_recordadas[cara][1]
    
    def on_sheet_preview_requested(self, is_simulated):
        """Prepara la vista de impresión con lo elegido ahora; cada hoja se arma al quedar a la vista"""
        vista = VistaHojas(
            self.file_path, dict(self.adjustment_config), self.paginas_base(), self.opciones_libro(),
            is_simulated, CALIDADES[self.calidad]
        )
        hojas = ColaVisible(
            self.trabajos, "hojas", "Armando las hojas",
            lambda indices: {i: vista.crear(i) for i in indices}, por_tanda=2, parent=self
        )
        self.preview_section.sheet_viewer.mostrar_hojas(hojas, vista.cantidad, vista.apaisada)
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
        if not self.fuente:
            self.update_preview()