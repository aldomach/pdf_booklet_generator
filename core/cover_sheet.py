"""
Pliego de tapa: contratapa, lomo y tapa en una sola hoja, para envolver el libro armado
"""
import io

from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from config.blank_insertion import usa_plantilla
from .cover_templates import generar_lomo
from .formatos import ESCALA_FORMATO, medida_cara, medida_libro
from .image_utils import draw_image
from .pdf_utils import crear_cara

# De menor a mayor. La oficio cubre el A5, que por el lomo no entra en una A4.
HOJAS = (
    ("a4", "A4", landscape(A4)),
    ("oficio", "oficio (Legal, 216 × 356 mm)", (355.6 * mm, 215.9 * mm)),
    ("a3", "A3", landscape(A3))
)
# Solo se ofrece cuando no entra en ninguna otra, como el pliego de un libro A4
HOJA_EXTRA = ("a3mas", "A3+ (329 × 483 mm)", (483 * mm, 329 * mm))
# Para los libros que salen de una carta o una oficio: quien los hace tiene hojas de esa familia
HOJAS_CARTA = (
    ("carta", "carta (216 × 279 mm)", (279.4 * mm, 215.9 * mm)),
    HOJAS[1],
    ("doblecarta", "doble carta (279 × 432 mm)", (431.8 * mm, 279.4 * mm)),
    HOJAS[2]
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


def hojas_posibles(formato, ancho_lomo, borde=0):
    """
    Hojas de HOJAS (o de HOJAS_CARTA) donde entra el pliego, de menor a mayor.
    
    Args:
        ancho_lomo: En mm; 0 si no lleva
        borde: Lo que se dobla hacia adentro en una tapa dura, en mm
    """
    ancho_cara, alto = medida_libro(formato)
    ancho = ancho_cara * 2 + (ancho_lomo + 2 * borde) * mm
    alto += 2 * borde * mm
    hojas = HOJAS_CARTA if "carta" in formato or "oficio" in formato else HOJAS
    entra = lambda hoja: ancho + 2 * MARGEN_LATERAL <= hoja[2][0] and alto + 2 * MARGEN_VERTICAL <= hoja[2][1]
    return [hoja for hoja in hojas if entra(hoja)] or [hoja for hoja in (HOJA_EXTRA,) if entra(hoja)]


def elegir_hoja(formato, ancho_lomo, preferida="auto", borde=0):
    """
    Retorna (clave, nombre, (ancho, alto)) de la hoja preferida o, si es "auto" o el pliego no
    entra en ella, de la más chica donde entre. Lanza ValueError si no entra en ninguna
    """
    posibles = hojas_posibles(formato, ancho_lomo, borde)
    if not posibles:
        raise ValueError("El pliego no entra en una hoja A3+. Achicá el lomo o el borde para doblar.")
    return next((hoja for hoja in posibles if hoja[0] == preferida), posibles[0])


def opciones_de_hoja(formato, ancho_lomo, borde=0):
    """Lista de (clave, nombre) para elegir la hoja, con la automática primero"""
    posibles = hojas_posibles(formato, ancho_lomo, borde)
    if not posibles:
        return [("auto", "No entra en A3+")]
    return [("auto", f"Automática: {posibles[0][1]}")] + [hoja[:2] for hoja in posibles]


def ancho_lomo_activo(config):
    """Ancho del lomo en mm, o 0 si no se agrega"""
    return config["lomo"]["ancho"] if config["lomo"].get("agregar") else 0


def crear_pliego_tapa(config, formato, output_pdf):
    """
    Crea el pliego a tamaño real, centrado en la hoja, con marcas para cortar y para doblar.
    
    Args:
        config: Diccionario con "tapa", "contratapa" y "lomo". Usa el contenido de las caras
                aunque no se agreguen al cuadernillo. lomo["hoja"] es la hoja preferida y
                lomo["borde"], los mm que se doblan hacia adentro en una tapa dura
        
    Returns:
        El nombre de la hoja usada
    """
    ancho_cara, alto = medida_libro(formato)
    medida = medida_cara(formato)
    lomo_mm, borde_mm = ancho_lomo_activo(config), config["lomo"].get("borde", 0)
    ancho_lomo, borde = lomo_mm * mm, borde_mm * mm
    ancho = ancho_cara * 2 + ancho_lomo
    
    _, nombre, hoja = elegir_hoja(formato, lomo_mm, config["lomo"].get("hoja", "auto"), borde_mm)
    c = canvas.Canvas(output_pdf, pagesize=hoja)
    x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
    
    partes = [(crear_cara(config["contratapa"], "contratapa", medida=medida), ancho_cara)]
    if lomo_mm:
        partes.append((imagen_lomo(config, formato), ancho_lomo))
    partes.append((crear_cara(config["tapa"], "tapa", medida=medida), ancho_cara))
    desde = x
    for i, (imagen, ancho_parte) in enumerate(partes):
        dibujar_con_borde(
            c, imagen, desde, y, ancho_parte, alto,
            izquierda=borde if i == 0 else 0, derecha=borde if i == len(partes) - 1 else 0, arriba=borde, abajo=borde
        )
        desde += ancho_parte
    
    dobleces = {borde + ancho_cara, borde + ancho_cara + ancho_lomo}
    if borde:
        dobleces |= {borde, borde + ancho}
    dibujar_marcas(
        c, x - borde, y - borde, ancho + 2 * borde, alto + 2 * borde, dobleces, {borde, borde + alto} if borde else ()
    )
    c.save()
    return nombre


def caras_listas(config):
    """Cuáles de "tapa" y "contratapa" se agregan al libro y tienen contenido"""
    return [
        cara for cara in ("tapa", "contratapa")
        if config[cara].get("agregar") and (usa_plantilla(config[cara]) or config[cara].get("archivo"))
    ]


def hoja_para_cara(formato):
    """(nombre, (ancho, alto)) de la hoja más chica donde entra una cara suelta con sus marcas de corte"""
    ancho, alto = medida_libro(formato)
    for _, nombre, medidas in HOJAS_CARTA if "carta" in formato or "oficio" in formato else HOJAS:
        for hoja in (medidas[::-1], medidas):
            if ancho + 2 * MARGEN_LATERAL <= hoja[0] and alto + 2 * MARGEN_VERTICAL <= hoja[1]:
                return nombre, hoja
    return "", (ancho, alto)


def crear_pdf_caras(config, formato, output_pdf, en_hoja=False):
    """
    Crea un PDF con la tapa y la contratapa, cada una en su página y a tamaño real.
    
    Args:
        en_hoja: True para centrarlas en una hoja común, con marcas de corte; False para que la
                 página mida lo mismo que el libro
    """
    ancho, alto = medida_libro(formato)
    hoja = hoja_para_cara(formato)[1] if en_hoja else (ancho, alto)
    x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
    c = canvas.Canvas(output_pdf, pagesize=hoja)
    for cara in caras_listas(config):
        draw_image(c, crear_cara(config[cara], cara, medida=medida_cara(formato)), x, y, ancho, alto)
        if en_hoja and x > 0:
            dibujar_marcas(c, x, y, ancho, alto)
        c.showPage()
    c.save()


def dibujar_con_borde(c, imagen, x, y, ancho, alto, izquierda=0, derecha=0, arriba=0, abajo=0):
    """
    Dibuja una imagen y prolonga hacia afuera los colores de su borde, para que al doblar o
    cortar apenas corrido no se vea el papel blanco.
    """
    draw_image(c, imagen, x, y, ancho, alto)
    if izquierda or derecha or arriba or abajo:
        imagen = imagen.convertir() if hasattr(imagen, "dibujar") else imagen
    w, h = imagen.size
    for recorte, px, py, pw, ph in (
        ((0, 0, 1, h), x - izquierda, y, izquierda, alto),
        ((w - 1, 0, w, h), x + ancho, y, derecha, alto),
        ((0, 0, w, 1), x, y + alto, ancho, arriba),
        ((0, h - 1, w, h), x, y - abajo, ancho, abajo),
        ((0, 0, 1, 1), x - izquierda, y + alto, izquierda, arriba),
        ((w - 1, 0, w, 1), x + ancho, y + alto, derecha, arriba),
        ((0, h - 1, 1, h), x - izquierda, y - abajo, izquierda, abajo),
        ((w - 1, h - 1, w, h), x + ancho, y - abajo, derecha, abajo)
    ):
        if pw and ph:
            draw_image(c, imagen.crop(recorte), px, py, pw, ph)


def dibujar_lomo_solo(c, config, formato, hoja):
    """Dibuja el lomo a tamaño real, en el medio de una hoja y con marcas de corte"""
    # Siempre a lo largo de la hoja: el lomo de un A5 mide casi lo mismo que el lado corto
    ancho, alto = ancho_lomo_activo(config) * mm, medida_libro(formato)[1]
    imagen = imagen_lomo(config, formato)
    if hoja[0] > hoja[1]:
        imagen = imagen.rotate(-90, expand=True)
        ancho, alto = alto, ancho
    x, y = (hoja[0] - ancho) / 2, (hoja[1] - alto) / 2
    draw_image(c, imagen, x, y, ancho, alto)
    dibujar_marcas(c, x, y, ancho, alto)


def crear_pdf_lomo(config, formato, output_pdf, hoja):
    """Crea un PDF solo con el lomo, en una hoja de esas medidas"""
    c = canvas.Canvas(output_pdf, pagesize=hoja)
    dibujar_lomo_solo(c, config, formato, hoja)
    c.save()


def agregar_hoja_lomo(pdf, config, formato):
    """
    Agrega el lomo solo, a tamaño real, en una hoja al final de un PDF ya creado. Suma también
    un reverso vacío, para que la impresión doble faz no se corra.
    """
    import pypdf
    
    writer = pypdf.PdfWriter()
    with open(pdf, "rb") as f:
        for pagina in pypdf.PdfReader(f).pages:
            writer.add_page(pagina)
        ultima = writer.pages[-1].mediabox
        hoja = float(ultima.width), float(ultima.height)
        
        paquete = io.BytesIO()
        c = canvas.Canvas(paquete, pagesize=hoja)
        dibujar_lomo_solo(c, config, formato, hoja)
        c.showPage()
        c.showPage()
        c.save()
        for pagina in pypdf.PdfReader(paquete).pages:
            writer.add_page(pagina)
        
        salida = io.BytesIO()
        writer.write(salida)
    with open(pdf, "wb") as f:
        f.write(salida.getvalue())


def imagen_lomo(config, formato):
    """El lomo del ancho elegido, como imagen"""
    datos = next(
        (config[cara]["plantilla"] for cara in ("lomo", "tapa", "contratapa") if config[cara].get("plantilla")), None
    )
    return generar_lomo(
        datos,
        config["lomo"]["ancho"] / ESCALA_FORMATO[formato], config["lomo"].get("sentido", "sube"),
        medida_cara(formato)[1]
    )


def dibujar_marcas(c, x, y, ancho, alto, dobleces=(), dobleces_acostados=(), separacion=1 * mm):
    """Marcas por fuera del dibujo: llenas para cortar, punteadas para doblar (desde x o desde y)"""
    aire = separacion
    largo, alto_marca = min(4 * mm, x - aire), min(4 * mm, y - aire)
    
    def vertical(px):
        c.line(px, y - aire, px, y - aire - alto_marca)
        c.line(px, y + alto + aire, px, y + alto + aire + alto_marca)
    
    def horizontal(py):
        c.line(x - aire, py, x - aire - largo, py)
        c.line(x + ancho + aire, py, x + ancho + aire + largo, py)
    
    c.setLineWidth(0.4)
    for px in (x, x + ancho):
        vertical(px)
    for py in (y, y + alto):
        horizontal(py)
    c.setDash(1, 1.5)
    for doblez in dobleces:
        vertical(x + doblez)
    for doblez in dobleces_acostados:
        horizontal(y + doblez)
    c.setDash()
