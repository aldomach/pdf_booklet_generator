"""
Conversión de páginas de un PDF a imágenes: solo las que hacen falta, y en paralelo
"""
import os
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from pdf2image import convert_from_path

from .image_transform_utils import apply_image_adjustments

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
        return zip(tramo, convert_from_path(archivo, dpi=dpi, first_page=tramo[0], last_page=tramo[-1]))
    
    with ThreadPoolExecutor(HILOS) as hilos:
        return {numero: imagen for parte in hilos.map(convertir, tramos) for numero, imagen in parte}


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
    
    def __init__(self, archivo, total, dpi, ajuste):
        self.archivo, self.total, self.dpi, self.ajuste = archivo, total, dpi, ajuste
        self.bloques = OrderedDict()
    
    def __call__(self, numero):
        bloque = (numero - 1) // BLOQUE
        if bloque in self.bloques:
            self.bloques.move_to_end(bloque)
        else:
            primera = bloque * BLOQUE + 1
            self.bloques[bloque] = convertir_paginas(
                self.archivo, range(primera, min(self.total, primera + BLOQUE - 1) + 1), self.dpi
            )
            if len(self.bloques) > self.BLOQUES_EN_MEMORIA:
                self.bloques.popitem(last=False)
        return apply_image_adjustments(self.bloques[bloque][numero], self.ajuste)
