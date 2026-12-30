"""
Pliego de tapa: contratapa, lomo y tapa en una sola hoja, para envolver el libro armado
"""
import io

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
    ("a4", "A4", landscape(A4)),
    ("oficio", "oficio (Legal, 216 × 356 mm)", (355.6 * mm, 215.9 * mm)),
    ("a3", "A3", landscape(A3))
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


def hojas_posibles(formato, ancho_lomo):
    """Hojas de HOJAS donde entra el pliego, de menor a mayor. Sin lomo, ancho_lomo es 0"""
    escala = ESCALA_FORMATO[formato]
    ancho = A4[0] * escala * 2 + ancho_lomo * mm
    alto = A4[1] * escala
    return [
        hoja for hoja in HOJAS
        if ancho + 2 * MARGEN_LATERAL <= hoja[2][0] and alto + 2 * MARGEN_VERTICAL <= hoja[2][1]
    ]


def elegir_hoja(formato, ancho_lomo, preferida="auto"):
    """
    Retorna (clave, nombre, (ancho, alto)) de la hoja preferida o, si es "auto" o el pliego no
    entra en ella, de la más chica donde entre
    """
    posibles = hojas_posibles(formato, ancho_lomo)
    return next((hoja for hoja in posibles if hoja[0] == preferida), posibles[0])


def opciones_de_hoja(formato, ancho_lomo):
    """Lista de (clave, nombre) para elegir la hoja, con la automática primero"""
    posibles = hojas_posibles(formato, ancho_lomo)
    return [("auto", f"Automática: {posibles[0][1]}")] + [hoja[:2] for hoja in posibles]


def ancho_lomo_activo(config):
    """Ancho del lomo en mm, o 0 si no se agrega"""
    return config["lomo"]["ancho"] if config["lomo"].get("agregar") else 0


def crear_pliego_tapa(config, formato, output_pdf):
    """
    Crea el pliego a tamaño real, centrado en la hoja, con marcas para cortar y para doblar.
    
    Args:
        config: Diccionario con "tapa", "contratapa" y "lomo". Usa el contenido de las caras
                aunque no se agreguen al cuadernillo. lomo["hoja"] es la hoja preferida
        
    Returns:
        El nombre de la hoja usada
    """
    escala = ESCALA_FORMATO[formato]
    alto, ancho_cara = A4[1] * escala, A4[0] * escala
    lomo_mm = ancho_lomo_activo(config)
    ancho_lomo = lomo_mm * mm
    ancho = ancho_cara * 2 + ancho_lomo
    
    _, nombre, hoja = elegir_hoja(formato, lomo_mm, config["lomo"].get("hoja", "auto"))
    c = canvas.Canvas(output_pdf, pagesize=hoja)
    x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
    draw_image(c, crear_cara(config["contratapa"], "contratapa"), x, y, ancho_cara, alto)
    if lomo_mm:
        draw_image(c, _imagen_lomo(config, escala), x + ancho_cara, y, ancho_lomo, alto)
    draw_image(c, crear_cara(config["tapa"], "tapa"), x + ancho_cara + ancho_lomo, y, ancho_cara, alto)
    _dibujar_marcas(c, x, y, ancho, alto, {ancho_cara, ancho_cara + ancho_lomo})
    c.save()
    return nombre


def agregar_hoja_lomo(pdf, config, formato):
    """
    Agrega el lomo solo, a tamaño real, en una hoja al final de un PDF ya creado. Suma también
    un reverso vacío, para que la impresión doble faz no se corra.
    """
    import PyPDF2
    
    writer = PyPDF2.PdfWriter()
    with open(pdf, "rb") as f:
        for pagina in PyPDF2.PdfReader(f).pages:
            writer.add_page(pagina)
        ultima = writer.pages[-1].mediabox
        hoja = float(ultima.width), float(ultima.height)
        
        # Siempre a lo largo de la hoja: el lomo de un A5 mide casi lo mismo que el lado corto
        escala = ESCALA_FORMATO[formato]
        ancho, alto = ancho_lomo_activo(config) * mm, A4[1] * escala
        imagen = _imagen_lomo(config, escala)
        if hoja[0] > hoja[1]:
            imagen = imagen.rotate(-90, expand=True)
            ancho, alto = alto, ancho
        
        paquete = io.BytesIO()
        c = canvas.Canvas(paquete, pagesize=hoja)
        x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
        draw_image(c, imagen, x, y, ancho, alto)
        _dibujar_marcas(c, x, y, ancho, alto)
        c.showPage()
        c.showPage()
        c.save()
        for pagina in PyPDF2.PdfReader(paquete).pages:
            writer.add_page(pagina)
        
        salida = io.BytesIO()
        writer.write(salida)
    with open(pdf, "wb") as f:
        f.write(salida.getvalue())


def _imagen_lomo(config, escala):
    datos = next(
        (config[cara]["plantilla"] for cara in ("lomo", "tapa", "contratapa") if config[cara].get("plantilla")), None
    )
    return generar_lomo(datos, config["lomo"]["ancho"] / escala, config["lomo"].get("sentido", "sube"))


def _dibujar_marcas(c, x, y, ancho, alto, dobleces=()):
    """Marcas por fuera del dibujo: llenas para cortar, punteadas para doblar (desde x)"""
    aire = 1 * mm
    largo, alto_marca = min(4 * mm, x - aire), min(4 * mm, y - aire)
    
    def vertical(px):
        c.line(px, y - aire, px, y - aire - alto_marca)
        c.line(px, y + alto + aire, px, y + alto + aire + alto_marca)
    
    c.setLineWidth(0.4)
    for px in (x, x + ancho):
        vertical(px)
    for py in (y, y + alto):
        c.line(x - aire, py, x - aire - largo, py)
        c.line(x + ancho + aire, py, x + ancho + aire + largo, py)
    c.setDash(1, 1.5)
    for doblez in dobleces:
        vertical(x + doblez)
    c.setDash()
