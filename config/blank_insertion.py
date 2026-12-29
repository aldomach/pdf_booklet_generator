"""
Configuración de inserción de páginas en blanco
"""
import copy


class BlankInsertionConfig:
    """Almacena la configuración de inserción de páginas en blanco"""
    
    def __init__(self):
        self.modules = []
        self.tapa = {
            "agregar": True,
            "archivo": None,
            "pagina_blanco_despues": True,
            "cantidad_blancos_despues": 1,
            "page_number": 1
        }
        self.contratapa = {
            "agregar": True,
            "archivo": None,
            "pagina_blanco_antes": True,
            "cantidad_blancos_antes": 1,
            "page_number": 1
        }
    
    def to_dict(self, include_files=True):
        """
        Convierte la configuración a un diccionario
        
        Args:
            include_files: Si False, excluye las rutas de archivos (para configuración)
        """
        data = {
            "modules": copy.deepcopy(self.modules)
        }
        
        if include_files:
            data["tapa"] = copy.deepcopy(self.tapa)
            data["contratapa"] = copy.deepcopy(self.contratapa)
        else:
            # Excluir archivos
            tapa_copy = copy.deepcopy(self.tapa)
            contratapa_copy = copy.deepcopy(self.contratapa)
            if "archivo" in tapa_copy:
                del tapa_copy["archivo"]
            if "archivo" in contratapa_copy:
                del contratapa_copy["archivo"]
            # La plantilla se guarda, pero sin la ruta de su imagen
            for cara in (tapa_copy, contratapa_copy):
                if cara.get("plantilla"):
                    cara["plantilla"]["imagen"] = None
            data["tapa"] = tapa_copy
            data["contratapa"] = contratapa_copy
        
        return data
    
    def from_dict(self, data):
        """Carga la configuración desde un diccionario"""
        self.modules = data.get("modules", [])
        
        if "tapa" in data:
            self.tapa = data["tapa"]
            # Asegurar compatibilidad con versiones antiguas
            if "cantidad_blancos_despues" not in self.tapa:
                self.tapa["cantidad_blancos_despues"] = 1
        else:
            self.tapa = {
                "agregar": True,
                "archivo": None,
                "pagina_blanco_despues": True,
                "cantidad_blancos_despues": 1,
                "page_number": 1
            }
        
        if "contratapa" in data:
            self.contratapa = data["contratapa"]
            # Asegurar compatibilidad con versiones antiguas
            if "cantidad_blancos_antes" not in self.contratapa:
                self.contratapa["cantidad_blancos_antes"] = 1
        else:
            self.contratapa = {
                "agregar": True,
                "archivo": None,
                "pagina_blanco_antes": True,
                "cantidad_blancos_antes": 1,
                "page_number": 1
            }
    
    def tiene_contenido_propio(self):
        """Indica si alguna de las caras activas usa un archivo o una plantilla"""
        return any(
            cara.get("agregar", False) and bool(cara.get("archivo") or cara.get("plantilla"))
            for cara in (self.tapa, self.contratapa)
        )
    
    def get_config_dict(self):
        """Retorna el diccionario completo de configuración"""
        return {
            "modules": self.modules,
            "tapa": self.tapa,
            "contratapa": self.contratapa
        }