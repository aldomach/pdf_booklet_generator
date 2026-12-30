"""
Elegir, guardar y borrar paletas de colores
"""
import json

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QInputDialog, QMessageBox, QPushButton, QVBoxLayout, QWidget

from core.cover_templates import COLORES
from core.palettes import PALETAS
from ui import preferencias

MEDIDA_MUESTRA = QSize(54, 16)
CLAVE = "paletas"
DEL_DISENO, SIN_GUARDAR = "Colores del diseño", "Mis colores (sin guardar)"


def paletas_propias():
    """Las que guardó el usuario; ignora las que no se puedan usar"""
    try:
        guardadas = json.loads(preferencias.abrir().value(CLAVE, "{}"))
        return {
            nombre: {clave: colores[clave] for clave in COLORES} for nombre, colores in guardadas.items()
            if all(QColor(colores[clave]).isValid() for clave in COLORES)
        }
    except (AttributeError, KeyError, TypeError, ValueError):
        return {}


def muestra(colores):
    """Ícono con los tres colores"""
    pixmap = QPixmap(MEDIDA_MUESTRA)
    pintor = QPainter(pixmap)
    ancho = MEDIDA_MUESTRA.width() // len(COLORES)
    for i, clave in enumerate(COLORES):
        pintor.fillRect(i * ancho, 0, ancho, MEDIDA_MUESTRA.height(), QColor(colores[clave]))
    pintor.setPen(QColor("gray"))
    pintor.drawRect(0, 0, MEDIDA_MUESTRA.width() - 1, MEDIDA_MUESTRA.height() - 1)
    pintor.end()
    icono = QIcon(pixmap)
    icono.addPixmap(pixmap, QIcon.Mode.Selected)  # Sin esto, Qt tiñe la muestra del renglón elegido
    return icono


class PalettePicker(QWidget):
    """Muestra qué paleta está en uso. Emite elegida con los colores de la que se elige"""
    
    elegida = Signal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.actuales = self.del_diseno = None
        self.sin_guardar = None  # Los últimos que no eran de ninguna paleta, para poder volver
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.combo = QComboBox()
        self.combo.setIconSize(MEDIDA_MUESTRA)
        self.combo.setMaxVisibleItems(24)
        self.combo.activated.connect(self._al_elegir)
        layout.addWidget(self.combo)
        fila = QHBoxLayout()
        self.btn_guardar = QPushButton("Guardar paleta...")
        self.btn_guardar.setToolTip("Guardar estos colores con un nombre, para usarlos en cualquier libro")
        self.btn_guardar.clicked.connect(self.guardar)
        self.btn_borrar = QPushButton("Borrar paleta")
        self.btn_borrar.setToolTip("Solo se pueden borrar las que guardaste")
        self.btn_borrar.clicked.connect(self.borrar)
        for boton in (self.btn_guardar, self.btn_borrar):
            boton.setAutoDefault(False)
            fila.addWidget(boton)
        layout.addLayout(fila)
    
    def mostrar(self, colores, del_diseno):
        """
        Args:
            colores: Los que se están usando
            del_diseno: Los originales de la plantilla elegida
        """
        colores = {clave: QColor(colores[clave]).name() for clave in COLORES}
        if (colores, del_diseno) == (self.actuales, self.del_diseno):
            return
        self.actuales, self.del_diseno = colores, dict(del_diseno)
        self._llenar()
    
    def _llenar(self):
        propias = paletas_propias()
        grupos = [{DEL_DISENO: self.del_diseno}, propias, PALETAS]
        conocidas = [colores for grupo in grupos for colores in grupo.values()]
        if self.actuales not in conocidas:
            self.sin_guardar = self.actuales
        if self.sin_guardar and self.sin_guardar not in conocidas:
            grupos.insert(1, {SIN_GUARDAR: self.sin_guardar})
        
        self.combo.clear()
        for grupo in grupos:
            if grupo and self.combo.count():
                self.combo.insertSeparator(self.combo.count())
            for nombre, colores in grupo.items():
                self.combo.addItem(muestra(colores), nombre, colores)
                self.combo.setItemData(self.combo.count() - 1, grupo is propias, Qt.ItemDataRole.UserRole + 1)
        self.combo.setCurrentIndex(next(
            i for i in range(self.combo.count()) if self.combo.itemData(i) == self.actuales
        ))
        self._actualizar_botones()
    
    def _actualizar_botones(self):
        self.btn_borrar.setEnabled(bool(self.combo.currentData(Qt.ItemDataRole.UserRole + 1)))
    
    def _al_elegir(self, indice):
        self.actuales = dict(self.combo.itemData(indice))
        self._actualizar_botones()
        self.elegida.emit(self.actuales)
    
    def guardar(self):
        """Guarda los colores en uso con un nombre"""
        nombre, aceptado = QInputDialog.getText(self, "Guardar paleta", "Nombre de la paleta:")
        nombre = nombre.strip()
        if not aceptado or not nombre:
            return
        if nombre in PALETAS or nombre in (DEL_DISENO, SIN_GUARDAR):
            QMessageBox.warning(self, "Nombre en uso", "Ese nombre es de una paleta de la aplicación. Elegí otro.")
            return
        propias = paletas_propias()
        if nombre in propias and QMessageBox.question(
            self, "Reemplazar paleta", f"Ya guardaste una paleta «{nombre}». ¿La reemplazo?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._escribir({**propias, nombre: self.actuales})
    
    def borrar(self):
        """Borra la paleta elegida; el libro conserva sus colores"""
        nombre = self.combo.currentText()
        if QMessageBox.question(
            self, "Borrar paleta", f"¿Borro la paleta «{nombre}»? Los colores de este libro no cambian."
        ) == QMessageBox.StandardButton.Yes:
            self._escribir({clave: colores for clave, colores in paletas_propias().items() if clave != nombre})
    
    def _escribir(self, propias):
        preferencias.abrir().setValue(CLAVE, json.dumps(propias, ensure_ascii=False))
        self._llenar()
