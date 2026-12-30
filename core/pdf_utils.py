"""
Utilidades para manejo de PDFs
"""
import logging
from pdf2image import convert_from_path
from PIL import Image
from reportlab.lib.colors import HexColor


def pdf_to_images(pdf_path, dpi=150):
    """Convierte un PDF a lista de imágenes PIL"""
    return convert_from_path(pdf_path, dpi=dpi)


from .image_transform_utils import apply_image_adjustments
from .pdf_loader import PaginaPdf


# Colores para distinguir las líneas en la vista de impresión (el PDF final no los usa)
COLORES_LINEAS = {"corte": "#e04040", "doblez": "#2b88d8"}


def dibujar_lineas_guia(canvas, tipo, lineas, colores=None):
    """
    Dibuja líneas de "corte" o "doblez" punteadas.
    
    Args:
        lineas: Lista de (x1, y1, x2, y2)
        colores: Diccionario tipo -> color. Sin colores se usa la línea fina negra del PDF final
    """
    canvas.saveState()
    if colores:
        canvas.setStrokeColor(HexColor(colores[tipo]))
        canvas.setLineWidth(2.5)
        canvas.setDash(8, 5)
    else:
        canvas.setDash(1, 2)
    for linea in lineas:
        canvas.line(*linea)
    canvas.restoreState()


def pagina_blanca(size, tipo="blanca"):
    """Crea una página en blanco marcada como "blanca" (la pidió el usuario) o "relleno" """
    return marcar_pagina(Image.new("RGB", size, "white"), tipo)


def marcar_pagina(imagen, tipo):
    """Anota en la imagen qué es la página, para identificarla en la vista simulada"""
    imagen.info["tipo_pagina"] = tipo
    return imagen


def compute_position(pos_mode, width, height, margin=10):
    """
    Calcula la posición basada en un modo de posicionamiento (0-8)
    que representa una grilla 3x3
    """
    row = pos_mode // 3
    col = pos_mode % 3
    
    if row == 0:
        y = height - margin
    elif row == 1:
        y = height / 2
    else:
        y = margin
    
    if col == 0:
        x = margin
    elif col == 1:
        x = width / 2
    else:
        x = width - margin
    
    return (x, y)


def draw_page_number(canvas, page_number, total_pages, config, offset_x=0, offset_y=0, w=0, h=0, giro=0):
    """
    Dibuja el número de página en el canvas con la configuración especificada
    
    Args:
        offset_x, offset_y, w, h: Celda donde está dibujada la página
        giro: Grados (antihorario) que se giró la página en su celda: 0, 90 o -90
    """
    lugar = page_number + config.omit_first
    if not config.enabled or lugar in config.saltear:
        return
    # Las páginas sin número tampoco cuentan
    en_rango = [n for n in config.saltear if config.omit_first < n <= config.omit_first + total_pages]
    page_number -= sum(1 for n in en_rango if n < lugar)
    total_pages -= len(en_rango)
    
    # Desplazar también el total para que {COUNT} sea el último número impreso (ej: 5/14 ... 14/14)
    desplazamiento = config.start_number - 1
    text = config.pattern.replace("{NUM}", str(page_number + desplazamiento))
    text = text.replace("{COUNT}", str(total_pages + desplazamiento))
    
    canvas.saveState()
    try:
        canvas.setFont(config.font_name, config.font_size)
    except:
        canvas.setFont("Helvetica", config.font_size)
    
    r = config.color.redF()
    g = config.color.greenF()
    b = config.color.blueF()
    canvas.setFillColorRGB(r, g, b)
    
    # Ubicarse en la página, derecha, aunque en la hoja esté girada
    canvas.translate(offset_x + w / 2, offset_y + h / 2)
    canvas.rotate(giro)
    if giro % 180:
        w, h = h, w
    (rel_x, rel_y) = compute_position(config.pos_mode, w, h, config.margin)
    canvas.translate(rel_x - w / 2, rel_y - h / 2)
    
    if config.angle != 0:
        canvas.rotate(config.angle)
    
    col = config.pos_mode % 3
    if col == 1:
        canvas.drawCentredString(0, 0, text)
    elif col == 2:
        canvas.drawRightString(0, 0, text)
    else:
        canvas.drawString(0, 0, text)
    
    canvas.restoreState()


def posicion_de_modulo(modulo, total):
    """
    Lugar (desde 0) donde se inserta un módulo de blancas en un PDF de 'total' páginas.
    
    El módulo dice "antes" o "después" de una página, contada desde el inicio o desde el final.
    """
    pagina = modulo["pagina"]
    if modulo.get("inversa", False):
        pagina = total - pagina + 1
    lugar = pagina - 1 if modulo.get("lado", "despues") == "antes" else pagina
    return max(0, min(total, lugar))


