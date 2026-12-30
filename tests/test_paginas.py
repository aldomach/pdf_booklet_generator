"""Exclusiones, blancas, tapas, relleno y numeración"""
import os
import unittest

from tests.ayudas import carpeta_temporal
from PIL import Image
from config import PageNumberingConfig
from core import pdf_to_images
from core.booklet_builder import OpcionesLibro, contar_paginas, dibujar_hojas, preparar_paginas
from core.page_ranges import escribir_rangos, leer_rangos
from core.pdf_loader import PaginaPdf
from core.pdf_utils import normalizar_modulo

TAPAS = {
    "tapa": {"agregar": True, "pagina_blanco_despues": True, "cantidad_blancos_despues": 1},
    "contratapa": {"agregar": True, "pagina_blanco_antes": False}
}


def armar(total, **opciones):
    """Resumen del libro: número de página original, o la inicial de su tipo"""
    opciones = OpcionesLibro(formato="A5", firma=32, **opciones)
    paginas, reales = preparar_paginas([PaginaPdf(i) for i in range(1, total + 1)], opciones)
    resumen = [p.numero if isinstance(p, PaginaPdf) else p.info["tipo_pagina"][0] for p in paginas]
    agregadas, relleno, final = contar_paginas(total, opciones)
    assert final == len(paginas) and final - relleno == reales, "El contador no coincide con el libro"
    return resumen


class TestRangos(unittest.TestCase):
    def test_leer(self):
        casos = {
            "1-3, 8": [1, 2, 3, 8], "-1": [10], "-5:-1": [6, 7, 8, 9, 10], "8--1": [8, 9, 10], "3-1": [1, 2, 3],
            "9-20": [9, 10], " 2 ,, 2": [2], "": []
        }
        for texto, esperado in casos.items():
            self.assertEqual(leer_rangos(texto, 10), (esperado, []), texto)
        for texto in ("a", "1-2-3", "11", "0", "1.5"):
            self.assertEqual(len(leer_rangos(texto, 10)[1]), 1, texto)
    
    def test_escribir(self):
        self.assertEqual(escribir_rangos([8, 1, 2, 3]), "1-3, 8")
        self.assertEqual(escribir_rangos([]), "")


