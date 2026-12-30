"""
PDF para mandar a una gráfica: las páginas sueltas y en orden, a tamaño final, con sangrado y
marcas de corte. La gráfica hace su propia imposición.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .cover_sheet import ESCALA_FORMATO, dibujar_con_borde, dibujar_marcas
from .image_utils import draw_image
from .pdf_utils import draw_page_number

ESPACIO_MARCAS = 6 * mm


def crear_pdf_grafica(paginas, reales, numeracion, formato, salida, sangrado, margen):
    """
    Args:
        paginas: Todas las páginas del libro, en orden de lectura
        reales: Cuántas hay sin contar el relleno, que no se numera
        sangrado: Cuánto sigue el dibujo más allá del corte, en mm
        margen: Margen de seguridad en mm: aleja del corte el contenido de las páginas (no de
                las tapas, que suelen llegar hasta el borde)
    """
    escala = ESCALA_FORMATO[formato]
    ancho, alto = A4[0] * escala, A4[1] * escala
    sangrado, margen = sangrado * mm, margen * mm
    x = y = sangrado + ESPACIO_MARCAS
    c = canvas.Canvas(salida, pagesize=(ancho + 2 * x, alto + 2 * y))
    
    primera, ultima = numeracion.omit_first + 1, reales - numeracion.omit_last
    for i in range(len(paginas)):
        pagina, numero = paginas[i], i + 1
        es_tapa = pagina.info.get("tipo_pagina") in ("tapa", "contratapa")
        if margen and not es_tapa:
            c.setFillColorRGB(1, 1, 1)
            draw_image(c, pagina, x + margen, y + margen, ancho - 2 * margen, alto - 2 * margen, True)
        else:
            dibujar_con_borde(c, pagina, x, y, ancho, alto, sangrado, sangrado, sangrado, sangrado)
        if primera <= numero <= ultima:
            draw_page_number(
                c, numero - primera + 1, ultima - primera + 1, numeracion, offset_x=x, offset_y=y, w=ancho, h=alto
            )
        # Las marcas empiezan donde termina el sangrado
        dibujar_marcas(c, x, y, ancho, alto, separacion=max(sangrado, 1 * mm))
        
        # Medidas que leen los programas de imprenta: dónde se corta y hasta dónde llega el dibujo
        c.setTrimBox((x, y, x + ancho, y + alto))
        c.setBleedBox((x - sangrado, y - sangrado, x + ancho + sangrado, y + alto + sangrado))
        c.showPage()
    c.save()
