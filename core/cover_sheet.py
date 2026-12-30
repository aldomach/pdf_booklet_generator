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

# De menor a mayor. La oficio cubre el A5, que por el lomo no entra en una A4.
HOJAS = (
    ("A4", landscape(A4)),
    ("oficio (Legal, 216 × 356 mm)", (355.6 * mm, 215.9 * mm)),
    ("A3", landscape(A3))
)
MARGEN_LATERAL, MARGEN_VERTICAL = 6 * mm, 2.9 * mm

# Grosor aproximado en mm de una hoja común (sin brillo), según su gramaje
GROSOR_PAPEL = {75: 0.095, 80: 0.1, 90: 0.11, 100: 0.12, 120: 0.14}
HOLGURA_TAPA_DURA = 1  # mm, para que el libro abra bien


def anchos_lomo(paginas, gramaje=80, carton=2.0):
    """
    Calcula el rango sugerido para el lomo, en mm.
    
    Returns:
        (mínimo, máximo). Mínimo: solo las hojas, para tapa blanda. Máximo: hojas, los dos
        cartones y una holgura, para forrar una tapa dura
    """
    hojas = paginas / 2 * GROSOR_PAPEL[gramaje]
    return round(hojas, 1), round(hojas + 2 * carton + HOLGURA_TAPA_DURA, 1)


def elegir_hoja(formato, ancho_lomo):
    """Retorna (nombre, (ancho, alto)) de la hoja más chica donde entra el pliego"""
    escala = ESCALA_FORMATO[formato]
    ancho = A4[0] * escala * 2 + ancho_lomo * mm
    alto = A4[1] * escala
    for nombre, hoja in HOJAS:
        if ancho + 2 * MARGEN_LATERAL <= hoja[0] and alto + 2 * MARGEN_VERTICAL <= hoja[1]:
            break
    return nombre, hoja


def crear_pliego_tapa(config, formato, output_pdf):
    """
    Crea el pliego a tamaño real, centrado en la hoja más chica donde entre, con marcas para
    cortar y para doblar el lomo.
    
    Args:
        config: Diccionario con "tapa", "contratapa" y "lomo". Usa el contenido de las caras
                aunque no se agreguen al cuadernillo
        
    Returns:
        El nombre de la hoja usada
    """
    lomo = config["lomo"]
    escala = ESCALA_FORMATO[formato]
    alto, ancho_cara = A4[1] * escala, A4[0] * escala
    ancho_lomo = lomo["ancho"] * mm
    ancho = ancho_cara * 2 + ancho_lomo
    
    nombre, hoja = elegir_hoja(formato, lomo["ancho"])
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
    aire = 1 * mm
    largo, alto_marca = min(4 * mm, x - aire), min(4 * mm, y - aire)
    for px in (x, x + ancho):
        c.line(px, y - aire, px, y - aire - alto_marca)
        c.line(px, y + alto + aire, px, y + alto + aire + alto_marca)
    for py in (y, y + alto):
        c.line(x - aire, py, x - aire - largo, py)
        c.line(x + ancho + aire, py, x + ancho + aire + largo, py)
    c.setDash(1, 1.5)
    for px in (x + ancho_cara, x + ancho_cara + ancho_lomo):
        c.line(px, y - aire, px, y - aire - alto_marca)
        c.line(px, y + alto + aire, px, y + alto + aire + alto_marca)
    c.save()
    return nombre
