"""El libro armado en papel tiene que leerse en orden: se simula cortar, dar vuelta y doblar"""
import os
import unittest

from tests.ayudas import carpeta_temporal, leer_pliegos, pagina_marcada
from config import PageNumberingConfig
from core import pdf_to_images
from core.booklet_builder import CLASES, PAGINAS_POR_HOJA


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
    
    def test_a8(self):
        self.comprobar("A8", 32, (4, 10, 21, 32, 45))


if __name__ == "__main__":
    unittest.main()
