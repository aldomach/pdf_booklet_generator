"""
Partes de una configuración o proyecto que se pueden guardar y abrir por separado.

Trabaja con los diccionarios de MainWindow.reunir_opciones. Cada archivo guarda en "partes" lo que
se eligió; los que no lo tienen son de versiones anteriores, que guardaban todo.
"""
import copy

from core.cover_templates import CAMPOS, IMAGENES
from .blank_insertion import ANTERIORES, BlankInsertionConfig, libro_de

CARAS = ("tapa", "contratapa", "lomo")
# Lo que es del libro; el resto de una plantilla (colores, letras) es del diseño de las tapas
CLAVES_DATOS = (*CAMPOS, *IMAGENES, "ajuste_imagen", "imagen_entera", "imagenes_caras", *ANTERIORES.values(), "lugares")

# parte: (nombre para el usuario, claves de la configuración, claves dentro de "blank_insertion")
PARTES = {
    "datos": ("Datos del libro y en qué cara van", (), ()),
    "tapas": ("Diseño de tapa, contratapa y lomo", ("covers_enabled",), CARAS),
    "libro": ("Hoja, tamaño del libro y patrón", ("hoja", "tipo", "patron"), ()),
    "ajuste": ("Ajustes de página", ("ajuste",), ()),
    "paginas": ("Páginas blancas e insertadas", ("modules_enabled",), ("modules", "modulos_sobre")),
    "exclusion": ("Páginas excluidas", ("exclusion_enabled", "pages_exclusion"), ()),
    "numeracion": ("Numeración", ("numbering",), ()),
    "salida": ("Opciones para crear el PDF", (
        "cut_line", "fold_line", "bordes", "separar_caras", "reverso_al_reves", "abrir_pdf", "nitido",
        "salida_tapas", "grafica"
    ), ()),
    "archivos": ("Dónde están las imágenes y los archivos insertados", (), ()),
    "pdf": ("Dónde está el PDF abierto", ("archivo",), ())
}


# Lo que es de un libro en particular: no va si se quieren usar las opciones guardadas en otro
PROPIAS_DEL_LIBRO = ("datos", "paginas", "exclusion", "archivos", "pdf")


def es_proyecto(datos):
    """Si un archivo guardado es un libro para seguir (con su PDF, aunque falte) y no solo opciones"""
    return bool(datos.get("archivo")) or "pdf" in datos.get("partes", ())


def _de_partes(libro, partes):
    """La parte de los datos de plantilla que corresponde: datos del libro, diseño o los dos"""
    return copy.deepcopy({
        clave: valor for clave, valor in (libro or {}).items()
        if ("datos" if clave in CLAVES_DATOS else "tapas") in partes
    })


def hay_datos(datos):
    """Indica si hay algún dato del libro cargado"""
    libro = libro_de(datos.get("blank_insertion", {})) or {}
    return any(libro.get(clave) for clave in (*CAMPOS, *IMAGENES))


def partes_de(datos):
    """Qué partes tiene un archivo guardado"""
    guardadas = datos.get("partes", list(PARTES))
    insercion = BlankInsertionConfig()
    insercion.from_dict(datos.get("blank_insertion", {}))
    ausentes = {"pdf": not datos.get("archivo"), "archivos": not insercion.archivos()}
    return [parte for parte in PARTES if parte in guardadas and not ausentes.get(parte)]


def recortar(datos, partes):
    """Copia solo las partes elegidas"""
    insercion = datos.get("blank_insertion", {})
    if "archivos" not in partes:
        config = BlankInsertionConfig()
        config.from_dict(insercion)
        insercion = config.to_dict(include_files=False)
    
    resultado, nueva = {"partes": [parte for parte in PARTES if parte in partes]}, {}
    for parte in resultado["partes"]:
        _, claves, internas = PARTES[parte]
        resultado.update({clave: copy.deepcopy(datos[clave]) for clave in claves if clave in datos})
        nueva.update({clave: copy.deepcopy(insercion[clave]) for clave in internas if clave in insercion})
    
    libro = insercion.get("libro") if {"datos", "tapas"} <= set(partes) else libro_de(insercion)
    if _de_partes(libro, partes):
        nueva["libro"] = _de_partes(libro, partes)
    for cara in CARAS:
        if (nueva.get(cara) or {}).get("plantilla"):
            nueva[cara]["plantilla"] = _de_partes(nueva[cara]["plantilla"], partes)
    if nueva:
        resultado["blank_insertion"] = nueva
    return resultado


def combinar(actual, nuevo, partes):
    """Reemplaza en la configuración actual las partes elegidas; las demás quedan como están"""
    nuevo = recortar(nuevo, partes)
    resultado = copy.deepcopy(actual)
    insercion, nueva = resultado.setdefault("blank_insertion", {}), nuevo.get("blank_insertion", {})
    libro_actual = libro_de(insercion)
    for parte in partes:
        _, claves, internas = PARTES[parte]
        for destino, origen, lista in ((resultado, nuevo, claves), (insercion, nueva, internas)):
            for clave in lista:
                destino.pop(clave, None)  # Lo que el archivo no trae vuelve a su valor inicial
                if clave in origen:
                    destino[clave] = origen[clave]
    
    if {"datos", "tapas"} <= set(partes):
        insercion.pop("libro", None)
        if "libro" in nueva:
            insercion["libro"] = nueva["libro"]
    elif "datos" in partes or "tapas" in partes:
        otras = {"datos", "tapas"} - set(partes)
        libro = {**_de_partes(libro_actual, otras), **_de_partes(libro_de(nueva), partes)}
        if libro:
            insercion["libro"] = libro
            for cara in CARAS:  # Las tres caras comparten los datos
                if (insercion.get(cara) or {}).get("plantilla") is not None:
                    insercion[cara]["plantilla"] = copy.deepcopy(libro)
    return resultado
