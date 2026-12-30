"""
Configuración de exclusión de páginas
"""


class PagesExclusionConfig:
    """Almacena la configuración de exclusión de páginas del PDF original"""
    
    def __init__(self):
        self.enabled = False
        self.exclusion_text = ""
        self.excluded_pages = []
    
    def to_dict(self):
        """Convierte la configuración a un diccionario"""
        return {
            "enabled": self.enabled,
            "exclusion_text": self.exclusion_text,
            "excluded_pages": self.excluded_pages
        }
    
    def from_dict(self, data):
        """Carga la configuración desde un diccionario"""
        self.enabled = data.get("enabled", False)
        self.exclusion_text = data.get("exclusion_text", "")
        self.excluded_pages = [n for n in data.get("excluded_pages", []) if isinstance(n, int)]
