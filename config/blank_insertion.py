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
# Dónde se recuerdan las que se usaron antes en cada una, para poder volver a elegirlas
ANTERIORES = {"imagen": "otras_imagenes", "foto_autor": "otras_fotos"}


def usa_plantilla(cara):
    """Indica si una cara (tapa o contratapa) se crea con plantilla en lugar de un archivo"""
    return bool(cara.get("plantilla")) and cara.get("origen", "plantilla") == "plantilla"


def imagenes_de_caras(plantilla):
    """Lo que alguna cara tiene distinto del resto: {cara: imágenes y ajuste} (ver cover_templates.datos_de)"""
    caras = plantilla.get("imagenes_caras")
    return {cara: propias for cara, propias in caras.items() if isinstance(propias, dict)} if isinstance(caras, dict) else {}


def quitar_imagenes(plantilla):
    """Le saca a una plantilla las rutas de sus archivos"""
    for propias in imagenes_de_caras(plantilla).values():
        if "imagen" in propias:
            propias.clear()  # El ajuste era de esa imagen
        propias.pop("foto_autor", None)
    plantilla.update(dict.fromkeys(IMAGENES_PLANTILLA))
    for clave in ANTERIORES.values():
        plantilla.pop(clave, None)


def libro_de(insercion):
    """
    Datos de la plantilla (libro y diseño), o None. Las caras los comparten; si en un archivo
    anterior son distintos, valen los de una cara que use plantilla.
    """
    caras = [insercion.get(cara) or {} for cara in ("tapa", "contratapa", "lomo")]
    con_datos = sorted((c for c in caras if c.get("plantilla")), key=lambda c: not usa_plantilla(c))
    return con_datos[0]["plantilla"] if con_datos else insercion.get("libro")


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
        # Los datos de la plantilla, para no perderlos aunque ninguna cara la use
        self.libro = None
    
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
            for cara in (tapa_copy, contratapa_copy):
                cara.pop("archivo", None)
                cara.pop("otros_archivos", None)
            # La plantilla se guarda, pero sin las rutas de sus imágenes
            data["lomo"] = copy.deepcopy(self.lomo)
            data["modules"] = [m for m in data["modules"] if not m.get("archivo")]
            for cara in (tapa_copy, contratapa_copy, data["lomo"]):
                if cara.get("plantilla"):
                    quitar_imagenes(cara["plantilla"])
            data["tapa"] = tapa_copy
            data["contratapa"] = contratapa_copy
        
        if self.libro:
            data["libro"] = copy.deepcopy(self.libro)
            if not include_files:
                quitar_imagenes(data["libro"])
        
        return data
    
    def from_dict(self, data):
        """Carga la configuración desde un diccionario; lo que falta queda en su valor inicial"""
        inicial = BlankInsertionConfig()
        self.modules = [m for m in data.get("modules", []) if isinstance(m, dict)]
        self.modulos_sobre = "restantes" if data.get("modulos_sobre") == "restantes" else "original"
        self.tapa = {**inicial.tapa, **data.get("tapa", {})}
        self.contratapa = {**inicial.contratapa, **data.get("contratapa", {})}
        for cara in (self.tapa, self.contratapa):
            if "otros_archivos" in cara:
                guardados = cara["otros_archivos"] if isinstance(cara["otros_archivos"], list) else []
                cara["otros_archivos"] = [
                    {"page_number": 1, "adjustment": {}, **otro} for otro in guardados
                    if isinstance(otro, dict) and isinstance(otro.get("archivo"), str)
                ]
        self.lomo = {**LOMO_INICIAL, **data.get("lomo", {})}
        self.libro = data.get("libro") or None
    
    def _plantillas(self):
        """Cada copia de los datos de la plantilla"""
        copias = [cara.get("plantilla") for cara in (self.tapa, self.contratapa, self.lomo)]
        return [datos for datos in (*copias, self.libro) if datos]
    
    def conservar_archivos(self, otra, con_modulos=True):
        """Toma de otra configuración los archivos que en esta faltan"""
        if con_modulos:
            self.modules += [m for m in otra.modules if m.get("archivo")]
        for cara, anterior in ((self.tapa, otra.tapa), (self.contratapa, otra.contratapa)):
            if not cara.get("archivo") and anterior.get("archivo"):
                cara["archivo"], cara["page_number"] = anterior["archivo"], anterior["page_number"]
            if not cara.get("otros_archivos") and anterior.get("otros_archivos"):
                cara["otros_archivos"] = anterior["otros_archivos"]
        for clave in IMAGENES_PLANTILLA:
            imagen = next((datos[clave] for datos in otra._plantillas() if datos.get(clave)), None)
            for datos in self._plantillas():
                if imagen and not datos.get(clave):
                    datos[clave] = imagen
        propias = next((imagenes_de_caras(datos) for datos in otra._plantillas() if imagenes_de_caras(datos)), {})
        for datos in self._plantillas():
            for cara, valores in propias.items():
                actuales = imagenes_de_caras(datos).get(cara)
                if any(valores.get(clave) for clave in IMAGENES_PLANTILLA) and not actuales:
                    datos["imagenes_caras"] = {**imagenes_de_caras(datos), cara: copy.deepcopy(valores)}
        for clave in ANTERIORES.values():
            otras = next((datos[clave] for datos in otra._plantillas() if datos.get(clave)), [])
            for datos in self._plantillas():
                if otras and not datos.get(clave):
                    datos[clave] = list(otras)
    
    def _de_reserva(self):
        """Imágenes que una cara usó antes, guardadas para poder volver a ellas"""
        return [otro for cara in (self.tapa, self.contratapa) for otro in cara.get("otros_archivos") or []]
    
    def es_de_reserva(self, lugar):
        """Indica si un lugar de archivos() no se usa en el libro: si falta, no hace falta avisar"""
        return any(lugar is otro for otro in self._de_reserva())
    
    def archivos(self):
        """Rutas de todos los archivos que usa: lista de (diccionario, clave) para leerlas o cambiarlas"""
        lugares = [(self.tapa, "archivo"), (self.contratapa, "archivo")]
        lugares += [(datos, clave) for datos in self._plantillas() for clave in IMAGENES_PLANTILLA]
        lugares += [
            (propias, clave) for datos in self._plantillas() for propias in imagenes_de_caras(datos).values()
            for clave in IMAGENES_PLANTILLA
        ]
        lugares += [(otro, "archivo") for otro in self._de_reserva()]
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
            "lomo": self.lomo,
            "libro": self.libro
        }