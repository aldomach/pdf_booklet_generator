from PIL import Image

def apply_image_adjustments(image, config):
    """
    Aplica ajustes (rotación, espejo, escala) a una imagen PIL.
    
    Args:
        image (PIL.Image): Imagen original.
        config (dict): Configuración con claves:
            - rotation (int): 0, 90, 180, 270 (grados CW).
            - flip_h (bool): Espejo horizontal.
            - flip_v (bool): Espejo vertical.
            - scale (float): Factor de escala (ej. 1.0, 0.5, 2.0).
            
    Returns:
        PIL.Image: Imagen transformada.
    """
    if not config:
        return image
        
    # Copia para no modificar original si fuera necesario (aunque PIL suele retornar copias en transformaciones)
    img = image.copy()
    
    # Rotación
    # Asumimos que la rotación en UI es Clockwise (CW)
    # PIL rotate es Counter-Clockwise (CCW)
    # 90 CW = 270 CCW (-90)
    rotation = config.get('rotation', 0)
    if rotation != 0:
        # expand=True ajusta el tamaño del canvas al rotar
        # Usamos BICUBIC para mejor calidad en rotaciones arbitrarias
        img = img.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC)
    
    # Espejo Horizontal
    if config.get('flip_h', False):
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
        
    # Espejo Vertical
    if config.get('flip_v', False):
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    
    # Escala
    scale = config.get('scale', 1.0)
    if scale != 1.0 and scale > 0:
        w, h = img.size
        new_w = int(w * scale)
        new_h = int(h * scale)
        # Usar LANCZOS para mejor calidad
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        
    return img