def normalizar_modulo(modulo):
    """
    Completa un módulo guardado. Las versiones anteriores usaban "despues_de", y 0 era "antes de
    la primera" (o después de la última, si era inversa).
    """
    completo = {"cantidad": 1, "pagina": 1, "lado": "despues", "inversa": False, "con_numero": True, **modulo}
    if "despues_de" in completo:
        pagina = completo.pop("despues_de")
        completo["pagina"] = max(1, pagina)
        if pagina == 0:
            completo["lado"] = "despues" if completo["inversa"] else "antes"
    return completo


def reemplazar_entre_restantes(modulos, lugar, total):
    """
    Pone una blanca donde estaba una página que se acaba de excluir, cuando las posiciones se
    cuentan sobre lo que queda. Corrige los demás módulos para que no se muevan.
    
    Args:
        lugar: Cuántas páginas quedan antes de la excluida
        total: Páginas que había antes de excluirla
    """
    def ubicar(modulo, donde):
        if posicion_de_modulo(modulo, total - 1) == donde:
            return modulo
        pagina, lado = (donde, "despues") if donde else (1, "antes")
        return {**modulo, "pagina": pagina, "lado": lado, "inversa": False}
    
    antes, despues = [], []
    for modulo in map(normalizar_modulo, modulos):
        donde = posicion_de_modulo(modulo, total)
        if donde > lugar:
            despues.append(ubicar(modulo, donde - 1))
        else:
            antes.append(ubicar(modulo, donde))
    return antes + [ubicar(normalizar_modulo({}), lugar)] + despues


def cantidad_de_modulo(modulo):
    """Cuántas páginas agrega un módulo"""
    return len(modulo["numeros"]) if modulo.get("archivo") else normalizar_modulo(modulo)["cantidad"]


def apply_module_insertions(pages, modules):
    """
    Inserta las páginas en blanco, o de otros archivos, que pidió el usuario. Cuentan y llevan
    número como las demás, salvo que el módulo diga que no.
    
    Args:
        pages: Páginas sobre las que se cuentan las posiciones
        modules: Módulos de inserción (ver posicion_de_modulo). Los que usan un "archivo" traen
                 en "numeros" las páginas ya numeradas (ver pdf_loader.Documento)
    """
    size = pages[0].size if pages else (595, 842)
    agregadas = {}
    for module in modules:
        module = normalizar_modulo(module)
        lugar = posicion_de_modulo(module, len(pages))
        if module.get("archivo"):
            nuevas = [marcar_pagina(PaginaPdf(n, size), "insertada") for n in module["numeros"]]
        else:
            nuevas = [pagina_blanca(size) for _ in range(module["cantidad"])]
        for pagina in nuevas:
            pagina.info["sin_numero"] = not module["con_numero"]
        agregadas.setdefault(lugar, []).extend(nuevas)
    
    resultado = []
    for i in range(len(pages) + 1):
        resultado += agregadas.get(i, [])
        resultado += pages[i:i + 1]
    return resultado


def crear_cara(config, cara, size=(595, 842)):
    """
    Crea la imagen de la tapa o la contratapa, ya ubicada en su página.
    
    Args:
        config: Configuración de la cara; puede usar una plantilla o un archivo
        cara: "tapa" o "contratapa"
        size: Tamaño de la página blanca que se usa si no hay contenido
    """
    from .image_utils import open_cover_image
    from .cover_templates import generar_cara
    from config.blank_insertion import usa_plantilla
    
    if usa_plantilla(config):
        return generar_cara(config["plantilla"], cara)
    
    imagen = None
    if config.get("archivo"):
        imagen = open_cover_image(
            config["archivo"],
            use_last=config.get("use_last", False),
            page_number=config.get("page_number", 1)
        )
    if imagen is None:
        return Image.new("RGB", size, "white")
    return apply_image_adjustments(imagen, config.get("adjustment"))


def add_cover_pages(pages, tapa_config, contratapa_config, crear=crear_cara):
    """
    PASO 5: Agrega tapa y contratapa con sus páginas en blanco
    (estas páginas NO deben numerarse)
    
    Args:
        pages: Lista de páginas PIL (ya numeradas)
        tapa_config: Configuración de tapa
        contratapa_config: Configuración de contratapa
        
    Returns:
        Lista de páginas con tapa/contratapa agregadas
    """
    new_pages = pages.copy()
    size = new_pages[0].size if new_pages else (595, 842)
    
    # Procesar Tapa
    if tapa_config.get("agregar", False):
        cover = crear(tapa_config, "tapa", size)
        new_pages.insert(0, marcar_pagina(cover, "tapa"))
        
        # Agregar páginas en blanco después de la tapa
        cantidad_blancos = tapa_config.get("cantidad_blancos_despues", 1)
        if tapa_config.get("pagina_blanco_despues", False) and cantidad_blancos > 0:
            for i in range(cantidad_blancos):
                new_pages.insert(1 + i, pagina_blanca(size))
            logging.info(f"Tapa: 1 página + {cantidad_blancos} página(s) en blanco")
    
    # Procesar Contratapa
    if contratapa_config.get("agregar", False):
        back = crear(contratapa_config, "contratapa", size)
        
        # Primero insertar páginas en blanco
        cantidad_blancos = contratapa_config.get("cantidad_blancos_antes", 1)
        if contratapa_config.get("pagina_blanco_antes", False) and cantidad_blancos > 0:
            for _ in range(cantidad_blancos):
                new_pages.append(pagina_blanca(size))
            logging.info(f"Contratapa: {cantidad_blancos} página(s) en blanco + 1 página")
        
        # Luego agregar la contratapa al final (siempre debe ser la última)
        new_pages.append(marcar_pagina(back, "contratapa"))
    
    return new_pages


