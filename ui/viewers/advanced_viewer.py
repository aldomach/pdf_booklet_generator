"""
Visor de páginas con formato libro abierto. El dibujo está en book_canvas.py
Muestra el booklet final con tapa y contratapa siempre
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, 
    QScrollArea, QMenu, QLineEdit, QBoxLayout
)
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QActionGroup, QColor, QFont, QFontMetricsF, QPainter
from PIL import Image
from config.page_numbering import CON_NUMERO, ESTADOS_NUMERO, OCULTO, SIN_CONTAR
from core.pdf_loader import PaginaPdf, es_del_libro
from core.pdf_utils import compute_position, numero_en_libro
from core.simulation_utils import pagina_cargando
from ui.widgets.custom_widgets import ResetSlider, pil_a_pixmap
from .book_canvas import ANGULOS, ANGULOS_ATRAS, MESA, LienzoLibro


def fuente_de_pdf(nombre):
    """La letra de pantalla que corresponde a una de las de un PDF, como "Times-Bold" """
    familia, _, estilo = nombre.partition("-")
    fuente = QFont({"Helvetica": "Arial", "Times": "Times New Roman", "Courier": "Courier New"}.get(familia, familia))
    fuente.setBold("Bold" in estilo)
    fuente.setItalic("Oblique" in estilo or "Italic" in estilo)
    return fuente


class AdvancedViewer(QWidget):
    """Visor avanzado con formato libro abierto - Muestra booklet final"""
    
    page_exclusion_requested = Signal(int)  # page_number
    reemplazo_pedido = Signal(int)  # página del PDF que se cambia por una en blanco
    lectura_pedida = Signal()
    numero_pedido = Signal(object, str)  # {"pagina"} del PDF o {"modulo"} insertado, y uno de ESTADOS_NUMERO
    insercion_pedida = Signal(object, bool, int)  # lugar (ver lugar_entre), de un archivo, cuántas si son blancas
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages = []
        self.fuente = None  # FuentePaginas del PDF abierto
        self.numeros_visibles = set()
        self.excluded_pages = set()
        self.current_spread = 0
        self.total_spreads = 0
        self.zoom_level = 1.0  # Default 100%
        self.numeracion, self.reales, self.alto_pagina = None, 0, 842
        self.tapas = None
        self.medidas, self.grosor_hojas = (148.5, 210), 0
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
        
        # Dos mitades: al lado, o una debajo de la otra (ver set_angosta)
        self.barra = QBoxLayout(QBoxLayout.Direction.LeftToRight, toolbar_frame)
        self.barra.setSpacing(5)
        self.barra.setContentsMargins(5, 5, 5, 5)
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setSpacing(8)
        self.barra.addLayout(toolbar_layout)
        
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
        self.slider_zoom.setRange(30, 300)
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
        self.info_label.setStyleSheet("font-size: 9pt; border: none; padding: 0 4px;")
        self.info_label.setFixedHeight(25)
        toolbar_layout.addWidget(self.info_label)
        
        self.campo_ir = QLineEdit()
        self.campo_ir.setPlaceholderText("Ir a...")
        self.campo_ir.setToolTip("Número de página del libro (no del PDF) y Enter")
        self.campo_ir.setFixedSize(60, 25)
        self.campo_ir.setStyleSheet("font-size: 9pt;")
        self.campo_ir.returnPressed.connect(self.on_ir_a)
        toolbar_layout.addWidget(self.campo_ir)
        toolbar_layout.addStretch()
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setSpacing(8)
        self.barra.addLayout(toolbar_layout, 1)
        
        toolbar_layout.addStretch(1)
        
        self.btn_afuera = QPushButton("Por fuera")
        self.btn_afuera.setCheckable(True)
        self.btn_afuera.setToolTip("Ver contratapa, lomo y tapa desplegados, como envuelven al libro")
        self.btn_afuera.setStyleSheet(
            "QPushButton { font-size: 9pt; padding: 3px 8px; }"
            "QPushButton:checked { background-color: palette(highlight); color: palette(highlighted-text); }"
        )
        self.btn_afuera.clicked.connect(lambda: self.ver_cerrado(self.btn_afuera))
        self.btn_afuera.hide()
        toolbar_layout.addWidget(self.btn_afuera)
        self.btn_3d = QPushButton("3D")
        self.btn_3d.setCheckable(True)
        self.btn_3d.setToolTip("Ver el libro terminado, con sus medidas reales. Se gira arrastrándolo.\n"
            "También se entra con un clic al lado de la tapa o de la contratapa")
        self.btn_3d.setStyleSheet(self.btn_afuera.styleSheet())
        self.btn_3d.clicked.connect(self.ver_en_3d)
        toolbar_layout.addWidget(self.btn_3d)
        
        self.btn_leer = QPushButton("Modo lectura")
        self.btn_leer.setToolTip("Hojear el libro en una ventana grande o en pantalla completa (F11)")
        self.btn_leer.setStyleSheet("font-size: 9pt; padding: 3px 8px;")
        self.btn_leer.clicked.connect(self.lectura_pedida.emit)
        toolbar_layout.addWidget(self.btn_leer)
        
        # Editar el libro en el lugar que se está mirando
        self.btn_editar = QPushButton("Editar acá")
        self.btn_editar.setStyleSheet("font-size: 9pt; padding: 3px 20px 3px 8px;")
        self.menu_editar, self.submenus = QMenu(self), []
        self.menu_pagina = QMenu(self)  # El del clic derecho, solo con lo de esa página
        self.accion_deshacer = None  # La pone la ventana principal
        self.menu_editar.aboutToShow.connect(self.armar_menu_editar)
        self.btn_editar.setMenu(self.menu_editar)
        toolbar_layout.addWidget(self.btn_editar)
        
        self.toolbar_frame = toolbar_frame
        layout.addWidget(toolbar_frame)
        
        # Páginas a la vista
        self.current_left_page_num = None
        self.current_right_page_num = None
        
        layout.addWidget(self.crear_area_libro(), 1)  # El libro ocupa todo el espacio disponible
        # Que las flechas del teclado pasen las hojas, y no muevan el zoom ni recorran los botones
        for control in (*toolbar_frame.findChildren(QPushButton), self.slider_zoom):
            control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setLayout(layout)
    
    def set_angosta(self, angosta):
        """Pone los botones en dos renglones, para que entren en una columna"""
        self.barra.setDirection(QBoxLayout.Direction.TopToBottom if angosta else QBoxLayout.Direction.LeftToRight)
        self.toolbar_frame.setFixedHeight(80 if angosta else 45)
    
    def crear_area_libro(self):
        """Crea el lugar donde se ven las dos páginas"""
        self.lienzo = LienzoLibro()
        self.lienzo.pedida.connect(self.on_hoja_pedida)
        self.lienzo.menu_pedido.connect(self.on_menu_pedido)
        self.lienzo.mesa_apretada.connect(lambda: self.ver_en_3d(True))
        self.lienzo.clic_en_3d.connect(self.on_clic_en_3d)
        self.lienzo.extremo_pedido.connect(lambda sentido: self.go_last() if sentido > 0 else self.go_first())
        self.lienzo.zoom_pedido.connect(lambda cambio: self.slider_zoom.setValue(self.slider_zoom.value() + cambio))
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(f"QScrollArea {{ background-color: {MESA}; border: none; }}")
        self.scroll_area.setWidget(self.lienzo)
        return self.scroll_area
    
    def on_hoja_pedida(self, sentido):
        """Con el mouse o el teclado. Desde las tapas por fuera, primero vuelve al libro"""
        if not self.cerrar_afuera():
            (self.go_next if sentido > 0 else self.go_previous)()
    
    def aplicar_zoom(self):
        ancho, alto = self.pages[0].size if self.pages else (210, 297)
        self.lienzo.acomodar(self.scroll_area.maximumViewportSize(), self.zoom_level, alto / ancho)
    
    # Números de página
    def set_numeracion(self, numeracion, reales, alto_pagina):
        """
        Cómo se numera el libro, para mostrar los números donde van a salir.
        
        Args:
            numeracion: Lo que retorna preparar_numeracion
            reales: Páginas sin contar el relleno, que no se numera
            alto_pagina: Alto de la página impresa, en puntos
        """
        self.numeracion, self.reales, self.alto_pagina = numeracion, reales, alto_pagina
    
    def _con_numero(self, imagen, lugar):
        """Convierte una página para la pantalla, con su número si lleva"""
        if imagen is None:
            return None
        pixmap = pil_a_pixmap(imagen)
        texto = numero_en_libro(lugar, self.reales, self.numeracion) if self.numeracion and lugar else None
        if texto:
            config, escala = self.numeracion, pixmap.height() / self.alto_pagina
            ancho, alto = pixmap.width() / escala, self.alto_pagina
            x, y = compute_position(config.pos_mode, ancho, alto, config.margin)
            p = QPainter(pixmap)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            p.scale(escala, escala)
            p.translate(x, alto - y)  # En el PDF se cuenta desde abajo
            p.rotate(-config.angle)
            fuente = fuente_de_pdf(config.font_name)
            fuente.setPixelSize(max(1, round(config.font_size)))
            p.setFont(fuente)
            p.setPen(QColor(config.color.red(), config.color.green(), config.color.blue()))
            largo = QFontMetricsF(fuente).horizontalAdvance(texto)
            p.drawText(QPointF(-largo * (config.pos_mode % 3) / 2, 0), texto)
            p.end()
        return pixmap
    
    # Lomo y tapas por fuera
    def set_tapas(self, tapas):
        """
        Las tapas para ver por fuera, o None si el libro no lleva.
        
        Args:
            tapas: Diccionario con "tapa", "contratapa" y "lomo" (imágenes; lomo puede ser None),
                   "ancho_lomo" en anchos de página
        """
        self.tapas = tapas
        self.btn_afuera.setVisible(bool(tapas))
        if not tapas:
            self.btn_afuera.setChecked(False)
        self.mostrar_tapas()
    
    def set_medidas(self, medidas, grosor_hojas):
        """
        Args:
            medidas: (ancho, alto) del libro terminado, en mm
            grosor_hojas: Lo que suman sus hojas, en mm
        """
        self.medidas, self.grosor_hojas = medidas, grosor_hojas
    
    def ver_cerrado(self, boton):
        """Muestra las tapas desplegadas o el libro en 3D, según el botón; con None, el libro abierto"""
        for otro in (self.btn_afuera, self.btn_3d):
            if otro is not boton:
                otro.setChecked(False)
        self.mostrar_tapas()
        self.lienzo.setFocus()
    
    def ver_en_3d(self, ver):
        """Entra al 3D o sale. Entra por el lado que se estaba mirando: desde el final, la contratapa"""
        self.btn_3d.setChecked(ver)
        if ver:
            al_final = self.total_spreads > 1 and self.current_spread == self.total_spreads - 1
            self.lienzo.angulos = ANGULOS_ATRAS if al_final else ANGULOS
        self.ver_cerrado(self.btn_3d)
    
    def on_clic_en_3d(self):
        """
        Vuelve al libro. Si estaba cerrado, del lado que quedó a la vista después de girarlo; si se
        entró desde el medio, a la página donde se estaba
        """
        cerrado = self.current_spread in (0, self.total_spreads - 1)
        al_principio = self.lienzo.se_ve_la_tapa()
        self.cerrar_afuera()
        if cerrado:
            self.current_spread = 0 if al_principio else self.total_spreads - 1  # Sin dar vuelta hojas
            self.update_display()
    
    def mostrar_tapas(self):
        """Pasa al lienzo lo que corresponde al botón marcado"""
        tapas, afuera = self.tapas, self.btn_afuera.isChecked()
        con_lomo = tapas and tapas["lomo"]
        self.lienzo.poner_lomo(
            pil_a_pixmap(tapas["lomo"]) if con_lomo else None, tapas["ancho_lomo"] if con_lomo else 0
        )
        self.lienzo.mostrar_afuera(
            tuple(pil_a_pixmap(tapas[cara]) for cara in ("contratapa", "tapa")) if afuera else None
        )
        self.lienzo.mostrar_3d(*(self.libro_3d() if self.btn_3d.isChecked() and self.pages else (None,)))
        self.info_label.setText(self._describir_paginas())
    
    def libro_3d(self):
        """Caras, medidas y texto para LienzoLibro.mostrar_3d"""
        def mm(valor):
            return f"{valor:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        
        ancho, alto = self.medidas
        if self.tapas:
            tapa, contratapa, lomo = (self.tapas[cara] for cara in ("tapa", "contratapa", "lomo"))
        else:
            tapa, contratapa, lomo = self._conseguir(self.pages[0]), self._conseguir(self.pages[-1]), None
            if self.fuente:
                self.numeros_visibles |= {p.numero for p in (self.pages[0], self.pages[-1]) if isinstance(p, PaginaPdf)}
        hojas = f"las hojas suman {mm(self.grosor_hojas)} mm"
        if lomo:
            grosor = self.tapas["ancho_lomo"] * ancho
            texto = f"lomo de {mm(grosor)} mm ({hojas})"
        else:
            grosor, texto = self.grosor_hojas, hojas
        caras = {"tapa": pil_a_pixmap(tapa), "contratapa": pil_a_pixmap(contratapa), "lomo": pil_a_pixmap(lomo) if lomo else None}
        texto = f"{mm(ancho / 10)} × {mm(alto / 10)} cm, {texto}. Arrastralo para girarlo; un clic vuelve al libro"
        # Menos de medio milímetro no se ve: un cuadernillo de una hoja también tiene su canto
        return caras, (ancho, alto, max(0.5, grosor)), texto
    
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
        
        self.aplicar_zoom()
        self.update_display()
    
    def update_display(self):
        """Actualiza la visualización del spread actual"""
        if not self.pages:
            self.lienzo.poner(None, None, 0)
            self.current_left_page_num = None
            self.current_right_page_num = None
            self.info_label.setText(self._describir_paginas())
            self.update_buttons()
            return
        
        total_pages = len(self.pages)
        spread_idx = self.current_spread
        
        left_img = None
        right_img = None
        self.current_left_page_num = None
        self.current_right_page_num = None
        
        # SPREAD 0: TAPA
        if spread_idx == 0:
            left_img = None  # No mostrar página, dejar fondo visible
            right_img = self.pages[0]
            self.current_right_page_num = 1
        
        # SPREADS INTERIORES
        elif spread_idx < self.total_spreads - 1:
            interior_spread_idx = spread_idx - 1
            left_page_idx = 1 + interior_spread_idx * 2
            right_page_idx = left_page_idx + 1
            
            if left_page_idx < total_pages - 1:
                left_img = self.pages[left_page_idx]
                self.current_left_page_num = left_page_idx + 1
            else:
                left_img = self._create_blank_page()
            
            if right_page_idx < total_pages - 1:
                right_img = self.pages[right_page_idx]
                self.current_right_page_num = right_page_idx + 1
            else:
                right_img = self._create_blank_page()
        
        # SPREAD FINAL: CONTRATAPA
        else:
            left_img = self.pages[-1]
            right_img = None  # No mostrar página, dejar fondo visible
            self.current_left_page_num = total_pages
        
        # Aplicar imágenes
        self.lienzo.poner(
            self._con_numero(self._conseguir(left_img), self.current_left_page_num),
            self._con_numero(self._conseguir(right_img), self.current_right_page_num),
            spread_idx / max(1, self.total_spreads - 1)
        )
        self.numeros_visibles = {p.numero for p in (left_img, right_img) if isinstance(p, PaginaPdf)}
        if self.fuente:
            # Tener listas las que siguen y las anteriores
            desde = max(0, spread_idx * 2 - 3)
            self.fuente.adelantar(
                p.numero for p in self.pages[desde:desde + 8] if isinstance(p, PaginaPdf)
            )
        
        self.info_label.setText(self._describir_paginas())
        self.update_buttons()
    
    def on_menu_pedido(self, lado, donde):
        """Clic derecho en una página"""
        self.armar_menu_editar(lado)
        self.menu_pagina.popup(donde)
    
    def armar_menu_editar(self, solo=None):
        """
        Ofrece insertar entre las páginas que se ven, o excluir una de ellas.
        
        Args:
            solo: "izquierda" o "derecha" para armar menu_pagina, con lo de esa página; None para
                  menu_editar, con las dos
        """
        destino = self.menu_pagina if solo else self.menu_editar
        destino.clear()
        for menu in self.submenus:
            menu.deleteLater()
        self.submenus = []
        self.cerrar_afuera()  # Se edita lo que está a la vista
        if self.accion_deshacer:
            destino.addAction(self.accion_deshacer)
            destino.addSeparator()
        paginas = {
            lado: self.pages[numero - 1].numero
            for lado, numero in (("izquierda", self.current_left_page_num), ("derecha", self.current_right_page_num))
            if numero and solo in (None, lado) and isinstance(self.pages[numero - 1], PaginaPdf) and es_del_libro(self.pages[numero - 1].numero)
        }
        lugares = self.lugares_para_insertar(solo)
        if not paginas and not lugares:
            destino.addAction("Acá no hay páginas del PDF").setEnabled(False)
            return
        for titulo, con_archivo in (("Insertar una página en blanco", False), ("Insertar páginas de un archivo", True)):
            menu = QMenu(titulo, destino)
            menu.setEnabled(bool(lugares))
            destino.addMenu(menu)
            self.submenus.append(menu)
            for texto, lugar in lugares:
                menu.addAction(texto + ("..." if con_archivo else "")).triggered.connect(
                    lambda _, l=lugar, c=con_archivo: self.insercion_pedida.emit(l, c, 1)
                )
            if not con_archivo:
                hoja = self.lugar_para_hoja()
                if hoja:
                    destino.addAction(f"Insertar una hoja en blanco (2 páginas) {hoja[0]}").triggered.connect(
                        lambda _, l=hoja[1]: self.insercion_pedida.emit(l, False, 2)
                    )
        destino.addSeparator()
        for lado, pagina_pdf in paginas.items():
            cual = "esta página" if solo else f"la de la {lado}"
            destino.addAction(f"Excluir {cual} (página {pagina_pdf} del PDF)").triggered.connect(
                lambda _, p=pagina_pdf: self.page_exclusion_requested.emit(p)
            )
        destino.addSeparator()
        for lado, pagina_pdf in paginas.items():
            cual = "esta página" if solo else f"la de la {lado}"
            destino.addAction(f"Reemplazar {cual} por una en blanco (página {pagina_pdf} del PDF)").triggered.connect(
                lambda _, p=pagina_pdf: self.reemplazo_pedido.emit(p)
            )
        destino.addSeparator()
        for lado, numero in (("izquierda", self.current_left_page_num), ("derecha", self.current_right_page_num)):
            if numero and solo in (None, lado):
                self.agregar_menu_numero(destino, numero, "" if solo else f" (la de la {lado})")
    
    def agregar_menu_numero(self, destino, lugar, aclaracion):
        """Submenú para elegir si una página lleva número. Las tapas, sus blancas y el relleno nunca llevan"""
        pagina, titulo = self.pages[lugar - 1], f"Número de la página {lugar}{aclaracion}"
        modulo = pagina.info.get("modulo")
        if modulo is not None:
            cual = {"modulo": modulo}
            estado = SIN_CONTAR if pagina.info["sin_numero"] else OCULTO if pagina.info["numero_oculto"] else CON_NUMERO
            juntas = sum(otra.info.get("modulo") == modulo for otra in self.pages)
            if juntas > 1:
                titulo = f"Número de las {juntas} páginas insertadas juntas"
        elif isinstance(pagina, PaginaPdf):
            cual, estado = {"pagina": pagina.numero}, self.numeracion.estado_de(pagina.numero) if self.numeracion else CON_NUMERO
        else:
            return
        if any(menu.title() == titulo for menu in self.submenus):
            return  # Las dos que se ven se insertaron juntas
        numeradas = bool(self.numeracion and self.numeracion.enabled)
        menu = QMenu(titulo if numeradas else "Número de página (la numeración está apagada)", destino)
        menu.setEnabled(numeradas)
        destino.addMenu(menu)
        self.submenus.append(menu)
        grupo = QActionGroup(menu)
        for clave, texto in ESTADOS_NUMERO:
            accion = menu.addAction(texto)
            accion.setCheckable(True)
            accion.setChecked(clave == estado)
            grupo.addAction(accion)
            accion.triggered.connect(lambda _, e=clave: self.numero_pedido.emit(cual, e))
    
    def lugares_para_insertar(self, solo=None):
        """
        Lista de (texto, lugar) antes, entre y después de las páginas a la vista; con solo, los dos
        que rodean a la de ese lado
        """
        izquierda, derecha = self.current_left_page_num, self.current_right_page_num
        primera, ultima = izquierda or derecha, derecha or izquierda
        if not primera:
            return []
        
        def nombre(numero, lado=""):
            tipo = self.pages[numero - 1].info.get("tipo_pagina")
            texto = f"la {tipo}" if tipo in ("tapa", "contratapa") else f"la página {numero}"
            return texto + (f" (la de la {lado})" if lado and izquierda and derecha else "")
        
        opciones = [(f"Antes de {nombre(primera, 'izquierda')}", self.lugar_entre(primera - 1))]
        if izquierda and derecha:
            opciones.append((f"Entre {nombre(izquierda)} y {nombre(derecha)}", self.lugar_entre(izquierda)))
        opciones.append((f"Después de {nombre(ultima, 'derecha')}", self.lugar_entre(ultima)))
        if solo and len(opciones) == 3:
            opciones = opciones[:2] if solo == "izquierda" else opciones[1:]
        return [(texto, lugar) for texto, lugar in opciones if lugar]
    
    def lugar_para_hoja(self):
        """
        Dónde agregar dos páginas que sean el frente y el dorso de una misma hoja: tiene que empezar
        en una de la derecha. Retorna (texto, lugar), o None si acá no se puede
        """
        izquierda, derecha = self.current_left_page_num, self.current_right_page_num
        if not (izquierda or derecha):
            return None
        lugar = self.lugar_entre(izquierda or 0)
        if not lugar:
            return None
        if izquierda and derecha:
            return f"entre la {izquierda} y la {derecha}", lugar
        return (f"antes de la {derecha}" if derecha else f"después de la {izquierda}"), lugar
    
    def lugar_entre(self, numero):
        """
        Cómo indicar el lugar que sigue a una página del libro (0: antes de la primera).
        
        Returns:
            {"pagina", "lado"} respecto de una página del PDF, {"modulo", "lado"} respecto de lo
            insertado por un módulo, o None si ahí no se puede
        """
        def pagina(n):
            return self.pages[n - 1] if 1 <= n <= len(self.pages) else None
        
        antes, despues = pagina(numero), pagina(numero + 1)
        modulos = [p.info.get("modulo") if p is not None else None for p in (antes, despues)]
        if modulos[0] is not None and modulos[0] == modulos[1] and isinstance(antes, PaginaPdf):
            return None  # Por la mitad de lo que viene de un archivo
        # Primero los módulos: al lado de una página del PDF puede haber varios, y el orden importa
        for modulo, lado in ((modulos[1], "antes"), (modulos[0], "despues")):
            if modulo is not None:
                return {"modulo": modulo, "lado": lado}
        for vecina, lado in ((antes, "despues"), (despues, "antes")):
            if isinstance(vecina, PaginaPdf):
                return {"pagina": vecina.numero, "lado": lado}
        return None
    
    def _describir_paginas(self):
        """Texto con las páginas a la vista, por ejemplo "Pág. 4-5 de 20" o "Tapa" """
        if self.btn_afuera.isChecked():
            return "Tapas por fuera"
        if self.btn_3d.isChecked():
            return "Libro en 3D"
        if not self.pages:
            return "Sin páginas"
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
        self.btn_3d.setEnabled(bool(self.pages))
        if self.btn_3d.isChecked():
            self.mostrar_tapas()  # Pueden haber cambiado la tapa, las medidas o la cantidad de hojas
        self.campo_ir.setEnabled(bool(self.pages))
        self.btn_first.setEnabled(self.current_spread > 0)
        self.btn_prev.setEnabled(self.current_spread > 0)
        self.btn_next.setEnabled(self.current_spread < self.total_spreads - 1)
        self.btn_last.setEnabled(self.current_spread < self.total_spreads - 1)
    
    def _create_blank_page(self):
        """Crea una página en blanco"""
        return Image.new('RGB', (595, 842), 'white')
    
    def cerrar_afuera(self):
        """Si se estaba viendo por fuera o en 3D, vuelve al libro abierto. Retorna si hizo falta"""
        estaba = self.btn_afuera.isChecked() or self.btn_3d.isChecked()
        if estaba:
            self.ver_cerrado(None)
        return estaba
    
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
            self.cerrar_afuera()
            self.lienzo.preparar(nueva > self.current_spread)
            self.current_spread = nueva
            self.update_display()
    
    def ir_a_pagina(self, numero):
        """Abre el libro en una página, contada en el libro armado; si no existe, en la más cercana"""
        ultima = numero >= len(self.pages)
        self.ir_a_abertura(self.total_spreads - 1 if ultima else max(1, numero) // 2)
    
    def on_ir_a(self):
        texto = self.campo_ir.text().strip()
        if texto.isdigit():
            self.cerrar_afuera()
            self.ir_a_pagina(int(texto))
        self.campo_ir.clear()
        self.lienzo.setFocus()
    
    def update_excluded_pages(self, excluded_pages):
        """Actualiza las páginas excluidas desde fuente externa"""
        self.excluded_pages = set(excluded_pages)
    
    def resizeEvent(self, event):
        """Maneja el redimensionamiento de la ventana"""
        super().resizeEvent(event)
        self.aplicar_zoom()
