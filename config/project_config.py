"""
Manejo de proyectos y configuraciones
"""
import json
import os


class ProjectConfig:
    """Maneja la carga y guardado de proyectos y configuraciones"""
    
    @staticmethod
    def save_config(filename, config_data, include_files=False):
        """
        Guarda la configuración en un archivo JSON
        
        Args:
            filename: Ruta del archivo donde guardar
            config_data: Diccionario con toda la configuración
            include_files: Si True, incluye rutas de archivos (proyecto completo)
        """
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)
            return True
        except Exception as e:
            raise Exception(f"No se pudo guardar la configuración: {e}")
    
    @staticmethod
    def load_config(filename):
        """
        Carga la configuración desde un archivo JSON
        
        Args:
            filename: Ruta del archivo a cargar
            
        Returns:
            Diccionario con la configuración cargada
        """
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data
        except Exception as e:
            raise Exception(f"No se pudo abrir la configuración: {e}")
    
    @staticmethod
    def validate_config(data, required_keys=None):
        """
        Valida que la configuración contenga las claves requeridas
        
        Args:
            data: Diccionario de configuración
            required_keys: Lista de claves que deben existir
            
        Returns:
            (is_valid, missing_keys)
        """
        if required_keys is None:
            required_keys = ["tipo", "patron"]
        
        missing = [key for key in required_keys if key not in data]
        return len(missing) == 0, missing