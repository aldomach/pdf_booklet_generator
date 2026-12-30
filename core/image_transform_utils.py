import math

from PIL import Image, ImageOps

# La de los libros A4 a A8. La de los demás depende de la hoja (ver formatos.proporcion)
PROPORCION_PAGINA = 297 / 210


# Sin tocar nada: la página entra justo
SIN_AJUSTES = {'rotation': 0, 'flip_h': False, 'flip_v': False, 'scale': 1.0, 'x': 0, 'y': 0}


def ajuste_de(ajuste, numero):
    """
    Ajuste que le toca a una página del PDF. Los que son para algunas páginas reemplazan al general.
    
    Args:
        ajuste: El general, y opcionalmente "especiales" (lista de ajustes, cada uno con sus
                "paginas"), "pares" e "impares". Ese es el orden en que mandan
        numero: Número de la página en el PDF original
    """
    ajuste = ajuste or {}
    for especial in ajuste.get("especiales") or ():
        if numero in especial["paginas"]:
            return especial
    return ajuste.get("impares" if numero % 2 else "pares") or ajuste


def limpiar_ajuste(ajuste):
    """Completa un ajuste guardado y descarta lo que no se puede usar"""
    def basico(datos):
        return {
            clave: datos[clave] if isinstance(datos.get(clave), (int, float)) else valor
            for clave, valor in SIN_AJUSTES.items()
        }
    
    limpio = basico(ajuste)
    for grupo in ("pares", "impares"):
        if isinstance(ajuste.get(grupo), dict):
            limpio[grupo] = basico(ajuste[grupo])
    especiales = ajuste.get("especiales")
    especiales = [
        {**basico(e), "paginas": [n for n in e["paginas"] if isinstance(n, int)]}
        for e in (especiales if isinstance(especiales, list) else ())
        if isinstance(e, dict) and isinstance(e.get("paginas"), list)
    ]
    if any(e["paginas"] for e in especiales):
        limpio["especiales"] = [e for e in especiales if e["paginas"]]
    return limpio


def tamano_pagina(ancho, alto, proporcion=PROPORCION_PAGINA):
    """Retorna la página más chica, con esa proporción (alto / ancho), donde entra completa una imagen"""
    ideal = ancho * proporcion
    if abs(ideal - alto) <= 2:
        return ancho, alto  # Ya tiene la forma de la página, salvo redondeo
    if alto < ideal:
        return ancho, round(ideal)
    return round(alto / proporcion), alto


def tamano_girado(ancho, alto, grados):
    """Retorna el espacio que ocupa la imagen después de girarla"""
    seno, coseno = abs(math.sin(math.radians(grados))), abs(math.cos(math.radians(grados)))
    return ancho * coseno + alto * seno, ancho * seno + alto * coseno


def ubicar_imagen(ancho, alto, marco_ancho, marco_alto, config, cubrir=False):
    """
    Calcula cómo ubicar en pantalla una imagen dentro de un marco, con sus ajustes.
    
    Args:
        cubrir: Con escala 1, True llena el marco (recorta) y False entra completa
        
    Returns:
        (escala, corrimiento x, corrimiento y) respecto del centro del marco
    """
    ocupa_ancho, ocupa_alto = tamano_girado(ancho, alto, config.get('rotation', 0))
    elegir = max if cubrir else min
    escala = elegir(marco_ancho / ocupa_ancho, marco_alto / ocupa_alto) * config.get('scale', 1.0)
    return escala, marco_ancho * config.get('x', 0) / 100, marco_alto * config.get('y', 0) / 100


def escala_para(modo, ancho, alto, marco_ancho, marco_alto, giro=0, cubrir=False):
    """
    Escala que hace falta para que la imagen girada ocupe el marco según el modo.
    
    Args:
        modo: "encajar" (entra completa), "cubrir" (llena el marco), "ancho" o "alto"
        cubrir: Qué significa la escala 1 en ese marco (ver ubicar_imagen)
    """
    ocupa_ancho, ocupa_alto = tamano_girado(ancho, alto, giro)
    por_ancho, por_alto = marco_ancho / ocupa_ancho, marco_alto / ocupa_alto
    buscada = {
        "encajar": min(por_ancho, por_alto), "cubrir": max(por_ancho, por_alto), "ancho": por_ancho, "alto": por_alto
    }[modo]
    return buscada / (max if cubrir else min)(por_ancho, por_alto)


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


def apply_image_adjustments(image, config=None, proporcion=PROPORCION_PAGINA):
    """
    Coloca una imagen en su página, con los ajustes elegidos. Sin ajustes, entra completa
    y centrada. Lo que sobresale se recorta y lo que falta queda blanco.
    
    ubicar_imagen hace esta misma cuenta para mostrarla en pantalla.
    
    Args:
        image (PIL.Image): Imagen original.
        config (dict): Configuración con claves:
            - flip_h, flip_v (bool): Espejos. Se aplican antes de girar.
            - rotation (float): Grados en sentido horario.
            - scale (float): 1.0 = la imagen entra justo en la página.
            - x, y (float): Corrimiento desde el centro, en % de la página (derecha y abajo).
            
    Returns:
        PIL.Image: Página con la proporción pedida (alto / ancho).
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
    
    ancho, alto = tamano_pagina(*img.size, proporcion)
    scale = config.get('scale', 1.0)
    if scale > 1:
        # Recortar una página más chica equivale a agrandar, sin perder calidad
        ancho, alto = max(1, round(ancho / scale)), max(1, round(alto / scale))
    elif 0 < scale < 1:
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.Resampling.LANCZOS
        )
    
    x, y = config.get('x', 0), config.get('y', 0)
    if img.size == (ancho, alto) and not x and not y:
        return img
    
    pagina = Image.new("RGB", (ancho, alto), "white")
    pagina.paste(img, (
        round((ancho - img.width) / 2 + ancho * x / 100),
        round((alto - img.height) / 2 + alto * y / 100)
    ))
    return pagina
