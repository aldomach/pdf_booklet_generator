"""
Generación de booklets para hojas A4 cortadas a la mitad
"""
import io
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .image_utils import draw_image
from .pdf_utils import draw_page_number, dibujar_lineas_guia


class BookletA5:
    @staticmethod
    def calcular_paginacion(total_paginas, base):
        """
        Calcula el total final de páginas.
        Cada media hoja cortada lleva 4 páginas, así que alcanza con un múltiplo de 4:
        si la última hoja queda por la mitad, la parte de abajo se descarta.
        """
        return max(4, (total_paginas + 3) // 4 * 4)

    @staticmethod
    def generar_orden_imposicion(total_paginas, firma_size):
        """
        Genera el orden de imposición en firmas de 'firma_size' páginas; el resto forma una
        sola firma más chica. Cada hoja ocupa 8 posiciones (4 del anverso y 4 del reverso);
        None indica una posición vacía.
        """
        orden = []
        for offset in range(0, total_paginas, firma_size):
            total = min(firma_size, total_paginas - offset)
            for arriba in range(0, total // 2, 4):
                anverso, reverso = [], []
                # Media hoja de arriba y media de abajo, de afuera hacia adentro de la firma
                for k in (arriba, arriba + 2):
                    if k < total // 2:
                        anverso += [offset + total - k, offset + 1 + k]
                        reverso += [offset + 2 + k, offset + total - 1 - k]
                    else:
                        anverso += [None, None]
                        reverso += [None, None]
                orden += anverso + reverso
        return orden

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, base, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None, colores_lineas=None, solo_hoja=None, papel=A4):
        """
        Crea el PDF Booklet para hojas A4 cortadas.
        
        Args:
            ...
            dibujar_linea_doblar: Si se dibujan líneas de doblado
            dibujar_bordes: Si se dibujan los bordes de cada página
            ...
        """
        import logging
        from PIL import Image
        
        real_total = len(pages)
        if total_real_pages is None:
            total_real_pages = real_total
            
        total_final = BookletA5.calcular_paginacion(real_total, base)
        
        logging.info(f"BookletA5: Páginas originales={real_total}, Base seleccionada={base}, Total final={total_final}")
        
        # Agregar páginas en blanco si es necesario
        paginas_ajuste = 0
        if len(pages) < total_final:
            size = pages[0].size if pages else (595, 842)
            paginas_blancas = total_final - len(pages)
            paginas_ajuste = paginas_blancas
            logging.info(f"Agregando {paginas_blancas} páginas en blanco para ajuste")
            for _ in range(paginas_blancas):
                pages.append(Image.new("RGB", size, "white"))
            
            # CRÍTICO: Actualizar omit_last para excluir las páginas de ajuste de la numeración
            numbering_config.omit_last += paginas_ajuste
            logging.info(f"Omisiones finales actualizadas: omit_last = {numbering_config.omit_last} (incluye {paginas_ajuste} de ajuste)")
        
        orden = BookletA5.generar_orden_imposicion(total_final, base)
        logging.info(f"Orden de imposición generado: {len(orden)} páginas")
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=papel)
        page_width, page_height = papel
        quad_width = page_width / 2
        quad_height = page_height / 2
        
        # Calcular el total de páginas numerables (excluyendo omisiones)
        total_numerables = total_real_pages - numbering_config.omit_first - (numbering_config.omit_last - paginas_ajuste)
        logging.info(f"Total de páginas que se numerarán: {total_numerables}")
        
        for i in range(0, len(orden), 8):
            if solo_hoja not in (None, i // 8):
                continue
            grupo = orden[i:i+8]
            # Primer lado
            for idx, num in enumerate(grupo[:4]):
                if num is None:
                    continue
                col = idx % 2
                row = 0 if idx < 2 else 1
                x = col * quad_width
                y = page_height - (row + 1) * quad_height
                img = pages[num - 1]
                draw_image(c, img, x, y, quad_width, quad_height, maintain_aspect_ratio=True)
                if dibujar_bordes:
                    c.rect(x, y, quad_width, quad_height, stroke=1, fill=0)
                # Solo numerar si está dentro del rango (excluyendo páginas de ajuste)
                if num > numbering_config.omit_first and num <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                    draw_page_number(c, num - numbering_config.omit_first,
                                   total_numerables,
                                   numbering_config, offset_x=x, offset_y=y,
                                   w=quad_width, h=quad_height)
            
            if dibujar_linea_corte:
                dibujar_lineas_guia(c, "corte", [(0, page_height/2, page_width, page_height/2)], colores_lineas)
            if dibujar_linea_doblar:
                dibujar_lineas_guia(c, "doblez", [(page_width/2, 0, page_width/2, page_height)], colores_lineas)
            c.showPage()
            
            # Segundo lado
            for idx, num in enumerate(grupo[4:]):
                if num is None:
                    continue
                col = idx % 2
                row = 0 if idx < 2 else 1
                x = col * quad_width
                y = page_height - (row + 1) * quad_height
                img = pages[num - 1]
                draw_image(c, img, x, y, quad_width, quad_height, maintain_aspect_ratio=True)
                if dibujar_bordes:
                    c.rect(x, y, quad_width, quad_height, stroke=1, fill=0)
                if num > numbering_config.omit_first and num <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                    draw_page_number(c, num - numbering_config.omit_first,
                                   total_numerables,
                                   numbering_config, offset_x=x, offset_y=y,
                                   w=quad_width, h=quad_height)
            
            if dibujar_linea_corte:
                dibujar_lineas_guia(c, "corte", [(0, page_height/2, page_width, page_height/2)], colores_lineas)
            if dibujar_linea_doblar:
                dibujar_lineas_guia(c, "doblez", [(page_width/2, 0, page_width/2, page_height)], colores_lineas)
            c.showPage()
        
        c.save()
        logging.info(f"PDF generado exitosamente: {output_pdf}")
        with open(output_pdf, "wb") as f:
            f.write(packet.getvalue())