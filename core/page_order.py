"""
Arma un PDF nuevo con páginas de otros, en el orden que se elija. Copia las páginas originales, sin
convertirlas en imagen: el texto queda como estaba.
"""
import io
import logging
import os

import pypdf

from .image_utils import abrir_pagina_pdf, contar_paginas_pdf

DPI_COPIA = 200  # Para los archivos que no dejan copiar sus páginas


class _Origen:
    """Un PDF de donde se copian páginas"""
    
    def __init__(self, ruta):
        self.ruta, self.lector = ruta, None
        try:
            lector = pypdf.PdfReader(ruta)
            if (not lector.is_encrypted or lector.decrypt("")) and len(lector.pages) == contar_paginas_pdf(ruta):
                self.lector = lector
        except Exception as e:
            logging.warning(f"Las páginas de {ruta} se copian como imagen: {e}")
    
    def pagina(self, numero):
        if self.lector:
            return self.lector.pages[numero - 1]
        archivo = io.BytesIO()
        abrir_pagina_pdf(self.ruta, numero, DPI_COPIA).convert("RGB").save(archivo, "PDF", resolution=DPI_COPIA)
        return pypdf.PdfReader(archivo).pages[0]


def crear_pdf_ordenado(paginas, destino, avance=lambda hecho, total: None):
    """
    Args:
        paginas: Lista de (ruta del PDF, número desde 1, giro en grados hacia la derecha)
        destino: Archivo que se crea; recién aparece cuando está completo
    
    Returns:
        Nombres de los archivos cuyas páginas hubo que copiar como imagen
    """
    origenes, escritor = {}, pypdf.PdfWriter()
    for i, (ruta, numero, giro) in enumerate(paginas):
        avance(i, len(paginas))
        if ruta not in origenes:
            origenes[ruta] = _Origen(ruta)
        pagina = escritor.add_page(origenes[ruta].pagina(numero))
        if giro % 360:
            pagina.rotate(giro % 360)
    temporal = destino + ".parcial"
    try:
        with open(temporal, "wb") as archivo:
            escritor.write(archivo)
        avance(len(paginas), len(paginas))
        os.replace(temporal, destino)
    finally:
        if os.path.exists(temporal):
            os.remove(temporal)
    return [os.path.basename(ruta) for ruta, origen in origenes.items() if not origen.lector]
