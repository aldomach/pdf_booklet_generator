"""
Generación de tapa y contratapa con plantillas.

Cada plantilla es un archivo JSON de la carpeta plantillas/ (formato en plantillas/LEEME.md).
Las plantillas se diseñan en una A4: las celdas de los libros A4 a A8 tienen su proporción,
así que la tapa ocupa la página completa.

El lomo se dibuja acostado y se gira. Solo sale en el pliego de tapa (core/cover_sheet.py).
"""
import json
import logging
import os
from functools import lru_cache

from PIL import Image, ImageOps
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QTransform

from . import plantillas_basicas
from .barcodes import dibujar_isbn, dibujar_qr
from .formatos import MEDIDA_A4
from .image_transform_utils import ubicar_imagen

CARPETA_PLANTILLAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plantillas")

PUNTOS_POR_PULGADA = 200
PX_POR_MM = 1654 / 210
PX_POR_PT = PUNTOS_POR_PULGADA / 72
TEXTO_MINIMO_PT = 8

COLORES = ("color_fondo", "color_texto", "color_acento")
LETRAS = ("fuente_titulo", "fuente_texto")
LETRA_COMUN = "Georgia"  # Para las plantillas que no definen las suyas
CAMPOS = (
    "titulo", "subtitulo", "tomo", "autor", "colaboradores", "coleccion", "frase", "texto_contratapa", "biografia",
    "creditos", "editorial", "edicion", "lugar_fecha", "web", "precio", "qr", "isbn"
)
IMAGENES = ("imagen", "foto_autor")
# Nunca superan el tamaño que el usuario eligió para el texto
CAMPOS_CHICOS = {"creditos", "colaboradores", "editorial", "edicion", "lugar_fecha", "web", "precio"}
# En qué caras va cada dato si el usuario no eligió otra cosa. "imagen" también se elige así
LUGARES_INICIALES = {
    "titulo": ["tapa", "lomo"], "subtitulo": ["tapa"], "autor": ["tapa", "lomo"], "coleccion": ["tapa"],
    "texto_contratapa": ["contratapa"], "creditos": ["contratapa"], "qr": ["contratapa"], "isbn": ["contratapa"],
    "tomo": ["tapa", "lomo"], "colaboradores": ["tapa"], "frase": ["contratapa"], "biografia": ["contratapa"],
    "editorial": ["tapa", "contratapa"], "edicion": ["contratapa"], "lugar_fecha": ["contratapa"],
    "web": ["contratapa"], "precio": ["contratapa"], "foto_autor": ["contratapa"],
    "imagen": ["tapa", "contratapa", "lomo"]
}

ALINEACIONES = {
    "izquierda": Qt.AlignmentFlag.AlignLeft, "centro": Qt.AlignmentFlag.AlignHCenter,
    "derecha": Qt.AlignmentFlag.AlignRight, "arriba": Qt.AlignmentFlag.AlignTop,
    "medio": Qt.AlignmentFlag.AlignVCenter, "abajo": Qt.AlignmentFlag.AlignBottom
}

SEPARADOR = " · "  # Entre los datos que comparten un renglón
FOTO_AUTOR = (34, 42, 5)  # Ancho, alto y distancia al texto, en mm

# Para las plantillas que no definen su lomo
LOMO_SIMPLE = [
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [15, 12, 175, 76], "tamano": 40,
     "alinear": "centro medio", "negrita": True},
    {"tipo": "texto", "campos": ["autor", "editorial"], "caja": [198, 18, 85, 64], "tamano": 24, "alinear": "centro medio"}
]

PLANTILLAS = {}
ERRORES_PLANTILLAS = []


