"""
Utilidades para manejo de imágenes
"""
import os
import logging
from functools import lru_cache

from pdf2image import convert_from_path, pdfinfo_from_path
from PIL import Image, ImageOps
from reportlab import rl_config
from reportlab.lib.utils import ImageReader

# Guardar las imágenes en binario y no como texto: el PDF pesa menos y se crea mucho más rápido
rl_config.useA85 = 0


def draw_image(canvas, img, x, y, width, height, maintain_aspect_ratio=False, rotate_angle=0):
    """
    Dibuja una imagen PIL en el canvas de ReportLab.
    
    Args:
        canvas: Canvas de ReportLab
        img: Imagen PIL
        x, y: Coordenadas de la esquina inferior izquierda del área de dibujo
        width, height: Dimensiones del área de dibujo
        maintain_aspect_ratio: Si es True, mantiene la relación de aspecto y escala para ajustar (letterbox)
        rotate_angle: Ángulo de rotación en grados (antihorario)
    """
    if img is not None:
        try:
            # Rotar si es necesario
            if rotate_angle != 0:
                # expand=True ajusta el tamaño de la imagen resultante para contener todo
                img = img.rotate(rotate_angle, expand=True)
            
            final_w, final_h = width, height
            offset_x, offset_y = 0, 0
            
            if maintain_aspect_ratio:
                img_w, img_h = img.size
                if img_w > 0 and img_h > 0:
                    ratio_w = width / img_w
                    ratio_h = height / img_h
                    ratio = min(ratio_w, ratio_h)
                    
                    final_w = img_w * ratio
                    final_h = img_h * ratio
                    
                    # Centrar
                    offset_x = (width - final_w) / 2
                    offset_y = (height - final_h) / 2
            
            if hasattr(img, "dibujar"):
                # Página original del PDF (ver vector_pages)
                img.dibujar(canvas, x + offset_x, y + offset_y, final_w, final_h)
                return
            if img.mode != "RGB":
                img = img.convert("RGB")
            canvas.drawImage(ImageReader(img), x + offset_x, y + offset_y, width=final_w, height=final_h)
        except Exception as e:
            logging.error(f"Error al dibujar la imagen: {e}")
            canvas.rect(x, y, width, height, stroke=1)
    else:
        canvas.rect(x, y, width, height, stroke=1)


def contar_paginas_pdf(archivo):
    """Cuenta las páginas de un PDF sin convertirlas (es inmediato)"""
    return _contar_paginas(archivo, os.path.getmtime(archivo))


@lru_cache(maxsize=32)
def _contar_paginas(archivo, _modificado):
    return pdfinfo_from_path(archivo)["Pages"]


def se_puede_abrir(archivo):
    """Indica si un PDF o una imagen existe y se puede leer"""
    try:
        if archivo.lower().endswith(".pdf"):
            return contar_paginas_pdf(archivo) > 0
        with Image.open(archivo):
            return True
    except Exception as e:
        logging.error(f"No se puede abrir {archivo}: {e}")
        return False


def pisa_alguno(rutas, protegidas):
    """Indica si guardar en alguna de las rutas reemplazaría un archivo protegido"""
    def normal(ruta):
        return os.path.normcase(os.path.realpath(ruta))
    
    return bool({normal(r) for r in rutas} & {normal(r) for r in protegidas if r})


def abrir_pagina_pdf(archivo, numero, dpi):
    """Convierte una sola página de un PDF (desde 1). Recuerda las últimas que se usaron"""
    return _convertir_pagina(archivo, os.path.getmtime(archivo), numero, dpi).copy()


@lru_cache(maxsize=8)
def _convertir_pagina(archivo, _modificado, numero, dpi):
    """La fecha en la clave evita usar una versión vieja del archivo"""
    return convert_from_path(archivo, dpi=dpi, first_page=numero, last_page=numero, use_cropbox=True)[0]


def open_cover_image(archivo, use_last=False, page_number=1):
    """
    Abre una imagen de tapa/contratapa desde un archivo o PDF
    
    Args:
        archivo: Ruta del archivo (PDF o imagen)
        use_last: Si es PDF, usar la última página (deprecado, usar page_number)
        page_number: Número de página a usar (1-indexed)
        
    Returns:
        Imagen PIL o None si hay error
    """
    ext = os.path.splitext(archivo)[1].lower()
    try:
        if ext == ".pdf":
            total = contar_paginas_pdf(archivo)
            # Si use_last está activo, ignorar page_number
            numero = total if use_last else max(1, min(page_number, total))
            return abrir_pagina_pdf(archivo, numero, dpi=150)
        else:
            with Image.open(archivo) as imagen:
                # Respetar la orientación de las fotos de celular
                return ImageOps.exif_transpose(imagen)
    except Exception as e:
        logging.error("Error al cargar %s: %s", archivo, e)
    return None