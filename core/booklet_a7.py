"""
Generación de booklets para formato Pocket (A7)
Hojas A4 divididas en 4 cuadrantes, cada uno doblado para formar páginas A7
"""
import io
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .image_utils import draw_image
from .pdf_utils import draw_page_number, dibujar_lineas_guia


class BookletA7:
    @staticmethod
    def calcular_paginacion(total_paginas, base):
        """
        Calcula el total final de páginas para Pocket (A7).
        Cada pieza cortada lleva 4 páginas, así que alcanza con un múltiplo de 4:
        las piezas que sobran en la última hoja quedan vacías y se descartan.
        """
        return max(4, (total_paginas + 3) // 4 * 4)

    @staticmethod
    def pagina_en_posicion(posicion, total, hoja=0):
        """
        Traduce una posición de la hoja (0 a 15) a la página de una firma de 'total' páginas.
        La firma puede ocupar varias hojas: la primera lleva las piezas de afuera. Retorna None
        si esa pieza queda vacía.
        """
        desde_afuera = min(posicion, 15 - posicion) + 8 * hoja
        if desde_afuera >= total // 2:
            return None
        return desde_afuera if posicion < 8 else total - 1 - desde_afuera

    @staticmethod
    def dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas, papel):
        """Corte: en 4 piezas A6 por los centros. Doblez: al medio de cada pieza."""
        w, h = papel
        if dibujar_linea_corte:
            dibujar_lineas_guia(c, "corte", [(w/2, 0, w/2, h), (0, h/2, w, h/2)], colores_lineas)
        if dibujar_linea_doblar:
            dibujar_lineas_guia(c, "doblez", [(0, y, w, y) for y in (h/4, h*3/4)], colores_lineas)

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, base, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None, colores_lineas=None, solo_hoja=None, papel=A4):
        """
        Crea el PDF Booklet para formato Pocket (A7) usando mapping basado en pstops.
        
        Mapping pstops 16 páginas:
        Front (1 sheet):
        Row 4 (Top):    3R(P4)   4L(P5)
        Row 3:          12R(P13) 11L(P12)
        Row 2:          15R(P16) 8L(P9)
        Row 1 (Bottom): 0R(P1)   7L(P8)
        
        Back (1 sheet):
        Row 4 (Top):    5R(P6)   2L(P3)
        Row 3:          10R(P11) 13L(P14)
        Row 2:          9R(P10)  14L(P15)
        Row 1 (Bottom): 6R(P7)   1L(P2)
        
        R = Rotate -90 (CW). L = Rotate 90 (CCW).
        """
        import logging
        from PIL import Image
        
        real_total = len(pages)
        if total_real_pages is None:
            total_real_pages = real_total
            
        total_final = BookletA7.calcular_paginacion(real_total, base)
        
        logging.info(f"BookletA7: Páginas originales={real_total}, Total final={total_final}")
        
        # Agregar páginas en blanco
        paginas_ajuste = 0
        if len(pages) < total_final:
            size = pages[0].size if pages else (595, 842)
            paginas_blancas = total_final - len(pages)
            paginas_ajuste = paginas_blancas
            logging.info(f"Agregando {paginas_blancas} páginas en blanco para ajuste")
            for _ in range(paginas_blancas):
                pages.append(Image.new("RGB", size, "white"))
            
            numbering_config.omit_last += paginas_ajuste
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=papel)
        page_width, page_height = papel
        
        # Grid dimensions: 2 Cols, 4 Rows
        col_width = page_width / 2
        row_height = page_height / 4
        
        total_numerables = total_real_pages - numbering_config.omit_first - (numbering_config.omit_last - paginas_ajuste)
        
        # La última firma puede ser más corta
        hojas = [
            (offset, min(base, total_final - offset), hoja) for offset in range(0, total_final, base)
            for hoja in range(-(-min(base, total_final - offset) // 16))
        ]
        for indice, (offset, tam_firma, hoja) in enumerate(hojas):
            if solo_hoja not in (None, indice):
                continue
            
            # --- FRONT SIDE ---
            # Mapping: (Index 0-15) -> (Row 0-3, Col 0-1, Rot)
            # Col 0 (Left) uses R (-90). Col 1 (Right) uses L (90).
            # Row 0=Bottom, 3=Top.
            
            front_map = [
                (0,  0, 0, -90), # P1 (0R) -> Row 0, Col 0
                (7,  0, 1, 90),  # P8 (7L) -> Row 0, Col 1
                (15, 1, 0, -90), # P16 (15R) -> Row 1, Col 0
                (8,  1, 1, 90),  # P9 (8L) -> Row 1, Col 1
                (12, 2, 0, -90), # P13 (12R) -> Row 2, Col 0
                (11, 2, 1, 90),  # P12 (11L) -> Row 2, Col 1
                (3,  3, 0, -90), # P4 (3R) -> Row 3, Col 0
                (4,  3, 1, 90)   # P5 (4L) -> Row 3, Col 1
            ]
            
            for p_idx, r, col, rot in front_map:
                pagina = BookletA7.pagina_en_posicion(p_idx, tam_firma, hoja)
                if pagina is not None:
                    abs_idx = offset + pagina
                    img = pages[abs_idx]
                    x = col * col_width
                    y = r * row_height
                    
                    draw_image(c, img, x, y, col_width, row_height, maintain_aspect_ratio=True, rotate_angle=rot)
                    if dibujar_bordes:
                        c.rect(x, y, col_width, row_height, stroke=1, fill=0)
                    
                    page_num = abs_idx + 1
                    if page_num > numbering_config.omit_first and page_num <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=x, offset_y=y, w=col_width, h=row_height, giro=rot)

            BookletA7.dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas, papel)
            c.showPage()
            
            # --- BACK SIDE ---
            back_map = [
                (6,  0, 0, -90), # P7 (6R)
                (1,  0, 1, 90),  # P2 (1L)
                (9,  1, 0, -90), # P10 (9R)
                (14, 1, 1, 90),  # P15 (14L)
                (10, 2, 0, -90), # P11 (10R)
                (13, 2, 1, 90),  # P14 (13L)
                (5,  3, 0, -90), # P6 (5R)
                (2,  3, 1, 90)   # P3 (2L)
            ]
            
            for p_idx, r, col, rot in back_map:
                pagina = BookletA7.pagina_en_posicion(p_idx, tam_firma, hoja)
                if pagina is not None:
                    abs_idx = offset + pagina
                    img = pages[abs_idx]
                    x = col * col_width
                    y = r * row_height
                    
                    draw_image(c, img, x, y, col_width, row_height, maintain_aspect_ratio=True, rotate_angle=rot)
                    if dibujar_bordes:
                        c.rect(x, y, col_width, row_height, stroke=1, fill=0)
                    
                    page_num = abs_idx + 1
                    if page_num > numbering_config.omit_first and page_num <= total_real_pages - (numbering_config.omit_last - paginas_ajuste):
                        draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=x, offset_y=y, w=col_width, h=row_height, giro=rot)

            BookletA7.dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas, papel)
            c.showPage()

        c.save()
        logging.info(f"PDF generado exitosamente: {output_pdf}")
        with open(output_pdf, "wb") as f:
            f.write(packet.getvalue())