def cargar_plantillas():
    """
    Lee la carpeta de plantillas. Las que tienen errores se saltean y se informan. Las básicas están
    siempre: si su archivo falta o tiene errores, se usa la copia del código.
    """
    ERRORES_PLANTILLAS.clear()
    encontradas = {clave: plantillas_basicas.leer(clave) for clave in plantillas_basicas.CLAVES}
    archivos = os.listdir(CARPETA_PLANTILLAS) if os.path.isdir(CARPETA_PLANTILLAS) else []
    for archivo in sorted(archivos):
        clave, extension = os.path.splitext(archivo)
        if extension.lower() != ".json":
            continue
        try:
            with open(os.path.join(CARPETA_PLANTILLAS, archivo), encoding="utf-8-sig") as f:
                plantilla = json.load(f)
            _validar(plantilla)
            encontradas[clave] = plantilla
        except Exception as e:
            logging.error(f"Plantilla {archivo} con errores: {e}")
            ERRORES_PLANTILLAS.append(f"{archivo}: {e}")
    ordenadas = sorted(encontradas.items(), key=lambda p: (p[1].get("orden", 999), p[1]["nombre"]))
    # Juntos y al final: puede haber un libro generándose en segundo plano
    PLANTILLAS.clear()
    PLANTILLAS.update(ordenadas)


def _validar(plantilla):
    """Comprueba que la plantilla se pueda dibujar; lanza ValueError si no"""
    if not plantilla.get("nombre"):
        raise ValueError("falta el nombre")
    for color in COLORES:
        if not QColor(plantilla.get("colores", {}).get(color, "")).isValid():
            raise ValueError(f"{color} no es un color válido")
    fuentes = plantilla.get("fuentes", {})
    if not isinstance(fuentes, dict) or not all(clave in LETRAS and isinstance(f, str) for clave, f in fuentes.items()):
        raise ValueError("fuentes lleva fuente_titulo y fuente_texto")
    for cara in ("tapa", "contratapa", "lomo"):
        for elemento in plantilla.get(cara, []):
            tipo = elemento.get("tipo")
            if tipo not in (("rectangulo", "texto", "imagen") if cara == "lomo" else ("rectangulo", "marco", "imagen", "texto", "columna", "qr", "isbn")):
                raise ValueError(f"tipo desconocido: {tipo}")
            caja = elemento.get("caja")
            if tipo != "marco" and not (
                isinstance(caja, list) and len(caja) == 4
                and all(isinstance(n, (int, float)) for n in caja) and min(caja[2:]) > 0
            ):
                raise ValueError(f"{tipo} necesita una caja con 4 números")
            if tipo == "marco" and not isinstance(elemento.get("margen"), (int, float)):
                raise ValueError("marco necesita un margen")
            textos = elemento.get("textos") if tipo == "columna" else [elemento] if tipo == "texto" else []
            if not isinstance(textos, list) or (tipo == "columna" and not textos):
                raise ValueError("columna necesita una lista de textos")
            for texto in textos:
                for campo in _campos_de(texto) or [None]:
                    if campo not in CAMPOS:
                        raise ValueError(f"campo desconocido: {campo}")
            for pintado in (elemento, *textos):
                if f"color_{pintado.get('color', 'texto')}" not in COLORES:
                    raise ValueError(f"color desconocido: {pintado['color']}")
            for palabra in elemento.get("alinear", "").split():
                if palabra not in ALINEACIONES:
                    raise ValueError(f"alineación desconocida: {palabra}")


def completar_datos(datos=None):
    """Completa los datos faltantes; si la plantilla ya no existe, usa la primera"""
    completos = {
        "plantilla": None, "ajuste_imagen": {}, "otras_imagenes": [], "otras_fotos": [], "imagenes_caras": {}, **{clave: None for clave in IMAGENES},
        "tamano_texto": 20,
        # En los libros guardados antes de esta opción, el diseño decidía si la imagen se recortaba
        "imagen_entera": not (datos or {}).get("imagen"),
        **{campo: "" for campo in CAMPOS}, **(datos or {})
    }
    if completos["plantilla"] not in PLANTILLAS:
        completos["plantilla"] = next(iter(PLANTILLAS), None)
    plantilla = PLANTILLAS.get(completos["plantilla"], {})
    iniciales = plantilla.get("colores", dict(zip(COLORES, ("#ffffff", "#000000", "#000000"))))
    lugares = {**LUGARES_INICIALES, **completos.get("lugares", {})}
    return {**iniciales, **letras_de(completos["plantilla"]), **completos, "lugares": lugares}


def datos_de(datos, cara):
    """
    Datos completos como valen en una cara. "imagenes_caras" guarda lo que en esa cara es distinto del
    resto del libro: su imagen, su foto del autor o el ajuste de la imagen.
    """
    d = completar_datos(datos)
    return {**d, **(d["imagenes_caras"].get(cara) or {})}


