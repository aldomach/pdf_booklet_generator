"""
Generación de booklets para hojas A4 cortadas a la mitad
"""
import io
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .image_utils import draw_image
from .pdf_utils import draw_page_number


class BookletA5:
    @staticmethod
    def calcular_paginacion(total_paginas, base):
        """
        Calcula el total final de páginas, ajustando:
         - Si total_paginas < base: se redondea al siguiente múltiplo de 8.
         - Si total_paginas >= base: se toman bloques completos de 'base' páginas y al resto se le
           añade la mínima cantidad de páginas en blanco para que sea múltiplo de 8.
        """
        if total_paginas < base:
            if total_paginas % 8 != 0:
                total_final = total_paginas + (8 - (total_paginas % 8))
            else:
                total_final = total_paginas
            return total_final
        else:
            complete = (total_paginas // base) * base
            remainder = total_paginas - complete
            if remainder == 0:
                return total_paginas
            if remainder % 8 != 0:
                remainder += (8 - (remainder % 8))
            return complete + remainder

    @staticmethod
    def generar_orden_imposicion(total_paginas, base, real_total):
        """
        Genera el orden de imposición para BookletA5.
        """
        patrones = {
            8:  [8, 1, 6, 3, 2, 7, 4, 5],
            16: [16, 1, 14, 3, 2, 15, 4, 13, 12, 5, 10, 7, 6, 11, 8, 9],
            24: [24, 1, 22, 3, 2, 23, 4, 21, 20, 5, 18, 7, 6, 19, 8, 17, 16, 9, 14, 11, 10, 15, 12, 13],
            32: [32, 1, 30, 3, 2, 31, 4, 29, 28, 5, 26, 7, 6, 27, 8, 25, 
                 24, 9, 22, 11, 10, 23, 12, 21, 20, 13, 18, 15, 14, 19, 16, 17]
        }
        orden = []
        
        if real_total < base:
            num_blocks = total_paginas // 8
            for i in range(num_blocks):
                offset = i * 8
                for num in patrones[8]:
                    orden.append(num + offset)
            return orden
        else:
            bloques_completos = real_total // base
            complete = bloques_completos * base
            for i in range(bloques_completos):
                offset = i * base
                patron = patrones.get(base, patrones[8])
                for num in patron:
                    orden.append(num + offset)
            
            remainder = total_paginas - complete
            if remainder > 0:
                num_blocks_remainder = remainder // 8
                offset = complete
                for j in range(num_blocks_remainder):
                    off = offset + j * 8
                    for num in patrones[8]:
                        orden.append(num + off)
            return orden

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, base, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None):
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
        
        patron_para_orden = base if real_total >= base else 8
        logging.info(f"Usando patrón base: {patron_para_orden}")
        
        orden = BookletA5.generar_orden_imposicion(total_final, patron_para_orden, real_total)
        logging.info(f"Orden de imposición generado: {len(orden)} páginas")
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=A4)
        page_width, page_height = A4
        quad_width = page_width / 2
        quad_height = page_height / 2
        
        # Calcular el total de páginas numerables (excluyendo omisiones)
        total_numerables = total_real_pages - numbering_config.omit_first - (numbering_config.omit_last - paginas_ajuste)
        logging.info(f"Total de páginas que se numerarán: {total_numerables}")
        
        for i in range(0, len(orden), 8):
            grupo = orden[i:i+8]
            # Primer lado
            for idx, num in enumerate(grupo[:4]):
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
                c.setDash(1, 2)
                c.line(0, page_height/2, page_width, page_height/2)
                c.setDash()
            if dibujar_linea_doblar:
                c.setDash(1, 2)
                c.line(page_width/2, 0, page_width/2, page_height)
                c.setDash()
            c.showPage()
            
            # Segundo lado
            for idx, num in enumerate(grupo[4:]):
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
                c.setDash(1, 2)
                c.line(0, page_height/2, page_width, page_height/2)
                c.setDash()
            if dibujar_linea_doblar:
                c.setDash(1, 2)
                c.line(page_width/2, 0, page_width/2, page_height)
                c.setDash()
            c.showPage()
        
        c.save()
        logging.info(f"PDF generado exitosamente: {output_pdf}")
        with open(output_pdf, "wb") as f:
            f.write(packet.getvalue())