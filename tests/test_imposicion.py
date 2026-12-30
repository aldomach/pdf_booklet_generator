"""El libro armado en papel tiene que leerse en orden: se simula cortar, dar vuelta y doblar"""
import os
import unittest

from tests.ayudas import carpeta_temporal, leer_pliegos, pagina_marcada
from config import PageNumberingConfig
from core import pdf_to_images
from core.booklet_builder import CLASES, PAGINAS_POR_HOJA, OpcionesLibro, comparar_patrones, contar_hojas, dibujar_hojas
from pypdf import PdfReader
from reportlab.lib.pagesizes import A3
from core.image_utils import contar_paginas_pdf


def lados_esperados(total, firma):
    lados = []
    for desde in range(0, total, firma):
        n = min(firma, total - desde)
        for k in range(0, n // 2, 2):
            lados += [(desde + n - k, desde + 1 + k), (desde + 2 + k, desde + n - 1 - k)]
    return sorted(lados)


class TestImposicion(unittest.TestCase):
    def comprobar(self, formato, firma, cantidades):
        carpeta = carpeta_temporal(self)
        clase, salida = CLASES[formato], os.path.join(carpeta, "hojas.pdf")
        for cantidad in cantidades:
            with self.subTest(formato=formato, firma=firma, paginas=cantidad):
                total = clase.calcular_paginacion(cantidad, firma)
                self.assertLessEqual(total - cantidad, 3)
                clase.crear_pdf(
                    None, salida, firma, False, False, False, PageNumberingConfig(),
                    [pagina_marcada(i) for i in range(1, total + 1)], total
                )
                caras = [cara.convert("RGB") for cara in pdf_to_images(salida, dpi=40)]
                por_firma = PAGINAS_POR_HOJA[formato][1] or firma
                self.assertEqual(sorted(leer_pliegos(caras, formato)), lados_esperados(total, por_firma))
    
    def test_a5(self):
        self.comprobar("A5", 8, (4, 5, 21))
        self.comprobar("A5", 32, (10, 32, 45))
    
    def test_a6(self):
        self.comprobar("A6", 16, (4, 13, 27))
        self.comprobar("A6", 32, (24, 45))
    
    def test_a7(self):
        self.comprobar("A7", 16, (4, 10, 16, 27))
        self.comprobar("A7", 32, (10, 20, 32, 45))
    
    def test_a8(self):
        self.comprobar("A8", 32, (4, 10, 21, 32, 45))
    
    def test_en_a3(self):
        """En A3 cada armado da el libro del tamaño siguiente, y se lee igual"""
        for formato, armado, firma in (("A4", "A5", 8), ("A5", "A6", 16), ("A6", "A7", 32), ("A7", "A8", 32)):
            with self.subTest(formato=formato):
                salida = os.path.join(carpeta_temporal(self), "a3.pdf")
                opciones = OpcionesLibro(formato, firma, hoja="a3", numeracion=PageNumberingConfig(), linea_corte=True)
                paginas = [pagina_marcada(i) for i in range(1, 21)]
                dibujar_hojas(paginas, 20, opciones, salida)
                medidas = PdfReader(salida).pages[0].mediabox
                esperadas = A3[::-1] if formato == "A4" else A3
                self.assertAlmostEqual(float(medidas.width), esperadas[0], delta=0.1)
                self.assertAlmostEqual(float(medidas.height), esperadas[1], delta=0.1)
                caras = [cara.convert("RGB") for cara in pdf_to_images(salida, dpi=40)]
                self.assertEqual(sorted(leer_pliegos(caras, armado)), lados_esperados(20, firma))
                self.assertEqual(len(caras), 2 * contar_hojas(20, opciones.armado, firma))


class TestPatrones(unittest.TestCase):
    def test_comparar(self):
        opciones = OpcionesLibro("A5", 32)
        resumen = comparar_patrones(50, opciones, [4, 16, 24, 32])
        self.assertEqual([f["cuadernillos"] for f in resumen], [13, 4, 3, 2])
        self.assertEqual([f["ultimo"] for f in resumen], [4, 4, 4, 20])
        self.assertTrue(all(f["hojas"] == 13 and f["blancas"] == 2 for f in resumen))
        self.assertEqual([f["recomendado"] for f in resumen], [False, False, False, True])
    
    def test_las_hojas_contadas_son_las_que_salen(self):
        for formato, firma in (("A5", 8), ("A6", 24), ("A7", 32), ("A8", 32)):
            for paginas in (4, 20, 44):
                salida = os.path.join(carpeta_temporal(self), "h.pdf")
                CLASES[formato].crear_pdf(
                    None, salida, firma, True, True, False, PageNumberingConfig(), [pagina_marcada(1)] * paginas
                )
                self.assertEqual(contar_paginas_pdf(salida), 2 * contar_hojas(paginas, formato, firma))


if __name__ == "__main__":
    unittest.main()
