"""
Plantillas para generar tapa y contratapa.

Las caras se dibujan en proporción A4: todas las celdas del booklet (A5 a A8) la comparten,
así que la tapa ocupa la página completa. Las medidas están en mm sobre una A4 (210 x 297).
"""
import logging
import os
from functools import lru_cache

from PIL import Image, ImageOps
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen

ANCHO_PX = 1654  # A4 a 200 dpi
ALTO_PX = 2339
PX_POR_MM = ANCHO_PX / 210
PX_POR_PT = 200 / 72
TEXTO_MINIMO_PT = 8

PLANTILLAS = {
    "clasica": {
        "nombre": "Clásica centrada",
        "usa_imagen": True,
        "colores": {"color_fondo": "#f7f1e3", "color_texto": "#2b2b2b", "color_acento": "#8c2f2b"}
    },
    "imagen": {
        "nombre": "Imagen completa con franja",
        "usa_imagen": True,
        "colores": {"color_fondo": "#14213d", "color_texto": "#ffffff", "color_acento": "#fca311"}
    },
    "minimal": {
        "nombre": "Minimal tipográfica",
        "usa_imagen": False,
        "colores": {"color_fondo": "#ffffff", "color_texto": "#111111", "color_acento": "#d62828"}
    }
}

DATOS_INICIALES = {
    "plantilla": "clasica",
    "titulo": "",
    "subtitulo": "",
    "autor": "",
    "imagen": None,
    "texto_contratapa": "",
    "creditos": "",
    "fuente_titulo": "Georgia",
    "fuente_texto": "Georgia",
    "tamano_texto": 20,
    **PLANTILLAS["clasica"]["colores"]
}

CENTRO = Qt.AlignmentFlag.AlignHCenter
IZQUIERDA = Qt.AlignmentFlag.AlignLeft
ARRIBA = Qt.AlignmentFlag.AlignTop
MEDIO = Qt.AlignmentFlag.AlignVCenter
ABAJO = Qt.AlignmentFlag.AlignBottom


def completar_datos(datos):
    """Completa los datos faltantes y descarta una plantilla desconocida"""
    completos = {**DATOS_INICIALES, **(datos or {})}
    if completos["plantilla"] not in PLANTILLAS:
        completos["plantilla"] = "clasica"
    return completos


def generar_tapa(datos):
    """Genera la tapa como imagen PIL"""
    return _a_pil(componer_tapa(datos))


def generar_contratapa(datos):
    """Genera la contratapa como imagen PIL"""
    return _a_pil(componer_contratapa(datos)[0])


def componer_tapa(datos):
    """Dibuja la tapa y retorna un QImage"""
    d = completar_datos(datos)
    lienzo, p = _nuevo_lienzo(d)
    texto, acento = QColor(d["color_texto"]), QColor(d["color_acento"])
    imagen = _imagen_de(d)

    if d["plantilla"] == "clasica":
        _marco(p, acento)
        # Sin imagen, el bloque del título baja hacia el centro de la página
        y = 40 if imagen else 75
        _texto(p, (25, y, 160, 62), d["titulo"], d["fuente_titulo"], 48, texto, CENTRO | ABAJO, negrita=True)
        p.fillRect(_rect(85, y + 67, 40, 1), acento)
        _texto(p, (30, y + 73, 150, 24), d["subtitulo"], d["fuente_texto"], 20, texto, CENTRO | ARRIBA, cursiva=True)
        if imagen:
            _dibujar_imagen(p, imagen, _rect(45, 142, 120, 95), recortar=False)
        _texto(p, (25, 246, 160, 24), d["autor"], d["fuente_texto"], 22, texto, CENTRO | MEDIO)

    elif d["plantilla"] == "imagen":
        if imagen:
            _dibujar_imagen(p, imagen, _rect(0, 0, 210, 297), recortar=True)
        p.fillRect(_rect(0, 180, 210, 85), _con_opacidad(d["color_fondo"], 0.82))
        p.fillRect(_rect(0, 180, 210, 2), acento)
        _texto(p, (18, 188, 174, 40), d["titulo"], d["fuente_titulo"], 44, texto, IZQUIERDA | MEDIO, negrita=True)
        _texto(p, (18, 230, 174, 14), d["subtitulo"], d["fuente_texto"], 18, texto, IZQUIERDA | MEDIO)
        _texto(p, (18, 247, 174, 12), d["autor"], d["fuente_texto"], 18, acento, IZQUIERDA | MEDIO, negrita=True)

    else:
        _texto(p, (20, 30, 170, 120), d["titulo"], d["fuente_titulo"], 72, texto, IZQUIERDA | ABAJO, negrita=True)
        p.fillRect(_rect(20, 158, 45, 4), acento)
        _texto(p, (20, 170, 160, 40), d["subtitulo"], d["fuente_texto"], 24, texto, IZQUIERDA | ARRIBA)
        _texto(p, (20, 250, 170, 22), d["autor"], d["fuente_texto"], 22, texto, IZQUIERDA | ABAJO)

    p.end()
    return lienzo


