from PIL import Image, ImageDraw, ImageFont

# Etiqueta y color de fondo de las páginas que no son del libro original
ETIQUETAS = {
    "tapa": ("TAPA", "#cfe2ff"),
    "contratapa": ("CONTRATAPA", "#cfe2ff"),
    "blanca": ("BLANCA", "#fff3bf"),
    "relleno": ("RELLENO", "#dee2e6")
}


def _cargar_fuente(tamano):
    try:
        # En Windows a veces es arial.ttf
        return ImageFont.truetype("arial.ttf", tamano)
    except OSError:
        return ImageFont.load_default(tamano)


def generate_simulated_pages(num_pages, width=595, height=842, tipos=None):
    """
    Genera una lista de imágenes PIL con números grandes centrados.
    
    Args:
        tipos: Lista con el tipo de cada página ("tapa", "contratapa", "blanca", "relleno" o
               None si es del libro). Las que tienen tipo llevan etiqueta y fondo de color.
    """
    pages = []
    font = _cargar_fuente(int(width * 0.34))
    font_etiqueta = _cargar_fuente(int(width * 0.13))
    
    for i in range(1, num_pages + 1):
        tipo = tipos[i - 1] if tipos and i <= len(tipos) else None
        etiqueta, fondo = ETIQUETAS.get(tipo, (None, "white"))
        
        img = Image.new("RGB", (width, height), fondo)
        draw = ImageDraw.Draw(img)
        draw.text((width/2, height/2), str(i), font=font, fill="black", anchor="mm")
        if etiqueta:
            draw.text((width/2, height * 0.75), etiqueta, font=font_etiqueta, fill="black", anchor="mm")
        draw.rectangle([0, 0, width-1, height-1], outline="black", width=2)
        
        pages.append(img)
        
    return pages
