"""
Datos de libros de Open Library (openlibrary.org), un catálogo abierto y gratuito.

Solo se consulta cuando el usuario lo pide, y se envía nada más que lo que escribió para buscar.
Las funciones que consultan tardan: se usan en segundo plano.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .barcodes import normalizar_isbn

SITIO = "https://openlibrary.org"
ESPERA = 20  # segundos
TAMANO_MAXIMO = 8 * 1024 * 1024
IDIOMAS = {
    "spa": "español", "eng": "inglés", "por": "portugués", "fre": "francés", "ita": "italiano", "ger": "alemán",
    "cat": "catalán", "glg": "gallego", "baq": "vasco", "lat": "latín"
}


class SinConexion(Exception):
    """No se pudo consultar el catálogo"""


def _pedir(ruta, **parametros):
    """Consulta el catálogo. Retorna un diccionario, vacío si no existe lo pedido"""
    direccion = SITIO + ruta + ("?" + urllib.parse.urlencode(parametros) if parametros else "")
    pedido = urllib.request.Request(direccion, headers={"User-Agent": "PDFBooklet/1.0"})
    try:
        with urllib.request.urlopen(pedido, timeout=ESPERA) as respuesta:
            datos = json.loads(respuesta.read(TAMANO_MAXIMO))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}
        motivo = "recibió demasiadas consultas" if e.code == 429 else f"no responde bien (error {e.code})"
        raise SinConexion(f"El catálogo {motivo}. Probá de nuevo en un rato.")
    except (OSError, ValueError):
        raise SinConexion("No se pudo consultar el catálogo. Revisá la conexión a internet y probá de nuevo.")
    return datos if isinstance(datos, dict) else {}


def _pedir_ficha(clave):
    """Ficha de una obra o un autor; si se unió con otra, trae la que quedó"""
    for _ in range(3):
        if not re.fullmatch(r"/(works|authors)/OL\d+[WA]", clave or ""):
            return {}
        ficha = _pedir(clave + ".json")
        if (ficha.get("type") or {}).get("key") != "/type/redirect":
            return ficha
        clave = ficha.get("location")
    return {}


def buscar_libros(texto):
    """
    Busca por ISBN, título o autor.
    
    Returns:
        Lista de {"obra", "titulo", "autores", "anio", "ediciones", "edicion"}; "edicion" solo
        viene si se buscó por ISBN
    """
    isbn = normalizar_isbn(texto)
    if isbn:
        edicion = _pedir(f"/isbn/{isbn}.json")
        if not edicion:
            return []
        obras = edicion.get("works") or [{}]
        return [{
            "obra": obras[0].get("key"), "titulo": edicion.get("title", ""), "autores": [],
            "anio": _anio(edicion), "ediciones": 1, "edicion": edicion
        }]
    encontrados = _pedir(
        "/search.json", q=texto, limit=30, lang="es", fields="key,title,author_name,first_publish_year,edition_count"
    )
    return [{
        "obra": libro.get("key"), "titulo": libro.get("title", ""), "autores": libro.get("author_name", []),
        "anio": libro.get("first_publish_year"), "ediciones": libro.get("edition_count", 0), "edicion": None
    } for libro in encontrados.get("docs", [])]


def traer_libro(libro):
    """Completa un resultado de buscar_libros. Retorna {"obra", "autores", "ediciones"} con sus fichas"""
    obra = _pedir_ficha(libro["obra"])
    claves = [(a.get("author") or {}).get("key") for a in obra.get("authors", []) if isinstance(a, dict)]
    claves = claves or [a.get("key") for a in (libro["edicion"] or {}).get("authors", [])]
    autores = [ficha for ficha in map(_pedir_ficha, claves[:3]) if ficha]
    if libro["edicion"]:
        ediciones = [libro["edicion"]]
    elif obra:
        ediciones = _pedir(obra["key"] + "/editions.json", limit=200).get("entries", [])
        ediciones.sort(key=lambda e: ("spa" not in _idiomas(e), -int(_anio(e) or 0)))
    else:
        ediciones = []
    return {"obra": obra, "autores": autores, "ediciones": ediciones}


def nombre_edicion(edicion):
    """Renglón que la distingue de las demás"""
    partes = [_limpio(edicion.get("title")), _primero(edicion.get("publishers")), str(_anio(edicion) or "")]
    partes += [", ".join(IDIOMAS.get(i, i) for i in _idiomas(edicion))]
    return " · ".join(parte for parte in partes if parte)


def datos_de_edicion(libro, edicion):
    """
    Pasa las fichas a los campos de las plantillas (ver cover_templates.CAMPOS). Solo incluye lo
    que se encontró.
    
    Args:
        libro: Lo que retorna traer_libro
        edicion: Una de sus ediciones, o {} si no tiene
    """
    obra, autores = libro["obra"], libro["autores"]
    colaboradores = [
        f"{c['role']}: {c['name']}" if c.get("role") else c["name"]
        for c in edicion.get("contributors", []) if isinstance(c, dict) and c.get("name")
    ]
    isbn = next((n for n in map(normalizar_isbn, [
        *edicion.get("isbn_13", []), *edicion.get("isbn_10", [])
    ]) if n), "")
    lugar = _primero(edicion.get("publish_places"))
    datos = {
        "titulo": _limpio(edicion.get("title") or obra.get("title")),
        "subtitulo": _limpio(edicion.get("subtitle") or obra.get("subtitle")),
        "autor": ", ".join(a["name"] for a in autores if a.get("name")),
        "colaboradores": "; ".join(colaboradores),
        "coleccion": _primero(edicion.get("series")),
        "editorial": _primero(edicion.get("publishers")),
        "edicion": _limpio(edicion.get("edition_name")),
        "lugar_fecha": ", ".join(str(p) for p in (lugar, _anio(edicion)) if p),
        "isbn": isbn,
        "texto_contratapa": _parrafos(obra.get("description")) or _parrafos(edicion.get("description")),
        "biografia": _parrafos(autores[0].get("bio")) if len(autores) == 1 else ""
    }
    return {campo: valor for campo, valor in datos.items() if valor}


def _anio(edicion):
    encontrado = re.search(r"\b(1[4-9]|20)\d\d\b", str(edicion.get("publish_date", "")))
    return encontrado.group() if encontrado else None


def _idiomas(edicion):
    return [str(i.get("key", "")).split("/")[-1] for i in edicion.get("languages", []) if isinstance(i, dict)]


def _limpio(texto):
    """Un renglón, sin los signos que dejan las fichas de biblioteca"""
    limpio = re.sub(r"\s+", " ", texto if isinstance(texto, str) else "").strip(" /:;,[]")
    # "Martín Fierro." pierde el punto; "22a ed." y "S.A." lo conservan
    return limpio[:-1] if re.search(r"[^\W\d_]{4,}\.$", limpio) else limpio


def _primero(lista):
    return _limpio(lista[0]) if isinstance(lista, list) and lista else ""


def _parrafos(texto):
    """Texto largo, sin las fuentes ni los enlaces que se agregan al final"""
    if isinstance(texto, dict):
        texto = texto.get("value")
    if not isinstance(texto, str):
        return ""
    texto = re.split(r"\n\s*-{4,}|\n\s*\[\d+\]:|\(\[[^\]]*\]", texto.replace("\r\n", "\n"))[0]
    texto = re.sub(r"\[([^\]]+)\](\([^)]*\)|\[\d+\])", r"\1", texto)
    texto = re.sub(r"\*+|__", "", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()
