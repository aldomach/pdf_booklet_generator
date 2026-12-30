"""
Texto nítido: coloca en las hojas las páginas originales del PDF, sin convertirlas en imagen.

Los formatos dibujan igual que siempre: una PaginaVectorial se comporta como una imagen, pero en
lugar de dibujarse anota dónde iba. Al final, 'incrustar' agrega ahí las páginas de verdad.
"""
import math

import pypdf
from PIL import Image
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject

from .image_transform_utils import PROPORCION_PAGINA, tamano_pagina, ubicar_imagen


class NoSePuedeIncrustar(Exception):
    """El PDF no permite reusar sus páginas; hay que convertirlas en imagen"""


# Matrices (a, b, c, d, e, f) como las usa PDF: x' = a x + c y + e; y' = b x + d y + f
def combinar(primera, segunda):
    """Matriz que aplica 'primera' y después 'segunda'"""
    a, b, c, d, e, f = primera
    A, B, C, D, E, F = segunda
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)


def aplicar(matriz, punto):
    a, b, c, d, e, f = matriz
    x, y = punto
    return a * x + c * y + e, b * x + d * y + f


def mover(x, y):
    return 1, 0, 0, 1, x, y


class PaginaVectorial:
    """Página del PDF que se puede girar y dibujar como si fuera una imagen"""
    
    def __init__(self, numero, size, matriz, recorte, registro, convertir):
        """
        Args:
            size: Ancho y alto
            matriz: Lleva de la página original a este rectángulo (con el origen abajo)
            recorte: Puntos del contorno visible, en este rectángulo
            registro: Lista donde anotar lo que se dibuja: (hoja, número, matriz, recorte)
            convertir: Función sin argumentos que la da como imagen, para prolongar sus bordes
        """
        self.numero, self.size, self.matriz, self.recorte = numero, size, matriz, recorte
        self.registro, self.convertir = registro, convertir
        self.info = {}
    
    def _transformar(self, matriz, size):
        otra = PaginaVectorial(
            self.numero, size, combinar(self.matriz, matriz), [aplicar(matriz, p) for p in self.recorte],
            self.registro, self.convertir
        )
        otra.info = self.info
        return otra
    
    def rotate(self, grados, expand=True):
        """Gira en sentido antihorario, de a cuartos de vuelta"""
        w, h = self.size
        cuartos = round(grados / 90) % 4
        matriz = ((1, 0, 0, 1, 0, 0), (0, 1, -1, 0, h, 0), (-1, 0, 0, -1, w, h), (0, -1, 1, 0, 0, w))[cuartos]
        return self._transformar(matriz, (h, w) if cuartos % 2 else (w, h))
    
    def transpose(self, metodo):
        return self.rotate({Image.ROTATE_90: 90, Image.ROTATE_180: 180, Image.ROTATE_270: 270}[metodo])
    
    def dibujar(self, canvas, x, y, ancho, alto):
        """Anota que va en ese lugar de la hoja actual"""
        w, h = self.size
        en_hoja = combinar((ancho / w, 0, 0, alto / h, x, y), canvas._currentMatrix)
        self.registro.append((
            canvas.getPageNumber() - 1, self.numero, combinar(self.matriz, en_hoja),
            [aplicar(en_hoja, p) for p in self.recorte]
        ))


