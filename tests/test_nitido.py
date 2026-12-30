"""El texto nítido tiene que verse igual que el libro hecho con imágenes"""
import os
import subprocess
import unittest

from tests.ayudas import carpeta_temporal, crear_pdf
from PIL import Image, ImageChops, ImageStat
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from config import PageNumberingConfig
from core import pdf_to_images
from core.booklet_builder import OpcionesLibro, SalidaLibro, crear_libro
from core.pdf_loader import SEPARACION, Documento


def pdf_variado(carpeta):
    """Páginas distintas entre sí, asimétricas: vertical, apaisada, girada y recortada"""
    ruta = os.path.join(carpeta, "variado.pdf")
    c = canvas.Canvas(ruta)
    for i, tamano in enumerate(((595, 842), (842, 595), (595, 842), (595, 842), (400, 400), (595, 842), (595, 842), (595, 842))):
        w, h = tamano
        c.setPageSize(tamano)
        c.setFillColorRGB(0.8, 0.2, 0.1)
        c.rect(w * 0.1, h * 0.7, w * 0.5, h * 0.2, fill=1, stroke=0)
        c.setFillColorRGB(0.1, 0.3, 0.8)
        c.circle(w * 0.75, h * 0.25, w * 0.12, fill=1, stroke=0)
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 120)
        c.drawString(w * 0.2, h * 0.4, str(i + 1))
        c.showPage()
    c.save()
    escritor = PdfWriter()
    for i, pagina in enumerate(PdfReader(ruta).pages):
        if i == 2:
            pagina.rotate(90)
        if i == 3:
            pagina.cropbox.lower_left, pagina.cropbox.upper_right = (60, 150), (500, 760)
        escritor.add_page(pagina)
    with open(ruta, "wb") as f:
        escritor.write(f)
    return ruta