def letras_de(plantilla):
    """Las letras con que se diseñó una plantilla"""
    return {**dict.fromkeys(LETRAS, LETRA_COMUN), **PLANTILLAS.get(plantilla, {}).get("fuentes", {})}


def _campos_de(texto):
    """Campos que muestra un texto: "campo" si es uno, "campos" si van varios en el mismo renglón"""
    return texto.get("campos") or ([texto["campo"]] if texto.get("campo") else [])


def datos_de_elemento(elemento):
    """Qué datos muestra un elemento: campos o imágenes. Vacío si es un adorno"""
    if elemento["tipo"] == "texto":
        return _campos_de(elemento)
    if elemento["tipo"] == "columna":
        datos = [campo for texto in elemento["textos"] for campo in _campos_de(texto)]
        return datos + ["foto_autor"] * any(texto.get("foto") for texto in elemento["textos"])
    return [elemento["tipo"]] if elemento["tipo"] in ("imagen", "qr", "isbn") else []


def lugares_posibles(plantilla):
    """Caras donde una plantilla tiene lugar para cada dato: diccionario dato -> conjunto de caras"""
    posibles = {dato: set() for dato in LUGARES_INICIALES}
    for cara in ("tapa", "contratapa", "lomo"):
        for elemento in _elementos_de(plantilla, cara):
            for dato in datos_de_elemento(elemento):
                posibles[dato].add(cara)
    return posibles


def datos_sin_lugar(datos):
    """Los que el usuario completó y la plantilla elegida no muestra en ninguna cara"""
    d = completar_datos(datos)
    return [dato for dato, caras in lugares_posibles(d["plantilla"]).items() if not caras and (d[dato] or "").strip()]


def imagenes_en_uso(datos, cara):
    """Rutas de las imágenes que una cara muestra, estén o no en su lugar"""
    d = datos_de(datos, cara)
    posibles = lugares_posibles(d["plantilla"])
    return [d[clave] for clave in IMAGENES if d[clave] and cara in posibles[clave] and cara in d["lugares"][clave]]


def _elementos_de(plantilla, cara):
    propios = PLANTILLAS.get(plantilla, {})
    return propios.get(cara, LOMO_SIMPLE if cara == "lomo" else [])


def generar_cara(datos, cara, medida=MEDIDA_A4):
    """Genera "tapa" o "contratapa" como imagen PIL"""
    return _a_pil(componer_cara(datos, cara, medida)[0])


def generar_lomo(datos, ancho, sentido="sube", largo=MEDIDA_A4[1]):
    """Genera el lomo como imagen PIL (ver componer_lomo)"""
    return _a_pil(componer_lomo(datos, ancho, sentido, largo)[0])


def _a_pil(lienzo):
    return Image.frombytes(
        "RGBA", (lienzo.width(), lienzo.height()), bytes(lienzo.constBits())
    ).convert("RGB")


def componer_lomo(datos, ancho, sentido="sube", largo=MEDIDA_A4[1]):
    """
    Dibuja el lomo.
    
    Args:
        ancho: En mm, a escala de una A4 (como el resto de las medidas)
        sentido: "sube" si se lee de abajo hacia arriba; "baja" si es al revés
        largo: Alto del libro, en la misma escala
        
    Returns:
        (QImage, tamaño en pt del texto más chico o None si no hay, True si todo el texto entra)
    """
    d = _datos_de_cara(datos, "lomo")
    lienzo, p = _nuevo_lienzo(d, (largo, ancho))
    menor, entra_todo = None, True
    imagen = abrir_imagen(d["imagen"])
    for e in _elementos(d, "lomo", imagen is not None):
        x, arriba, tramo, alto = e["caja"]
        x, tramo = _acomodar(x, tramo, MEDIDA_A4[1], largo)
        e = {**e, "caja": [x, arriba * ancho / 100, tramo, alto * ancho / 100]}
        color = QColor(d[f"color_{e.get('color', 'texto')}"])
        if e["tipo"] == "rectangulo":
            color.setAlphaF(e.get("opacidad", 1))
            p.fillRect(_rect(*e["caja"]), color)
        elif e["tipo"] == "imagen":
            if imagen:
                # La tira está acostada: girar la imagen para que quede derecha con el libro parado
                caja = _rect(*e["caja"])
                p.save()
                p.translate(caja.center())
                p.rotate(90 if sentido == "sube" else -90)
                parada = QRectF(-caja.height() / 2, -caja.width() / 2, caja.height(), caja.width())
                _dibujar_imagen(p, imagen, parada, _cubre(e, d), d["ajuste_imagen"])
                p.restore()
        elif _contenido(e, d):
            tamano, entra = _texto(p, e, d, color, un_renglon=True)
            entra_todo = entra_todo and entra
            menor = tamano if menor is None else min(menor, tamano)
    p.end()
    return lienzo.transformed(QTransform().rotate(-90 if sentido == "sube" else 90)), menor, entra_todo


