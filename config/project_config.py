"""
Manejo de proyectos y configuraciones

Una configuración guarda las opciones; un proyecto guarda además las rutas de los archivos.
Las dos usan el mismo formato JSON, y el usuario elige qué partes van (config/partes.py).
"""
import json
import os

NUMERO = (int, float)

# Qué se espera en cada clave. Lo que no coincide se descarta y se le avisa al usuario.
ESQUEMA = {
    "partes": list,
    "hoja": str, "tipo": int, "patron": int, "cut_line": bool, "fold_line": bool, "bordes": bool,
    "modules_enabled": bool, "covers_enabled": bool, "exclusion_enabled": bool,
    "separar_caras": bool, "reverso_al_reves": bool, "abrir_pdf": bool, "nitido": bool,
    "salida_tapas": {"tapas": str, "lomo_al_final": bool, "lomo_aparte": bool},
    "grafica": {"crear": bool, "sangrado": int, "margen": int},
    "ajuste": {
        "rotation": NUMERO, "flip_h": bool, "flip_v": bool, "scale": NUMERO, "x": NUMERO, "y": NUMERO,
        "pares": dict, "impares": dict, "especiales": list
    },
    "blank_insertion": {"modules": list, "modulos_sobre": str, "tapa": dict, "contratapa": dict, "lomo": dict, "libro": dict},
    "numbering": {
        "enabled": bool, "pattern": str, "font_name": str, "font_size": NUMERO, "angle": NUMERO,
        "omit_first": int, "omit_last": int, "start_number": int, "color_rgba": list,
        "pos_mode": int, "margin": NUMERO, "ocultas": list, "sin_contar": list
    },
    "pages_exclusion": {"enabled": bool, "exclusion_text": str, "excluded_pages": list},
    "archivo": str
}

NOMBRES = {
    "partes": "lista de partes guardadas",
    "hoja": "hoja para imprimir", "tipo": "tipo de libro", "patron": "patrón", "salida_tapas": "dónde se guardan las tapas",
    "grafica": "PDF para gráfica", "ajuste": "ajustes de página", "blank_insertion": "páginas blancas y tapas", "numbering": "numeración",
    "pages_exclusion": "páginas excluidas", "archivo": "archivo PDF"
}


class ArchivoIncompatible(Exception):
    """El archivo no es una configuración ni un proyecto de esta app"""


class ProjectConfig:
    """Maneja la carga y guardado de proyectos y configuraciones"""
    
    @staticmethod
    def save_config(filename, config_data):
        """Guarda un diccionario en un archivo JSON"""
        # Escribir primero aparte: si algo falla, no se pierde el archivo anterior
        temporal = filename + ".tmp"
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        os.replace(temporal, filename)
    
    @staticmethod
    def load_config(filename):
        """
        Carga una configuración o un proyecto.
        
        Returns:
            (diccionario solo con lo que se puede usar, lista de lo que se descartó)
        """
        try:
            with open(filename, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise ArchivoIncompatible(f"No se pudo leer el archivo: {e}")
        if not isinstance(data, dict) or not set(data) & set(ESQUEMA):
            raise ArchivoIncompatible("No es una configuración ni un proyecto de esta aplicación.")
        
        usable, problemas = {}, []
        for clave, esperado in ESQUEMA.items():
            if clave in data:
                valor, sirve = _filtrar(data[clave], esperado)
                if valor is not None:
                    usable[clave] = valor
                if not sirve:
                    problemas.append(NOMBRES.get(clave, clave))
        return usable, problemas


def _filtrar(valor, esperado):
    """Retorna (parte del valor que se puede usar o None, True si se puede usar todo)"""
    if not isinstance(esperado, dict):
        # En Python un bool también es int, pero acá mezclarlos es un error
        sirve = isinstance(valor, esperado) and (esperado is bool or not isinstance(valor, bool))
        return (valor, True) if sirve else (None, False)
    if not isinstance(valor, dict):
        return None, False
    partes = {k: _filtrar(v, esperado[k]) for k, v in valor.items() if k in esperado}
    return {k: v for k, (v, _) in partes.items() if v is not None}, all(sirve for _, sirve in partes.values())


def buscar_archivo(ruta, carpeta_proyecto):
    """
    Ubica un archivo de un proyecto. Si no está en su lugar, lo busca al lado del proyecto, por
    si se movió la carpeta completa. Retorna None si no aparece.
    """
    for candidata in (ruta, os.path.join(carpeta_proyecto, os.path.basename(ruta.replace("\\", "/")))):
        if os.path.isfile(candidata):
            return candidata
    return None
