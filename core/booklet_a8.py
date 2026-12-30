"""
Generación de booklets para formato Mini (A8)
Re-implementación usando lógica basada en pstops proporcionada por el usuario.
"""
import io
import math
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .image_utils import draw_image
from .pdf_utils import draw_page_number, dibujar_lineas_guia


class BookletA8:
    @staticmethod
    def calcular_paginacion(total_paginas, base):
        """
        Calcula el total final de páginas para Mini (A8).
        Cada pieza cortada lleva 4 páginas, así que alcanza con un múltiplo de 4:
        las piezas que sobran en la última hoja quedan vacías y se descartan.
        """
        return max(4, (total_paginas + 3) // 4 * 4)

    @staticmethod
    def dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas):
        """Corte: en 8 piezas A7 (2 columnas x 4 filas). Doblez: al medio de cada pieza."""
        w, h = A4
        if dibujar_linea_corte:
            dibujar_lineas_guia(
                c, "corte", [(w/2, 0, w/2, h)] + [(0, i*h/4, w, i*h/4) for i in range(1, 4)], colores_lineas
            )
        if dibujar_linea_doblar:
            dibujar_lineas_guia(c, "doblez", [(x, 0, x, h) for x in (w/4, w*3/4)], colores_lineas)

    @staticmethod
    def crear_pdf(input_pdf, output_pdf, base, dibujar_linea_corte, dibujar_linea_doblar, dibujar_bordes, numbering_config, pages, total_real_pages=None, colores_lineas=None, solo_hoja=None):
        """
        Crea el PDF Booklet para formato Mini (A8).
        Imposición basada en comando pstops:
        Front: 16:0R(0,0.25h)+15R(0,0.5h)+12R(0,0.75h)+3R(0,1h)+7L(1w,0)+8L(1w,0.25h)+11L(1w,0.5h)+4L(1w,0.75h)
        Back: 2L(1w,0.75h)+13L(1w,0.5h)+14L(1w,0.25h)+1L(1w,0)+5R(0,1h)+10R(0,0.75h)+9R(0,0.5h)+6R(0,0.25h)
        
        Esto implica 16 'Virtual Pages' (pares A7) por hoja.
        """
        import logging
        
        real_total = len(pages)
        if total_real_pages is None:
            total_real_pages = real_total
            
        total_final = BookletA8.calcular_paginacion(real_total, base)
        
        logging.info(f"BookletA8 (pstops): Páginas originales={real_total}, Total final={total_final}")
        
        # Agregar páginas en blanco
        paginas_ajuste = 0
        if len(pages) < total_final:
            size = pages[0].size if pages else (595, 842)
            paginas_blancas = total_final - len(pages)
            paginas_ajuste = paginas_blancas
            for _ in range(paginas_blancas):
                pages.append(Image.new("RGB", size, "white"))
            
            numbering_config.omit_last += paginas_ajuste
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=A4)
        page_width, page_height = A4 # 595.27, 841.89 points (210x297 mm)
        
        # Dimensions for A7 Virtual Page (Portrait)
        # A4 Landscape is 4x A7 Portrait width? No.
        # pstops uses A4 Portrait (210x297).
        # VPs are A7 Portrait (74.25 x 105).
        # 0.25h = 297/4 = 74.25mm. Matches VP Width.
        # But '0R' implies rotation. If VP is 74x105. Rotated -> 105x74.
        # A4 Width 210. 105 + 105 = 210. Matches.
        # So we construct VP as A7 Portrait (74.25mm x 105mm).
        
        vp_width_mm = 74.25
        vp_height_mm = 105.0
        # Convert to points (1 mm = 2.83465 pt)
        scale = 72 / 25.4
        vp_w = vp_width_mm * scale
        vp_h = vp_height_mm * scale
        
        total_numerables = total_real_pages - numbering_config.omit_first - (numbering_config.omit_last - paginas_ajuste)
        
        # 16 items per sheet (8 Front, 8 Back). Items are VPs.
        # Each VP contains 2 pages (Stacked).
        
        # layout specs: (vp_index, type='R'/'L', x_factor, y_factor)
        # R = -90 deg. L = 90 deg.
        # x_factor * page_width. y_factor * page_height.
        
        front_specs = [
            (0, 'R', 0.0, 0.25),
            (15, 'R', 0.0, 0.5),
            (12, 'R', 0.0, 0.75),
            (3, 'R', 0.0, 1.0),
            (7, 'L', 1.0, 0.0), # y=0
            (8, 'L', 1.0, 0.25),
            (11, 'L', 1.0, 0.5),
            (4, 'L', 1.0, 0.75)
        ]
        
        back_specs = [
            (2, 'L', 1.0, 0.75), 
            (13, 'L', 1.0, 0.5), 
            (14, 'L', 1.0, 0.25), 
            (1, 'L', 1.0, 0.0),
            (5, 'R', 0.0, 1.0), 
            (10, 'R', 0.0, 0.75), 
            (9, 'R', 0.0, 0.5), 
            (6, 'R', 0.0, 0.25)
        ]
        
        # Firmas de 32 páginas; la última puede ser más corta
        for offset in range(0, total_final, 32):
            if solo_hoja not in (None, offset // 32):
                continue
            tam_firma = min(32, total_final - offset)
            
            # --- Draw FRONT ---
            for spec in front_specs:
                BookletA8.draw_virtual_page_on_canvas(
                    c, spec, offset, tam_firma, pages,
                    vp_w, vp_h, page_width, page_height,
                    dibujar_bordes, numbering_config, total_numerables, total_real_pages, paginas_ajuste,
                    is_back=False
                )
                
            BookletA8.dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas)
                
            c.showPage()
            
            # --- Draw BACK ---
            for spec in back_specs:
                BookletA8.draw_virtual_page_on_canvas(
                    c, spec, offset, tam_firma, pages,
                    vp_w, vp_h, page_width, page_height,
                    dibujar_bordes, numbering_config, total_numerables, total_real_pages, paginas_ajuste,
                    is_back=True
                )
            
            BookletA8.dibujar_lineas(c, dibujar_linea_corte, dibujar_linea_doblar, colores_lineas)
                
            c.showPage()
            
        c.save()
        logging.info(f"PDF generado: {output_pdf}")
        with open(output_pdf, "wb") as f:
            f.write(packet.getvalue())

    @staticmethod
    def draw_virtual_page_on_canvas(c, spec, offset, tam_firma, pages, vp_w, vp_h, page_w, page_h, dibujar_bordes, numbering_config, total_numerables, real_total, paginas_ajuste, is_back=False):
        """
        Draws a Virtual Page (pair) onto the main canvas with transformation.
        VP is A7 Portrait (vp_w x vp_h).
        Contains 2 A8 pages (Stacked).
        """
        vp_idx, orientation, x_fac, y_fac = spec
        
        # Calculate Page Indices for this VP (Pair k)
        # Even k: Top=n-k, Bot=k+1
        # Odd k: Top=k+1, Bot=n-k
        if vp_idx >= tam_firma // 2:
            return  # Pieza vacía: se descarta al cortar
        
        p_top_rel = tam_firma - vp_idx if vp_idx % 2 == 0 else vp_idx + 1
        p_bot_rel = vp_idx + 1 if vp_idx % 2 == 0 else tam_firma - vp_idx
        
        # En el anverso se intercambian las mitades para que las páginas impares queden a la
        # derecha y el libro se abra de izquierda a derecha (el reverso ya sale espejado).
        if not is_back:
             p_top_rel, p_bot_rel = p_bot_rel, p_top_rel
            
        p_top_idx = offset + p_top_rel - 1
        p_bot_idx = offset + p_bot_rel - 1
        
        # Correct Back Orientation:
        # Front uses ROTATE_90 (Head Left).
        # Back uses ROTATE_270 (Head Right) to counteract the inversion caused by L/R Canvas rotation relative to sheet flip.
        rot_mode = Image.ROTATE_270 if is_back else Image.ROTATE_90
        
        # Setup Transform
        c.saveState()
        
        origin_x = x_fac * page_w
        origin_y = y_fac * page_h
        
        c.translate(origin_x, origin_y)
        
        if orientation == 'R':
            c.rotate(-90) # Clockwise
        elif orientation == 'L':
            c.rotate(90) # Counter-Clockwise
            
        # Draw VP Content (A7 Portrait)
        # Size: vp_w (74), vp_h (105).
        # Top Slot: y=vp_h/2 to vp_h.
        # Bottom Slot: y=0 to vp_h/2.
        
        sub_h = vp_h / 2
        
        # --- Top Slot (Page Top) ---
        if p_top_idx < len(pages):
            img = pages[p_top_idx]
            img_rot = img.transpose(rot_mode)
            
            draw_image(c, img_rot, 0, sub_h, vp_w, sub_h, maintain_aspect_ratio=True)
            if dibujar_bordes:
                c.rect(0, sub_h, vp_w, sub_h, stroke=1, fill=0)
            
            # Numbering
            page_num = p_top_idx + 1
            if page_num > numbering_config.omit_first and page_num <= real_total - (numbering_config.omit_last - paginas_ajuste):
                # If Back, rotate text 180 to match image orientation
                if is_back:
                    c.saveState()
                    # Rotate 180 around center of slot
                    cx = vp_w / 2
                    cy = sub_h + sub_h / 2
                    c.translate(cx, cy)
                    c.rotate(180)
                    c.translate(-cx, -cy)
                    draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=0, offset_y=sub_h, w=vp_w, h=sub_h)
                    c.restoreState()
                else:
                    draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=0, offset_y=sub_h, w=vp_w, h=sub_h)

        # --- Bottom Slot (Page Bottom) ---
        if p_bot_idx < len(pages):
            img = pages[p_bot_idx]
            img_rot = img.transpose(rot_mode)
            
            draw_image(c, img_rot, 0, 0, vp_w, sub_h, maintain_aspect_ratio=True)
            if dibujar_bordes:
                c.rect(0, 0, vp_w, sub_h, stroke=1, fill=0)
                
            page_num = p_bot_idx + 1
            if page_num > numbering_config.omit_first and page_num <= real_total - (numbering_config.omit_last - paginas_ajuste):
                if is_back:
                    c.saveState()
                    # Rotate 180 around center of slot
                    cx = vp_w / 2
                    cy = sub_h / 2
                    c.translate(cx, cy)
                    c.rotate(180)
                    c.translate(-cx, -cy)
                    draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=0, offset_y=0, w=vp_w, h=sub_h)
                    c.restoreState()
                else:
                    draw_page_number(c, page_num - numbering_config.omit_first, total_numerables, numbering_config, offset_x=0, offset_y=0, w=vp_w, h=sub_h)


        c.restoreState()