def _nuevo_lienzo(d, medida):
    lienzo = QImage(
        max(1, round(medida[0] * PX_POR_MM)), max(1, round(medida[1] * PX_POR_MM)),
        QImage.Format.Format_RGBA8888
    )
    lienzo.fill(QColor(d["color_fondo"]))
    p = QPainter(lienzo)
    p.setRenderHints(
        QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
        QPainter.RenderHint.SmoothPixmapTransform
    )
    return lienzo, p


def _acomodar(desde, tramo, disenado, disponible):
    """
    Pasa una posición a una página más larga que la diseñada: el diseño queda en el medio, y lo que
    llegaba hasta un borde sigue llegando.
    """
    corrido = (disponible - disenado) / 2
    hasta = desde + tramo
    nuevo_desde = desde if desde <= 0 else desde + corrido
    nuevo_hasta = hasta + 2 * corrido if hasta >= disenado else hasta + corrido
    return (desde, tramo) if corrido <= 1e-6 else (nuevo_desde, nuevo_hasta - nuevo_desde)


def _en_pagina(elemento, medida):
    """Acomoda un elemento de la plantilla, diseñada en una A4, a la forma de la página"""
    if "caja" not in elemento:
        return elemento
    x, y, ancho, alto = elemento["caja"]
    x, ancho = _acomodar(x, ancho, MEDIDA_A4[0], medida[0])
    y, alto = _acomodar(y, alto, MEDIDA_A4[1], medida[1])
    return {**elemento, "caja": [x, y, ancho, alto]}


def componer_cara(datos, cara, medida=MEDIDA_A4):
    """
    Dibuja una cara.
    
    Args:
        medida: Forma de la página (ver formatos.medida_cara)
    
    Returns:
        (QImage, tamaño en pt del texto ajustable o None si no hay, True si todo el texto entra)
    """
    d = _datos_de_cara(datos, cara)
    lienzo, p = _nuevo_lienzo(d, medida)
    imagen = abrir_imagen(d["imagen"])
    tamano_ajustable, entra_todo = None, True
    for e in _elementos(d, cara, imagen is not None):
        e = _en_pagina(e, medida)
        color = QColor(d[f"color_{e.get('color', 'texto')}"])
        if e["tipo"] == "rectangulo":
            color.setAlphaF(e.get("opacidad", 1))
            p.fillRect(_rect(*e["caja"]), color)
        elif e["tipo"] == "marco":
            m = e["margen"]
            p.setPen(QPen(color, e.get("grosor", 0.5) * PX_POR_MM))
            p.drawRect(_rect(m, m, medida[0] - 2 * m, medida[1] - 2 * m))
        elif e["tipo"] in ("qr", "isbn"):
            contenido = d[e["tipo"]].strip()
            if contenido:
                dibujar = dibujar_qr if e["tipo"] == "qr" else dibujar_isbn
                entra_todo = dibujar(p, _rect(*e["caja"]), contenido) and entra_todo
        elif e["tipo"] == "imagen":
            if imagen:
                _dibujar_imagen(p, imagen, _rect(*e["caja"]), _cubre(e, d), d["ajuste_imagen"])
        elif e["tipo"] == "columna":
            tamano, entra = _columna(p, e, d)
            entra_todo = entra_todo and entra
            tamano_ajustable = tamano or tamano_ajustable
        else:
            tamano, entra = _texto(p, e, d, color)
            entra_todo = entra_todo and entra
            if "tamano" not in e and _contenido(e, d):
                tamano_ajustable = tamano
    
    p.end()
    return lienzo, tamano_ajustable, entra_todo