class FuenteVectorial:
    """Lee las páginas originales de los archivos de un Documento (ver pdf_loader)"""
    
    def __init__(self, documento, separacion):
        self.documento, self.separacion = documento, separacion
        self.lectores = {}
        self.abrir(0)
    
    def abrir(self, indice):
        """Lector de un archivo: 0 es el PDF original, y el resto, los insertados"""
        if indice not in self.lectores:
            ruta = self.documento.extras[indice - 1] if indice else self.documento.archivo
            try:
                lector = pypdf.PdfReader(ruta)
                if lector.is_encrypted and not lector.decrypt(""):
                    raise NoSePuedeIncrustar("El PDF tiene contraseña.")
                len(lector.pages)
            except NoSePuedeIncrustar:
                raise
            except Exception as e:
                raise NoSePuedeIncrustar(str(e))
            self.lectores[indice] = lector
        return self.lectores[indice]
    
    def sirve(self, numero):
        """
        True si se puede usar la página original. No las imágenes insertadas, ni las páginas con
        notas o formularios completados: eso no es parte de la página y se perdería.
        """
        indice = numero // self.separacion
        if indice and not self.documento.extras[indice - 1].lower().endswith(".pdf"):
            return False
        try:
            notas = [nota.get_object() for nota in self.original(numero).get("/Annots", ArrayObject()).get_object()]
        except Exception as e:
            raise NoSePuedeIncrustar(str(e))
        OCULTA = 2
        return not any("/AP" in nota and not int(nota.get("/F", 0)) & OCULTA for nota in notas)
    
    def original(self, numero):
        return self.abrir(numero // self.separacion).pages[numero % self.separacion - 1]
    
    def pagina(self, numero, ajuste, registro, convertir, proporcion=PROPORCION_PAGINA):
        """
        Crea la página ya ubicada en su lugar, con los ajustes elegidos: la misma cuenta que
        apply_image_adjustments.
        """
        original = self.original(numero)
        caja = original.cropbox
        izquierda, abajo = float(caja.left), float(caja.bottom)
        w, h = float(caja.width), float(caja.height)
        giro = int(original.get("/Rotate", 0) or 0) % 360
        
        # Enderezar: algunas páginas se guardan giradas (en sentido horario)
        derecha = PaginaVectorial(numero, (w, h), mover(-izquierda, -abajo), [], registro, convertir).rotate(-giro)
        w, h = derecha.size
        
        ajuste = ajuste or {}
        marco = tamano_pagina(w, h, proporcion)
        escala, dx, dy = ubicar_imagen(w, h, *marco, ajuste)
        angulo = math.radians(-ajuste.get("rotation", 0))
        seno, coseno = math.sin(angulo), math.cos(angulo)
        matriz = mover(-w / 2, -h / 2)
        for paso in (
            (-escala if ajuste.get("flip_h") else escala, 0, 0, -escala if ajuste.get("flip_v") else escala, 0, 0),
            (coseno, seno, -seno, coseno, 0, 0),
            mover(marco[0] / 2 + dx, marco[1] / 2 - dy)
        ):
            matriz = combinar(matriz, paso)
        lugar = derecha._transformar(matriz, marco)
        lugar.recorte = [(0, 0), (marco[0], 0), marco, (0, marco[1])]
        return lugar


def incrustar(pdf, registro, fuente, avance=lambda: None):
    """Agrega al PDF ya dibujado las páginas anotadas, debajo de las líneas y los números"""
    try:
        with open(pdf, "rb") as f:
            hojas = pypdf.PdfReader(f)
            writer = pypdf.PdfWriter()
            for hoja in hojas.pages:
                writer.add_page(hoja)
            
            por_hoja, formularios = {}, {}
            for indice, *datos in registro:
                por_hoja.setdefault(indice, []).append(datos)
            for indice, colocadas in por_hoja.items():
                hoja = writer.pages[indice]
                recursos = DictionaryObject(hoja["/Resources"].get_object())
                objetos = DictionaryObject(recursos["/XObject"].get_object() if "/XObject" in recursos else {})
                instrucciones = []
                for numero, matriz, recorte in colocadas:
                    avance()
                    if numero not in formularios:
                        formularios[numero] = writer._add_object(
                            _como_formulario(fuente.original(numero), writer)
                        )
                    nombre = f"/Pagina{numero}"
                    objetos[NameObject(nombre)] = formularios[numero]
                    camino = " ".join(
                        f"{x:.3f} {y:.3f} {'l' if i else 'm'}" for i, (x, y) in enumerate(recorte)
                    )
                    valores = " ".join(f"{v:.6f}" for v in matriz)
                    instrucciones.append(f"q {camino} h W n {valores} cm {nombre} Do Q")
                recursos[NameObject("/XObject")] = objetos
                hoja[NameObject("/Resources")] = recursos
                contenido = DecodedStreamObject()
                contenido.set_data("\n".join(instrucciones).encode("ascii") + b"\n" + hoja.get_contents().get_data())
                hoja[NameObject("/Contents")] = writer._add_object(contenido.flate_encode())
            
            with open(pdf + ".tmp", "wb") as f_out:
                writer.write(f_out)
    except (NoSePuedeIncrustar, OSError):
        raise
    except Exception as e:
        raise NoSePuedeIncrustar(str(e))


def _como_formulario(pagina, writer):
    """
    Convierte una página en un objeto que se puede dibujar dentro de otra. Lo que usa (letras,
    imágenes) se copia al archivo nuevo una sola vez, aunque lo compartan varias páginas.
    """
    contenido = pagina.get_contents()
    formulario = DecodedStreamObject()
    formulario.set_data(contenido.get_data() if contenido is not None else b"")
    formulario = formulario.flate_encode()
    caja = pagina.cropbox
    formulario.update({
        NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
        NameObject("/BBox"): ArrayObject(
            FloatObject(float(v)) for v in (caja.left, caja.bottom, caja.right, caja.top)
        ),
        NameObject("/Resources"): pagina.get("/Resources", DictionaryObject()).get_object().clone(writer)
    })
    if "/Group" in pagina:
        formulario[NameObject("/Group")] = pagina["/Group"].get_object().clone(writer)
    return formulario
