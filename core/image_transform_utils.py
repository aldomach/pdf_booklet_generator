import math

from PIL import Image, ImageOps

# Todas las celdas del booklet (A5 a A8) tienen la proporción de una A4
PROPORCION_PAGINA = 297 / 210


def tamano_pagina(ancho, alto):
    """Retorna la página más chica, en proporción A4, donde entra completa una imagen"""
    ideal = ancho * PROPORCION_PAGINA
    if abs(ideal - alto) <= 2:
        return ancho, alto  # Ya tiene la forma de la página, salvo redondeo
    if alto < ideal:
        return ancho, round(ideal)
    return round(alto / PROPORCION_PAGINA), alto


def tamano_girado(ancho, alto, grados):
    """Retorna el espacio que ocupa la imagen después de girarla"""
    seno, coseno = abs(math.sin(math.radians(grados))), abs(math.cos(math.radians(grados)))
    return ancho * coseno + alto * seno, ancho * seno + alto * coseno


def aplanar(image):
    """Convierte a RGB; lo transparente queda blanco, como el papel"""
    if image.mode == "RGB":
        return image
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        fondo = Image.new("RGB", image.size, "white")
        fondo.paste(rgba, mask=rgba.getchannel("A"))
        return fondo
    return image.convert("RGB")


def apply_image_adjustments(image, config=None):
    """
    Coloca una imagen en su página, con los ajustes elegidos. Sin ajustes, entra completa
    y centrada. Lo que sobresale se recorta y lo que falta queda blanco.
    
    PDFAdjustmentWidget.update_view_transform muestra esta misma cuenta en pantalla.
    
    Args:
        image (PIL.Image): Imagen original.
        config (dict): Configuración con claves:
            - flip_h, flip_v (bool): Espejos. Se aplican antes de girar.
            - rotation (float): Grados en sentido horario.
            - scale (float): 1.0 = la imagen entra justo en la página.
            
    Returns:
        PIL.Image: Página en proporción A4.
    """
    config = config or {}
    img = aplanar(image)
    
    if config.get('flip_h', False):
        img = ImageOps.mirror(img)
    if config.get('flip_v', False):
        img = ImageOps.flip(img)
    
    rotation = config.get('rotation', 0)
    if rotation != 0:
        # PIL gira en sentido antihorario; expand ajusta el lienzo para no cortar las puntas
        img = img.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC, fillcolor="white")
    
    ancho, alto = tamano_pagina(*img.size)
    scale = config.get('scale', 1.0)
    if scale > 1:
        # Recortar una página más chica equivale a agrandar, sin perder calidad
        ancho, alto = max(1, round(ancho / scale)), max(1, round(alto / scale))
    elif 0 < scale < 1:
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.Resampling.LANCZOS
        )
    
    if img.size == (ancho, alto):
        return img
    
    pagina = Image.new("RGB", (ancho, alto), "white")
    pagina.paste(img, ((ancho - img.width) // 2, (alto - img.height) // 2))
    return pagina