def elemento_imagen(datos, cara, medida=MEDIDA_A4):
    """Retorna el elemento de imagen de una cara, ya en su lugar, o None si la plantilla no la usa ahí"""
    d = datos_de(datos, cara)
    return next((
        {**_en_pagina(e, medida), "modo": "cubrir" if _cubre(e, d) else "entera"}
        for e in _elementos(d, cara, True) if e["tipo"] == "imagen"
    ), None)


def _cubre(elemento, datos):
    """Si con escala 1 la imagen llena su lugar y se recorta, o entra completa"""
    return elemento.get("modo") == "cubrir" and not datos["imagen_entera"]


def _datos_de_cara(datos, cara):
    """Completa los datos y vacía los textos que el usuario no puso en esa cara"""
    d = datos_de(datos, cara)
    ausentes = {campo: "" for campo in CAMPOS if cara not in d["lugares"][campo]}
    if cara not in d["lugares"]["foto_autor"]:
        ausentes["foto_autor"] = None
    return {**d, **ausentes}


def _elementos(d, cara, hay_imagen):
    """
    Elementos que corresponde dibujar en una cara, según los datos que el usuario puso ahí y si
    hay imagen y algún código (QR o ISBN).
    """
    va = {dato: cara in caras for dato, caras in d["lugares"].items()}
    hay_imagen = hay_imagen and va["imagen"]
    hay_codigo = any(va[codigo] and d[codigo].strip() for codigo in ("qr", "isbn"))
    return [
        e for e in _elementos_de(d["plantilla"], cara)
        if (e["tipo"] != "imagen" or va["imagen"])
        and e.get("si_imagen") in (None, hay_imagen) and e.get("si_codigo") in (None, hay_codigo)
    ]


def _rect(x, y, ancho, alto):
    """Convierte un rectángulo de mm a píxeles"""
    return QRectF(x * PX_POR_MM, y * PX_POR_MM, ancho * PX_POR_MM, alto * PX_POR_MM)


def _contenido(e, d):
    """Texto de un elemento. Si son varios campos, van en un renglón y se saltean los vacíos"""
    return SEPARADOR.join(d[campo].strip() for campo in _campos_de(e) if d[campo].strip())


def _tamano(e, d):
    """Tamaño inicial de un texto, en pt"""
    tamano = e.get("tamano", d["tamano_texto"])
    return min(tamano, d["tamano_texto"]) if set(_campos_de(e)) <= CAMPOS_CHICOS else tamano


def _fuente(e, d, tamano):
    fuente = QFont(d["fuente_" + e.get("fuente", "titulo" if _campos_de(e)[0] == "titulo" else "texto")])
    fuente.setBold(e.get("negrita", False))
    fuente.setItalic(e.get("cursiva", False))
    fuente.setPixelSize(round(tamano * PX_POR_PT))
    return fuente


def _alineacion(e):
    alineacion = Qt.AlignmentFlag(0)
    for palabra in e.get("alinear", "izquierda arriba").split():
        alineacion |= ALINEACIONES[palabra]
    return alineacion