def calculate_numbering_range(tapa_config, contratapa_config):
    """
    PASO 3: Calcula cuántas páginas omitir al inicio/final para la numeración
    
    Args:
        tapa_config: Configuración de tapa
        contratapa_config: Configuración de contratapa
        
    Returns:
        (omit_first, omit_last) - Cantidad de páginas a omitir
    """
    omit_first = 0
    omit_last = 0
    
    # Contar páginas de tapa
    if tapa_config.get("agregar", False):
        omit_first = 1  # La tapa misma
        if tapa_config.get("pagina_blanco_despues", False):
            cantidad_blancos = tapa_config.get("cantidad_blancos_despues", 1)
            omit_first += cantidad_blancos
    
    # Contar páginas de contratapa
    if contratapa_config.get("agregar", False):
        omit_last = 1  # La contratapa misma
        if contratapa_config.get("pagina_blanco_antes", False):
            cantidad_blancos = contratapa_config.get("cantidad_blancos_antes", 1)
            omit_last += cantidad_blancos
    
    logging.info(f"Numeración: omitir {omit_first} primeras, {omit_last} últimas")
    return omit_first, omit_last


def apply_blank_insertion_config(pages, config):
    """
    FLUJO ANTIGUO - Mantener por compatibilidad
    Aplica la configuración completa de inserción de páginas
    """
    from .image_utils import open_cover_image
    
    new_pages = pages.copy()
    
    # Aplicar módulos
    if config.get("modules"):
        new_pages = apply_module_insertions(new_pages, config["modules"])
    
    # Procesar Tapa
    if config.get("tapa", {}).get("agregar", False):
        size = new_pages[0].size if new_pages else (595, 842)
        cover = None
        if config["tapa"].get("archivo"):
            cover = open_cover_image(config["tapa"]["archivo"], use_last=False)
        if cover is None:
            cover = Image.new("RGB", size, "white")
        new_pages.insert(0, cover)
        if config["tapa"].get("pagina_blanco_despues", False):
            cantidad = config["tapa"].get("cantidad_blancos_despues", 1)
            for i in range(cantidad):
                new_pages.insert(1 + i, Image.new("RGB", size, "white"))
    
    # Procesar Contratapa
    if config.get("contratapa", {}).get("agregar", False):
        size = new_pages[0].size if new_pages else (595, 842)
        back = None
        if config["contratapa"].get("archivo"):
            back = open_cover_image(
                config["contratapa"]["archivo"],
                use_last=config["contratapa"].get("use_last", False)
            )
        if back is None:
            back = Image.new("RGB", size, "white")
        
        # Primero insertar páginas en blanco
        if config["contratapa"].get("pagina_blanco_antes", False):
            cantidad = config["contratapa"].get("cantidad_blancos_antes", 1)
            for _ in range(cantidad):
                new_pages.append(Image.new("RGB", size, "white"))
        
        # Luego agregar la contratapa al final (siempre debe ser la última)
        new_pages.append(back)
    
    return new_pages
    

def apply_pages_exclusion(pages, exclusion_config):
    """
    Excluye páginas del PDF original según la configuración
    
    Args:
        pages: Lista de páginas (imágenes PIL)
        exclusion_config: Objeto PagesExclusionConfig
        
    Returns:
        Lista de páginas sin las páginas excluidas
    """
    if not exclusion_config.enabled:
        return pages
    
    excluded_pages = exclusion_config.excluded_pages
    
    if not excluded_pages:
        return pages
    
    # Crear nueva lista sin las páginas excluidas
    # Las páginas están en base 1, pero el array es base 0
    result = []
    for i, page in enumerate(pages):
        page_number = i + 1  # Convertir índice a número de página
        if page_number not in excluded_pages:
            result.append(page)
    
    import logging
    logging.info(f"Páginas excluidas: {excluded_pages}")
    logging.info(f"Total páginas después de exclusión: {len(result)} (de {len(pages)} originales)")
    
    return result