class TestPaginas(unittest.TestCase):
    def test_modulos(self):
        casos = {
            ("antes", 1, False): ["b", 1, 2, 3], ("despues", 1, False): [1, "b", 2, 3],
            ("antes", 3, False): [1, 2, "b", 3], ("despues", 1, True): [1, 2, 3, "b"],
            ("antes", 1, True): [1, 2, "b", 3], ("antes", 3, True): ["b", 1, 2, 3],
            ("despues", 99, False): [1, 2, 3, "b"], ("antes", 99, True): ["b", 1, 2, 3]
        }
        for (lado, pagina, inversa), esperado in casos.items():
            with self.subTest(lado=lado, pagina=pagina, inversa=inversa):
                modulo = {"cantidad": 1, "pagina": pagina, "lado": lado, "inversa": inversa}
                self.assertEqual(armar(3, modulos=[modulo]), esperado)
    
    def test_modulos_de_versiones_anteriores(self):
        for despues_de, inversa, esperado in (
            (0, False, ["b", 1, 2, 3]), (2, False, [1, 2, "b", 3]), (0, True, [1, 2, 3, "b"])
        ):
            modulo = {"despues_de": despues_de, "cantidad": 1, "inversa": inversa}
            self.assertEqual(armar(3, modulos=[modulo]), esperado)
            self.assertNotIn("despues_de", normalizar_modulo(modulo))
    
    def test_modulos_cuentan_sobre_el_pdf_original(self):
        modulo = {"cantidad": 1, "pagina": 3, "lado": "despues"}
        self.assertEqual(armar(5, modulos=[modulo], excluidas=[1, 3]), [2, "b", 4, 5])
    
    def test_modulos_cuentan_sobre_lo_que_queda(self):
        modulo = {"cantidad": 1, "pagina": 3, "lado": "despues"}
        self.assertEqual(
            armar(6, modulos=[modulo], excluidas=[1, 3], modulos_tras_excluir=True), [2, 4, 5, "b", 6, "r", "r", "r"]
        )
    
    def test_reemplazos_no_mueven_lo_demas(self):
        """Reemplazar en cualquier orden da lo mismo contando sobre el original o sobre lo que queda"""
        from itertools import permutations
        from core.pdf_utils import reemplazar_entre_restantes
        archivo = {"archivo": "x.pdf", "numeros": [100]}
        for extra in (
            {**archivo, "pagina": 3, "lado": "antes"}, {**archivo, "pagina": 3, "lado": "despues"},
            {**archivo, "pagina": 1, "lado": "despues", "inversa": True}
        ):
            for orden in permutations((1, 2, 3, 6), 3):
                sobre_original, restantes, quedan = [extra], [extra], [1, 2, 3, 4, 5, 6]
                for n in orden:
                    sobre_original.append({"pagina": n, "lado": "antes"})
                    restantes = reemplazar_entre_restantes(restantes, quedan.index(n), len(quedan))
                    quedan.remove(n)
                self.assertEqual(
                    armar(6, modulos=restantes, excluidas=orden, modulos_tras_excluir=True),
                    armar(6, modulos=sobre_original, excluidas=orden), (extra, orden)
                )
    
    def test_insertadas_sin_numero(self):
        """Las que no llevan número tampoco cuentan, en ningún formato ni en el PDF para gráfica"""
        from pypdf import PdfReader
        from core.booklet_builder import preparar_numeracion
        from core.print_shop import crear_pdf_grafica
        numeracion = PageNumberingConfig()
        numeracion.pattern = "{NUM}/{COUNT}"
        numeracion.enabled = True
        modulos = [
            {"cantidad": 2, "pagina": 2, "lado": "despues", "con_numero": False},
            {"cantidad": 1, "pagina": 3, "lado": "despues"}
        ]
        salida = os.path.join(carpeta_temporal(self), "n.pdf")
        for formato, firma in (("A5", 32), ("A6", 16), ("A7", 16), ("A8", 32)):
            opciones = OpcionesLibro(formato, firma, modulos=modulos, tapas=TAPAS, numeracion=numeracion)
            paginas, reales = preparar_paginas([Image.new("RGB", (70, 99), "white") for _ in range(4)], opciones)
            dibujar_hojas(paginas, reales, opciones, salida)
            esperado = [f"{n}/5" for n in range(1, 6)]
            texto = " ".join(p.extract_text() for p in PdfReader(salida).pages).split()
            self.assertEqual(sorted(texto), esperado, formato)
            crear_pdf_grafica(paginas, reales, preparar_numeracion(opciones, paginas), formato, salida, 3, 0)
            textos = [p.extract_text().strip() for p in PdfReader(salida).pages]
            # Tapa, blanca, 1, 2, dos sin número, 3, la blanca que sí cuenta, 4... y la contratapa
            self.assertEqual(textos[:9], ["", "", "1/5", "2/5", "", "", "3/5", "4/5", "5/5"], formato)
    
    def test_exclusiones_fuera_del_pdf_no_cuentan(self):
        self.assertEqual(armar(4, excluidas=[9]), [1, 2, 3, 4])
    
    def test_contratapa_siempre_ultima(self):
        self.assertEqual(armar(6, tapas=TAPAS), ["t", "b", 1, 2, 3, 4, 5, 6, "r", "r", "r", "c"])
    
    def test_numeracion(self):
        """Las blancas del usuario cuentan; las tapas, sus blancas y el relleno no"""
        from pypdf import PdfReader
        numeracion = PageNumberingConfig()
        numeracion.pattern = "{NUM}/{COUNT}"
        numeracion.enabled, numeracion.start_number = True, 5
        opciones = OpcionesLibro(
            "A5", 32, modulos=[{"cantidad": 1, "pagina": 1, "lado": "antes"}], tapas=TAPAS, numeracion=numeracion
        )
        paginas, reales = preparar_paginas([Image.new("RGB", (70, 99), "white") for _ in range(4)], opciones)
        salida = os.path.join(carpeta_temporal(self), "n.pdf")
        dibujar_hojas(paginas, reales, opciones, salida)
        texto = " ".join(p.extract_text() for p in PdfReader(salida).pages).split()
        self.assertEqual(sorted(texto), sorted(f"{n}/9" for n in range(5, 10)))
    
    def test_numero_derecho_en_todos_los_formatos(self):
        """El número tiene que quedar abajo al centro de su página, aunque esté girada en la hoja"""
        from tests.ayudas import leer_celda, pagina_marcada, piezas
        numeracion = PageNumberingConfig()
        numeracion.pattern = "{NUM}/{COUNT}"
        numeracion.enabled, numeracion.pattern, numeracion.font_size = True, "8888", 14
        salida = os.path.join(carpeta_temporal(self), "n.pdf")
        for formato in ("A5", "A6", "A7", "A8"):
            opciones = OpcionesLibro(formato, 32 if formato != "A7" else 16, numeracion=numeracion)
            dibujar_hojas([pagina_marcada(i) for i in range(1, 33)], 32, opciones, salida)
            caras = [c.convert("RGB") for c in pdf_to_images(salida, dpi=100)[:2]]
            (columnas, filas), _ = piezas(formato)
            for cara in caras:
                for columna in range(columnas):
                    for fila in range(filas):
                        _, arriba = leer_celda(cara, columnas, filas, columna, fila)
                        ancho, alto = cara.width / columnas, cara.height / filas
                        celda = cara.crop((
                            int(columna * ancho), int(fila * alto), int((columna + 1) * ancho), int((fila + 1) * alto)
                        )).rotate({(0, -1): 0, (1, 0): 90, (0, 1): 180, (-1, 0): 270}[arriba], expand=True)
                        negros = [
                            (x, y) for x in range(3, celda.width - 3) for y in range(3, celda.height - 3)
                            if max(celda.getpixel((x, y))) < 60
                        ]
                        self.assertTrue(negros, formato)
                        xs, ys = [x for x, _ in negros], [y for _, y in negros]
                        self.assertGreater(min(ys), celda.height * 0.75, formato)
                        self.assertAlmostEqual((min(xs) + max(xs)) / 2, celda.width / 2, delta=celda.width * 0.05)
                        self.assertGreater(max(xs) - min(xs), max(ys) - min(ys), formato)


if __name__ == "__main__":
    unittest.main()