def _columna(p, e, d):
    """
    Dibuja varios textos uno debajo del otro, salteando los vacíos. Si no entran, los achica a
    todos. Un texto con "foto" lleva al costado la foto del autor.
    
    Returns:
        (tamaño en pt del texto ajustable o None si no hay, True si todo entra)
    """
    foto = abrir_imagen(d["foto_autor"])
    textos = [t for t in e["textos"] if _contenido(t, d) or (t.get("foto") and foto)]
    if not textos:
        return None, True
    if len(textos) == 1 and not (textos[0].get("foto") and foto):
        t = {**textos[0], "tipo": "texto", "caja": e["caja"], "alinear": e.get("alinear", "izquierda arriba")}
        tamano, entra = _texto(p, t, d, QColor(d[f"color_{t.get('color', 'texto')}"]))
        return (None if "tamano" in t else tamano), entra
    
    rect, alineacion = _rect(*e["caja"]), _alineacion(e)
    opciones = int((alineacion & Qt.AlignmentFlag.AlignHorizontal_Mask) | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap)
    separacion = e.get("separacion", 6) * PX_POR_MM
    foto_ancho, foto_alto, foto_aire = (medida * PX_POR_MM for medida in FOTO_AUTOR)
    quitar = 0
    while True:
        tamanos = [min(_tamano(t, d), max(TEXTO_MINIMO_PT, _tamano(t, d) - quitar)) for t in textos]
        altos, entra = [], True
        for t, tamano in zip(textos, tamanos):
            con_foto = bool(t.get("foto") and foto)
            corrido = foto_ancho + foto_aire if con_foto else 0
            espacio = QRectF(0, 0, rect.width() - corrido, 1e5)
            ocupado = QFontMetricsF(_fuente(t, d, tamano)).boundingRect(espacio, opciones, _contenido(t, d))
            altos.append(max(ocupado.height(), foto_alto if con_foto else 0))
            entra = entra and ocupado.width() <= espacio.width()
        total = sum(altos) + separacion * (len(textos) - 1)
        entra = entra and total <= rect.height()
        if entra or max(tamanos) <= TEXTO_MINIMO_PT:
            break
        quitar += 1
    
    sobra = max(0, rect.height() - total)
    y = rect.top()
    if alineacion & Qt.AlignmentFlag.AlignBottom:
        y += sobra
    elif alineacion & Qt.AlignmentFlag.AlignVCenter:
        y += sobra / 2
    p.save()
    p.setClipRect(rect)
    for t, tamano, alto in zip(textos, tamanos, altos):
        x = rect.left()
        if t.get("foto") and foto:
            solo_foto = not _contenido(t, d) and alineacion & Qt.AlignmentFlag.AlignHCenter
            lugar = QRectF(rect.center().x() - foto_ancho / 2 if solo_foto else x, y, foto_ancho, foto_alto)
            _dibujar_imagen(p, foto, lugar, True, {})
            p.setClipRect(rect)
            x += foto_ancho + foto_aire
        p.setFont(_fuente(t, d, tamano))
        p.setPen(QColor(d[f"color_{t.get('color', 'texto')}"]))
        # Al lado de la foto se lee mejor alineado a ella
        al_lado = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        p.drawText(
            QRectF(x, y, rect.right() - x, alto + 1), int(al_lado) if x > rect.left() else opciones, _contenido(t, d)
        )
        y += alto + separacion
    p.restore()
    ajustables = [tamano for t, tamano in zip(textos, tamanos) if "tamano" not in t]
    return (min(ajustables) if ajustables else None), entra


def _texto(p, e, d, color, un_renglon=False):
    """
    Dibuja un elemento de texto, achicándolo si no entra en su caja. En un solo renglón, si
    aun así no entra, no lo dibuja.
    
    Returns:
        (tamaño usado en pt, True si entra completo)
    """
    tamano = _tamano(e, d)
    contenido = _contenido(e, d)
    if un_renglon:
        contenido = " ".join(contenido.split())
    if not contenido:
        return tamano, True
    
    rect = _rect(*e["caja"])
    opciones = int(_alineacion(e) | (Qt.TextFlag.TextSingleLine if un_renglon else Qt.TextFlag.TextWordWrap))
    
    while True:
        fuente = _fuente(e, d, tamano)
        ocupado = QFontMetricsF(fuente).boundingRect(rect, opciones, contenido)
        entra = ocupado.height() <= rect.height() and ocupado.width() <= rect.width()
        if entra or tamano <= TEXTO_MINIMO_PT:
            break
        tamano -= 1
    if un_renglon and not entra:
        return tamano, False
    
    p.save()
    if e.get("respaldo"):
        # Sobre una foto no se sabe qué color hay: se apoya en el fondo del diseño
        aire = 2.5 * PX_POR_MM
        respaldo = QColor(d["color_fondo"])
        respaldo.setAlphaF(e["respaldo"])
        p.fillRect(ocupado.adjusted(-aire, -aire / 2, aire, aire / 2), respaldo)
    p.setClipRect(rect)
    p.setFont(fuente)
    p.setPen(color)
    p.drawText(rect, opciones, contenido)
    p.restore()
    return tamano, entra


