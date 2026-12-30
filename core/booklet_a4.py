"""
Generación de booklets para hojas A4 dobladas a la mitad
"""
import io
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4
from .image_utils import draw_image
from .pdf_utils import draw_page_number, dibujar_lineas_guia


class BookletA4:
    @staticmethod
    def calcular_paginacion(total_paginas, candidato):
        """
        Calcula el total final de páginas para hojas A4 dobladas.
        """
        if total_paginas % 4 != 0:
            total_paginas += (4 - (total_paginas % 4))
        
        if total_paginas < candidato:
            return total_paginas
        else:
            complete = (total_paginas // candidato) * candidato
            remainder = total_paginas - complete
            if remainder == 0:
                return total_paginas
            if remainder % 4 != 0:
                remainder += (4 - (remainder % 4))
            return complete + remainder

    @staticmethod
    def generar_orden_imposicion(total_paginas, firma_size):
        """
        Genera el orden de imposición para hojas A4 dobladas,
        dividiendo el trabajo en firmas (bloques) de tamaño 'firma_size'.
        """
        orden = []
        
        # Procesar por bloques/firmas
        paginas_procesadas = 0
        while paginas_procesadas < total_paginas:
            # Determinar tamaño del bloque actual
            # Normalmente firma_size, excepto si es el último bloque (resto)
            pages_left = total_paginas - paginas_procesadas
            if pages_left >= firma_size:
                current_block_size = firma_size
            else:
                current_block_size = pages_left
                
            # Logica de imposición para un bloque de 'current_block_size'
            n_hojas = current_block_size // 4
            offset = paginas_procesadas
            
            for i in range(n_hojas):
                # Indices relativos al bloque actual (1-based)
                l = current_block_size - 2 * i
                f = 1 + 2 * i
                s = 2 + 2 * i
                sl = current_block_size - 2 * i - 1
                
                orden.extend([
                    l + offset,
                    f + offset,
                    s + offset,
                    sl + offset
                ])
            
            paginas_procesadas += current_block_size
            
        return orden

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, candidato, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None, colores_lineas=None, solo_hoja=None, papel=A4):
        """
        Crea el PDF Booklet para hojas A4 dobladas.
        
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
            
        total_final = BookletA4.calcular_paginacion(real_total, candidato)
        
        logging.info(f"BookletA4: Páginas originales={real_total}, Candidato={candidato}, Total final={total_final}")
        
        # Agregar páginas en blanco si es necesario
        paginas_ajuste = 0
        if len(pages) < total_final:
            size = pages[0].size if pages else (842, 595)
            paginas_blancas = total_final - len(pages)
            paginas_ajuste = paginas_blancas
            logging.info(f"Agregando {paginas_blancas} páginas en blanco para ajuste")
            for _ in range(paginas_blancas):
                pages.append(Image.new("RGB", size, "white"))
            
            # CRÍTICO: Actualizar omit_last para excluir las páginas de ajuste de la numeración
            numbering_config.omit_last += paginas_ajuste
            logging.info(f"Omisiones finales actualizadas: omit_last = {numbering_config.omit_last} (incluye {paginas_ajuste} de ajuste)")
        
        orden = BookletA4.generar_orden_imposicion(total_final, candidato)
        logging.info(f"Orden de imposición generado: {len(orden)} páginas")
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=landscape(papel))
        page_width, page_height = landscape(papel)
        half_width = page_width / 2
        
        # Calcular el total de páginas numerables (excluyendo omisiones)
        total_numerables = total_real_pages - numbering_config.omit_first - (numbering_config.omit_last - paginas_ajuste)
        logging.info(f"Total de páginas que se numerarán: {total_numerables}")
        
        for i in range(0, len(orden), 4):
            if solo_hoja not in (None, i // 4):
                continue
            sheet = orden[i:i+4]
            if sheet:
                # Lado frontal
                if sheet[0]:
                    img_left = pages[sheet[0] - 1]
                    draw_image(c, img_left, 0, 0, half_width, page_height, maintain_aspect_ratio=True)
                    if dibujar_bordes:
                        c.rect(0, 0, half_width, page_height, stroke=1, fill=0)
                    # Solo numerar si está dentro del rango (excluyendo páginas de ajuste)
                    if sheet[0] > numbering_config.omit_first and sheet[0] <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, sheet[0] - numbering_config.omit_first,
                                       total_numerables,
                                       numbering_config, offset_x=0, offset_y=0, w=half_width, h=page_height)
                
                if len(sheet) > 1 and sheet[1]:
                    img_right = pages[sheet[1] - 1]
                    draw_image(c, img_right, half_width, 0, half_width, page_height, maintain_aspect_ratio=True)
                    if dibujar_bordes:
                        c.rect(half_width, 0, half_width, page_height, stroke=1, fill=0)
                    if sheet[1] > numbering_config.omit_first and sheet[1] <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, sheet[1] - numbering_config.omit_first,
                                       total_numerables,
                                       numbering_config, offset_x=half_width, offset_y=0, w=half_width, h=page_height)
            
            # En Booklet A4 (2 páginas por lado), NO hay linea de corte horizontal
            # ya que solo son 2 páginas lado a lado.
            # if dibujar_linea_corte:
            #    c.setDash(1, 2)
            #    c.line(0, page_height/2, page_width, page_height/2)
            #    c.setDash()
            if dibujar_linea_doblar:
                dibujar_lineas_guia(c, "doblez", [(page_width/2, 0, page_width/2, page_height)], colores_lineas)
            c.showPage()
            
            # Lado trasero
            if len(sheet) > 2:
                if sheet[2]:
                    img_left_back = pages[sheet[2] - 1]
                    draw_image(c, img_left_back, 0, 0, half_width, page_height, maintain_aspect_ratio=True)
                    if dibujar_bordes:
                        c.rect(0, 0, half_width, page_height, stroke=1, fill=0)
                    if sheet[2] > numbering_config.omit_first and sheet[2] <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, sheet[2] - numbering_config.omit_first,
                                       total_numerables,
                                       numbering_config, offset_x=0, offset_y=0, w=half_width, h=page_height)
                
                if len(sheet) > 3 and sheet[3]:
                    img_right_back = pages[sheet[3] - 1]
                    draw_image(c, img_right_back, half_width, 0, half_width, page_height, maintain_aspect_ratio=True)
                    if dibujar_bordes:
                        c.rect(half_width, 0, half_width, page_height, stroke=1, fill=0)
                    if sheet[3] > numbering_config.omit_first and sheet[3] <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, sheet[3] - numbering_config.omit_first,
                                       total_numerables,
                                       numbering_config, offset_x=half_width, offset_y=0, w=half_width, h=page_height)
            
            # En Booklet A4 (2 páginas por lado), NO hay linea de corte horizontal
            # if dibujar_linea_corte:
            #    c.setDash(1, 2)
            #    c.line(0, page_height/2, page_width, page_height/2)
            #    c.setDash()
            if dibujar_linea_doblar:
                dibujar_lineas_guia(c, "doblez", [(page_width/2, 0, page_width/2, page_height)], colores_lineas)
            c.showPage()
        
        c.save()
        logging.info(f"PDF generado exitosamente: {output_pdf}")
        with open(output_pdf, "wb") as f:
            f.write(packet.getvalue())