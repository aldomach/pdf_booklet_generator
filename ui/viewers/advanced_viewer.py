"""
Visor avanzado de páginas con formato libro abierto. El modo lectura (reading_viewer.py) es
este mismo visor con otra forma de dibujar el libro.
Muestra el booklet final con tapa y contratapa siempre
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, 
    QScrollArea, QMenu, QLineEdit
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen
from PIL import Image
from core.pdf_loader import PaginaPdf, es_del_libro
from core.simulation_utils import pagina_cargando
from ui.widgets.custom_widgets import ResetSlider, pil_a_pixmap


class FlipPage(QLabel):
    """Widget de página con contorno"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._original_pixmap = None
        self._is_blank = True
        self._zoom_level = 1.0  # Default zoom level (100%)
    
    def set_page_image(self, pil_image, is_blank=False):
        """Establece la imagen de la página"""
        self._is_blank = is_blank
        
        if pil_image:
            self.show()  # Asegurar que el widget esté visible
            pixmap = pil_a_pixmap(pil_image)
            self._original_pixmap = pixmap
            self._update_display()
            # Actualizar estilo (sin bordes en el widget, se dibujan en el pixmap)
            self.setStyleSheet("border: none; background-color: transparent;")
        else:
            # Si no hay imagen, ocultar el widget completamente para mostrar el fondo
            self.hide()
            self.clear()
            self._original_pixmap = None

    def set_zoom(self, zoom_level):
        """Establece el nivel de zoom"""
        self._zoom_level = zoom_level
        self._update_display()
    
    def set_base_height(self, height):
        """Establece la altura base para las páginas"""
        self._base_height = height
        self._update_display()
    
    def _update_display(self):
        """Actualiza la visualización, con sus bordes"""
        if not self._original_pixmap and not self._is_blank:
            return
            
        final_pixmap = None
        
        # Base height para páginas (altura de referencia al 100% zoom)
        # Usar base_height configurado externamente, o 400 por defecto
        base_height = getattr(self, '_base_height', 400)
        target_height = int(base_height * self._zoom_level)
        
        if self._original_pixmap:
            # Escalar según zoom, manteniendo aspecto
            scaled = self._original_pixmap.scaledToHeight(
                target_height,
                Qt.TransformationMode.SmoothTransformation
            )
            final_pixmap = scaled
        else:
            # Caso "Blank" sin imagen (pero queremos mostrar el recuadro vacío)
            # Aspecto A4 210/297 ~ 0.707
            target_w = int(target_height * 0.707)
            
            final_pixmap = QPixmap(target_w, target_height)
            final_pixmap.fill(Qt.GlobalColor.transparent)
            
            # Dibujar fondo dummy
            painter = QPainter(final_pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(final_pixmap.rect(), QColor("#e8e8e8"))
            painter.end()

        # Dibujar Borde y Fondo sobre el pixmap final
        result_pixmap = final_pixmap.copy()
        
        painter = QPainter(result_pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Si es página real (blanca con contenido) o dummy
        if self._is_blank:
            pen = QPen(QColor("#999999"))
            pen.setStyle(Qt.PenStyle.DashLine)
            pen.setWidth(2)
        else:
            pen = QPen(QColor("#333333"))
            pen.setStyle(Qt.PenStyle.SolidLine)
            pen.setWidth(2)
            
        # Dibujar borde EXTERIOR (rect - pen_width/2)
        r = result_pixmap.rect()
        # Ajustar para que el borde no se corte
        r.adjust(1, 1, -1, -1)
        
        painter.setPen(pen)
        painter.drawRect(r)
        painter.end()

        self.setPixmap(result_pixmap)


class AdvancedViewer(QWidget):
    """Visor avanzado con formato libro abierto - Muestra booklet final"""
    
    page_exclusion_requested = Signal(int)  # page_number
    reemplazo_pedido = Signal(int)  # página del PDF que se cambia por una en blanco
    lectura_pedida = Signal()
    insercion_pedida = Signal(int, str, bool)  # página del PDF, "antes" o "despues", de un archivo
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages = []
        self.fuente = None  # FuentePaginas del PDF abierto
        self.numeros_visibles = set()
        self.excluded_pages = set()
        self.current_spread = 0
        self.total_spreads = 0
        self.zoom_level = 1.0  # Default 100%
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz"""
        layout = QVBoxLayout()
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        
        # ============================================================
        # BARRA DE HERRAMIENTAS - DIMENSIONES FIJAS
        # ============================================================
        toolbar_frame = QFrame()
        toolbar_frame.setFixedHeight(45)  # Altura fija para evitar reorganización
        toolbar_frame.setStyleSheet("background-color: palette(window); border: 1px solid palette(mid);")
        
        toolbar_layout = QHBoxLayout(toolbar_frame)
        toolbar_layout.setSpacing(8)
        toolbar_layout.setContentsMargins(5, 5, 5, 5)
        
      # ============================================================
        # CONTROLES DE ZOOM - HORIZONTAL
        # ============================================================
        zoom_frame = QFrame()
        zoom_frame.setFixedSize(160, 30)  # ✅ CAMBIO: Invertir dimensiones (ancho x alto)
        zoom_frame.setStyleSheet("background-color: palette(base); border: 1px solid palette(mid); border-radius: 3px;")

        zoom_container = QHBoxLayout(zoom_frame)  # ✅ CAMBIO: QVBoxLayout → QHBoxLayout
        zoom_container.setSpacing(5)  # ✅ CAMBIO: Más espacio horizontal
        zoom_container.setContentsMargins(5, 3, 5, 3)

        zoom_label = QLabel("Zoom")
        zoom_label.setStyleSheet("font-size: 8pt; font-weight: bold; border: none;")
        zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        zoom_label.setFixedWidth(35)  # ✅ CAMBIO: Ancho fijo en lugar de alto
        zoom_container.addWidget(zoom_label)

        self.slider_zoom = ResetSlider(Qt.Orientation.Horizontal, default_value=100)  # ✅ CAMBIO: Vertical → Horizontal
        self.slider_zoom.setRange(30, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedSize(50, 18)  # ✅ CAMBIO: Invertir dimensiones (ancho x alto)
        self.slider_zoom.valueChanged.connect(self.on_zoom_changed)
        zoom_container.addWidget(self.slider_zoom, 0, Qt.AlignmentFlag.AlignCenter)

        self.lbl_zoom_val = QLabel("100%")
        self.lbl_zoom_val.setStyleSheet("font-size: 7pt; border: none;")
        self.lbl_zoom_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_zoom_val.setFixedWidth(30)  # ✅ CAMBIO: Ancho fijo en lugar de alto
        zoom_container.addWidget(self.lbl_zoom_val)

        toolbar_layout.addWidget(zoom_frame)
        

        
        # ============================================================
        # CONTROLES DE NAVEGACIÓN - TAMAÑOS FIJOS
        # ============================================================
        nav_container = QHBoxLayout()
        nav_container.setSpacing(5)
        
        self.btn_first = QPushButton("|◀")
        self.btn_first.clicked.connect(self.go_first)
        self.btn_first.setToolTip("Primera página")
        self.btn_first.setFixedSize(30, 25)
        self.btn_first.setStyleSheet("font-size: 9pt; padding: 2px;")
        nav_container.addWidget(self.btn_first)
        
        self.btn_prev = QPushButton("◀")
        self.btn_prev.clicked.connect(self.go_previous)
        self.btn_prev.setFixedSize(30, 25)
        self.btn_prev.setStyleSheet("font-size: 9pt; padding: 2px;")
        nav_container.addWidget(self.btn_prev)
        
        self.btn_next = QPushButton("▶")
        self.btn_next.clicked.connect(self.go_next)
        self.btn_next.setFixedSize(30, 25)
        self.btn_next.setStyleSheet("font-size: 9pt; padding: 2px;")
        nav_container.addWidget(self.btn_next)
        
        self.btn_last = QPushButton("▶|")
        self.btn_last.clicked.connect(self.go_last)
        self.btn_last.setToolTip("Última página")
        self.btn_last.setFixedSize(35, 25)
        self.btn_last.setStyleSheet("font-size: 9pt; padding: 2px;")
        nav_container.addWidget(self.btn_last)
        
        toolbar_layout.addLayout(nav_container)

        
        # ============================================================
        # INFORMACIÓN DEL SPREAD
        # ============================================================
        self.info_label = QLabel("Página 0 de 0")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_label.setStyleSheet("font-weight: bold; font-size: 10pt;")
        self.info_label.setFixedHeight(25)
        toolbar_layout.addWidget(self.info_label)
        
        self.campo_ir = QLineEdit()
        self.campo_ir.setPlaceholderText("Ir a...")
        self.campo_ir.setToolTip("Número de página del libro (no del PDF) y Enter")
        self.campo_ir.setFixedSize(60, 25)
        self.campo_ir.setStyleSheet("font-size: 9pt;")
        self.campo_ir.returnPressed.connect(self.on_ir_a)
        toolbar_layout.addWidget(self.campo_ir)
        
        toolbar_layout.addStretch(1)
        
        self.btn_leer = QPushButton("Modo lectura")
        self.btn_leer.setToolTip("Hojear el libro en una ventana grande o en pantalla completa (F11)")
        self.btn_leer.setStyleSheet("font-size: 9pt; padding: 3px 8px;")
        self.btn_leer.clicked.connect(self.lectura_pedida.emit)
        toolbar_layout.addWidget(self.btn_leer)
        
        # Editar el libro en el lugar que se está mirando
        self.btn_editar = QPushButton("Editar acá")
        self.btn_editar.setStyleSheet("font-size: 9pt; padding: 3px 20px 3px 8px;")
        self.menu_editar = QMenu(self)
        self.accion_deshacer = None  # La pone la ventana principal
        self.menu_editar.aboutToShow.connect(self.armar_menu_editar)
        self.btn_editar.setMenu(self.menu_editar)
        toolbar_layout.addWidget(self.btn_editar)
        
        self.toolbar_frame, self.toolbar_layout = toolbar_frame, toolbar_layout
        layout.addWidget(toolbar_frame)
        
        # Páginas a la vista
        self.current_left_page_num = None
        self.current_right_page_num = None
        
        layout.addWidget(self.crear_area_libro(), 1)  # El libro ocupa todo el espacio disponible
        self.setLayout(layout)
    
    # Cómo se dibuja el libro: lo que cambia en el modo lectura
    def crear_area_libro(self):
        """Crea el lugar donde se ven las dos páginas"""
        # ============================================================
        # ÁREA DE SCROLL PARA EL LIBRO
        # ============================================================
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("background-color: #e0e0e0; border: none;")
        
        # Contenedor del libro dentro del scroll
        book_widget = QWidget()
        book_widget.setStyleSheet("background-color: #e0e0e0;")
        book_layout = QHBoxLayout(book_widget)
        book_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        book_layout.setSpacing(4)
        book_layout.setContentsMargins(10, 10, 10, 10)
        
        # Página izquierda
        self.left_page = FlipPage()
        self.left_page.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        book_layout.addWidget(self.left_page)
        
        # Separador central (lomo del libro)
        spine = QFrame()
        spine.setFrameShape(QFrame.Shape.VLine)
        spine.setStyleSheet("background-color: #333; border: none;")
        spine.setFixedWidth(4)
        book_layout.addWidget(spine)
        
        # Página derecha
        self.right_page = FlipPage()
        self.right_page.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        book_layout.addWidget(self.right_page)
        
        scroll_area.setWidget(book_widget)
        
        self.scroll_area = scroll_area
        return scroll_area
    
    def aplicar_zoom(self):
        self.left_page.set_zoom(self.zoom_level)
        self.right_page.set_zoom(self.zoom_level)
    
    def poner_imagenes(self, izquierda, derecha, falta_izquierda, falta_derecha):
        """Muestra dos páginas (None si de ese lado no hay)"""
        self.left_page.set_page_image(izquierda, is_blank=falta_izquierda)
        self.right_page.set_page_image(derecha, is_blank=falta_derecha)
        # Otra vez cuando Qt terminó de acomodar todo, para que se dibuje bien
        QTimer.singleShot(0, self.left_page._update_display)
        QTimer.singleShot(0, self.right_page._update_display)
    
    def animar(self, adelante):
        """Avisa que se va a dar vuelta una hoja; después llega poner_imagenes con las nuevas"""
    
    def on_zoom_changed(self, value):
        """Maneja cambios en el zoom"""
        self.zoom_level = value / 100.0
        self.lbl_zoom_val.setText(f"{value}%")
        self.aplicar_zoom()
    
    def load_pages(self, pages, excluded_pages=None):
        """
        Carga las páginas en el visor mostrando el booklet final
        
        Args:
            pages: TODAS las páginas del booklet final: imágenes PIL, o PaginaPdf
            excluded_pages: Set de números de página excluidos (opcional, para compatibilidad)
        """
        self.pages = pages
        self._adjust_page_heights()
        self.excluded_pages = set(excluded_pages) if excluded_pages else set()
        
        if not pages:
            self.total_spreads = 0
            self.current_spread = 0
            self.update_display()
            return
        
        # Calcular spreads totales
        total_pages = len(pages)
        
        if total_pages == 1:
            # Solo tapa
            self.total_spreads = 1
        elif total_pages == 2:
            # Tapa y contratapa
            self.total_spreads = 2
        else:
            # Tapa + spreads interiores + contratapa
            interior_pages = total_pages - 2
            interior_spreads = (interior_pages + 1) // 2
            self.total_spreads = 1 + interior_spreads + 1
        
        # Quedarse en el lugar que se estaba mirando
        self.current_spread = min(self.current_spread, self.total_spreads - 1)
        
        # Ajustar altura de páginas según espacio disponible
        self._adjust_page_heights()
        
        self.aplicar_zoom()
        self.update_display()
    
    def update_display(self):
        """Actualiza la visualización del spread actual"""
        if not self.pages:
            self.poner_imagenes(None, None, True, True)
            self.info_label.setText("Sin páginas")
            self.current_left_page_num = None
            self.current_right_page_num = None
            self.update_buttons()
            return
        
        total_pages = len(self.pages)
        spread_idx = self.current_spread
        
        left_img = None
        right_img = None
        is_left_blank = False
        is_right_blank = False
        self.current_left_page_num = None
        self.current_right_page_num = None
        
        # SPREAD 0: TAPA
        if spread_idx == 0:
            left_img = None  # No mostrar página, dejar fondo visible
            right_img = self.pages[0]
            is_left_blank = True
            is_right_blank = False
            self.current_right_page_num = 1
        
        # SPREADS INTERIORES
        elif spread_idx < self.total_spreads - 1:
            interior_spread_idx = spread_idx - 1
            left_page_idx = 1 + interior_spread_idx * 2
            right_page_idx = left_page_idx + 1
            
            if left_page_idx < total_pages - 1:
                left_img = self.pages[left_page_idx]
                is_left_blank = False
                self.current_left_page_num = left_page_idx + 1
            else:
                left_img = self._create_blank_page()
                is_left_blank = True
            
            if right_page_idx < total_pages - 1:
                right_img = self.pages[right_page_idx]
                is_right_blank = False
                self.current_right_page_num = right_page_idx + 1
            else:
                right_img = self._create_blank_page()
                is_right_blank = True
        
        # SPREAD FINAL: CONTRATAPA
        else:
            left_img = self.pages[-1]
            right_img = None  # No mostrar página, dejar fondo visible
            is_left_blank = False
            is_right_blank = True
            self.current_left_page_num = total_pages
        
        # Aplicar imágenes
        self.poner_imagenes(self._conseguir(left_img), self._conseguir(right_img), is_left_blank, is_right_blank)
        self.numeros_visibles = {p.numero for p in (left_img, right_img) if isinstance(p, PaginaPdf)}
        if self.fuente:
            # Tener listas las que siguen y las anteriores
            desde = max(0, spread_idx * 2 - 3)
            self.fuente.adelantar(
                p.numero for p in self.pages[desde:desde + 8] if isinstance(p, PaginaPdf)
            )
        
        self.info_label.setText(self._describir_paginas())
        self.update_buttons()
    
    def armar_menu_editar(self):
        """Ofrece insertar entre las páginas que se ven, o excluir una de ellas"""
        self.menu_editar.clear()
        if self.accion_deshacer:
            self.menu_editar.addAction(self.accion_deshacer)
            self.menu_editar.addSeparator()
        paginas = {
            lado: self.pages[numero - 1].numero
            for lado, numero in (("despues", self.current_left_page_num), ("antes", self.current_right_page_num))
            if numero and isinstance(self.pages[numero - 1], PaginaPdf) and es_del_libro(self.pages[numero - 1].numero)
        }
        if not paginas:
            self.menu_editar.addAction("Acá no hay páginas del PDF").setEnabled(False)
            return
        # El lugar se indica respecto de una página del PDF: la izquierda, o si no la derecha
        lado, pagina = next(iter(paginas.items()))
        for texto, con_archivo in (
            ("Insertar una página en blanco", False), ("Insertar páginas de un archivo...", True)
        ):
            self.menu_editar.addAction(texto).triggered.connect(
                lambda _, c=con_archivo: self.insercion_pedida.emit(pagina, lado, c)
            )
        self.menu_editar.addSeparator()
        for pagina_pdf in paginas.values():
            self.menu_editar.addAction(f"Excluir la página {pagina_pdf} del PDF").triggered.connect(
                lambda _, p=pagina_pdf: self.page_exclusion_requested.emit(p)
            )
        self.menu_editar.addSeparator()
        for pagina_pdf in paginas.values():
            self.menu_editar.addAction(f"Reemplazar la página {pagina_pdf} por una en blanco").triggered.connect(
                lambda _, p=pagina_pdf: self.reemplazo_pedido.emit(p)
            )
    
    def _describir_paginas(self):
        """Texto con las páginas a la vista, por ejemplo "Pág. 4-5 de 20" o "Tapa" """
        textos = []
        for numero in (self.current_left_page_num, self.current_right_page_num):
            if numero:
                tipo = self.pages[numero - 1].info.get("tipo_pagina")
                textos.append({"tapa": "Tapa", "contratapa": "Contratapa"}.get(tipo, str(numero)))
        if any(t.isdigit() for t in textos):
            return f"Pág. {'-'.join(textos)} de {len(self.pages)}"
        return " - ".join(textos)
    
    def _conseguir(self, pagina):
        """Imagen de una página; si es del PDF y no está lista, una provisoria"""
        if isinstance(pagina, PaginaPdf):
            return self.fuente.imagen(pagina.numero) or pagina_cargando(self.fuente.proporcion)
        return pagina
    
    def pagina_llego(self, numero):
        """Redibuja si llegó una de las páginas que se están viendo"""
        if numero in self.numeros_visibles:
            self.update_display()
    
    def update_buttons(self):
        """Actualiza el estado de los botones de navegación"""
        self.btn_leer.setEnabled(bool(self.pages))
        self.campo_ir.setEnabled(bool(self.pages))
        self.btn_first.setEnabled(self.current_spread > 0)
        self.btn_prev.setEnabled(self.current_spread > 0)
        self.btn_next.setEnabled(self.current_spread < self.total_spreads - 1)
        self.btn_last.setEnabled(self.current_spread < self.total_spreads - 1)
    
    def _create_blank_page(self):
        """Crea una página en blanco"""
        return Image.new('RGB', (595, 842), 'white')
    
    def go_previous(self):
        self.ir_a_abertura(self.current_spread - 1)
    
    def go_next(self):
        self.ir_a_abertura(self.current_spread + 1)
    
    def go_first(self):
        """Va a la tapa"""
        self.ir_a_abertura(0)
    
    def go_last(self):
        """Va a la contratapa"""
        self.ir_a_abertura(self.total_spreads - 1)
    
    def ir_a_abertura(self, nueva):
        """Abre el libro en otro lugar: 0 es la tapa, 1 las páginas 2 y 3, etc."""
        if 0 <= nueva < self.total_spreads and nueva != self.current_spread:
            self.animar(nueva > self.current_spread)
            self.current_spread = nueva
            self.update_display()
    
    def ir_a_pagina(self, numero):
        """Abre el libro en una página, contada en el libro armado; si no existe, en la más cercana"""
        ultima = numero >= len(self.pages)
        self.ir_a_abertura(self.total_spreads - 1 if ultima else max(1, numero) // 2)
    
    def on_ir_a(self):
        texto = self.campo_ir.text().strip()
        if texto.isdigit():
            self.ir_a_pagina(int(texto))
        self.campo_ir.clear()
    
    def update_excluded_pages(self, excluded_pages):
        """Actualiza las páginas excluidas desde fuente externa"""
        self.excluded_pages = set(excluded_pages)
    
    def resizeEvent(self, event):
        """Maneja el redimensionamiento de la ventana"""
        super().resizeEvent(event)
        self._adjust_page_heights()
    
    def _adjust_page_heights(self):
        """Ajusta la altura de las páginas según el espacio disponible"""
        # Calcular altura disponible
        total_height = self.height()
        toolbar_height = self.toolbar_frame.height()
        
        # Espacio disponible para las páginas (restando toolbar y márgenes)
        available_height = total_height - toolbar_height - 40  # 40px para márgenes
        
        # Asegurar un mínimo razonable
        if available_height < 200:
            available_height = 200
        
        # Las apaisadas ocupan mucho ancho: que entren las dos sin desplazarse
        if self.pages and self.pages[0].size[0] > self.pages[0].size[1]:
            ancho, alto = self.pages[0].size
            available_height = min(available_height, max(100, int((self.width() - 80) / 2 * alto / ancho)))
        
        # Establecer la altura base en ambas páginas
        self.left_page.set_base_height(available_height)
        self.right_page.set_base_height(available_height)