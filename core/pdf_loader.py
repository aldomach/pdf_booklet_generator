"""
Conversión de páginas de un PDF a imágenes: solo las que hacen falta, y en paralelo
"""
import os
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageOps
from pdf2image import convert_from_path

from .image_transform_utils import PROPORCION_PAGINA, ajuste_de, apply_image_adjustments

# Con más hilos no mejora: el resto del tiempo se va en leer las imágenes
HILOS = min(4, os.cpu_count() or 1)
PAGINAS_POR_HILO = 4
BLOQUE = HILOS * PAGINAS_POR_HILO


def convertir_paginas(archivo, numeros, dpi):
    """Convierte las páginas pedidas (desde 1). Retorna un diccionario número -> imagen"""
    tramos = []
    for numero in sorted(set(numeros)):
        if tramos and numero == tramos[-1][-1] + 1 and len(tramos[-1]) < PAGINAS_POR_HILO:
            tramos[-1].append(numero)
        else:
            tramos.append([numero])
    
    def convertir(tramo):
        return zip(tramo, convert_from_path(
            archivo, dpi=dpi, first_page=tramo[0], last_page=tramo[-1], use_cropbox=True  # Lo que muestra un visor
        ))
    
    with ThreadPoolExecutor(HILOS) as hilos:
        return {numero: imagen for parte in hilos.map(convertir, tramos) for numero, imagen in parte}


# Las páginas de otros archivos se numeran desde acá: archivo k, página p -> SEPARACION * (k + 1) + p
SEPARACION = 100000


class Documento:
    """
    El PDF del libro más los archivos de donde se insertan páginas, como si fuera uno solo.
    
    'extras' es una lista de rutas que solo crece: así cada página conserva siempre su número.
    """
    def __init__(self, archivo, extras=()):
        self.archivo, self.extras = archivo, extras
    
    def convertir(self, numeros, dpi):
        """Como convertir_paginas, con páginas de cualquiera de los archivos"""
        por_archivo = {}
        for numero in numeros:
            por_archivo.setdefault(numero // SEPARACION, []).append(numero % SEPARACION)
        imagenes = {}
        for indice, paginas in por_archivo.items():
            ruta = self.extras[indice - 1] if indice else self.archivo
            if ruta.lower().endswith(".pdf"):
                convertidas = convertir_paginas(ruta, paginas, dpi)
            else:
                convertidas = {pagina: abrir_como_pagina(ruta, dpi) for pagina in paginas}
            imagenes.update({indice * SEPARACION + p: imagen for p, imagen in convertidas.items()})
        return imagenes


def es_del_libro(numero):
    """True si la página es del PDF original y no de un archivo insertado"""
    return numero < SEPARACION


def ubicar(imagen, numero, ajuste, proporcion=PROPORCION_PAGINA):
    """Coloca una página; los ajustes de "Ajustar PDF" valen solo para el PDF original"""
    return apply_image_adjustments(imagen, ajuste_de(ajuste, numero) if es_del_libro(numero) else None, proporcion)


def abrir_como_pagina(ruta, dpi):
    """Abre una imagen, no más grande que una A4 a esa calidad"""
    with Image.open(ruta) as original:
        imagen = ImageOps.exif_transpose(original)
        imagen.thumbnail((round(11.7 * dpi), round(11.7 * dpi)))
        return imagen.copy()


class PaginaPdf:
    """
    Página del PDF original que todavía no se convirtió. Ocupa el lugar de la imagen mientras
    se arma el libro, para convertirla recién cuando se va a ver o a dibujar.
    """
    def __init__(self, numero, size=(1240, 1754)):
        self.numero = numero
        self.size = size
        self.info = {}


class PaginasBajoDemanda(list):
    """Lista de páginas que consigue cada imagen recién cuando se dibuja"""
    
    def __init__(self, paginas, conseguir):
        """
        Args:
            conseguir: Función (página, índice) -> imagen
        """
        super().__init__(paginas)
        self.conseguir = conseguir
    
    def __getitem__(self, indice):
        return self.conseguir(super().__getitem__(indice), indice)


class ConversorPorBloques:
    """
    Consigue las páginas para generar el libro completo. Los formatos dibujan en orden de
    pliego, siempre dentro de una firma (hasta 32 páginas): por eso alcanza con recordar unos
    pocos bloques, sin tener todo el libro en memoria.
    """
    BLOQUES_EN_MEMORIA = 5
    
    def __init__(self, documento, total, dpi, ajuste, proporcion=PROPORCION_PAGINA):
        self.documento, self.total, self.dpi, self.ajuste = documento, total, dpi, ajuste
        self.proporcion = proporcion
        self.bloques = OrderedDict()
    
    def __call__(self, numero):
        if not es_del_libro(numero):
            return ubicar(self.documento.convertir([numero], self.dpi)[numero], numero, None, self.proporcion)
        bloque = (numero - 1) // BLOQUE
        if bloque in self.bloques:
            self.bloques.move_to_end(bloque)
        else:
            primera = bloque * BLOQUE + 1
            self.bloques[bloque] = self.documento.convertir(
                range(primera, min(self.total, primera + BLOQUE - 1) + 1), self.dpi
            )
            if len(self.bloques) > self.BLOQUES_EN_MEMORIA:
                self.bloques.popitem(last=False)
        return ubicar(self.bloques[bloque][numero], numero, self.ajuste, self.proporcion)
