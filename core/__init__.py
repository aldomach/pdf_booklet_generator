"""
Módulo core - Lógica principal del generador de booklets
"""
from .booklet_a5 import BookletA5
from .booklet_a4 import BookletA4
from .booklet_a7 import BookletA7
from .booklet_a8 import BookletA8
from .pdf_utils import (
    pdf_to_images, 
    draw_page_number, 
    apply_blank_insertion_config,
    apply_module_insertions,
    add_cover_pages,
    calculate_numbering_range,
    apply_pages_exclusion
)
from .image_utils import draw_image, open_cover_image

__all__ = [
    'BookletA5',
    'BookletA4',
    'BookletA7',
    'pdf_to_images',
    'draw_page_number',
    'apply_blank_insertion_config',
    'apply_module_insertions',
    'add_cover_pages',
    'calculate_numbering_range',
    'apply_pages_exclusion',
    'draw_image',
    'open_cover_image'
]