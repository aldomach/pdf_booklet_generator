"""
Trabajos en segundo plano: la ventana sigue respondiendo mientras corren
"""
import logging
import threading

from PySide6.QtCore import QObject, QThread, Signal


class Cancelado(Exception):
    """El usuario canceló el trabajo, o empezó otro igual que lo reemplaza"""


class _Hilo(QThread):
    avance = Signal(int, int)
    
    def __init__(self, funcion, parent):
        super().__init__(parent)
        self.funcion = funcion
        self.cancelar = threading.Event()
        self.resultado = self.error = None
    
    def run(self):
        try:
            self.resultado = self.funcion(self)
        except Cancelado:
            pass
        except Exception as e:
            logging.error(f"Error en segundo plano: {e}", exc_info=True)
            self.error = e
    
    def informar(self, hecho, total):
        """Lo llama el trabajo a cada paso: avisa el avance y corta si se canceló"""
        if self.cancelar.is_set():
            raise Cancelado()
        self.avance.emit(hecho, total)


class Trabajos(QObject):
    """
    Corre funciones en segundo plano, una por clave: empezar otra con la misma clave cancela la
    anterior. Todas las señales y respuestas llegan en el hilo de la ventana.
    """
    empezo = Signal(str, str)         # clave, texto
    avanzo = Signal(str, int, int)    # clave, hecho, total (0 si no se sabe)
    termino = Signal(str)
    fallo = Signal(str, str)          # qué se estaba haciendo, error
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.actuales = {}
        self.vivos = set()
        self.cerrado = False
    
    def empezar(self, clave, texto, funcion, al_terminar, al_fallar=None, al_cancelar=None):
        """
        Args:
            funcion: Recibe el hilo; conviene que llame hilo.informar(hecho, total) seguido.
                     No puede tocar la ventana
            al_terminar: Recibe lo que retorna la función
        """
        if self.cerrado:
            return  # La ventana se está yendo: no hay a quién mostrarle nada
        self.cancelar(clave)
        hilo = _Hilo(funcion, self)
        self.actuales[clave] = hilo
        self.vivos.add(hilo)
        
        def vigente():
            return self.actuales.get(clave) is hilo and not hilo.cancelar.is_set()
        
        def al_final():
            self.vivos.discard(hilo)
            hilo.deleteLater()
            es_actual = self.actuales.get(clave) is hilo
            if es_actual:
                del self.actuales[clave]
                self.termino.emit(clave)
            if hilo.cancelar.is_set():
                if al_cancelar and es_actual:
                    al_cancelar()
            elif hilo.error is not None:
                if al_fallar:
                    al_fallar(hilo.error)
            else:
                al_terminar(hilo.resultado)
        
        # Los puentes viven en el hilo de la ventana: así las respuestas corren ahí
        hilo.avance.connect(
            _Puente(lambda n, total: vigente() and self.avanzo.emit(clave, n, total), hilo).correr
        )
        hilo.finished.connect(_Puente(al_final, hilo).correr)
        self.empezo.emit(clave, texto)
        hilo.start()
    
    def activo(self, clave):
        return clave in self.actuales
    
    def cancelar(self, clave):
        if clave in self.actuales:
            self.actuales[clave].cancelar.set()
    
    def cerrar(self):
        """Cancela todo, espera a que termine y no acepta más; para usar al cerrar la app"""
        self.cerrado = True
        for hilo in list(self.vivos):
            hilo.cancelar.set()
        for hilo in list(self.vivos):
            hilo.wait()


class _Puente(QObject):
    def __init__(self, funcion, parent):
        super().__init__(parent)
        self.funcion = funcion
    
    def correr(self, *args):
        self.funcion(*args)
