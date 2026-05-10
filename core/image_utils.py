"""
Utilidades para manejo de imágenes
"""
import io
import os
import logging
from PIL import Image
from reportlab.lib.utils import ImageReader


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
            
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            
            canvas.drawImage(ImageReader(buf), x + offset_x, y + offset_y, width=final_w, height=final_h)
        except Exception as e:
            logging.error(f"Error al dibujar la imagen: {e}")
            canvas.rect(x, y, width, height, stroke=1)
    else:
        canvas.rect(x, y, width, height, stroke=1)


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
    from pdf2image import convert_from_path
    
    ext = os.path.splitext(archivo)[1].lower()
    try:
        if ext == ".pdf":
            pages = convert_from_path(archivo, dpi=150)
            if pages:
                # Si use_last está activo, ignorar page_number
                if use_last:
                    return pages[-1]
                else:
                    # Usar page_number (convertir de 1-indexed a 0-indexed)
                    index = max(0, min(page_number - 1, len(pages) - 1))
                    return pages[index]
        else:
            return Image.open(archivo)
    except Exception as e:
        logging.error("Error al cargar %s: %s", archivo, e)
    return None