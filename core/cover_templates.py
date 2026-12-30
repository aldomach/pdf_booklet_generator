"""
Generación de tapa y contratapa con plantillas.

Cada plantilla es un archivo JSON de la carpeta plantillas/ (formato en plantillas/LEEME.md).
Las caras se dibujan en proporción A4: todas las celdas del booklet (A5 a A8) la comparten,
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

from .barcodes import dibujar_isbn, dibujar_qr
from .image_transform_utils import ubicar_imagen

CARPETA_PLANTILLAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plantillas")

PUNTOS_POR_PULGADA = 200
PX_POR_MM = 1654 / 210
PX_POR_PT = PUNTOS_POR_PULGADA / 72
MEDIDA_CARA = (210, 297)
TEXTO_MINIMO_PT = 8

COLORES = ("color_fondo", "color_texto", "color_acento")
CAMPOS = ("titulo", "subtitulo", "autor", "coleccion", "texto_contratapa", "creditos", "qr", "isbn")
# En qué caras va cada dato si el usuario no eligió otra cosa. "imagen" también se elige así
LUGARES_INICIALES = {
    "titulo": ["tapa", "lomo"], "subtitulo": ["tapa"], "autor": ["tapa", "lomo"], "coleccion": ["tapa"],
    "texto_contratapa": ["contratapa"], "creditos": ["contratapa"], "qr": ["contratapa"], "isbn": ["contratapa"],
    "imagen": ["tapa", "contratapa", "lomo"]
}

ALINEACIONES = {
    "izquierda": Qt.AlignmentFlag.AlignLeft, "centro": Qt.AlignmentFlag.AlignHCenter,
    "derecha": Qt.AlignmentFlag.AlignRight, "arriba": Qt.AlignmentFlag.AlignTop,
    "medio": Qt.AlignmentFlag.AlignVCenter, "abajo": Qt.AlignmentFlag.AlignBottom
}

# Para las plantillas que no definen su lomo
LOMO_SIMPLE = [
    {"tipo": "texto", "campo": "titulo", "caja": [15, 12, 175, 76], "tamano": 40,
     "alinear": "centro medio", "negrita": True},
    {"tipo": "texto", "campo": "autor", "caja": [198, 18, 85, 64], "tamano": 24, "alinear": "centro medio"}
]

PLANTILLAS = {}
ERRORES_PLANTILLAS = []


def cargar_plantillas():
    """Lee la carpeta de plantillas. Las que tienen errores se saltean y se informan"""
    ERRORES_PLANTILLAS.clear()
    encontradas = {}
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
    for cara in ("tapa", "contratapa", "lomo"):
        for elemento in plantilla.get(cara, []):
            tipo = elemento.get("tipo")
            if tipo not in (("rectangulo", "texto", "imagen") if cara == "lomo" else ("rectangulo", "marco", "imagen", "texto", "qr", "isbn")):
                raise ValueError(f"tipo desconocido: {tipo}")
            caja = elemento.get("caja")
            if tipo != "marco" and not (
                isinstance(caja, list) and len(caja) == 4
                and all(isinstance(n, (int, float)) for n in caja) and min(caja[2:]) > 0
            ):
                raise ValueError(f"{tipo} necesita una caja con 4 números")
            if tipo == "marco" and not isinstance(elemento.get("margen"), (int, float)):
                raise ValueError("marco necesita un margen")
            if tipo == "texto" and elemento.get("campo") not in CAMPOS:
                raise ValueError(f"campo desconocido: {elemento.get('campo')}")
            if f"color_{elemento.get('color', 'texto')}" not in COLORES:
                raise ValueError(f"color desconocido: {elemento['color']}")
            for palabra in elemento.get("alinear", "").split():
                if palabra not in ALINEACIONES:
                    raise ValueError(f"alineación desconocida: {palabra}")


def completar_datos(datos=None):
    """Completa los datos faltantes; si la plantilla ya no existe, usa la primera"""
    completos = {
        "plantilla": None, "imagen": None, "ajuste_imagen": {},
        "fuente_titulo": "Georgia", "fuente_texto": "Georgia", "tamano_texto": 20,
        **{campo: "" for campo in CAMPOS}, **(datos or {})
    }
    if completos["plantilla"] not in PLANTILLAS:
        completos["plantilla"] = next(iter(PLANTILLAS), None)
    plantilla = PLANTILLAS.get(completos["plantilla"], {})
    iniciales = plantilla.get("colores", dict(zip(COLORES, ("#ffffff", "#000000", "#000000"))))
    lugares = {**LUGARES_INICIALES, **completos.get("lugares", {})}
    return {**iniciales, **completos, "lugares": lugares}


def dato_de_elemento(elemento):
    """Qué dato muestra un elemento: un campo, "imagen", o None si es un adorno"""
    if elemento["tipo"] == "texto":
        return elemento["campo"]
    return elemento["tipo"] if elemento["tipo"] in ("imagen", "qr", "isbn") else None


def lugares_posibles(plantilla):
    """Caras donde una plantilla tiene lugar para cada dato: diccionario dato -> conjunto de caras"""
    posibles = {dato: set() for dato in LUGARES_INICIALES}
    for cara in ("tapa", "contratapa", "lomo"):
        for elemento in _elementos_de(plantilla, cara):
            dato = dato_de_elemento(elemento)
            if dato:
                posibles[dato].add(cara)
    return posibles


def _elementos_de(plantilla, cara):
    propios = PLANTILLAS.get(plantilla, {})
    return propios.get(cara, LOMO_SIMPLE if cara == "lomo" else [])


def generar_cara(datos, cara):
    """Genera "tapa" o "contratapa" como imagen PIL"""
    return _a_pil(componer_cara(datos, cara)[0])


def generar_lomo(datos, ancho, sentido="sube"):
    """Genera el lomo como imagen PIL (ver componer_lomo)"""
    return _a_pil(componer_lomo(datos, ancho, sentido)[0])


def _a_pil(lienzo):
    return Image.frombytes(
        "RGBA", (lienzo.width(), lienzo.height()), bytes(lienzo.constBits())
    ).convert("RGB")


def componer_lomo(datos, ancho, sentido="sube"):
    """
    Dibuja el lomo.
    
    Args:
        ancho: En mm, a escala de una A4 (como el resto de las medidas)
        sentido: "sube" si se lee de abajo hacia arriba; "baja" si es al revés
        
    Returns:
        (QImage, tamaño en pt del texto más chico o None si no hay, True si todo el texto entra)
    """
    d = completar_datos(datos)
    lienzo, p = _nuevo_lienzo(d, (MEDIDA_CARA[1], ancho))
    menor, entra_todo = None, True
    imagen = abrir_imagen(d["imagen"])
    for e in _elementos(d, "lomo", imagen is not None):
        x, arriba, largo, alto = e["caja"]
        e = {**e, "caja": [x, arriba * ancho / 100, largo, alto * ancho / 100]}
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
                _dibujar_imagen(p, imagen, parada, e.get("modo") == "cubrir", d["ajuste_imagen"])
                p.restore()
        elif d[e["campo"]].strip():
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


def componer_cara(datos, cara):
    """
    Dibuja una cara.
    
    Returns:
        (QImage, tamaño en pt del texto ajustable o None si no hay, True si todo el texto entra)
    """
    d = completar_datos(datos)
    lienzo, p = _nuevo_lienzo(d, MEDIDA_CARA)
    imagen = abrir_imagen(d["imagen"])
    tamano_ajustable, entra_todo = None, True
    for e in _elementos(d, cara, imagen is not None):
        color = QColor(d[f"color_{e.get('color', 'texto')}"])
        if e["tipo"] == "rectangulo":
            color.setAlphaF(e.get("opacidad", 1))
            p.fillRect(_rect(*e["caja"]), color)
        elif e["tipo"] == "marco":
            m = e["margen"]
            p.setPen(QPen(color, e.get("grosor", 0.5) * PX_POR_MM))
            p.drawRect(_rect(m, m, MEDIDA_CARA[0] - 2 * m, MEDIDA_CARA[1] - 2 * m))
        elif e["tipo"] in ("qr", "isbn"):
            contenido = d[e["tipo"]].strip()
            if contenido:
                dibujar = dibujar_qr if e["tipo"] == "qr" else dibujar_isbn
                entra_todo = dibujar(p, _rect(*e["caja"]), contenido) and entra_todo
        elif e["tipo"] == "imagen":
            if imagen:
                _dibujar_imagen(p, imagen, _rect(*e["caja"]), e.get("modo") == "cubrir", d["ajuste_imagen"])
        else:
            tamano, entra = _texto(p, e, d, color)
            entra_todo = entra_todo and entra
            if "tamano" not in e and d[e["campo"]].strip():
                tamano_ajustable = tamano
    
    p.end()
    return lienzo, tamano_ajustable, entra_todo


def elemento_imagen(datos, cara):
    """Retorna el elemento de imagen de una cara, o None si la plantilla no la usa ahí"""
    return next((e for e in _elementos(completar_datos(datos), cara, True) if e["tipo"] == "imagen"), None)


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
        if va.get(dato_de_elemento(e), True)
        and e.get("si_imagen") in (None, hay_imagen) and e.get("si_codigo") in (None, hay_codigo)
    ]


def _rect(x, y, ancho, alto):
    """Convierte un rectángulo de mm a píxeles"""
    return QRectF(x * PX_POR_MM, y * PX_POR_MM, ancho * PX_POR_MM, alto * PX_POR_MM)


def _texto(p, e, d, color, un_renglon=False):
    """
    Dibuja un elemento de texto, achicándolo si no entra en su caja. En un solo renglón, si
    aun así no entra, no lo dibuja.
    
    Returns:
        (tamaño usado en pt, True si entra completo)
    """
    # Los créditos y similares nunca superan el tamaño que el usuario eligió para el texto
    tamano = e.get("tamano", d["tamano_texto"])
    if e["campo"] == "creditos":
        tamano = min(tamano, d["tamano_texto"])
    contenido = d[e["campo"]].strip()
    if un_renglon:
        contenido = " ".join(contenido.split())
    if not contenido:
        return tamano, True
    
    rect = _rect(*e["caja"])
    alineacion = Qt.AlignmentFlag(0)
    for palabra in e.get("alinear", "izquierda arriba").split():
        alineacion |= ALINEACIONES[palabra]
    opciones = int(alineacion | (Qt.TextFlag.TextSingleLine if un_renglon else Qt.TextFlag.TextWordWrap))
    
    fuente = QFont(d["fuente_" + e.get("fuente", "titulo" if e["campo"] == "titulo" else "texto")])
    fuente.setBold(e.get("negrita", False))
    fuente.setItalic(e.get("cursiva", False))
    while True:
        fuente.setPixelSize(round(tamano * PX_POR_PT))
        ocupado = QFontMetricsF(fuente).boundingRect(rect, opciones, contenido)
        entra = ocupado.height() <= rect.height() and ocupado.width() <= rect.width()
        if entra or tamano <= TEXTO_MINIMO_PT:
            break
        tamano -= 1
    if un_renglon and not entra:
        return tamano, False
    
    p.save()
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
    acento = QColor.fromHsl(max(0, vivo.hslHue()), max(120, vivo.hslSaturation()), 165 if oscuro else 90)
    return dict(zip(COLORES, (fondo.name(), "#ffffff" if oscuro else "#1c1c1c", acento.name())))


@lru_cache(maxsize=2)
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
