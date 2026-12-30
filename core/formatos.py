"""
Hojas para imprimir y tamaños de libro que salen de cada una.

Hay cuatro armados, según cómo se corta y se dobla la hoja. Cada uno lleva el nombre del libro
que da en una A4. En una A3 el mismo armado da el tamaño siguiente: doblarla da un A4.
"""
from dataclasses import dataclass

from reportlab.lib.pagesizes import A3, A4


@dataclass(frozen=True)
class Armado:
    """Cómo se pasa de la hoja impresa al libro"""
    paginas_por_hoja: int  # Contando las dos caras
    hojas_maximas: int  # Por cuadernillo
    piezas: tuple  # (columnas, filas) en que se corta la hoja
    apaisada: bool
    dobla_al_ancho: bool  # True si el doblez de cada pieza es una línea vertical
    
    @property
    def cantidad_piezas(self):
        return self.piezas[0] * self.piezas[1]


ARMADOS = {
    "A5": Armado(4, 8, (1, 1), True, True),
    "A6": Armado(8, 4, (1, 2), False, True),
    "A7": Armado(16, 2, (2, 2), False, False),
    "A8": Armado(32, 1, (2, 4), False, True)
}


@dataclass(frozen=True)
class Hoja:
    nombre: str
    medidas: tuple  # En pt, vertical
    formatos: tuple  # Libros que da, en el orden de ARMADOS


HOJAS_LIBRO = {
    "a4": Hoja("A4", A4, ("A5", "A6", "A7", "A8")),
    "a3": Hoja("A3", A3, ("A4", "A5", "A6", "A7"))
}

# Nombre y medidas de cada libro terminado
LIBROS = {
    "A4": ("Libro", "21 × 29,7 cm"), "A5": ("Libro", "14,8 × 21 cm"), "A6": ("Libro", "10,5 × 14,8 cm"),
    "A7": ("Pocket", "7,4 × 10,5 cm"), "A8": ("Mini", "5,2 × 7,4 cm")
}


def clave_armado(formato, hoja="a4"):
    """Armado que da ese libro en esa hoja (clave de ARMADOS)"""
    return list(ARMADOS)[HOJAS_LIBRO[hoja].formatos.index(formato)]


def nombre_libro(formato):
    """Texto para elegir un libro, por ejemplo "Libro (A5) (14,8 × 21 cm)" """
    nombre, medidas = LIBROS[formato]
    return f"{nombre} ({formato}) ({medidas})"


def patrones(formato, hoja="a4"):
    """Cuadernillos posibles: lista de (texto, páginas por cuadernillo)"""
    armado, nombre = ARMADOS[clave_armado(formato, hoja)], HOJAS_LIBRO[hoja].nombre
    return [
        (f"{n} {'hoja' if n == 1 else 'hojas'} {nombre} ({n * armado.paginas_por_hoja} páginas)",
         n * armado.paginas_por_hoja)
        for n in range(1, armado.hojas_maximas + 1)
    ]


def pasos(formato, hoja="a4"):
    """Qué hacer con la hoja impresa: (cómo darla vuelta, cómo cortarla, cómo doblarla)"""
    armado = ARMADOS[clave_armado(formato, hoja)]
    piezas = armado.cantidad_piezas
    return (
        f"Doble faz, volteando por el borde {'corto' if armado.apaisada else 'largo'}",
        "No se corta" if piezas == 1 else f"Cortar en {piezas}",
        "Doblar al medio" if piezas == 1 else "Doblar cada parte"
    )
