"""
Pliego de tapa: contratapa, lomo y tapa en una sola hoja, para envolver el libro armado
"""
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .cover_templates import generar_lomo
from .image_utils import draw_image
from .pdf_utils import crear_cara

# Reducción de cada formato respecto de una A4
ESCALA_FORMATO = {"A5": 0.5 ** 0.5, "A6": 0.5, "A7": 0.5 ** 1.5, "A8": 0.25}
GROSOR_HOJA_80G = 0.1  # mm
MARGEN_MARCAS = 6 * mm


def ancho_lomo_sugerido(paginas):
    """Ancho en mm para la cantidad de páginas, en papel común de 80 g"""
    return round(paginas / 2 * GROSOR_HOJA_80G, 1)


def crear_pliego_tapa(config, formato, output_pdf):
    """
    Crea el pliego a tamaño real, centrado en la hoja más chica donde entre, con marcas para
    cortar y para doblar el lomo.
    
    Args:
        config: Diccionario con "tapa", "contratapa" y "lomo". Usa el contenido de las caras
                aunque no se agreguen al cuadernillo
        
    Returns:
        "A4" o "A3", la hoja usada
    """
    lomo = config["lomo"]
    escala = ESCALA_FORMATO[formato]
    alto, ancho_cara = A4[1] * escala, A4[0] * escala
    ancho_lomo = lomo["ancho"] * mm
    ancho = ancho_cara * 2 + ancho_lomo
    
    for nombre, hoja in (("A4", landscape(A4)), ("A3", landscape(A3))):
        if ancho + 2 * MARGEN_MARCAS <= hoja[0] and alto + 2 * MARGEN_MARCAS <= hoja[1]:
            break
    
    c = canvas.Canvas(output_pdf, pagesize=hoja)
    x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
    datos = config["tapa"].get("plantilla") or config["contratapa"].get("plantilla") or lomo.get("plantilla")
    draw_image(c, crear_cara(config["contratapa"], "contratapa"), x, y, ancho_cara, alto)
    draw_image(
        c, generar_lomo(datos, lomo["ancho"] / escala, lomo.get("sentido", "sube")),
        x + ancho_cara, y, ancho_lomo, alto
    )
    draw_image(c, crear_cara(config["tapa"], "tapa"), x + ancho_cara + ancho_lomo, y, ancho_cara, alto)
    
    # Marcas por fuera del dibujo: llenas para cortar, punteadas para doblar
    c.setLineWidth(0.4)
    largo, aire = 4 * mm, 1 * mm
    for px in (x, x + ancho):
        c.line(px, y - aire, px, y - aire - largo)
        c.line(px, y + alto + aire, px, y + alto + aire + largo)
    for py in (y, y + alto):
        c.line(x - aire, py, x - aire - largo, py)
        c.line(x + ancho + aire, py, x + ancho + aire + largo, py)
    c.setDash(1, 1.5)
    for px in (x + ancho_cara, x + ancho_cara + ancho_lomo):
        c.line(px, y - aire, px, y - aire - largo)
        c.line(px, y + alto + aire, px, y + alto + aire + largo)
    c.save()
    return nombre
