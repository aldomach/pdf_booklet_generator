"""
Datos e imágenes de libros de Open Library (openlibrary.org), un catálogo abierto y gratuito, y
biografía, foto del autor y corrección de lo mal escrito de la Wikipedia en español.

Solo se consulta cuando el usuario lo pide, y se envía nada más que lo que escribió para buscar.
Las funciones que consultan tardan: se usan en segundo plano.
"""
import difflib
import io
import json
import os
import re
import ssl
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import certifi
from PIL import Image

from .barcodes import normalizar_isbn

SITIO = "https://openlibrary.org"
WIKIDATA = "https://www.wikidata.org"
WIKIPEDIA = "https://es.wikipedia.org"
IMAGENES = "https://covers.openlibrary.org"
ESPERA = 20  # segundos
TAMANO_MAXIMO = 8 * 1024 * 1024
MAXIMO_TAPAS = 12
POCOS_RESULTADOS = 5  # Con menos, se buscan también libros parecidos
MAXIMO_PARECIDOS = 15
LARGO_BIOGRAFIA = 700  # Lo que entra en una contratapa sin achicar demasiado la letra
FORMATOS_IMAGEN = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
IDIOMAS = {
    "spa": "español", "eng": "inglés", "por": "portugués", "fre": "francés", "ita": "italiano", "ger": "alemán",
    "cat": "catalán", "glg": "gallego", "baq": "vasco", "lat": "latín"
}


class SinConexion(Exception):
    """No se pudo consultar el catálogo"""


def _abrir(pedido):
    """
    Abre la dirección, siempre comprobando el certificado del sitio. Usa primero los de certifi: en
    Windows puede haber viejos y vencidos que hacen fallar a sitios que están bien. Los del sistema
    sirven si un antivirus o una red de trabajo agrega el suyo.
    """
    try:
        return urllib.request.urlopen(
            pedido, timeout=ESPERA, context=ssl.create_default_context(cafile=certifi.where())
        )
    except urllib.error.URLError as e:
        if not isinstance(e.reason, ssl.SSLError):
            raise
    return urllib.request.urlopen(pedido, timeout=ESPERA)


def _descargar(direccion):
    """Contenido de una dirección, o None si no existe"""
    pedido = urllib.request.Request(direccion, headers={"User-Agent": "PDFBooklet/1.0"})
    try:
        with _abrir(pedido) as respuesta:
            return respuesta.read(TAMANO_MAXIMO)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        motivo = "recibió demasiadas consultas" if e.code == 429 else f"no responde bien (error {e.code})"
        raise SinConexion(f"El catálogo {motivo}. Probá de nuevo en un rato.")
    except OSError:
        raise SinConexion("No se pudo consultar el catálogo. Revisá la conexión a internet y probá de nuevo.")


def _pedir(ruta, sitio=SITIO, **parametros):
    """Consulta el catálogo. Retorna un diccionario, vacío si no existe lo pedido"""
    contenido = _descargar(sitio + ruta + ("?" + urllib.parse.urlencode(parametros) if parametros else ""))
    try:
        datos = json.loads(contenido or b"{}")
    except ValueError:
        raise SinConexion("El catálogo no responde bien. Probá de nuevo en un rato.")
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


def _pedir_wikipedia(autor):
    """{"biografia", "foto"} del autor en la Wikipedia en español. Vacío si no está o no responde"""
    clave = (autor.get("remote_ids") or {}).get("wikidata")
    if not re.fullmatch(r"Q\d+", str(clave)):
        return {}
    try:
        ficha = _pedir(
            "/w/api.php", WIKIDATA, action="wbgetentities", ids=clave, props="sitelinks", sitefilter="eswiki",
            format="json"
        )
        titulo = ficha.get("entities", {}).get(clave, {}).get("sitelinks", {}).get("eswiki", {}).get("title")
        if not titulo:
            return {}
        # Sin pedir otra cosa, solo trae fotos de licencia libre
        paginas = _pedir(
            "/w/api.php", WIKIPEDIA, action="query", prop="extracts|pageimages", exintro=1, explaintext=1,
            redirects=1, piprop="thumbnail", pithumbsize=1000, titles=titulo, format="json", formatversion=2
        ).get("query", {}).get("pages") or [{}]
    except SinConexion:
        return {}  # Es un agregado: los datos del catálogo sirven igual
    foto = (paginas[0].get("thumbnail") or {}).get("source", "")
    partes = urllib.parse.urlsplit(foto)
    de_wikimedia = partes.scheme == "https" and (partes.hostname or "").endswith(".wikimedia.org")
    return {"biografia": _resumen(paginas[0].get("extract")), "foto": foto if de_wikimedia else None}