def componer_contratapa(datos):
    """
    Dibuja la contratapa.

    Returns:
        (QImage, tamaño usado en pt sobre A4, True si el texto entra completo)
    """
    d = completar_datos(datos)
    lienzo, p = _nuevo_lienzo(d)
    texto, acento = QColor(d["color_texto"]), QColor(d["color_acento"])
    alineacion = IZQUIERDA

    if d["plantilla"] == "clasica":
        _marco(p, acento)
        alineacion = CENTRO
    elif d["plantilla"] == "imagen":
        imagen = _imagen_de(d)
        if imagen:
            _dibujar_imagen(p, imagen, _rect(0, 0, 210, 297), recortar=True)
            p.fillRect(_rect(0, 0, 210, 297), _con_opacidad(d["color_fondo"], 0.88))
        p.fillRect(_rect(28, 38, 45, 2), acento)
    else:
        p.fillRect(_rect(28, 36, 45, 4), acento)

    tamano, entra = _texto(
        p, (28, 48, 154, 180), d["texto_contratapa"], d["fuente_texto"],
        d["tamano_texto"], texto, alineacion | (MEDIO if alineacion == CENTRO else ARRIBA)
    )
    _, entran_creditos = _texto(
        p, (28, 240, 154, 30), d["creditos"], d["fuente_texto"],
        min(14, d["tamano_texto"]), texto, alineacion | ABAJO
    )

    p.end()
    return lienzo, tamano, entra and entran_creditos


def _nuevo_lienzo(d):
    lienzo = QImage(ANCHO_PX, ALTO_PX, QImage.Format.Format_RGBA8888)
    lienzo.fill(QColor(d["color_fondo"]))
    p = QPainter(lienzo)
    p.setRenderHints(
        QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
        QPainter.RenderHint.SmoothPixmapTransform
    )
    return lienzo, p


def _rect(x, y, ancho, alto):
    """Convierte un rectángulo de mm a píxeles"""
    return QRectF(x * PX_POR_MM, y * PX_POR_MM, ancho * PX_POR_MM, alto * PX_POR_MM)


def _con_opacidad(color, opacidad):
    resultado = QColor(color)
    resultado.setAlphaF(opacidad)
    return resultado


def _marco(p, color):
    """Marco doble de la plantilla clásica"""
    for margen, grosor in ((12, 0.9), (14.5, 0.3)):
        p.setPen(QPen(color, grosor * PX_POR_MM))
        p.drawRect(_rect(margen, margen, 210 - 2 * margen, 297 - 2 * margen))


def _texto(p, caja, contenido, familia, tamano_pt, color, alineacion, negrita=False, cursiva=False):
    """
    Dibuja texto dentro de una caja en mm, achicándolo si no entra.

    Returns:
        (tamaño usado en pt, True si entra completo)
    """
    contenido = (contenido or "").strip()
    if not contenido:
        return tamano_pt, True

    rect = _rect(*caja)
    opciones = int(alineacion | Qt.TextFlag.TextWordWrap)
    fuente = QFont(familia)
    fuente.setBold(negrita)
    fuente.setItalic(cursiva)

    while True:
        fuente.setPixelSize(round(tamano_pt * PX_POR_PT))
        ocupado = QFontMetricsF(fuente).boundingRect(rect, opciones, contenido)
        entra = ocupado.height() <= rect.height() and ocupado.width() <= rect.width()
        if entra or tamano_pt <= TEXTO_MINIMO_PT:
            break
        tamano_pt -= 1

    p.save()
    p.setClipRect(rect)
    p.setFont(fuente)
    p.setPen(color)
    p.drawText(rect, opciones, contenido)
    p.restore()
    return tamano_pt, entra


def _dibujar_imagen(p, imagen, destino, recortar):
    """Dibuja la imagen sin deformarla: recortada para cubrir el destino, o entera y centrada"""
    escalas = (destino.width() / imagen.width(), destino.height() / imagen.height())
    escala = max(escalas) if recortar else min(escalas)
    ancho, alto = imagen.width() * escala, imagen.height() * escala
    p.save()
    p.setClipRect(destino)
    p.drawImage(
        QRectF(destino.center().x() - ancho / 2, destino.center().y() - alto / 2, ancho, alto), imagen
    )
    p.restore()


def _imagen_de(d):
    """Retorna la imagen elegida, o None si no hay, no se usa o no se puede abrir"""
    ruta = d["imagen"]
    if not ruta or not PLANTILLAS[d["plantilla"]]["usa_imagen"] or not os.path.exists(ruta):
        return None
    return cargar_imagen(ruta, os.path.getmtime(ruta))


@lru_cache(maxsize=2)
def cargar_imagen(ruta, _modificada):
    """Abre una imagen como QImage (la fecha evita usar una versión vieja del archivo)"""
    try:
        with Image.open(ruta) as original:
            # Respetar la orientación de las fotos de celular
            img = ImageOps.exif_transpose(original)
            img.thumbnail((ALTO_PX, ALTO_PX))
            img = img.convert("RGBA")
        return QImage(img.tobytes(), img.width, img.height, QImage.Format.Format_RGBA8888).copy()
    except Exception as e:
        logging.error(f"Error al cargar la imagen de tapa {ruta}: {e}")
        return None


def _a_pil(lienzo):
    return Image.frombytes(
        "RGBA", (lienzo.width(), lienzo.height()), bytes(lienzo.constBits())
    ).convert("RGB")
