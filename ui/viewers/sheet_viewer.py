import io

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QGridLayout, QLabel, 
    QHBoxLayout, QRadioButton, QButtonGroup,
    QSpinBox, QGroupBox, QPushButton, QBoxLayout, QCheckBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from core.pdf_utils import COLORES_LINEAS
from ui import preferencias
from ui.widgets.custom_widgets import ResetSlider
from .simulated_sheet import dibujar_cara


def comprimir_hoja(caras):
    """
    Guarda las dos caras de una hoja como PNG: ocupan diez veces menos que las imágenes, y así
    se pueden recordar todas las de un libro largo
    """
    comprimidas = []
    for cara in caras:
        archivo = io.BytesIO()
        cara.save(archivo, "PNG", compress_level=1)
        comprimidas.append(archivo.getvalue())
    return tuple(comprimidas)


PAGINAS_DE_PRUEBA = 32  # Con cuántas empieza la simulación sin un PDF


class SheetViewer(QWidget):
    """
    Visor de Hojas (Imposición)
    Muestra las hojas tal como se imprimirán (Anverso/Reverso).
    Permite simular el contenido con números grandes.
    """
    simulation_toggled = Signal(bool) # True=Simulated, False=Real
    page_count_changed = Signal(int)
    update_requested = Signal()
    opciones_cambiadas = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.zoom_level = 0.5 # Default zoom (scaling factor)
        self.hojas = None
        self.items = []
        self.init_ui()
        
        
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Barra de herramientas con opciones de visualización
        # Dos mitades: al lado, o una debajo de la otra (ver set_angosta)
        self.barra = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        controls_layout = QHBoxLayout()
        self.barra.addLayout(controls_layout)
        
        # Grupo de Modo de Vista
        grp_mode = QGroupBox("Modo de Vista")
        mode_layout = QHBoxLayout()
        mode_layout.setContentsMargins(5, 5, 5, 5)
        
        self.rad_simulation = QRadioButton("Simulación (Esquemática)")
        self.rad_simulation.setChecked(True) # Default
        self.rad_simulation.toggled.connect(self.on_mode_changed)
        
        self.rad_real = QRadioButton("Contenido Real")
        self.rad_real.setEnabled(False) # Disabled by default (no file)
        self.rad_real.toggled.connect(self.on_mode_changed)
        
        self.mode_group = QButtonGroup()
        self.mode_group.addButton(self.rad_simulation)
        self.mode_group.addButton(self.rad_real)
        
        mode_layout.addWidget(self.rad_simulation)
        mode_layout.addWidget(self.rad_real)
        grp_mode.setLayout(mode_layout)
        
        controls_layout.addWidget(grp_mode)
        
        # Grupo de Cantidad de Páginas
        grp_pages = QGroupBox("Configuración")
        pages_layout = QHBoxLayout()
        pages_layout.setContentsMargins(5, 5, 5, 5)
        
        pages_layout.addWidget(QLabel("Páginas:"))
        self.spin_pages = QSpinBox()
        self.spin_pages.setRange(1, 1000)
        self.spin_pages.setValue(PAGINAS_DE_PRUEBA)
        self.spin_pages.valueChanged.connect(self.on_page_count_changed)
        pages_layout.addWidget(self.spin_pages)
        
        grp_pages.setLayout(pages_layout)
        
        controls_layout.addWidget(grp_pages)
        
        controls_layout.addStretch()
        controls_layout = QHBoxLayout()
        self.barra.addLayout(controls_layout, 1)
        
        # Botón Actualizar
        self.btn_update = QPushButton("Actualizar Vista")
        self.btn_update.clicked.connect(self.on_update_clicked)
        columna_actualizar = QVBoxLayout()
        self.check_auto = QCheckBox("Actualizar sola")
        self.check_auto.setToolTip(
            "La vista sigue los cambios que hagas. Si en esta computadora va lento, sacá la marca:\n"
            "vuelve el botón para actualizarla cuando quieras."
        )
        self.check_auto.setChecked(preferencias.abrir().value("vista_hojas/automatica", True, type=bool))
        self.check_auto.toggled.connect(self.on_auto_cambiado)
        columna_actualizar.addWidget(self.check_auto)
        self.btn_update.setVisible(not self.check_auto.isChecked())
        columna_actualizar.addWidget(self.btn_update)
        # Mismos colores que las líneas de la vista
        leyenda = QLabel(
            f"<span style='color: {COLORES_LINEAS['corte']};'>┅ Corte</span>&nbsp;&nbsp;"
            f"<span style='color: {COLORES_LINEAS['doblez']};'>┅ Doblez</span>"
        )
        leyenda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        columna_actualizar.addWidget(leyenda)
        controls_layout.addLayout(columna_actualizar)
        
        # Zoom Controls
        controls_layout.addSpacing(20)
        controls_layout.addWidget(QLabel("Zoom:"))
        self.slider_zoom = ResetSlider(Qt.Orientation.Horizontal, default_value=50)
        self.slider_zoom.setRange(20, 200) # 20% to 200%
        self.slider_zoom.setValue(50) # Default 50%
        self.slider_zoom.setFixedWidth(150)
        self.slider_zoom.valueChanged.connect(self.on_zoom_changed)
        controls_layout.addWidget(self.slider_zoom)
        
        self.lbl_zoom_val = QLabel("50%")
        controls_layout.addWidget(self.lbl_zoom_val)
        
        controls_layout.addStretch()
        
        layout.addLayout(self.barra)
        
        # Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.verticalScrollBar().valueChanged.connect(self.soltar_las_que_no_se_ven)
        
        self.content_widget = QWidget()
        self.grid_layout = QGridLayout(self.content_widget)
        self.grid_layout.setSpacing(20)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.scroll_area.setWidget(self.content_widget)
        layout.addWidget(self.scroll_area, 1)
        
        self.setLayout(layout)
    
    def set_angosta(self, angosta):
        """Pone los controles en dos renglones, para que entren en una columna"""
        self.barra.setDirection(QBoxLayout.Direction.TopToBottom if angosta else QBoxLayout.Direction.LeftToRight)
    
    def on_zoom_changed(self, value):
        self.zoom_level = value / 100.0
        self.lbl_zoom_val.setText(f"{value}%")
        # Update all items
        for i in range(self.grid_layout.count()):
            item = self.grid_layout.itemAt(i)
            if item and item.widget():
                if isinstance(item.widget(), SheetItemWidget):
                    item.widget().set_zoom(self.zoom_level)

    def on_auto_cambiado(self, automatica):
        preferencias.abrir().setValue("vista_hojas/automatica", automatica)
        self.btn_update.setVisible(not automatica)
        self.opciones_cambiadas.emit()
    
    def se_actualiza_sola(self):
        """Si hay que rehacerla ya: está a la vista y con la casilla marcada"""
        return self.check_auto.isChecked() and self.isVisible()
    
    def showEvent(self, evento):
        super().showEvent(evento)
        self.opciones_cambiadas.emit()  # Mientras no se veía pudo quedar vieja
    
    def on_mode_changed(self):
        # La ventana principal decide si la rehace o solo avisa que quedó vieja
        self.opciones_cambiadas.emit()

    def on_page_count_changed(self, value):
        self.opciones_cambiadas.emit()
        
    def set_file_status(self, has_file, page_count=0):
        """
        Actualiza el estado de los controles según si hay un archivo cargado.
        """
        if has_file:
            self.rad_real.setEnabled(True)
            self.spin_pages.setValue(page_count)
            self.spin_pages.setEnabled(False) # Deshabilitar manual, usar del archivo
        else:
            self.rad_real.setEnabled(False)
            self.rad_simulation.setChecked(True)
            self.spin_pages.setEnabled(True) # Habilitar manual
            
    def set_desactualizada(self, desactualizada):
        """Resalta el botón cuando hay cambios que la vista todavía no muestra"""
        self.btn_update.setStyleSheet(
            "background-color: #fd7e14; color: black; font-weight: bold; padding: 5px 10px;"
            if desactualizada else ""
        )
        self.btn_update.setToolTip(
            "Hay cambios que la vista todavía no muestra" if desactualizada else "La vista está al día"
        )
    
    def get_manual_page_count(self):
        return self.spin_pages.value()
        
    def is_simulation_active(self):
        return self.rad_simulation.isChecked()
        
    def mostrar_hojas(self, hojas, cantidad, forma):
        """
        Muestra las hojas; cada una se arma recién cuando queda a la vista. Reusa los recuadros
        que ya están: es más rápido, y así no se mueve ni parpadea lo que se estaba mirando.
        
        Args:
            hojas: Quien las consigue: ColaVisible, índice -> lo que retorna comprimir_hoja; o
                   HojasSimuladas
            forma: Alto / ancho de la hoja
        """
        if self.hojas:
            self.hojas.cerrar()
        self.hojas = hojas
        if hasattr(hojas, "llego"):
            hojas.llego.connect(self.hoja_llego)
        while len(self.items) > cantidad * 2:
            item = self.items.pop()
            self.grid_layout.removeWidget(item)
            item.deleteLater()
        for item in self.items:
            item.reiniciar(hojas, forma)
        for i in range(len(self.items), cantidad * 2):
            hoja, cara = divmod(i, 2)
            item = SheetItemWidget(
                f"Hoja {hoja + 1} - {('Anverso', 'Reverso')[cara]}", hojas, hoja, cara, forma, self.zoom_level
            )
            self.items.append(item)
            self.grid_layout.addWidget(item, hoja, cara)
    
    def soltar_las_que_no_se_ven(self):
        for item in self.items:
            if item.pixmap and item.visibleRegion().isEmpty():
                item.soltar()
    
    def hoja_llego(self, indice):
        for item in self.items[indice * 2:indice * 2 + 2]:
            if not item.visibleRegion().isEmpty():
                item.mostrar()
    
    def on_update_clicked(self):
        self.update_requested.emit()