def buscar_libros(texto):
    """
    Busca por ISBN, título o autor. Si encuentra poco, agrega al final libros parecidos, por si
    hay algo mal escrito.
    
    Returns:
        Lista de {"obra", "titulo", "autores", "anio", "ediciones", "edicion", "parecido"}; "edicion"
        solo viene si se buscó por ISBN, y "parecido" indica que no coincide con lo escrito
    """
    isbn = normalizar_isbn(texto)
    if isbn:
        edicion = _pedir(f"/isbn/{isbn}.json")
        if not edicion:
            return []
        obras = edicion.get("works") or [{}]
        return [{
            "obra": obras[0].get("key"), "titulo": edicion.get("title", ""), "autores": [],
            "anio": _anio(edicion), "ediciones": 1, "edicion": edicion, "parecido": False
        }]
    palabras = re.findall(r"\w+", texto)
    if not palabras:
        return []
    libros = _buscar_texto(" ".join(palabras))
    if len(libros) < POCOS_RESULTADOS:
        vistos = {libro["obra"] for libro in libros}
        try:
            parecidos = _buscar_parecidos(palabras)
        except SinConexion:
            if not libros:
                raise
            parecidos = []
        libros += [{**libro, "parecido": True} for libro in parecidos if libro["obra"] not in vistos]
    return libros


def _buscar_texto(consulta):
    """Libros que tienen todas las palabras"""
    encontrados = _pedir(
        "/search.json", q=consulta, limit=30, lang="es", fields="key,title,author_name,first_publish_year,edition_count"
    )
    return [{
        "obra": libro.get("key"), "titulo": libro.get("title", ""), "autores": libro.get("author_name", []),
        "anio": libro.get("first_publish_year"), "ediciones": libro.get("edition_count", 0), "edicion": None,
        "parecido": False
    } for libro in encontrados.get("docs", [])]


def _buscar_parecidos(palabras):
    """Prueba con la ortografía corregida y, si no alcanza, con libros que tengan solo algunas palabras"""
    corregidas = re.findall(r"\w+", _corregir(" ".join(palabras)))
    libros = _buscar_texto(" ".join(corregidas)) if corregidas else []
    if len(libros) >= POCOS_RESULTADOS:
        return libros
    todas = list(dict.fromkeys(palabra.lower() for palabra in (*palabras, *corregidas)))
    largas = [palabra for palabra in todas if len(palabra) > 3] or todas
    try:
        # Si ninguna palabra existe, "palabra~2" admite hasta dos letras distintas
        sueltos = _buscar_texto(" OR ".join(largas)) or _buscar_texto(
            " OR ".join(f"{p}~{2 if len(p) > 5 else 1}" for p in largas)
        )
    except SinConexion:
        if not libros:
            raise
        sueltos = []
    vistos = {libro["obra"] for libro in libros}
    sueltos = [libro for libro in sueltos if libro["obra"] not in vistos]
    sueltos.sort(key=lambda libro: -_parecido(corregidas or palabras, libro))
    return libros + sueltos[:MAXIMO_PARECIDOS]


