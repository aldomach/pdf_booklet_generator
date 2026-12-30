"""
Generador de Booklet PDF - Punto de entrada principal
Autor: https://www.aldo.net.ar
"""
import functools
import os
import subprocess
import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow


def preparar_empaquetada():
    """En la aplicación empaquetada (ver empaquetar.py) poppler viene adentro, y no hay consola"""
    if not getattr(sys, "frozen", False) or os.name != "nt":
        return  # En Linux se usa el poppler del sistema
    import pdf2image.pdf2image
    
    carpeta = os.path.join(sys._MEIPASS, "poppler", "Library", "bin")
    os.environ["PATH"] = carpeta + os.pathsep + os.environ.get("PATH", "")
    # Sin esto, se abre y se cierra una ventana negra cada vez que se convierte una página
    pdf2image.pdf2image.Popen = functools.partial(subprocess.Popen, creationflags=subprocess.CREATE_NO_WINDOW)


def comprobar(carpeta):
    """
    Hace un libro de prueba con tapas, sin mostrar la ventana. Lo usa empaquetar.py para saber si
    la aplicación quedó completa. Deja en la carpeta libro.pdf, y resultado.txt con "bien" o el error.
    """
    import faulthandler
    import ssl
    import traceback
    
    import certifi
    from reportlab.pdfgen import canvas
    from config import PageNumberingConfig
    from core.booklet_builder import OpcionesLibro, SalidaLibro, guardar_libro
    from core.cover_templates import PLANTILLAS
    from core.image_utils import abrir_pagina_pdf, contar_paginas_pdf
    from core.pdf_loader import Documento
    
    # Si se cae de golpe no llega a anotar nada: queda acá en qué función fue
    caida = open(os.path.join(carpeta, "caida.txt"), "w", encoding="utf-8")
    faulthandler.enable(caida)
    try:
        ssl.create_default_context(cafile=certifi.where())
        original, salida = os.path.join(carpeta, "original.pdf"), os.path.join(carpeta, "libro.pdf")
        c = canvas.Canvas(original)
        for i in range(6):
            c.drawString(100, 400, f"Página {i + 1}")
            c.showPage()
        c.save()
        datos = {"plantilla": next(iter(PLANTILLAS)), "titulo": "Prueba", "isbn": "9788437624747", "qr": "hola"}
        cara = {"agregar": True, "plantilla": datos}
        tapas = {"tapa": cara, "contratapa": cara, "lomo": {"agregar": True, "ancho": 5, "plantilla": datos}}
        for nitido in (True, False):
            opciones = OpcionesLibro("A5", 8, tapas=tapas, numeracion=PageNumberingConfig())
            guardar_libro(
                Documento(original), {}, opciones, tapas, SalidaLibro(salida, pliego=True, nitido=nitido), lambda *_: None
            )
            assert contar_paginas_pdf(salida) == 4 and abrir_pagina_pdf(salida, 1, dpi=50)
        MainWindow()
        resultado = "bien"
    except Exception:
        resultado = traceback.format_exc()
    with open(os.path.join(carpeta, "resultado.txt"), "w", encoding="utf-8") as archivo:
        archivo.write(resultado)
    return resultado == "bien"


def main():
    preparar_empaquetada()
    app = QApplication(sys.argv)
    if sys.argv[1:2] == ["--comprobar"]:
        sys.exit(0 if comprobar(sys.argv[2]) else 1)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