class TestNitido(unittest.TestCase):
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        self.pdf = pdf_variado(self.carpeta)
    
    def comparar(self, formato, ajuste=None, archivo=None, grafica=None, **opciones):
        """Con hoja="a3" los libros son un tamaño más grandes"""
        numeracion = PageNumberingConfig()
        numeracion.pattern = "{NUM}/{COUNT}"
        numeracion.enabled = True
        opciones = OpcionesLibro(
            formato, {"A4": 8, "A5": 8, "A6": 8, "A7": 16, "A8": 32}[formato], numeracion=numeracion, linea_doblez=True, **opciones
        )
        documento = Documento(archivo or self.pdf, [self.pdf])
        caras = []
        for nitido in (False, True):
            salida = SalidaLibro(os.path.join(self.carpeta, f"{nitido}.pdf"), nitido=nitido, grafica=grafica)
            self.assertEqual(crear_libro(documento, ajuste, opciones, salida, lambda *a: None), "")
            caras.append(pdf_to_images(salida.libro, dpi=60) + (pdf_to_images(salida.ruta_grafica, dpi=60) if grafica else []))
        self.assertEqual(len(caras[0]), len(caras[1]))
        for i, (imagen, nitida) in enumerate(zip(*caras)):
            # Achicar las dos: solo importa que cada cosa esté en su lugar, no el suavizado
            chicas = [c.resize((c.width // 3, c.height // 3), Image.Resampling.BOX) for c in (imagen, nitida)]
            diferencia = max(ImageStat.Stat(ImageChops.difference(*chicas)).mean)
            mensaje = f"{formato}, cara {i + 1}, ajuste {ajuste}"
            self.assertLess(diferencia, 2.5, mensaje)
            # Lo oscuro (letras) tiene que ocupar lo mismo en las dos
            oscuros = [sum(c.convert("L").histogram()[:60]) for c in (imagen, nitida)]
            self.assertAlmostEqual(oscuros[0], oscuros[1], delta=max(120, oscuros[0] * 0.15), msg=mensaje)
        return SalidaLibro(os.path.join(self.carpeta, "True.pdf"))
    
    def test_todos_los_formatos(self):
        for formato in ("A5", "A6", "A7", "A8"):
            salida = self.comparar(formato)
            texto = subprocess.run(["pdftotext", salida.libro, "-"], capture_output=True, text=True).stdout
            self.assertIn("1/8", texto)
    
    def test_en_a3(self):
        self.comparar("A4", hoja="a3", grafica=(3, 0))
        self.comparar("A5", hoja="a3")
    
    def test_ajustes(self):
        for ajuste in (
            {"rotation": 90}, {"rotation": 17, "scale": 0.8}, {"scale": 1.7, "x": 12, "y": -20},
            {"flip_h": True, "rotation": -30}, {"flip_v": True, "x": -15},
            {"scale": 0.8, "pares": {"rotation": 180}, "especiales": [{"paginas": [1, 4], "scale": 1.5, "x": 10}]}
        ):
            self.comparar("A5", ajuste)
    
        self.comparar("A8", {"flip_h": True, "rotation": -30, "scale": 1.3, "x": 9})
    
    def test_con_insertadas_y_grafica(self):
        modulo = {"pagina": 2, "lado": "despues", "archivo": self.pdf, "numeros": [SEPARACION + 5, SEPARACION + 2]}
        self.comparar("A5", {"scale": 0.7}, modulos=[modulo], excluidas=[4], grafica=(3, 0))
        self.comparar("A6", modulos=[modulo], grafica=(4, 6))
    
    def test_pesa_menos_y_conserva_el_texto(self):
        libro = crear_pdf(self.carpeta, 12)
        salida = self.comparar("A5", archivo=libro)
        pesos = [os.path.getsize(os.path.join(self.carpeta, f"{n}.pdf")) for n in (False, True)]
        self.assertLess(pesos[1], pesos[0] / 2)
        texto = subprocess.run(["pdftotext", salida.libro, "-"], capture_output=True, text=True).stdout
        for numero in range(1, 13):
            self.assertIn(f"\n{numero}\n", "\n" + texto.replace("\f", "\n"))
    
    def test_paginas_con_notas(self):
        """Los formularios completados se tienen que ver: esa página va como imagen"""
        ruta = os.path.join(self.carpeta, "formulario.pdf")
        c = canvas.Canvas(ruta)
        for i in range(4):
            c.setFont("Helvetica", 60)
            c.drawString(100, 700, f"Hoja {i + 1}")
            if i == 1:
                c.acroForm.textfield(value="COMPLETADO", x=100, y=300, width=400, height=80, fontSize=50)
            c.showPage()
        c.save()
        salida = self.comparar("A5", archivo=ruta)
        texto = subprocess.run(["pdftotext", salida.libro, "-"], capture_output=True, text=True).stdout
        self.assertIn("Hoja 1", texto)
        self.assertNotIn("Hoja 2", texto)
    
    def test_con_contrasena_vuelve_a_imagen(self):
        escritor = PdfWriter()
        for pagina in PdfReader(self.pdf).pages:
            escritor.add_page(pagina)
        escritor.encrypt("", "duena")
        protegido = os.path.join(self.carpeta, "protegido.pdf")
        with open(protegido, "wb") as f:
            escritor.write(f)
        self.comparar("A5", archivo=protegido)  # Sin contraseña para abrir: se puede usar
        
        from unittest import mock
        from core import booklet_builder
        from core.vector_pages import NoSePuedeIncrustar
        salida = SalidaLibro(os.path.join(self.carpeta, "r.pdf"), nitido=True)
        with mock.patch.object(booklet_builder, "incrustar", side_effect=NoSePuedeIncrustar("x")):
            aviso = crear_libro(
                Documento(self.pdf), None, OpcionesLibro("A5", 8, numeracion=PageNumberingConfig()), salida, lambda *a: None
            )
        self.assertIn("se guardó como imagen", aviso)
        self.assertEqual(len(PdfReader(salida.libro).pages), 4)


if __name__ == "__main__":
    unittest.main()