def _corregir(texto):
    """Lo que sugiere Wikipedia para algo mal escrito, o "" si no sugiere nada"""
    try:
        respuesta = _pedir(
            "/w/api.php", WIKIPEDIA, action="query", list="search", srsearch=texto, srlimit=1, srinfo="suggestion",
            format="json", formatversion=2
        )
    except SinConexion:
        return ""
    return ((respuesta.get("query") or {}).get("searchinfo") or {}).get("suggestion", "")


def _parecido(palabras, libro):
    """
    Cuánto se parece lo buscado al título y el autor. Compara en los dos sentidos, para que
    un título larguísimo no gane solo por tener más palabras.
    """
    def separar(texto):
        sin_acentos = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", texto.lower()))
        return re.findall(r"\w+", sin_acentos)
    
    def cubiertas(unas, otras):
        mejores = [max(difflib.SequenceMatcher(None, una, otra).ratio() for otra in otras) for una in unas]
        return sum(valor for valor in mejores if valor > 0.6) / len(unas)  # Menos que eso es casualidad
    
    buscadas, del_libro = separar(" ".join(palabras)), separar(" ".join([libro["titulo"], *libro["autores"]]))
    return cubiertas(buscadas, del_libro) + cubiertas(del_libro, buscadas) if del_libro else 0


def traer_libro(libro):
    """Completa un resultado de buscar_libros. Retorna {"obra", "autores", "ediciones", "wikipedia"}"""
    obra = _pedir_ficha(libro["obra"])
    claves = [(a.get("author") or {}).get("key") for a in obra.get("authors", []) if isinstance(a, dict)]
    claves = claves or [a.get("key") for a in (libro["edicion"] or {}).get("authors", [])]
    autores = [ficha for ficha in map(_pedir_ficha, claves[:3]) if ficha]
    if libro["edicion"]:
        ediciones = [libro["edicion"]]
    elif obra:
        ediciones = _pedir(obra["key"] + "/editions.json", limit=200).get("entries", [])
        ediciones = sorted(ediciones, key=lambda e: ("spa" not in _idiomas(e), -int(_anio(e) or 0)))
    else:
        ediciones = []
    wikipedia = _pedir_wikipedia(autores[0]) if len(autores) == 1 else {}
    return {"obra": obra, "autores": autores, "ediciones": ediciones, "wikipedia": wikipedia}


def imagenes_de(libro, edicion):
    """
    Imágenes que se pueden traer: ("tapas", "fotos"), cada una una lista de {"nombre", "chica", "grande"}.
    Primero las tapas de la edición elegida. El catálogo no aclara si alguna es una contratapa.
    """
    def imagen(tipo, numero, nombre):
        base = f"{IMAGENES}/{tipo}/id/{numero}"
        return {"nombre": nombre, "chica": f"{base}-M.jpg?default=false", "grande": f"{base}.jpg?default=false"}
    
    def numeros(ficha, clave):
        return [n for n in ficha.get(clave) or [] if isinstance(n, int) and n > 0]  # -1 es una borrada
    
    propias = list(dict.fromkeys(numeros(edicion, "covers")))
    otras = [n for ficha in (libro["obra"], *libro["ediciones"]) for n in numeros(ficha, "covers")]
    otras = [n for n in dict.fromkeys(otras) if n not in propias]
    tapas = [imagen("b", n, "De esta edición") for n in propias]
    tapas += [imagen("b", n, "De otra edición") for n in otras]
    
    foto = libro["wikipedia"].get("foto")
    fotos = [{"nombre": "De Wikipedia", "chica": foto, "grande": foto}] if foto else []
    if len(libro["autores"]) == 1:
        fotos += [imagen("a", n, "Del catálogo") for n in numeros(libro["autores"][0], "photos")[:3]]
    return tapas[:MAXIMO_TAPAS], fotos


def traer_miniaturas(direcciones, cancelado=lambda: False):
    """Retorna {dirección: contenido}, sin las que no se pudieron traer"""
    def traer(direccion):
        try:
            return None if cancelado() else _descargar(direccion)
        except SinConexion:
            return None
    
    with ThreadPoolExecutor(4) as grupo:
        return {d: contenido for d, contenido in zip(direcciones, grupo.map(traer, direcciones)) if contenido}


