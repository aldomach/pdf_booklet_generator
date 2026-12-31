from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

# Etiqueta y color de fondo de las páginas que no son del libro original
ETIQUETAS = {
    "tapa": ("TAPA", "#cfe2ff"),
    "contratapa": ("CONTRATAPA", "#cfe2ff"),
    "blanca": ("BLANCA", "#fff3bf"),
    "relleno": ("RELLENO", "#dee2e6"),
    "insertada": ("INSERTADA", "#d3f9d8")
}


def _cargar_fuente(tamano):
    try:
        # En Windows a veces es arial.ttf
        return ImageFont.truetype("arial.ttf", tamano)
    except OSError:
        return ImageFont.load_default(tamano)


@lru_cache(maxsize=4)
def pagina_cargando(proporcion=297 / 210):
    """Página que ocupa el lugar de las que todavía no se cargaron"""
    pagina = Image.new("RGB", (420, round(420 * proporcion)), "#f4f4f4")
    ImageDraw.Draw(pagina).text((210, pagina.height / 2), "Cargando...", font=_cargar_fuente(36), fill="#909090", anchor="mm")
    return pagina
