"""
Vista de una página con sus ajustes, para "Ajustar PDF"
"""
import copy

from PySide6.QtWidgets import (
    QComboBox, QInputDialog, QMessageBox,
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGraphicsView, QGraphicsScene,
    QGraphicsPixmapItem, QFrame, QSpinBox, QGraphicsRectItem, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QPen, QPainterPath, QTransform
from core.image_transform_utils import SIN_AJUSTES, limpiar_ajuste, tamano_pagina, ubicar_imagen
from core.page_ranges import escribir_rangos, leer_rangos
from core.simulation_utils import pagina_cargando
from .custom_widgets import ResetSlider, pil_a_pixmap
from .image_adjust_panel import ImageAdjustPanel


TODAS, IMPARES, PARES = "todas", "impares", "pares"
ELEGIR = "elegir"  # Opción de la lista para sumar un ajuste de algunas páginas


class ImagenMovible(QGraphicsPixmapItem):
    """Imagen que se arrastra con el mouse y avisa su nueva posición"""
    def __init__(self, pixmap, al_mover):
        super().__init__(pixmap)
        self.al_mover = al_mover
        self.setFlag(QGraphicsPixmapItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsPixmapItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
    
    def itemChange(self, change, value):
        if change == QGraphicsPixmapItem.GraphicsItemChange.ItemPositionHasChanged:
            self.al_mover(self.pos())
        return super().itemChange(change, value)


class PDFAdjustmentWidget(QWidget):
    """Ajusta las páginas del PDF (giro, espejo, escala y posición) con vista en tiempo real"""
    
    def __init__(self, fuente, current_config=None, parent=None):
        """
        Args:
            fuente: FuentePaginas del PDF abierto
        """
        super().__init__(parent)
        self.fuente = fuente
        fuente.llego.connect(self.pagina_llego)
        self.current_page_index = 0
        self.ubicando = False  # True mientras el programa (no el mouse) mueve la imagen
        
        self.ajuste = copy.deepcopy(limpiar_ajuste(current_config or {}))
        # Para quién son los ajustes que se ven: TODAS, IMPARES, PARES o la posición en "especiales"
        self.grupo = TODAS
        self.init_ui()
        self.elegir_grupo(self.grupo_de(1))
    
    def init_ui(self):
        main_layout = QHBoxLayout(self)
        
        # --- VISTA PREVIA (IZQUIERDA/CENTRO) ---
        viewport_layout = QVBoxLayout()
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QColor("#404040"))
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        viewport_layout.addWidget(self.view)
        
        nota = QLabel(
            "Arrastrá la imagen para ubicarla. El marco rojo es el borde de la página: "
            "lo que queda afuera no se imprime."
        )
        nota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        viewport_layout.addWidget(nota)
        main_layout.addLayout(viewport_layout, stretch=1)
        
        # --- PANEL DERECHO (CONTROLES) ---
        panel_controls = QFrame()
        panel_controls.setFrameShape(QFrame.Shape.StyledPanel)
        panel_controls.setFixedWidth(380)
        layout_controls = QVBoxLayout(panel_controls)
        
        lbl_title = QLabel("Ajustes de Página")
        lbl_title.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout_controls.addWidget(lbl_title)
        
        layout_controls.addWidget(QLabel("Estos ajustes son para:"))
        self.combo_grupo = QComboBox()
        self.combo_grupo.setToolTip("Los números son los de las páginas del PDF")
        self.combo_grupo.activated.connect(self.on_grupo_elegido)
        layout_controls.addWidget(self.combo_grupo)
        fila = QHBoxLayout()
        self.btn_paginas = QPushButton("Cambiar páginas...")
        self.btn_paginas.clicked.connect(lambda: self.pedir_paginas(self.grupo))
        self.btn_quitar = QPushButton("Quitar este ajuste")
        self.btn_quitar.setToolTip("Estas páginas vuelven a usar el ajuste general")
        self.btn_quitar.clicked.connect(self.quitar_grupo)
        for boton in (self.btn_paginas, self.btn_quitar):
            boton.setAutoDefault(False)
            fila.addWidget(boton)
        layout_controls.addLayout(fila)
        self.label_grupo = QLabel()
        self.label_grupo.setWordWrap(True)
        layout_controls.addWidget(self.label_grupo)
        layout_controls.addSpacing(10)
        
        self.panel = ImageAdjustPanel()
        self.panel.cambiado.connect(self.on_ajuste_cambiado)
        self.panel.medidas = lambda: (
            self.image_item.pixmap().width(), self.image_item.pixmap().height(), *self.tamano_marco, False
        )
        layout_controls.addWidget(self.panel)
        layout_controls.addSpacing(20)
        
        layout_controls.addWidget(QLabel("Zoom Vista:"))
        self.slider_zoom_view = ResetSlider(Qt.Orientation.Horizontal, default_value=100)
        self.spin_zoom_view = QSpinBox()
        self.spin_zoom_view.setSingleStep(10)
        self.spin_zoom_view.setSuffix("%")
        for control in (self.slider_zoom_view, self.spin_zoom_view):
            control.setRange(10, 500)
            control.setValue(100)
            control.valueChanged.connect(self.apply_zoom)
            layout_controls.addWidget(control)
        
        btn_fit = QPushButton("Ajustar a Pantalla")
        btn_fit.clicked.connect(self.fit_view)
        layout_controls.addWidget(btn_fit)
        layout_controls.addSpacing(20)
        
        layout_controls.addWidget(QLabel("Navegación:"))
        nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton("<")
        self.btn_prev.setFixedSize(40, 30)
        self.btn_prev.clicked.connect(self.prev_page)
        nav_layout.addWidget(self.btn_prev)
        self.lbl_page = QLabel("1 / 1")
        self.lbl_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(self.lbl_page)
        self.btn_next = QPushButton(">")
        self.btn_next.setFixedSize(40, 30)
        self.btn_next.clicked.connect(self.next_page)
        nav_layout.addWidget(self.btn_next)
        layout_controls.addLayout(nav_layout)
        
        layout_controls.addStretch()
        main_layout.addWidget(panel_controls)
    
    # Ajustes para algunas páginas
    def grupo_de(self, numero):
        """Qué ajuste usa una página (el mismo orden que ajuste_de)"""
        for i, especial in enumerate(self.ajuste.get("especiales", ())):
            if numero in especial["paginas"]:
                return i
        mitad = IMPARES if numero % 2 else PARES
        return mitad if mitad in self.ajuste else TODAS
    
    def paginas_de(self, grupo):
        """Páginas donde se ve el ajuste de un grupo, o donde se vería si todavía no tiene uno propio"""
        todas = range(1, self.fuente.total + 1)
        if grupo in (IMPARES, PARES):
            return [n for n in todas if n % 2 == (grupo == IMPARES) and self.grupo_de(n) in (TODAS, grupo)]
        return [n for n in todas if self.grupo_de(n) == grupo]
    
    def config_de(self, grupo):
        """Ajuste de un grupo; si no tiene uno propio, el general"""
        if isinstance(grupo, int):
            return self.ajuste["especiales"][grupo]
        return self.ajuste.get(grupo, self.ajuste)
    
    def elegir_grupo(self, grupo):
        """Pasa a editar el ajuste de otras páginas, y muestra una de ellas"""
        self.grupo = grupo
        paginas, actual = self.paginas_de(grupo), self.current_page_index + 1
        if paginas and actual not in paginas:
            self.current_page_index = next((n for n in paginas if n > actual), paginas[0]) - 1
        self.panel.set_config({clave: self.config_de(grupo)[clave] for clave in SIN_AJUSTES})
        self.mostrar_grupos()
        self.load_current_page()
    
    def mostrar_grupos(self):
        """Actualiza la lista de grupos y lo que se puede hacer con el elegido"""
        especiales = self.ajuste.get("especiales", [])
        propios = [g for g in (IMPARES, PARES) if g in self.ajuste]
        opciones = [
            (TODAS, "Las demás páginas" if especiales or propios else "Todas las páginas"),
            (IMPARES, "Solo las impares (1, 3, 5...)"), (PARES, "Solo las pares (2, 4, 6...)"),
            *((i, f"Solo: {escribir_rangos(e['paginas'])}") for i, e in enumerate(especiales)),
            (ELEGIR, "Elegir páginas...")
        ]
        self.combo_grupo.clear()
        for clave, texto in opciones:
            self.combo_grupo.addItem(texto + (" ✔" if clave in propios else ""), clave)
        self.combo_grupo.setCurrentIndex([clave for clave, _ in opciones].index(self.grupo))
        
        es_especial, hay_paginas = isinstance(self.grupo, int), bool(self.paginas_de(self.grupo))
        self.btn_paginas.setVisible(es_especial)
        self.btn_quitar.setVisible(es_especial or self.grupo in propios)
        self.panel.setEnabled(hay_paginas)
        if not hay_paginas:
            aviso = "Ninguna página usa este ajuste."
            if self.grupo == TODAS:
                aviso = "Ninguna página usa este ajuste: todas tienen uno propio."
        elif self.grupo in (IMPARES, PARES) and self.grupo not in propios:
            aviso = f"Por ahora las {self.grupo} usan el ajuste general. Si cambiás algo, van a tener el suyo."
        else:
            aviso = ""
        self.label_grupo.setText(aviso)
        self.label_grupo.setVisible(bool(aviso))
    
    def on_grupo_elegido(self):
        grupo = self.combo_grupo.currentData()
        if grupo == ELEGIR:
            self.pedir_paginas()
        else:
            self.elegir_grupo(grupo)
    
    def pedir_paginas(self, grupo=None):
        """Pregunta qué páginas llevan un ajuste propio: uno nuevo, o el de la posición 'grupo'"""
        texto = str(self.current_page_index + 1)
        if grupo is not None:
            texto = escribir_rangos(self.ajuste["especiales"][grupo]["paginas"])
        while True:
            texto, seguir = QInputDialog.getText(
                self, "Elegir páginas", "Páginas del PDF, por ejemplo: 1, 4-8, -1 (la última)", text=texto
            )
            if not seguir:
                self.mostrar_grupos()  # La lista vuelve a mostrar el que se estaba editando
                return
            paginas, errores = leer_rangos(texto, self.fuente.total)
            if paginas and not errores:
                self.poner_paginas(paginas, grupo)
                return
            QMessageBox.warning(self, "Páginas", "\n".join(errores) or "Escribí al menos una página.")
    
    def poner_paginas(self, paginas, grupo=None):
        """Les da un ajuste propio a esas páginas. Si es nuevo, empieza igual al que tenía la primera"""
        especiales = self.ajuste.setdefault("especiales", [])
        if grupo is None:
            base = self.config_de(self.grupo_de(paginas[0]))
            elegido = {clave: base[clave] for clave in SIN_AJUSTES}
            especiales.append(elegido)
        else:
            elegido = especiales[grupo]
        # Una página tiene un solo ajuste: sale de los otros
        for especial in especiales:
            especial["paginas"] = [n for n in especial.get("paginas", ()) if n not in paginas]
        elegido["paginas"] = paginas
        especiales[:] = [e for e in especiales if e["paginas"]]
        self.elegir_grupo(next(i for i, e in enumerate(especiales) if e is elegido))
    
    def quitar_grupo(self):
        """Estas páginas vuelven a usar el ajuste que les tocaría sin este"""
        if isinstance(self.grupo, int):
            self.ajuste["especiales"].pop(self.grupo)
            if not self.ajuste["especiales"]:
                del self.ajuste["especiales"]
        else:
            self.ajuste.pop(self.grupo, None)
        self.elegir_grupo(self.grupo_de(self.current_page_index + 1))
    
    def restablecer(self):
        """Quita los ajustes de todas las páginas"""
        self.ajuste = dict(SIN_AJUSTES)
        self.elegir_grupo(TODAS)
    
    def on_ajuste_cambiado(self):
        """Guarda lo que se cambió en el panel o con el mouse"""
        if self.grupo in (IMPARES, PARES) and self.grupo not in self.ajuste:
            self.ajuste[self.grupo] = {}
            self.config_de(self.grupo).update(self.panel.config)
            self.mostrar_grupos()
        self.config_de(self.grupo).update(self.panel.config)
        self.update_view_transform()
    
    def showEvent(self, event):
        super().showEvent(event)
        # Ajustar vista inicial cuando se muestra el diálogo
        QTimer.singleShot(50, self.fit_view)
    
    def apply_zoom(self, value):
        self._mostrar_zoom(value)
        self.view.resetTransform()
        self.view.scale(value / 100.0, value / 100.0)
    
    def fit_view(self):
        if hasattr(self, 'page_container'):
            self.view.fitInView(self.page_container, Qt.AspectRatioMode.KeepAspectRatio)
            self._mostrar_zoom(int(self.view.transform().m11() * 100))
    
    def _mostrar_zoom(self, value):
        for control in (self.slider_zoom_view, self.spin_zoom_view):
            control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(False)
    
    def load_current_page(self):
        original = self.fuente.original(self.current_page_index + 1)
        pixmap = pil_a_pixmap(original or pagina_cargando(self.fuente.proporcion))
        self.scene.clear()
        
        # Página real, centrada en 0,0
        w, h = tamano_pagina(pixmap.width(), pixmap.height(), self.fuente.proporcion)
        self.tamano_marco = (w, h)
        pagina = QRectF(-w/2, -h/2, w, h)
        
        self.page_container = QGraphicsRectItem(pagina)
        self.page_container.setBrush(QColor("white"))
        self.page_container.setPen(QPen(Qt.PenStyle.NoPen))
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150))
        shadow.setOffset(0, 0)
        self.page_container.setGraphicsEffect(shadow)
        self.scene.addItem(self.page_container)
        
        # Imagen: es lo único que se mueve con los ajustes
        self.image_item = ImagenMovible(pixmap, self.on_imagen_arrastrada)
        self.image_item.setOffset(-pixmap.width()/2, -pixmap.height()/2)
        self.image_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.scene.addItem(self.image_item)
        
        # Oscurecer lo que sobresale de la página
        afuera = QPainterPath()
        afuera.addRect(QRectF(-w*10, -h*10, w*20, h*20))
        afuera.addRect(pagina)
        self.scene.addPath(afuera, QPen(Qt.PenStyle.NoPen), QColor(64, 64, 64, 190))
        
        pen_marco = QPen(Qt.GlobalColor.red, 2, Qt.PenStyle.DashLine)
        pen_marco.setCosmetic(True)  # Mismo grosor con cualquier zoom
        self.scene.addRect(pagina, pen_marco)
        
        self.view.setSceneRect(QRectF(-w, -h, w*2, h*2))
        self.update_view_transform()
        
        self.lbl_page.setText(f"Página {self.current_page_index + 1} de {self.fuente.total}")
        self.image_item.setFlag(QGraphicsPixmapItem.GraphicsItemFlag.ItemIsMovable, self.panel.isEnabled())
        self.btn_prev.setEnabled(self.vecina(-1) is not None)
        self.btn_next.setEnabled(self.vecina(1) is not None)
    
    def update_view_transform(self):
        """Ubica la imagen en la página con la misma cuenta que apply_image_adjustments"""
        if not hasattr(self, 'image_item'):
            return
        
        config = self.panel.config
        pixmap = self.image_item.pixmap()
        escala, dx, dy = ubicar_imagen(pixmap.width(), pixmap.height(), *self.tamano_marco, config)
        
        # Qt aplica primero la escala (con los espejos) y después el giro
        trans = QTransform()
        trans.rotate(config['rotation'])
        trans.scale(-escala if config['flip_h'] else escala, -escala if config['flip_v'] else escala)
        self.image_item.setTransform(trans)
        
        self.ubicando = True
        self.image_item.setPos(dx, dy)
        self.ubicando = False
    
    def on_imagen_arrastrada(self, pos):
        """Pasa al panel la posición elegida con el mouse"""
        if not self.ubicando:
            self.panel.mover(pos.x() / self.tamano_marco[0] * 100, pos.y() / self.tamano_marco[1] * 100)
    
    def pagina_llego(self, numero):
        if numero == self.current_page_index + 1:
            self.load_current_page()
            self.fit_view()
    
    def vecina(self, sentido):
        """La página siguiente (1) o anterior (-1) que usa el ajuste elegido, o None"""
        actual = self.current_page_index + 1
        otras = [n for n in self.paginas_de(self.grupo) if (n - actual) * sentido > 0]
        return min(otras, key=lambda n: abs(n - actual)) if otras else None
    
    def ir_a_vecina(self, sentido):
        numero = self.vecina(sentido)
        if numero:
            self.current_page_index = numero - 1
            self.load_current_page()
    
    def prev_page(self):
        self.ir_a_vecina(-1)
    
    def next_page(self):
        self.ir_a_vecina(1)
    
    def get_config(self):
        return self.ajuste