def guardar_imagenes(imagenes, carpeta, ya_traidas=None):
    """
    Trae imágenes y las guarda, sin pisar nunca otro archivo. No guarda ninguna si falla una.
    
    Args:
        imagenes: {dirección: nombre del archivo, sin extensión}
        ya_traidas: {dirección: contenido}, para no descargarlas otra vez
        
    Returns:
        {dirección: ruta}
    """
    traidas = {}
    for direccion in imagenes:
        contenido = (ya_traidas or {}).get(direccion) or _descargar(direccion)
        try:
            with Image.open(io.BytesIO(contenido or b"")) as imagen:
                extension = FORMATOS_IMAGEN.get(imagen.format)
                imagen.load()  # Falla si llegó incompleta
        except Exception:
            extension = None
        if not extension:
            raise SinConexion("Una de las imágenes no se pudo traer. Elegí otra.")
        traidas[direccion] = contenido, extension
    
    try:
        os.makedirs(carpeta, exist_ok=True)
        return {
            direccion: _guardar_sin_pisar(carpeta, imagenes[direccion], *traida)
            for direccion, traida in traidas.items()
        }
    except OSError as e:
        raise SinConexion(f"No se pudieron guardar las imágenes en {carpeta}: {e.strerror}")


def _guardar_sin_pisar(carpeta, nombre, contenido, extension):
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", nombre)
    nombre = re.sub(r"\s+", " ", nombre).strip(" .")[:100]
    numero = 1
    while True:
        ruta = os.path.join(carpeta, nombre + (f" ({numero})" if numero > 1 else "") + extension)
        try:
            with open(ruta, "xb") as archivo:
                archivo.write(contenido)
            return ruta
        except FileExistsError:
            if os.path.isfile(ruta):
                with open(ruta, "rb") as archivo:
                    if archivo.read() == contenido:
                        return ruta  # Ya se había traído
            numero += 1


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
    sinopsis = [_parrafos(obra.get("description")), _parrafos(edicion.get("description"))]
    if "spa" in _idiomas(edicion):
        sinopsis.reverse()  # La de la obra suele estar en inglés
    citas = [edicion.get("first_sentence"), *(
        e.get("excerpt") for e in obra.get("excerpts") or [] if isinstance(e, dict)
    ), obra.get("first_sentence")]
    colaboradores = [
        f"{c['role']}: {c['name']}" if c.get("role") else c["name"]
        for c in edicion.get("contributors", []) if isinstance(c, dict) and c.get("name")
    ] or [_nombre_derecho(c) for c in edicion.get("contributions") or [] if isinstance(c, str)]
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
        "texto_contratapa": sinopsis[0] or sinopsis[1],
        "frase": next((cita for cita in map(_parrafos, citas) if cita), ""),
        "biografia": libro["wikipedia"].get("biografia") or (
            _parrafos(autores[0].get("bio")) if len(autores) == 1 else ""
        )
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


def _nombre_derecho(nombre):
    """ "Breccia, Alberto, 1919-" pasa a "Alberto Breccia" """
    nombre = _limpio(re.sub(r",\s*\d{4}\s*-?\s*(\d{4})?\.?\s*$", "", nombre))
    partes = [parte.strip() for parte in nombre.split(",")]
    return " ".join(reversed(partes)) if len(partes) == 2 else nombre


def _resumen(texto):
    """Primer párrafo de una introducción; si es largo, hasta donde termina una oración"""
    if not isinstance(texto, str):
        return ""
    texto = re.sub(r"[\u200b\u2060\ufeff]|\[\d+\]", "", texto).strip().split("\n")[0].strip()
    if len(texto) > LARGO_BIOGRAFIA:
        corte = texto.rfind(". ", 0, LARGO_BIOGRAFIA)
        texto = texto[:corte + 1] if corte > 0 else texto[:LARGO_BIOGRAFIA].rsplit(" ", 1)[0] + "…"
    return texto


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
