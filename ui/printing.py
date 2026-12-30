"""
Impresión directa de un PDF, siempre a tamaño real
"""
from PySide6.QtCore import QRectF, QSizeF, Qt
from PySide6.QtGui import QGuiApplication, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrinterInfo
from PySide6.QtWidgets import QMessageBox

from core.image_utils import contar_paginas_pdf
from core.pdf_loader import convertir_paginas
from ui.widgets.custom_widgets import pil_a_pixmap

PUNTOS_POR_PULGADA = 300
TOLERANCIA = 0.03  # En pulgadas: una hoja carta u oficio puede variar apenas entre impresoras


def medida_paginas(archivo):
    """Ancho y alto de la primera página, en puntos"""
    import pypdf
    
    with open(archivo, "rb") as f:
        caja = pypdf.PdfReader(f).pages[0].mediabox
        return float(caja.width), float(caja.height)


def preparar_impresora(ancho, alto):
    """Impresora predeterminada con la hoja de esa medida (en puntos), acostada si hace falta"""
    impresora = QPrinter(QPrinter.PrinterMode.HighResolution)
    # De a uno: con setPageLayout, Windows pierde la orientación
    impresora.setPageSize(QPageSize(
        QSizeF(min(ancho, alto), max(ancho, alto)), QPageSize.Unit.Point, "", QPageSize.SizeMatchPolicy.FuzzyMatch
    ))
    impresora.setPageOrientation(
        QPageLayout.Orientation.Landscape if ancho > alto else QPageLayout.Orientation.Portrait
    )
    # Contar desde el borde del papel, y no desde donde la impresora puede imprimir
    impresora.setFullPage(True)
    return impresora


def entra(impresora, ancho, alto):
    """Indica si una página de esa medida (en puntos) entra en la hoja elegida"""
    hoja = impresora.pageLayout().fullRect(QPageLayout.Unit.Inch)
    return ancho / 72 <= hoja.width() + TOLERANCIA and alto / 72 <= hoja.height() + TOLERANCIA


def dibujar_pdf(archivo, impresora):
    """Dibuja cada página al 100 %, centrada en la hoja. Retorna False si la impresora no pudo empezar"""
    ancho, alto = medida_paginas(archivo)
    painter = QPainter()
    if not painter.begin(impresora):
        return False
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    puntos_x, puntos_y = impresora.logicalDpiX(), impresora.logicalDpiY()
    hoja = impresora.pageLayout().fullRect(QPageLayout.Unit.Inch)
    w, h = ancho / 72, alto / 72
    destino = QRectF(
        (hoja.width() - w) / 2 * puntos_x, (hoja.height() - h) / 2 * puntos_y, w * puntos_x, h * puntos_y
    )
    for numero in range(1, contar_paginas_pdf(archivo) + 1):
        if numero > 1:
            impresora.newPage()
        pixmap = pil_a_pixmap(convertir_paginas(archivo, [numero], PUNTOS_POR_PULGADA)[numero])
        painter.drawPixmap(destino, pixmap, QRectF(pixmap.rect()))
    return painter.end()


def imprimir_pdf(archivo, titulo, hoja, padre):
    """
    Pregunta en qué impresora y manda el PDF a tamaño real.
    
    Args:
        hoja: Nombre de la hoja que hace falta, para el aviso si se elige una más chica
    """
    if not QPrinterInfo.availablePrinters():
        QMessageBox.warning(
            padre, "Sin impresora", "No hay ninguna impresora instalada. Podés guardar el PDF y llevarlo a imprimir."
        )
        return
    medidas = medida_paginas(archivo)
    impresora = preparar_impresora(*medidas)
    impresora.setDocName(titulo)
    dialogo = QPrintDialog(impresora, padre)
    dialogo.setWindowTitle(titulo)
    if not dialogo.exec():
        return
    impresora.setFullPage(True)  # El diálogo puede cambiarlo
    if not entra(impresora, *medidas) and QMessageBox.question(
        padre, "No entra en la hoja",
        f"La hoja elegida es más chica que la que hace falta ({hoja}): lo de los bordes no se va a imprimir."
        "\n\n¿Imprimir igual?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
    ) != QMessageBox.StandardButton.Yes:
        return
    QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        listo = dibujar_pdf(archivo, impresora)
    except Exception as e:
        listo, titulo = False, f"{titulo}: {e}"
    finally:
        QGuiApplication.restoreOverrideCursor()
    if not listo:
        QMessageBox.critical(padre, "Error", f"No se pudo imprimir.\n{titulo}")