def transformacion_imagen(ancho, alto, marco, ajuste, cubrir=False):
    """QTransform que ubica una imagen (con origen en su centro) dentro del marco"""
    escala, dx, dy = ubicar_imagen(ancho, alto, marco.width(), marco.height(), ajuste, cubrir)
    # Qt aplica primero la escala (con los espejos), después el giro y al final el corrimiento
    trans = QTransform()
    trans.translate(marco.center().x() + dx, marco.center().y() + dy)
    trans.rotate(ajuste.get("rotation", 0))
    trans.scale(
        -escala if ajuste.get("flip_h") else escala, -escala if ajuste.get("flip_v") else escala
    )
    return trans


def _dibujar_imagen(p, imagen, destino, cubrir, ajuste):
    p.save()
    p.setClipRect(destino)
    p.setTransform(transformacion_imagen(imagen.width(), imagen.height(), destino, ajuste, cubrir), True)
    p.drawImage(QRectF(-imagen.width() / 2, -imagen.height() / 2, imagen.width(), imagen.height()), imagen)
    p.restore()


def abrir_imagen(ruta):
    """Abre una imagen como QImage, o retorna None si no hay o no se puede abrir"""
    if not ruta or not os.path.exists(ruta):
        return None
    return _abrir_imagen(ruta, os.path.getmtime(ruta))


CONTRASTE_MINIMO = 4.5  # Lo recomendado para que un texto común se lea sin esfuerzo


def contraste(uno, otro):
    """Cuánto se distinguen dos colores: de 1 (iguales) a 21 (negro y blanco), como lo mide WCAG"""
    def luz(color):
        partes = [
            v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            for v in (color.redF(), color.greenF(), color.blueF())
        ]
        return 0.2126 * partes[0] + 0.7152 * partes[1] + 0.0722 * partes[2]
    
    oscura, clara = sorted((luz(QColor(uno)), luz(QColor(otro))))
    return (clara + 0.05) / (oscura + 0.05)


def colores_de_imagen(ruta):
    """
    Elige una combinación legible con los colores de una imagen.
    
    Returns:
        Diccionario con COLORES, o None si no se puede abrir
    """
    imagen = abrir_imagen(ruta)
    if imagen is None:
        return None
    chica = imagen.scaled(60, 60).convertToFormat(QImage.Format.Format_RGB888)
    muestra = Image.frombytes("RGB", (60, 60), bytes(chica.constBits()), "raw", "RGB", chica.bytesPerLine())
    paleta = muestra.quantize(8).convert("RGB").getcolors(3600)
    colores = [QColor(*color) for _, color in sorted(paleta, reverse=True)]
    
    # Fondo: el más frecuente, llevado a claro u oscuro para que el texto contraste
    fondo = colores[0]
    oscuro = fondo.lightness() < 140
    fondo = QColor.fromHsl(max(0, fondo.hslHue()), min(110, fondo.hslSaturation()), 40 if oscuro else 235)
    # Acento: el más vivo, con un brillo que se vea sobre ese fondo
    vivo = max(colores, key=lambda c: c.hslSaturation() * (1 - abs(c.lightness() - 128) / 128))
    brillo = 165 if oscuro else 90
    acento = QColor.fromHsl(max(0, vivo.hslHue()), max(120, vivo.hslSaturation()), brillo)
    # Con el mismo brillo, un amarillo se ve mucho más claro que un azul
    while contraste(acento, fondo) < CONTRASTE_MINIMO and 20 < brillo < 240:
        brillo += 5 if oscuro else -5
        acento.setHsl(max(0, vivo.hslHue()), max(120, vivo.hslSaturation()), brillo)
    return dict(zip(COLORES, (fondo.name(), "#ffffff" if oscuro else "#1c1c1c", acento.name())))


@lru_cache(maxsize=4)
def _abrir_imagen(ruta, _modificada):
    """La fecha en la clave evita usar una versión vieja del archivo"""
    try:
        with Image.open(ruta) as original:
            # Respetar la orientación de las fotos de celular
            img = ImageOps.exif_transpose(original)
            img.thumbnail((2400, 2400))
            img = img.convert("RGBA")
        return QImage(img.tobytes(), img.width, img.height, QImage.Format.Format_RGBA8888).copy()
    except Exception as e:
        logging.error(f"Error al cargar la imagen de tapa {ruta}: {e}")
        return None


cargar_plantillas()
