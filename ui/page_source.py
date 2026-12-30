"""
Contenido de las vistas previas: se convierte en segundo plano, y solo lo que se está viendo
"""
from collections import OrderedDict

from PySide6.QtCore import QObject, QTimer, Signal

from core.image_transform_utils import PROPORCION_PAGINA
from core.pdf_loader import BLOQUE, ubicar


class ColaVisible(QObject):
    """
    Consigue elementos a pedido, de a tandas. Lo último que se pidió va primero: es lo que el
    usuario tiene adelante. Recuerda lo que ya consiguió.
    """
    llego = Signal(int)  # clave del elemento
    
    def __init__(self, trabajos, nombre, texto, producir, por_tanda, limite=None, parent=None):
        """
        Args:
            producir: Función (lista de claves) -> diccionario clave (int) -> resultado. Corre en
                      segundo plano
            limite: Cuántos resultados recordar; None para todos
        """
        super().__init__(parent)
        self.trabajos, self.nombre, self.texto = trabajos, nombre, texto
        self.producir, self.por_tanda, self.limite = producir, por_tanda, limite
        self.hechos = OrderedDict()
        self.nuevos, self.pendientes = [], []
        self.fallo = None
        self.cerrada = self.trabajando = False
        self.espera = QTimer(self)
        self.espera.setSingleShot(True)
        self.espera.timeout.connect(self._seguir)
    
    def obtener(self, clave):
        """Retorna el elemento, o None si todavía no está; en ese caso lo pide"""
        if clave in self.hechos:
            self.hechos.move_to_end(clave)
            return self.hechos[clave]
        if clave not in self.nuevos and not self.cerrada and self.fallo is None:
            self.nuevos.append(clave)
            self.espera.start()
        return None
    
    def cerrar(self):
        """Abandona lo pendiente; no se puede volver a usar"""
        self.cerrada = True
        self.nuevos, self.pendientes = [], []
        self.trabajos.cancelar(self.nombre)
    
    def _seguir(self):
        self.pendientes = self.nuevos + [c for c in self.pendientes if c not in self.nuevos]
        self.nuevos = []
        if self.trabajando or self.cerrada:
            return  # Sigue al terminar la tanda actual
        tanda = [c for c in self.pendientes if c not in self.hechos][:self.por_tanda]
        if not tanda:
            self.pendientes = []
            return
        self.pendientes = [c for c in self.pendientes if c not in tanda]
        
        def producir(hilo):
            hilo.informar(0, 0)
            return self.producir(tanda)
        
        self.trabajando = True
        self.trabajos.empezar(self.nombre, self.texto, producir, self._recibir, self._fallar, self._cancelada)
    
    def _recibir(self, resultados):
        self.trabajando = False
        self.hechos.update(resultados)
        while self.limite and len(self.hechos) > self.limite:
            self.hechos.popitem(last=False)
        for clave in resultados:
            self.llego.emit(clave)
        self.espera.start()
    
    def _fallar(self, error):
        self.trabajando = False
        self.fallo = error
        self.trabajos.fallo.emit(self.texto, str(error))
    
    def _cancelada(self):
        self.trabajando = False
        # Lo que siga a la vista se vuelve a pedir al redibujarse
        self.pendientes = []


class FuentePaginas(QObject):
    """Páginas del PDF abierto, para todas las vistas previas"""
    
    llego = Signal(int)  # número de página
    MEMORIA = 160e6  # Bytes para las páginas convertidas; ubicadas ocupan aparte, y son menos
    UBICADAS = 12
    
    def __init__(self, trabajos, documento, total, dpi, ajuste, parent=None, proporcion=PROPORCION_PAGINA):
        super().__init__(parent)
        self.proporcion = proporcion  # Forma de las páginas del libro: alto / ancho
        self.trabajos, self.documento, self.total = trabajos, documento, total
        self.ajuste = dict(ajuste)
        self.ubicadas = {}
        self.anteriores = {}  # Se muestran mientras llegan las de otra calidad
        self.paginas = self.miniaturas = None
        self.set_dpi(dpi)
        self._crear_miniaturas()
    
    def set_dpi(self, dpi):
        """Cambia la calidad"""
        self.anteriores = self.ubicadas
        # Una A4 a esa calidad, en color. Siempre tienen que entrar varias tandas
        limite = max(20, min(60, int(self.MEMORIA / (8.27 * dpi * 11.7 * dpi * 3))))
        self.ubicadas = {}
        if self.paginas:
            self.paginas.cerrar()
        self.paginas = ColaVisible(
            self.trabajos, "paginas", "Preparando páginas",
            lambda numeros: self.documento.convertir(numeros, dpi),
            por_tanda=8, limite=limite, parent=self
        )
        self.paginas.llego.connect(self.llego)
    
    def set_ajuste(self, ajuste):
        """Cambia giro, escala, etc. No hace falta convertir de nuevo"""
        self.ajuste = dict(ajuste)
        self.ubicadas, self.anteriores = {}, {}
        self._crear_miniaturas()
    
    def set_proporcion(self, proporcion):
        """Cambia la forma de las páginas. No hace falta convertir de nuevo"""
        if abs(proporcion - self.proporcion) > 1e-6:
            self.proporcion = proporcion
            self.set_ajuste(self.ajuste)
    
    def _crear_miniaturas(self):
        if self.miniaturas:
            self.miniaturas.cerrar()
        ajuste, proporcion = self.ajuste, self.proporcion
        
        def producir(numeros):
            paginas = self.documento.convertir(numeros, dpi=20)
            return {n: ubicar(imagen, n, ajuste, proporcion) for n, imagen in paginas.items()}
        
        self.miniaturas = ColaVisible(
            self.trabajos, "miniaturas", "Preparando miniaturas", producir, por_tanda=BLOQUE, parent=self
        )
    
    def original(self, numero):
        """Página sin ajustes, o None si todavía no está (y la pide)"""
        return self.paginas.obtener(numero)
    
    def imagen(self, numero):
        """Página con los ajustes, o None si todavía no está (y la pide)"""
        original = self.paginas.obtener(numero)
        if original is None:
            return self.anteriores.get(numero)
        if numero not in self.ubicadas:
            self.anteriores.pop(numero, None)
            if len(self.ubicadas) >= self.UBICADAS:
                self.ubicadas.pop(next(iter(self.ubicadas)))
            self.ubicadas[numero] = ubicar(original, numero, self.ajuste, self.proporcion)
        return self.ubicadas[numero]
    
    def adelantar(self, numeros):
        """Pide páginas que probablemente se vean después"""
        for numero in numeros:
            self.paginas.obtener(numero)
    
    def cerrar(self):
        self.paginas.cerrar()
        self.miniaturas.cerrar()