class SheetItemWidget(QWidget):
    """Widget wrapper para mostrar imagen centrada y controlada por zoom"""
    def __init__(self, title, hojas, indice, cara, forma, zoom=0.5):
        super().__init__()
        self.hojas, self.indice, self.cara = hojas, indice, cara
        self.simulada = None  # CaraSimulada, en lugar de una imagen
        self.lista = False
        self.title = title
        self.zoom = zoom
        self.pixmap = None
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        # Centrar contenido verticalmente si sobra espacio
        self.layout.setAlignment(Qt.AlignmentFlag.AlignCenter) 
        
        # Label Title
        self.lbl_title = QLabel(title)
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_title.setStyleSheet("font-weight: bold;")
        self.layout.addWidget(self.lbl_title)
        
        # Image Label
        self.lbl_img = QLabel()
        self.lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Permite que el label se encoja si es necesario
        self.lbl_img.setMinimumSize(10, 10) 
        # Background para distinguir el area
        self.lbl_img.setStyleSheet("background-color: #f0f0f0; border: 1px solid #ccc;")
        
        self.layout.addWidget(self.lbl_img)
        
        # Hasta que esté lista, un recuadro vacío con su forma
        self.proporcion = forma
    
    def reiniciar(self, hojas, forma):
        """Pasa a mostrar otra versión de la hoja. La anterior queda a la vista hasta que llegue"""
        if abs(forma - self.proporcion) > 0.001:
            self.pixmap = self.simulada = None
            self.lbl_img.clear()
        self.hojas, self.proporcion, self.lista = hojas, forma, False
        if self.pixmap is None:
            self.update_image()
        self.update()
    
    def paintEvent(self, event):
        # Solo se dibuja lo que está a la vista: es el momento de pedir la hoja
        if not self.lista:
            self.mostrar()
        super().paintEvent(event)
    
    def mostrar(self):
        """Muestra la hoja si ya está lista; si no, la pide"""
        caras = self.hojas.obtener(self.indice)
        if caras:
            self.lista = True
            cara = caras[self.cara]
            if isinstance(cara, bytes):
                self.simulada, self.pixmap = None, QPixmap()
                self.pixmap.loadFromData(cara, "PNG")
            else:
                self.simulada = cara
            self.update_image()
    
    def soltar(self):
        """Libera la imagen; al volver a verse se abre de nuevo. Conserva su tamaño, para no mover las demás"""
        self.lista, self.pixmap, self.simulada = False, None, None
        self.lbl_img.clear()
        
    def set_zoom(self, zoom):
        self.zoom = zoom
        self.update_image()
        
    def resizeEvent(self, event):
        self.update_image()
        super().resizeEvent(event)
        
    def showEvent(self, event):
        self.update_image()
        super().showEvent(event)
        
    def update_image(self):
        # Calcular ancho disponible en el widget contenedor
        available_w = self.width() - 20 
        if available_w <= 0: return
        
        # Ancho base (100% zoom)
        # Usamos un ancho base de referencia de la hoja real escalada a pantalla logica (ej. 595pt ~ 600px)
        # O usamos el ancho de la imagen original si es razonable.
        base_w = 600 # Ancho base "ideal" para visualización al 100%
        
        target_w = int(base_w * self.zoom)
        
        # Si el ancho calculado es mayor al disponible, restringirlo (responsive down)
        # Pero si es menor, mantenerlo chico (no estirar a full width)
        final_w = min(target_w, available_w)
        
        if self.simulada:
            self.pixmap = dibujar_cara(self.simulada, final_w, self.devicePixelRatioF())
            self.lbl_img.setPixmap(self.pixmap)
            self.lbl_img.setFixedSize(final_w, round(final_w * self.proporcion))
            return
        if not self.pixmap:
            self.lbl_img.setFixedSize(final_w, round(final_w * self.proporcion))
            return
        
        # Escalar pixmap manteniendo aspecto
        scaled = self.pixmap.scaledToWidth(final_w, Qt.TransformationMode.SmoothTransformation)
        self.lbl_img.setPixmap(scaled)
        
        # Fijar tamaño fijo en el label para que centre correctamente
        self.lbl_img.setFixedSize(scaled.size())
