"""
Libros Mini (A8 en una hoja A4): 8 piezas, en 2 columnas y 4 filas. Ver imposicion.py
"""
from reportlab.lib.pagesizes import A4

from .imposicion import crear_pdf_cortado


class BookletA8:
    @staticmethod
    def calcular_paginacion(total_paginas, base):
        """
        Calcula el total final de páginas. Cada pieza cortada lleva 4, así que alcanza con un
        múltiplo de 4: las piezas que sobran en la última hoja quedan vacías y se descartan.
        """
        return max(4, (total_paginas + 3) // 4 * 4)

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, base, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None, colores_lineas=None, solo_hoja=None, papel=A4):
        """
        Crea el PDF. Puede modificar pages y numbering_config, si tiene que agregar relleno.
        Los cuadernillos son siempre de una hoja (32 páginas): 'base' no se usa.
        
        Args:
            base: Páginas por cuadernillo
            total_real_pages: Páginas sin contar el relleno, que no se numera
            colores_lineas: Diccionario "corte" y "doblez" -> color; sin colores, líneas finas negras
            solo_hoja: Índice de la única hoja a dibujar (desde 0), o None para todas
        """
        crear_pdf_cortado(
            2, 4, True, BookletA8.calcular_paginacion(len(pages), base), output_pdf, 32, dibujar_linea_corte,
            dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages, colores_lineas, solo_hoja, papel
        )
