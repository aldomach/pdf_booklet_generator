from PIL import Image, ImageDraw, ImageFont

def generate_simulated_pages(num_pages, width=595, height=842):
    """
    Genera una lista de imágenes PIL con números grandes centrados.
    Ancla el origen en top-left como es estándar en PIL.
    """
    pages = []
    # Intentar cargar una fuente grande
    try:
        # En Windows a veces es arial.ttf
        font = ImageFont.truetype("arial.ttf", 200)
    except:
        font = None # Default
        
    for i in range(1, num_pages + 1):
        img = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(img)
        
        text = str(i)
        
        # Calcular centro
        # bbox = draw.textbbox((0, 0), text, font=font)
        # text_w = bbox[2] - bbox[0]
        # text_h = bbox[3] - bbox[1]
        # x = (width - text_w) / 2
        # y = (height - text_h) / 2
        
        # Simplest center if font is default is tricky, but with TrueType it's easier.
        # Fallback to simple drawing if font fails
        
        if font:
            draw.text((width/2, height/2), text, font=font, fill="black", anchor="mm")
        else:
            # Draw big text manually or without font object (will be small)
            # Just draw text
            draw.text((width/2, height/2), text, fill="black", anchor="mm")
            
        # Draw border
        draw.rectangle([0, 0, width-1, height-1], outline="black", width=2)
        
        pages.append(img)
        
    return pages
