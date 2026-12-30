"""
Configuración de inserción de páginas en blanco
"""
import copy


# ancho, carton y borde (lo que se dobla en una tapa dura) en mm; papel en gramos; hoja del pliego: "auto" o una clave de cover_sheet.HOJAS
LOMO_INICIAL = {
    "agregar": False, "ancho": 5.0, "sentido": "sube", "papel": 80, "carton": 2.0, "hoja": "auto", "borde": 0
}

# Archivos de imagen que guarda una plantilla, además de sus textos
IMAGENES_PLANTILLA = ("imagen", "foto_autor")


def usa_plantilla(cara):
    """Indica si una cara (tapa o contratapa) se crea con plantilla en lugar de un archivo"""
    return bool(cara.get("plantilla")) and cara.get("origen", "plantilla") == "plantilla"


class BlankInsertionConfig:
    """Almacena la configuración de inserción de páginas en blanco"""
    
    def __init__(self):
        self.modules = []
        self.modulos_sobre = "original"  # O "restantes": cómo se cuentan sus posiciones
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
        # El lomo usa los datos de la plantilla de las tapas; "plantilla" es para cuando no la usan
        self.lomo = dict(LOMO_INICIAL)
    
    def to_dict(self, include_files=True):
        """
        Convierte la configuración a un diccionario
        
        Args:
            include_files: Si False, excluye las rutas de archivos (para configuración)
        """
        data = {
            "modules": copy.deepcopy(self.modules),
            "modulos_sobre": self.modulos_sobre
        }
        
        if include_files:
            data["tapa"] = copy.deepcopy(self.tapa)
            data["contratapa"] = copy.deepcopy(self.contratapa)
            data["lomo"] = copy.deepcopy(self.lomo)
        else:
            # Excluir archivos
            tapa_copy = copy.deepcopy(self.tapa)
            contratapa_copy = copy.deepcopy(self.contratapa)
            if "archivo" in tapa_copy:
                del tapa_copy["archivo"]
            if "archivo" in contratapa_copy:
                del contratapa_copy["archivo"]
            # La plantilla se guarda, pero sin las rutas de sus imágenes
            data["lomo"] = copy.deepcopy(self.lomo)
            data["modules"] = [m for m in data["modules"] if not m.get("archivo")]
            for cara in (tapa_copy, contratapa_copy, data["lomo"]):
                if cara.get("plantilla"):
                    cara["plantilla"].update({clave: None for clave in IMAGENES_PLANTILLA})
            data["tapa"] = tapa_copy
            data["contratapa"] = contratapa_copy
        
        return data
    
    def from_dict(self, data):
        """Carga la configuración desde un diccionario; lo que falta queda en su valor inicial"""
        inicial = BlankInsertionConfig()
        self.modules = [m for m in data.get("modules", []) if isinstance(m, dict)]
        self.modulos_sobre = "restantes" if data.get("modulos_sobre") == "restantes" else "original"
        self.tapa = {**inicial.tapa, **data.get("tapa", {})}
        self.contratapa = {**inicial.contratapa, **data.get("contratapa", {})}
        self.lomo = {**LOMO_INICIAL, **data.get("lomo", {})}
    
    def conservar_archivos(self, otra):
        """Toma de otra configuración los archivos que en esta faltan"""
        self.modules += [m for m in otra.modules if m.get("archivo")]
        for cara, anterior in ((self.tapa, otra.tapa), (self.contratapa, otra.contratapa)):
            if not cara.get("archivo") and anterior.get("archivo"):
                cara["archivo"], cara["page_number"] = anterior["archivo"], anterior["page_number"]
        for clave in IMAGENES_PLANTILLA:
            imagen = next(
                (c["plantilla"][clave] for c in (otra.tapa, otra.contratapa) if (c.get("plantilla") or {}).get(clave)),
                None
            )
            for cara in (self.tapa, self.contratapa, self.lomo):
                if cara.get("plantilla") and not cara["plantilla"].get(clave):
                    cara["plantilla"][clave] = imagen
    
    def archivos(self):
        """Rutas de todos los archivos que usa: lista de (diccionario, clave) para leerlas o cambiarlas"""
        lugares = [(self.tapa, "archivo"), (self.contratapa, "archivo")]
        lugares += [
            (cara["plantilla"], clave) for cara in (self.tapa, self.contratapa, self.lomo) if cara.get("plantilla")
            for clave in IMAGENES_PLANTILLA
        ]
        lugares += [(modulo, "archivo") for modulo in self.modules]
        return [(datos, clave) for datos, clave in lugares if datos.get(clave)]
    
    def archivos_del_libro(self, con_tapas, con_modulos):
        """Rutas de los archivos que aparecen en el libro o en su pliego, según lo que esté activado"""
        from core.cover_templates import imagenes_en_uso
        
        rutas = [modulo.get("archivo") for modulo in self.modules] if con_modulos else []
        for nombre, cara in (("tapa", self.tapa), ("contratapa", self.contratapa), ("lomo", self.lomo)):
            if not con_tapas or not cara.get("agregar"):
                continue
            if nombre != "lomo" and not usa_plantilla(cara):
                rutas.append(cara.get("archivo"))
            elif cara.get("plantilla"):
                rutas += imagenes_en_uso(cara["plantilla"], nombre)
        return list(dict.fromkeys(ruta for ruta in rutas if ruta))
    
    def tiene_contenido_propio(self):
        """Indica si alguna de las caras activas usa un archivo o una plantilla"""
        return any(
            cara.get("agregar", False) and bool(cara.get("archivo") or usa_plantilla(cara))
            for cara in (self.tapa, self.contratapa)
        )
    
    def get_config_dict(self):
        """Retorna el diccionario completo de configuración"""
        return {
            "modules": self.modules,
            "modulos_sobre": self.modulos_sobre,
            "tapa": self.tapa,
            "contratapa": self.contratapa,
            "lomo": self.lomo
        }