"""
Ubicación de las páginas en los libros que se cortan (A6, A7 y A8, y sus equivalentes).

La hoja se corta en piezas de 4 páginas, y cada una se dobla al medio. Las piezas van repartidas
para que no haya que ordenarlas: se corta el cuadernillo entero, se juntan los montones como se
lee (de izquierda a derecha y de arriba a abajo, el primero encima) y se dobla todo junto.
"""
import io

from PIL import Image
from reportlab.pdfgen import canvas

from .image_utils import draw_image
from .pdf_utils import dibujar_lineas_guia, draw_page_number


def pieza_de_cuadernillo(numero, total):
    """
    Páginas de una pieza (la 0 va afuera de todo) en un cuadernillo de 'total' páginas:
    (izquierda y derecha de la cara de afuera, izquierda y derecha de la de adentro)
    """
    return total - 2 * numero, 2 * numero + 1, 2 * numero + 2, total - 2 * numero - 1


def repartir_piezas(total, firma, por_hoja):
    """
    Lista de hojas; cada una es una lista de 'por_hoja' piezas (ver pieza_de_cuadernillo), en el
    orden en que se lee la hoja, o None donde no hay. Las que faltan caen al final del montón.
    
    Args:
        total: Páginas del libro, múltiplo de 4
        firma: Páginas por cuadernillo; el último puede ser más corto
    """
    hojas = []
    for desde in range(0, total, firma):
        paginas = min(firma, total - desde)
        piezas = paginas // 4
        cantidad = -(-piezas // por_hoja)
        for hoja in range(cantidad):
            # Al cortar, cada lugar de la hoja da un montón con una pieza de cada hoja
            numeros = [lugar * cantidad + hoja for lugar in range(por_hoja)]
            hojas.append([
                tuple(desde + pagina for pagina in pieza_de_cuadernillo(n, paginas)) if n < piezas else None
                for n in numeros
            ])
    return hojas


def crear_pdf_cortado(
    columnas, filas, dobla_al_ancho, total_final, output_pdf, base, linea_corte, linea_doblez, bordes, numeracion,
    pages, total_real_pages, colores_lineas, solo_hoja, papel
):
    """
    Crea el PDF de un libro que se corta. Los últimos parámetros son los de crear_pdf de cada clase.
    
    Args:
        columnas, filas: En cuántas piezas se corta la hoja
        dobla_al_ancho: True si el doblez de cada pieza es vertical; False si es horizontal, con
                        las páginas acostadas
        total_final: Páginas con el relleno incluido
    """
    if total_real_pages is None:
        total_real_pages = len(pages)
    ajuste = max(0, total_final - len(pages))
    if ajuste:
        size = pages[0].size if pages else (595, 842)
        pages.extend(Image.new("RGB", size, "white") for _ in range(ajuste))
        numeracion.omit_last += ajuste  # El relleno no se numera
    primera, ultima = numeracion.omit_first + 1, total_real_pages - (numeracion.omit_last - ajuste)
    
    ancho_papel, alto_papel = papel
    ancho_pieza, alto_pieza = ancho_papel / columnas, alto_papel / filas
    ancho, alto = (ancho_pieza / 2, alto_pieza) if dobla_al_ancho else (ancho_pieza, alto_pieza / 2)
    paquete = io.BytesIO()
    c = canvas.Canvas(paquete, pagesize=papel)
    
    def dibujar_pagina(numero, x, y, giro):
        draw_image(c, pages[numero - 1], x, y, ancho, alto, maintain_aspect_ratio=True, rotate_angle=giro)
        if bordes:
            c.rect(x, y, ancho, alto, stroke=1, fill=0)
        if primera <= numero <= ultima:
            draw_page_number(
                c, numero - primera + 1, ultima - primera + 1, numeracion, offset_x=x, offset_y=y, w=ancho, h=alto,
                giro=giro
            )
    
    def dibujar_lineas():
        if linea_corte:
            lineas = [(i * ancho_pieza, 0, i * ancho_pieza, alto_papel) for i in range(1, columnas)]
            lineas += [(0, i * alto_pieza, ancho_papel, i * alto_pieza) for i in range(1, filas)]
            dibujar_lineas_guia(c, "corte", lineas, colores_lineas)
        if linea_doblez:
            if dobla_al_ancho:
                lineas = [((i + 0.5) * ancho_pieza, 0, (i + 0.5) * ancho_pieza, alto_papel) for i in range(columnas)]
            else:
                lineas = [(0, (i + 0.5) * alto_pieza, ancho_papel, (i + 0.5) * alto_pieza) for i in range(filas)]
            dibujar_lineas_guia(c, "doblez", lineas, colores_lineas)
    
    for indice, piezas in enumerate(repartir_piezas(total_final, base, columnas * filas)):
        if solo_hoja not in (None, indice):
            continue
        for dorso in (False, True):
            for lugar, pieza in enumerate(piezas):
                if pieza is None:
                    continue
                izquierda, derecha = pieza[2:] if dorso else pieza[:2]
                fila, columna = divmod(lugar, columnas)
                if dorso:
                    columna = columnas - 1 - columna  # Al dar vuelta la hoja, las columnas quedan espejadas
                x, y = columna * ancho_pieza, alto_papel - (fila + 1) * alto_pieza
                if dobla_al_ancho:
                    dibujar_pagina(izquierda, x, y, 0)
                    dibujar_pagina(derecha, x + ancho, y, 0)
                elif dorso:
                    dibujar_pagina(derecha, x, y + alto, 90)
                    dibujar_pagina(izquierda, x, y, 90)
                else:
                    dibujar_pagina(izquierda, x, y + alto, -90)
                    dibujar_pagina(derecha, x, y, -90)
            dibujar_lineas()
            c.showPage()
    c.save()
    with open(output_pdf, "wb") as f:
        f.write(paquete.getvalue())
