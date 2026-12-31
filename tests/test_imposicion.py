"""El libro armado en papel tiene que leerse en orden: se simula cortar, dar vuelta y doblar"""
import os
import unittest

from tests.ayudas import armar_cuadernillo, carpeta_temporal, leer_pliegos, pagina_marcada
from config import PageNumberingConfig
from core import pdf_to_images
from core.booklet_builder import CLASES, PAGINAS_POR_HOJA, OpcionesLibro, comparar_patrones, contar_hojas, dibujar_hojas
from pypdf import PdfReader
from reportlab.lib.pagesizes import A3
from core.formatos import ARMADOS, HOJAS_LIBRO, instrucciones, medida_libro, nombre_libro, patrones, proporcion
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


class TestTodasLasHojas(unittest.TestCase):
    def test_se_lee_en_orden_y_llena_la_hoja(self):
        for hoja, datos in HOJAS_LIBRO.items():
            for formato in datos.formatos:
                with self.subTest(hoja=hoja, formato=formato):
                    firma = patrones(formato, hoja)[-1][1]
                    opciones = OpcionesLibro(formato, firma, hoja=hoja, numeracion=PageNumberingConfig())
                    armado, salida = ARMADOS[opciones.armado], os.path.join(carpeta_temporal(self), "h.pdf")
                    dibujar_hojas([pagina_marcada(i, proporcion(formato)) for i in range(1, 21)], 20, opciones, salida)
                    medidas = PdfReader(salida).pages[0].mediabox
                    esperadas = datos.medidas[::-1] if armado.apaisada else datos.medidas
                    self.assertAlmostEqual(float(medidas.width), esperadas[0], delta=0.1)
                    self.assertAlmostEqual(float(medidas.height), esperadas[1], delta=0.1)
                    
                    # Las páginas del libro, puestas una al lado de otra, son justo la hoja
                    ancho, alto = medida_libro(formato)
                    self.assertAlmostEqual(
                        ancho * alto * armado.paginas_por_hoja / 2, esperadas[0] * esperadas[1], delta=200
                    )
                    self.assertEqual("apaisado" in formato, ancho > alto)
                    caras = [cara.convert("RGB") for cara in pdf_to_images(salida, dpi=40)]
                    self.assertEqual(sorted(leer_pliegos(caras, opciones.armado)), lados_esperados(20, firma))
                    if len(caras) == 2 * contar_hojas(20, opciones.armado, firma) and firma <= 16:
                        cara = caras[0]
                        for x in (3, cara.width - 4):  # Sin franjas blancas a los costados
                            self.assertLess(min(cara.getpixel((x, cara.height // 2 - 9))), 200)
    
    def test_queda_en_orden_sin_ordenar(self):
        """Cortar el cuadernillo entero, juntar los montones como se lee la hoja, y doblar"""
        for hoja, formatos in (("a4", HOJAS_LIBRO["a4"].formatos), ("oficio", HOJAS_LIBRO["oficio"].formatos[1:3])):
            for formato in formatos:
                for firma in sorted({patrones(formato, hoja)[0][1], patrones(formato, hoja)[-1][1]}):
                    for total in (firma, firma + 4, firma + firma // 8 * 4):  # El último, entero o por la mitad
                        with self.subTest(formato=formato, firma=firma, total=total):
                            opciones = OpcionesLibro(formato, firma, hoja=hoja, numeracion=PageNumberingConfig())
                            salida = os.path.join(carpeta_temporal(self), "h.pdf")
                            paginas = [pagina_marcada(i, proporcion(formato)) for i in range(1, total + 1)]
                            dibujar_hojas(paginas, total, opciones, salida)
                            caras = [cara.convert("RGB") for cara in pdf_to_images(salida, dpi=30)]
                            leidas, por_cuadernillo = [], 2 * contar_hojas(firma, opciones.armado, firma)
                            for i in range(0, len(caras), por_cuadernillo):
                                leidas += armar_cuadernillo(caras[i:i + por_cuadernillo], opciones.armado)
                            self.assertEqual(leidas, list(range(1, total + 1)))
    
    def test_instrucciones(self):
        """Los pasos dicen lo mismo que se simula, para cada libro"""
        for hoja, datos in HOJAS_LIBRO.items():
            for formato in datos.formatos:
                for firma in {n for _, n in patrones(formato, hoja)}:
                    armado = ARMADOS[OpcionesLibro(formato, firma, hoja=hoja).armado]
                    for paginas in (0, 4, 100):
                        pasos = instrucciones(formato, hoja, firma, paginas)
                        titulos, texto = [t for t, _ in pasos], " ".join(como for _, como in pasos)
                        self.assertEqual("Apilar las partes" in titulos, armado.cantidad_piezas > 1)
                        self.assertIn("borde corto" if armado.apaisada else "borde largo", texto)
                        if paginas:
                            hojas = contar_hojas(paginas, OpcionesLibro(formato, firma, hoja=hoja).armado, firma)
                            self.assertRegex(texto, rf"lleva {hojas} hojas? en {-(-paginas // firma)} cuadernillo")
        self.assertIn("reverso", instrucciones("A5", "a4", 8, separadas=True)[0][1])
        self.assertEqual(instrucciones("A5", "a4", 8, tapas_aparte=True)[-1][0], "Poner la tapa")
    
    def test_nombres(self):
        self.assertEqual(nombre_libro("A5"), "Libro (A5) (14,8 × 21 cm)")
        self.assertEqual(nombre_libro("A8"), "Mini (A8) (5,2 × 7,4 cm)")
        self.assertEqual(nombre_libro("1/2 carta"), "Libro (1/2 carta) (14 × 21,6 cm)")
        self.assertEqual(nombre_libro("A6 apaisado"), "Libro (A6 apaisado) (14,8 × 10,5 cm)")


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
