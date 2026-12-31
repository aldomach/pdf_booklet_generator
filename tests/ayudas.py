"""Ayudas para las pruebas: PDF de ejemplo, espera de trabajos y armado de hojas en papel"""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from reportlab.pdfgen import canvas

from ui import preferencias

app = QApplication.instance() or QApplication([])

# Que ninguna prueba lea ni cambie las preferencias del usuario
_carpeta_preferencias = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def usar_preferencias_en(ruta):
    preferencias.abrir = lambda: QSettings(ruta, QSettings.Format.IniFormat)


usar_preferencias_en(os.path.join(_carpeta_preferencias.name, "preferencias.ini"))


def crear_pdf(carpeta, paginas, nombre="libro.pdf", tamano=(595, 842), rojo=False):
    """Crea un PDF con el número de cada página; rojo=True lo pinta entero de rojo"""
    ruta = os.path.join(carpeta, nombre)
    c = canvas.Canvas(ruta, pagesize=tamano)
    for i in range(paginas):
        if rojo:
            c.setFillColorRGB(1, 0, 0)
            c.rect(0, 0, *tamano, fill=1, stroke=0)
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica", 100)
        c.drawString(tamano[0] / 3, tamano[1] / 2, str(i + 1))
        c.showPage()
    c.save()
    return ruta


def carpeta_temporal(prueba):
    temporal = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    prueba.addCleanup(temporal.cleanup)
    return temporal.name


def esperar(ventana, listo=lambda: True, limite=30):
    """Procesa eventos hasta que no queden trabajos en segundo plano y se cumpla la condición"""
    inicio, quieto = time.time(), time.time()
    while time.time() - inicio < limite:
        app.processEvents()
        time.sleep(0.002)
        if ventana.trabajos.vivos:
            quieto = time.time()
        elif time.time() - quieto > 0.05 and listo():
            return
    raise AssertionError("Los trabajos en segundo plano no terminaron a tiempo")


def pagina_marcada(numero, proporcion=99 / 70):
    """Página que se reconoce por su color, con una franja roja en el borde de arriba"""
    alto = round(70 * proporcion)
    imagen = Image.new("RGB", (70, alto), (0, 100 + numero, 255 - numero))
    ImageDraw.Draw(imagen).rectangle((0, 0, 70, alto // 5), fill=(255, 0, 0))
    return imagen


# Piezas de cada hoja al cortarla: celdas (columna, fila) de las dos mitades que se doblan.
# Van como se lee la hoja: así se juntan los montones. Las columnas y filas son del pliego visto de frente; "juntas" es hacia dónde está la otra mitad.
def piezas(formato):
    formato = formato.rstrip("H")  # Con la hoja acostada se corta y se dobla igual
    if formato == "A5":
        return (2, 1), [((0, 0), (1, 0))]
    if formato == "A6":
        return (2, 2), [((0, f), (1, f)) for f in range(2)]
    if formato == "A7":
        return (2, 4), [((c, f), (c, f + 1)) for f in (0, 2) for c in range(2)]
    return (4, 4), [((c, f), (c + 1, f)) for f in range(4) for c in (0, 2)]


def leer_celda(imagen, columnas, filas, columna, fila):
    """Retorna (número de página, hacia dónde apunta su borde de arriba), o None si está vacía"""
    ancho, alto = imagen.width / columnas, imagen.height / filas
    cx, cy = (columna + 0.5) * ancho, (fila + 0.5) * alto
    centro = imagen.getpixel((int(cx), int(cy)))
    if min(centro) > 250:
        return None
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        for lejos in (0.42, 0.36, 0.3):
            punto = imagen.getpixel((int(cx + dx * ancho * lejos), int(cy + dy * alto * lejos)))
            if punto[0] > 200 and punto[1] < 80:
                return centro[1] - 100, (dx, dy)
    raise AssertionError("No se reconoce la orientación de una página")


def leer_pliegos(caras, formato):
    """
    Corta y da vuelta las hojas (volteando por el borde largo del papel vertical) y retorna las
    hojas dobladas: lista de (página izquierda, página derecha) de cada lado de cada pieza.
    """
    (columnas, filas), cortes = piezas(formato)
    lados = []
    for hoja in range(0, len(caras), 2):
        for celdas in cortes:
            frente = [leer_celda(caras[hoja], columnas, filas, *celda) for celda in celdas]
            # Al dar vuelta la hoja, las columnas quedan espejadas
            dorso = [leer_celda(caras[hoja + 1], columnas, filas, columnas - 1 - c, f) for c, f in celdas]
            if frente == [None, None] and dorso == [None, None]:
                continue  # Pieza vacía: se descarta
            assert None not in frente + dorso, "Una pieza quedó a medio llenar"
            for i in (0, 1):
                assert (frente[i][0] - 1) // 2 == (dorso[i][0] - 1) // 2, "El dorso no corresponde"
            for lado, espejo in ((frente, 1), (dorso, -1)):
                (primera, arriba), (segunda, arriba_2) = lado
                assert arriba == arriba_2, "Las dos páginas de una pieza miran distinto"
                hacia = ((celdas[1][0] - celdas[0][0]) * espejo, celdas[1][1] - celdas[0][1])
                derecha = (-arriba[1], arriba[0])
                en_orden = hacia[0] * derecha[0] + hacia[1] * derecha[1] > 0
                lados.append((primera, segunda) if en_orden else (segunda, primera))
    return lados


def armar_cuadernillo(caras, formato):
    """
    Lo que hace una persona con las hojas de un cuadernillo, sin mirar los números: cortarlas todas
    juntas, poner cada montón debajo del anterior como se lee la hoja, y doblar todo a la vez.
    Retorna las páginas en el orden en que quedan.
    """
    hojas = []
    for i in range(0, len(caras), 2):
        lados = leer_pliegos(caras[i:i + 2], formato)
        # Las piezas vacías se descartan; siempre son las últimas de la hoja
        hojas.append(list(zip(lados[::2], lados[1::2])))
    monton = [
        hoja[lugar] for lugar in range(len(piezas(formato)[1])) for hoja in hojas if lugar < len(hoja)
    ]
    principio, final = [], []
    for (izquierda, derecha), (izquierda_adentro, derecha_adentro) in monton:
        principio += [derecha, izquierda_adentro]
        final = [derecha_adentro, izquierda] + final
    return principio + final
