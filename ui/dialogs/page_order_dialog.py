"""
Ordenar páginas: arriba, las que van a formar el libro; abajo, otros PDF de donde traer más
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget
)

from core.image_utils import contar_paginas_pdf, pisa_alguno
from core.page_order import crear_pdf_ordenado
from core.pdf_loader import SEPARACION, Documento
from ui import messages, preferencias
from ui.file_dialogs import carpeta_inicial, filtro, guardar_como
from ui.page_source import ColaVisible
from ui.widgets.custom_widgets import permitir_maximizar
from ui.widgets.page_strip import FranjaPaginas, color_de

LIBRO = 0  # La primera franja
CONSERVAR, BORRAR = "Seguir y dejarlo", "Seguir y borrarlo"


class _Grupo(QWidget):
    """Una franja con su nombre y sus botones"""
    
    def __init__(self, ventana, indice, nombre, color=None):
        super().__init__()
        self.nombre, es_libro = nombre, indice == LIBRO
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        fila = QHBoxLayout()
        self.titulo = QLabel()
        self.titulo.setTextFormat(Qt.TextFormat.RichText)
        self.color = color
        fila.addWidget(self.titulo, 1)
        self.botones = {}
        for clave, texto, ayuda, funcion in (
            ("agregar", "Agregar al libro", "Copia las elegidas al libro, o todas si no hay ninguna elegida", ventana.agregar_al_libro),
            ("girar", "Girar", "Un cuarto de vuelta hacia la derecha a las elegidas", ventana.girar),
            ("quitar", "Quitar", "Saca las páginas elegidas (Supr). No cambia el archivo", ventana.quitar),
            ("cerrar", "Cerrar", "Saca este PDF de la ventana. Lo que ya pasaste al libro queda", ventana.cerrar_grupo)
        ):
            if es_libro and clave in ("agregar", "cerrar"):
                continue
            boton = self.botones[clave] = QPushButton(texto)
            boton.setToolTip(ayuda)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, f=funcion: f(indice))
            fila.addWidget(boton)
        layout.addLayout(fila)
        self.franja = FranjaPaginas(ventana.miniatura, en_renglones=es_libro)
        self.franja.soltadas.connect(lambda origen, filas, lugar: ventana.soltar(indice, origen, filas, lugar))
        self.franja.quitar_pedido.connect(lambda: ventana.quitar(indice))
        self.franja.itemSelectionChanged.connect(self.actualizar)
        layout.addWidget(self.franja)
    
    def actualizar(self):
        total, elegidas = self.franja.count(), len(self.franja.elegidas())
        marca = f"<span style='color: {self.color.name()};'>■</span> " if self.color else ""
        nombre = self.nombre.replace("&", "&amp;").replace("<", "&lt;")
        texto = f"{marca}<b>{nombre}</b> · {total} página{'s' * (total != 1)}"
        self.titulo.setText(texto + (f", {elegidas} elegida{'s' * (elegidas != 1)}" if elegidas else ""))
        for clave in ("girar", "quitar"):
            self.botones[clave].setEnabled(elegidas > 0)
        if "agregar" in self.botones:
            self.botones["agregar"].setText("Agregar al libro" if elegidas else "Agregar todo al libro")
            self.botones["agregar"].setEnabled(total > 0)


class PageOrderDialog(QDialog):
    """
    Al aceptar deja en 'ruta' el PDF que hay que usar para el libro, y en 'borrar' si el usuario
    pidió olvidar lo que iba por número de página. Nunca cambia los PDF que se abren.
    """
    
    def __init__(self, trabajos, archivo="", protegidos=(), quedan=(), se_borran=(), parent=None):
        """
        Args:
            archivo: El PDF que está abierto, o ""
            protegidos: Archivos que no se pueden pisar
            quedan, se_borran: Lo que ya está configurado por número de página, para avisar antes de
                cambiarlas: lo que se puede conservar, y lo que se pierde siempre al abrir otro PDF
        """
        super().__init__(parent)
        permitir_maximizar(self)
        self.setWindowTitle("Ordenar páginas")
        self.trabajos, self.archivo = trabajos, archivo if archivo and os.path.isfile(archivo) else ""
        self.protegidos, self.quedan, self.se_borran = list(protegidos), list(quedan), list(se_borran)
        self.ruta, self.borrar = None, False
        self.archivos, self.totales = [], []  # Solo crecen: cada página conserva su archivo
        self.estado = {LIBRO: ()}  # Grupo -> sus páginas. Cada cambio crea otro
        self.hechos, self.deshechos = [], []
        self.miniaturas = ColaVisible(
            trabajos, "miniaturas_ordenar", "Preparando miniaturas", self._convertir, por_tanda=8, limite=600, parent=self
        )
        self.init_ui()
        if self.archivo:
            self.estado = {LIBRO: self._todas(self._sumar_archivo(self.archivo))}
        self.inicial = self.estado
        self.mostrar()
    
    def init_ui(self):
        self.setMinimumSize(700, 500)
        self.resize(1150, 760)
        layout = QVBoxLayout(self)
        ayuda = QLabel(
            "Arrastrá las páginas para ordenarlas, o desde un PDF de abajo hasta el libro: se copian, y ese PDF queda "
            "entero. Para elegir varias, usá Ctrl o Mayús al hacer clic."
        )
        ayuda.setWordWrap(True)
        layout.addWidget(ayuda)
        
        self.division = QSplitter(Qt.Orientation.Vertical)
        self.division.setChildrenCollapsible(False)
        self.grupos = {LIBRO: _Grupo(self, LIBRO, "El libro")}
        self.grupos[LIBRO].franja.vacia = "Acá van las páginas del libro.\nAgregá un PDF para empezar."
        self.division.addWidget(self.grupos[LIBRO])
        
        abajo = QWidget()
        columna = QVBoxLayout(abajo)
        columna.setContentsMargins(0, 6, 0, 0)
        fila = QHBoxLayout()
        self.btn_sumar = QPushButton("Agregar otro PDF...")
        self.btn_sumar.setAutoDefault(False)
        self.btn_sumar.clicked.connect(self.elegir_archivos)
        fila.addWidget(self.btn_sumar)
        fila.addStretch()
        columna.addLayout(fila)
        self.lugar_grupos = QWidget()
        self.lista_grupos = QVBoxLayout(self.lugar_grupos)
        self.lista_grupos.setContentsMargins(0, 0, 4, 0)
        self.lista_grupos.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.lugar_grupos)
        columna.addWidget(scroll, 1)
        self.division.addWidget(abajo)
        self.division.setSizes([380, 260])
        layout.addWidget(self.division, 1)
        
        fila = QHBoxLayout()
        self.btn_deshacer, self.btn_rehacer = QPushButton("Deshacer"), QPushButton("Rehacer")
        for boton, tecla, de, a in (
            (self.btn_deshacer, "Ctrl+Z", self.hechos, self.deshechos), (self.btn_rehacer, "Ctrl+Y", self.deshechos, self.hechos)
        ):
            boton.setToolTip(tecla)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, d=de, h=a: self.volver(d, h))
            QShortcut(QKeySequence(tecla), self).activated.connect(boton.click)
            fila.addWidget(boton)
        self.label_estado = QLabel()
        fila.addWidget(self.label_estado, 1, Qt.AlignmentFlag.AlignCenter)
        self.btn_crear, self.btn_cancelar = QPushButton("Usar para el libro..."), QPushButton("Cancelar")
        self.btn_crear.setToolTip("Crea un PDF nuevo con estas páginas y lo abre para hacer el libro")
        self.btn_crear.clicked.connect(self.crear)
        self.btn_cancelar.setAutoDefault(False)
        self.btn_cancelar.clicked.connect(self.reject)
        fila.addWidget(self.btn_crear)
        fila.addWidget(self.btn_cancelar)
        layout.addLayout(fila)
        self.miniaturas.llego.connect(self._redibujar)
    
    # Archivos y miniaturas
    def _sumar_archivo(self, ruta):
        """Retorna el número que identifica al archivo; el mismo si ya estaba"""
        ruta = os.path.abspath(ruta)
        if ruta not in self.archivos:
            self.totales.append(contar_paginas_pdf(ruta))
            self.archivos.append(ruta)
        return self.archivos.index(ruta)
    
    def _todas(self, archivo):
        return tuple((archivo, numero, 0) for numero in range(1, self.totales[archivo] + 1))
    
    def miniatura(self, archivo, numero):
        return self.miniaturas.obtener(SEPARACION * (archivo + 1) + numero)
    
    def _convertir(self, claves):
        documento, imagenes = Documento("", list(self.archivos)), {}
        try:
            imagenes = documento.convertir(claves, dpi=20)
        except Exception:
            for clave in claves:  # Que una dañada no deje sin ver a las otras
                try:
                    imagenes.update(documento.convertir([clave], dpi=20))
                except Exception:
                    pass
        return {clave: imagenes.get(clave) for clave in claves}
    
    def _redibujar(self, _clave):
        for grupo in self.grupos.values():
            grupo.franja.viewport().update()
    
    def elegir_archivos(self):
        recordar = preferencias.abrir().value("pdf/recordar_carpeta", False, type=bool)
        carpeta = os.path.dirname(self.archivos[-1]) if self.archivos else carpeta_inicial("pdf/carpeta", recordar)
        rutas, _ = QFileDialog.getOpenFileNames(self, "Agregar PDF", carpeta, filtro("Archivos PDF", "pdf"))
        self.agregar_archivos(rutas)
    
    def agregar_archivos(self, rutas):
        """Suma una franja por PDF. Si todavía no hay libro, el primero es la base"""
        estado, fallaron = dict(self.estado), []
        for ruta in rutas:
            try:
                archivo = self._sumar_archivo(ruta)
            except Exception as e:
                fallaron.append(f"{os.path.basename(ruta)}: {e}")
                continue
            if not estado[LIBRO] and len(estado) == 1 and not self.hechos:
                estado[LIBRO] = self._todas(archivo)
                continue
            indice = max(self.grupos) + 1
            grupo = self.grupos[indice] = _Grupo(self, indice, os.path.basename(ruta), color_de(archivo))
            grupo.titulo.setToolTip(ruta)
            self.lista_grupos.insertWidget(self.lista_grupos.count() - 1, grupo)
            estado[indice] = self._todas(archivo)
        self.cambiar(estado)
        if fallaron:
            QMessageBox.warning(self, "Advertencia", "No se pudieron abrir:\n" + "\n".join(fallaron))
    
    # Cambios
    def cambiar(self, estado, grupo=None, elegidas=()):
        """Pasa a otro estado, que se puede deshacer. En 'grupo' quedan seleccionadas esas filas"""
        if estado != self.estado:
            self.hechos.append(self.estado)
            self.deshechos.clear()
            self.estado = estado
        self.mostrar({grupo: elegidas})
    
    def volver(self, de, a):
        if de:
            a.append(self.estado)
            self.estado = de.pop()
            self.mostrar(dict.fromkeys(self.grupos, ()))
    
    def mostrar(self, elegidas=None):
        for indice, grupo in self.grupos.items():
            grupo.setVisible(indice in self.estado)
            grupo.franja.mostrar(self.estado.get(indice, ()), (elegidas or {}).get(indice))
            grupo.actualizar()
        self.btn_deshacer.setEnabled(bool(self.hechos))
        self.btn_rehacer.setEnabled(bool(self.deshechos))
        self.btn_crear.setEnabled(bool(self.estado[LIBRO]))
    
    def soltar(self, destino, origen, filas, lugar):
        """Dentro de la misma franja se mueven; desde otra, se copian"""
        propia = origen is self.grupos[destino].franja
        paginas = list(self.estado[destino])
        nuevas = [origen.paginas()[fila] for fila in filas]
        if propia:
            paginas = [p for i, p in enumerate(paginas) if i not in filas]
            lugar -= sum(fila < lugar for fila in filas)
        paginas[lugar:lugar] = nuevas
        self.cambiar({**self.estado, destino: tuple(paginas)}, destino, range(lugar, lugar + len(nuevas)))
    
    def agregar_al_libro(self, indice):
        """Van después de la última elegida en el libro, o al final"""
        franja, libro = self.grupos[indice].franja, self.grupos[LIBRO].franja
        filas, elegidas = franja.elegidas() or list(range(franja.count())), libro.elegidas()
        self.soltar(LIBRO, franja, filas, elegidas[-1] + 1 if elegidas else libro.count())
        libro.scrollToItem(libro.item(libro.elegidas()[-1]))
    
    def girar(self, indice):
        filas = self.grupos[indice].franja.elegidas()
        self.cambiar({**self.estado, indice: tuple(
            (archivo, numero, (giro + 90) % 360) if i in filas else (archivo, numero, giro)
            for i, (archivo, numero, giro) in enumerate(self.estado[indice])
        )}, indice, filas)
    
    def quitar(self, indice):
        filas = self.grupos[indice].franja.elegidas()
        self.cambiar({
            **self.estado, indice: tuple(p for i, p in enumerate(self.estado[indice]) if i not in filas)
        }, indice)
    
    def cerrar_grupo(self, indice):
        self.cambiar({clave: paginas for clave, paginas in self.estado.items() if clave != indice})
    
    # Resultado
    def entero(self):
        """Si el libro es un PDF tal como está, su ruta: no hace falta crear otro"""
        libro = self.estado[LIBRO]
        archivo = libro[0][0]
        return self.archivos[archivo] if libro == self._todas(archivo) else None
    
    def crear(self):
        """Crea el PDF con las páginas de la primera franja"""
        entero = self.entero()
        if entero and self.archivo and entero == os.path.abspath(self.archivo):
            super().reject()  # Quedó como estaba
            return
        if self.archivo and (self.quedan or self.se_borran):
            avisos = ["Hay opciones que van por número de página, y las páginas van a cambiar de lugar."]
            if self.quedan:
                avisos.append(f"Podés dejar o borrar: {' y '.join(self.quedan)}. Si lo dejás, revisalo después.")
            if self.se_borran:
                avisos.append(f"Se borra siempre, como al abrir otro PDF: {' y '.join(self.se_borran)}.")
            respuesta = messages.preguntar(
                self, "Ordenar páginas", "\n\n".join(avisos), *((CONSERVAR, BORRAR) if self.quedan else ("Seguir",))
            )
            if respuesta is None:
                return
            self.borrar = respuesta == BORRAR
        if entero:
            self.ruta = entero
            self.accept()
            return
        ruta = guardar_como(self, "Guardar el PDF ordenado", self.nombre_sugerido(), "Archivos PDF", "pdf")
        if not ruta:
            return
        if pisa_alguno([ruta], [*self.archivos, *self.protegidos]):
            QMessageBox.warning(self, "Advertencia", "Ese archivo lo usa el libro. Elegí otro nombre.")
            return
        paginas = [(self.archivos[archivo], numero, giro) for archivo, numero, giro in self.estado[LIBRO]]
        
        def terminar(como_imagen):
            if como_imagen:
                QMessageBox.information(
                    self, "PDF creado", "Estos PDF no dejan copiar sus páginas; van como imagen:\n" + "\n".join(como_imagen)
                )
            self.ruta = ruta
            self.accept()
        
        def fallar(error):
            self.trabar(False)
            QMessageBox.critical(self, "Error", f"No se pudo crear el PDF:\n{error}")
        
        self.trabar(True)
        self.trabajos.empezar(
            "ordenar", "Creando el PDF ordenado", lambda hilo: crear_pdf_ordenado(paginas, ruta, hilo.informar),
            terminar, fallar, lambda: self.trabar(False)
        )
    
    def trabar(self, trabada):
        """Mientras se crea el PDF solo se puede cancelar"""
        for control in (self.division, self.btn_crear):
            control.setEnabled(not trabada)
        self.btn_deshacer.setEnabled(not trabada and bool(self.hechos))
        self.btn_rehacer.setEnabled(not trabada and bool(self.deshechos))
        self.label_estado.setText("Creando el PDF..." if trabada else "")
    
    def nombre_sugerido(self):
        """Al lado del PDF base, con un nombre que no exista"""
        base = os.path.splitext(self.archivo or self.archivos[self.estado[LIBRO][0][0]])[0]
        base = base if base.endswith("_ordenado") else base + "_ordenado"
        ruta, n = base + ".pdf", 2
        while os.path.exists(ruta):
            ruta, n = f"{base}_{n}.pdf", n + 1
        return ruta
    
    def reject(self):
        """Si se está creando el PDF, cancela eso; si no, cierra, y pregunta si se pierde trabajo"""
        if self.trabajos.activo("ordenar"):
            self.trabajos.cancelar("ordenar")
        elif self.estado[LIBRO] == self.inicial[LIBRO] or messages.preguntar(
            self, "Ordenar páginas", "Se pierde el orden que armaste. No se borra ningún archivo.", "Salir sin usarlo"
        ):
            super().reject()
    
    def done(self, resultado):
        self.miniaturas.cerrar()
        super().done(resultado)
