"""La vista simulada se dibuja aparte del PDF: acá se comprueba que muestren lo mismo"""
import math
import os
import re
import tempfile
import unittest

from PIL import Image, ImageChops, ImageDraw
from pypdf import PdfReader

from tests.ayudas import app  # noqa: F401  (Qt sin pantalla)
from config.page_numbering import PageNumberingConfig
from core.booklet_builder import CALIDADES, OpcionesLibro, VistaHojas
from core.formatos import ARMADOS, HOJAS_LIBRO, clave_armado
from core.pdf_utils import COLORES_LINEAS
from ui.viewers.simulated_sheet import dibujar_cara


class SinPdf:
    """Documento sin páginas: las del libro ya son imágenes"""
    def convertir(self, numeros, dpi):
        return {}


def color_de(i):
    return 60 + i % 12 * 15, 60 + i // 12 * 15, 200


def pagina(i, size):
    """Una página con un color propio y la esquina de arriba a la izquierda negra"""
    imagen = Image.new("RGB", size, color_de(i))
    ImageDraw.Draw(imagen).rectangle((0, 0, size[0] * 0.3, size[1] * 0.3), fill="black")
    return imagen


def cerca(a, b, margen):
    return all(abs(x - y) <= margen for x, y in zip(a, b))


class TestSimulacion(unittest.TestCase):
    def comprobar(self, hoja, formato, hojas):
        numeracion = PageNumberingConfig()
        numeracion.enabled = True
        firma = ARMADOS[clave_armado(formato, hoja)].paginas_por_hoja * hojas
        opciones = OpcionesLibro(formato, firma, hoja=hoja, linea_corte=True, linea_doblez=True, numeracion=numeracion)
        paginas = [pagina(i, (105, 148)) for i in range(firma)]
        vista = VistaHojas(SinPdf(), {}, paginas, opciones, False, CALIDADES["rapida"])
        caras, vistas = vista.caras_simuladas(), []
        self.assertEqual(len(caras), vista.cantidad * 2)
        for indice in range(vista.cantidad):
            for cara, real in zip(caras[indice * 2:indice * 2 + 2], vista.crear(indice)):
                self.assertAlmostEqual(real.height / real.width, cara.alto / cara.ancho, delta=0.01)
                self.assertAlmostEqual(vista.forma_hoja, cara.alto / cara.ancho, places=5)
                escala = real.width / cara.ancho
                ver = lambda x, y: real.getpixel((int(x * escala), int((cara.alto - y) * escala)))
                for p in cara.paginas:
                    vistas.append(p.numero)
                    x, y = p.x + p.ancho / 2, p.y + p.alto / 2
                    w, h = (p.alto, p.ancho) if p.giro % 180 else (p.ancho, p.alto)
                    a = math.radians(p.giro)
                    girar = lambda dx, dy: (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a))
                    self.assertTrue(cerca(ver(x, y), color_de(p.numero - 1), 6), (hoja, formato, p, ver(x, y)))
                    self.assertTrue(cerca(ver(*girar(-w * 0.38, h * 0.38)), (0, 0, 0), 40), (hoja, formato, p))
                    self.assertFalse(cerca(ver(*girar(w * 0.38, -h * 0.38)), (0, 0, 0), 40), (hoja, formato, p))
                self.comprobar_lineas(cara, real, escala)
            self.comprobar_numeros(vista, indice, caras[indice * 2:indice * 2 + 2])
        self.assertEqual(sorted(vistas), list(range(1, len(paginas) + 1)))
    
    def comprobar_lineas(self, cara, real, escala):
        """Toda línea está pintada en el PDF, y no hay nada pintado de ese color en otro lugar"""
        for tipo, color in COLORES_LINEAS.items():
            distancia = ImageChops.difference(real, Image.new("RGB", real.size, color)).split()
            pintado = ImageChops.lighter(ImageChops.lighter(*distancia[:2]), distancia[2]).point(lambda v: 255 * (v <= 25))
            bandas = [(
                int(min(x1, x2) * escala) - 3, int((cara.alto - max(y1, y2)) * escala) - 3,
                int(max(x1, x2) * escala) + 4, int((cara.alto - min(y1, y2)) * escala) + 4
            ) for cual, x1, y1, x2, y2 in cara.lineas if cual == tipo]
            for banda in bandas:
                self.assertIsNotNone(pintado.crop(banda).getbbox(), (tipo, banda))
            for banda in bandas:
                pintado.paste(0, banda)
            self.assertIsNone(pintado.getbbox(), tipo)
    
    def comprobar_numeros(self, vista, indice, caras):
        """El número impreso, en el mismo lugar que en el PDF"""
        with tempfile.TemporaryDirectory() as carpeta:
            pdf = os.path.join(carpeta, "h.pdf")
            vista._dibujar(indice, pdf, lambda p, i: p)
            for cara, hoja in zip(caras, PdfReader(pdf).pages):
                lugares = {}
                
                def anotar(texto, cm, tm, *_):
                    if re.fullmatch(r"\s*\d+\s*", texto):
                        lugares[int(texto)] = (
                            tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                        )
                hoja.extract_text(visitor_text=anotar)
                self.assertEqual(sorted(lugares), sorted(int(p.impreso[0]) for p in cara.paginas))
                for p in cara.paginas:
                    _, dx, dy = p.impreso
                    w, h = (p.alto, p.ancho) if p.giro % 180 else (p.ancho, p.alto)
                    a, dx, dy = math.radians(p.giro), dx - w / 2, dy - h / 2
                    x = p.x + p.ancho / 2 + dx * math.cos(a) - dy * math.sin(a)
                    y = p.y + p.alto / 2 + dx * math.sin(a) + dy * math.cos(a)
                    self.assertTrue(cerca(lugares[int(p.impreso[0])], (x, y), 15), (p, lugares, x, y))
    
    def test_se_dibuja(self):
        opciones = OpcionesLibro("A5", 4, numeracion=PageNumberingConfig())
        vista = VistaHojas(None, {}, [pagina(i, (105, 148)) for i in range(3)], opciones, True, CALIDADES["rapida"])
        for cara in vista.caras_simuladas():
            imagen = dibujar_cara(cara, 300)
            self.assertEqual((imagen.width(), imagen.height()), (300, round(300 * vista.forma_hoja)))


def _agregar(hoja, formato):
    def prueba(self):
        for hojas in {1, min(2, ARMADOS[clave_armado(formato, hoja)].hojas_maximas)}:
            self.comprobar(hoja, formato, hojas)
    setattr(TestSimulacion, f"test_{hoja}_{formato}", prueba)


for _hoja, _datos in HOJAS_LIBRO.items():
    for _formato in _datos.formatos:
        _agregar(_hoja, _formato)
