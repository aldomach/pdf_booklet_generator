"""
Configuración de numeración de páginas
"""
from PySide6.QtGui import QColor


class PageNumberingConfig:
    """Almacena la configuración de numeración de páginas"""
    
    def __init__(self):
        self.enabled = False
        self.pattern = "{NUM}/{COUNT}"
        self.font_name = "Helvetica"
        self.font_size = 10
        self.angle = 0
        self.omit_first = 0
        self.omit_last = 0
        self.start_number = 1
        self.color = QColor(0, 0, 0, 255)
        self.pos_mode = 7  # Abajo-Centro por defecto
        self.margin = 10
        # Lugares del libro (desde 1) que no llevan número ni cuentan; se calcula al armarlo
        self.saltear = ()
    
    def to_dict(self):
        """Convierte la configuración a un diccionario"""
        return {
            "enabled": self.enabled,
            "pattern": self.pattern,
            "font_name": self.font_name,
            "font_size": self.font_size,
            "angle": self.angle,
            "omit_first": self.omit_first,
            "omit_last": self.omit_last,
            "start_number": self.start_number,
            "color_rgba": (
                self.color.red(),
                self.color.green(),
                self.color.blue(),
                self.color.alpha()
            ),
            "pos_mode": self.pos_mode,
            "margin": self.margin
        }
    
    def from_dict(self, data):
        """Carga la configuración desde un diccionario"""
        self.enabled = data.get("enabled", False)
        self.pattern = data.get("pattern", "{NUM}/{COUNT}")
        self.font_name = data.get("font_name", "Helvetica")
        self.font_size = data.get("font_size", 10)
        self.angle = data.get("angle", 0)
        self.omit_first = data.get("omit_first", 0)
        self.omit_last = data.get("omit_last", 0)
        self.start_number = data.get("start_number", 1)
        
        rgba = data.get("color_rgba", ())
        if len(rgba) != 4 or not all(isinstance(n, int) and 0 <= n <= 255 for n in rgba):
            rgba = (0, 0, 0, 255)
        self.color = QColor(rgba[0], rgba[1], rgba[2], rgba[3])
        
        self.pos_mode = data.get("pos_mode", 7)
        self.margin = data.get("margin", 10)