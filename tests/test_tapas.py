"""Tapas: plantillas, ajustes, pliego, lomo y salida para gráfica"""
import json
import os
import shutil
import unittest

from tests.ayudas import carpeta_temporal
from PIL import Image, ImageChops
from pypdf import PdfReader
from config import PageNumberingConfig
from config.blank_insertion import BlankInsertionConfig
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPageSize
from core.barcodes import CODIGO_G, CODIGO_L, barras_ean13, normalizar_isbn
from core import cover_templates, pdf_to_images, plantillas_basicas
from core.cover_sheet import (
    agregar_hoja_lomo, anchos_lomo, caras_listas, crear_pdf_caras, crear_pliego_tapa, hoja_para_cara, hojas_posibles
)
from core.formatos import HOJAS_LIBRO, medida_cara, medida_libro, proporcion
from core.image_transform_utils import PROPORCION_PAGINA, apply_image_adjustments, escala_para
from core.palettes import PALETAS
from core.print_shop import crear_pdf_grafica
from core.pdf_utils import marcar_pagina
from ui import printing

PUNTOS_POR_MM = 72 / 25.4


def es(color, imagen, x, y):
    return max(abs(a - b) for a, b in zip(imagen.getpixel((int(x), int(y))), color)) < 40


class TestImagenEncajada(unittest.TestCase):
    def test_en_todas_las_plantillas(self):
        """Una imagen nueva entra completa y centrada en su lugar; en un libro de antes queda como estaba"""
        ruta = os.path.join(carpeta_temporal(self), "foto.png")
        for size in ((300, 900), (900, 300)):
            Image.new("RGB", size, "red").save(ruta)
            for plantilla in cover_templates.PLANTILLAS:
                nuevos = cover_templates.completar_datos({"plantilla": plantilla})
                self.assertTrue(nuevos["imagen_entera"])
                nuevos["imagen"] = ruta
                antes = {"plantilla": plantilla, "imagen": ruta}
                for cara in ("tapa", "contratapa"):
                    elemento = cover_templates.elemento_imagen(nuevos, cara)
                    if not elemento:
                        continue
                    with self.subTest(size=size, plantilla=plantilla, cara=cara):
                        self.assertEqual(elemento["modo"], "entera")
                        _, _, w, h = elemento["caja"]
                        marco = QRectF(0, 0, w, h)
                        lugar = cover_templates.transformacion_imagen(
                            *size, marco, nuevos["ajuste_imagen"], elemento["modo"] == "cubrir"
                        ).mapRect(QRectF(-size[0] / 2, -size[1] / 2, *size))
                        self.assertTrue(marco.adjusted(-0.01, -0.01, 0.01, 0.01).contains(lugar))
                        original = next(
                            e for e in cover_templates.PLANTILLAS[plantilla][cara] if e["tipo"] == "imagen"
                        )
                        self.assertEqual(cover_templates.elemento_imagen(antes, cara)["modo"], original.get("modo", "entera"))
                        imagen, *_ = cover_templates.componer_cara(nuevos, cara)
                        anterior, *_ = cover_templates.componer_cara(antes, cara)
                        self.assertEqual(imagen == anterior, original.get("modo") != "cubrir")


class TestAjustes(unittest.TestCase):
    def test_siempre_queda_una_pagina(self):
        for tamano in ((600, 600), (900, 300), (300, 900), (420, 594)):
            for ajuste in ({}, {"rotation": 30}, {"scale": 0.4}, {"scale": 3, "x": 20}, {"rotation": 90, "flip_h": True}):
                pagina = apply_image_adjustments(Image.new("RGB", tamano, "red"), ajuste)
                self.assertAlmostEqual(pagina.height / pagina.width, PROPORCION_PAGINA, delta=0.02)
    
    def test_modos(self):
        """Encajar no recorta, cubrir no deja blanco, y al ancho o al alto llegan a los dos lados"""
        rojo, blanco = (255, 0, 0), (255, 255, 255)
        for tamano in ((600, 600), (900, 500), (300, 900)):
            for giro in (0, 90):
                for modo in ("encajar", "cubrir", "ancho", "alto"):
                    with self.subTest(tamano=tamano, giro=giro, modo=modo):
                        escala = escala_para(modo, *tamano, 210, 297, giro)
                        p = apply_image_adjustments(Image.new("RGB", tamano, "red"), {"scale": escala, "rotation": giro})
                        w, h = p.size
                        lados = [es(rojo, p, 2, h / 2) and es(rojo, p, w - 3, h / 2), es(rojo, p, w / 2, 2) and es(rojo, p, w / 2, h - 3)]
                        if modo == "encajar":
                            self.assertEqual(sorted(lados), [False, True])
                        elif modo == "cubrir":
                            self.assertEqual(lados + [es(rojo, p, 2, 2)], [True] * 3)
                        else:
                            self.assertTrue(lados[0 if modo == "ancho" else 1])
    
    def test_transparencia_y_giro_sobre_blanco(self):
        self.assertEqual(apply_image_adjustments(Image.new("RGBA", (50, 71))).getpixel((25, 30)), (255, 255, 255))
        girada = apply_image_adjustments(Image.new("RGB", (420, 594), "red"), {"rotation": 20})
        self.assertEqual(girada.getpixel((2, 2)), (255, 255, 255))


class TestPlantillas(unittest.TestCase):
    def test_incluidas(self):
        self.assertEqual(cover_templates.ERRORES_PLANTILLAS, [])
        for clave in ("clasica", "imagen", "minimal", "miniaturas"):
            datos = {"plantilla": clave, "titulo": "Título", "texto_contratapa": "Texto"}
            for cara in ("tapa", "contratapa"):
                imagen = cover_templates.generar_cara(datos, cara)
                self.assertEqual(imagen.size, (1654, 2339))
                self.assertIsNotNone(ImageChops.difference(imagen, cover_templates.generar_cara({"plantilla": clave}, cara)).getbbox())
    
    def test_datos_en_cada_cara(self):
        """Cada casilla cambia solo su cara, y las apagadas son las que no tienen lugar"""
        carpeta = carpeta_temporal(self)
        foto = os.path.join(carpeta, "foto.png")
        Image.new("RGB", (90, 90), "red").save(foto)
        textos = {d: "Texto" for d in cover_templates.CAMPOS}
        base = {**textos, "isbn": "978-3-16-148410-0", "imagen": foto, "foto_autor": foto}
        nada = {dato: [] for dato in cover_templates.LUGARES_INICIALES}
        
        def dibujar(plantilla, lugares):
            datos = {**base, "plantilla": plantilla, "lugares": {**nada, **lugares}}
            return {
                "tapa": cover_templates.generar_cara(datos, "tapa"),
                "contratapa": cover_templates.generar_cara(datos, "contratapa"),
                "lomo": cover_templates.generar_lomo(datos, 20)
            }
        
        for plantilla in cover_templates.PLANTILLAS:
            vacias = dibujar(plantilla, {})
            posibles = cover_templates.lugares_posibles(plantilla)
            self.assertLessEqual({"tapa", "contratapa", "lomo"}, posibles["titulo"], plantilla)
            for dato, caras in posibles.items():
                for cara in caras:
                    nuevas = dibujar(plantilla, {dato: [cara]})
                    cambiaron = {c for c in vacias if ImageChops.difference(vacias[c], nuevas[c]).getbbox()}
                    self.assertEqual(cambiaron, {cara}, f"{plantilla}: {dato}")
    
    def test_foto_de_celular_como_tapa(self):
        """Las fotos verticales se guardan acostadas, con una marca que dice cómo girarlas"""
        from core.pdf_utils import crear_cara
        from ui.dialogs import BlankInsertionDialog
        foto = os.path.join(carpeta_temporal(self), "foto.jpg")
        imagen = Image.new("RGB", (400, 300), "blue")
        exif = imagen.getexif()
        exif[274] = 6
        imagen.save(foto, exif=exif)
        for nombre, pagina in (
            ("libro", crear_cara({"archivo": foto}, "tapa")),
            ("ventana", BlankInsertionDialog({"tapa": {"archivo": foto, "origen": "archivo"}})._pagina("tapa"))
        ):
            x0, y0, x1, y1 = ImageChops.invert(pagina.convert("L").point(lambda v: 255 if v > 200 else 0)).getbbox()
            self.assertGreater(y1 - y0, x1 - x0, nombre)
    
    def test_miniatura_derecha_en_el_lomo(self):
        """Con el libro parado, la foto del lomo tiene que quedar derecha en los dos sentidos"""
        foto = os.path.join(carpeta_temporal(self), "foto.png")
        imagen = Image.new("RGB", (100, 100), "blue")
        imagen.paste((255, 0, 0), (0, 0, 100, 50))  # Rojo arriba
        imagen.save(foto)
        for sentido in ("sube", "baja"):
            lomo = cover_templates.generar_lomo({"plantilla": "miniaturas", "imagen": foto}, 24, sentido)
            columna = [lomo.getpixel((lomo.width // 2, y)) for y in range(lomo.height)]
            rojos = [y for y, p in enumerate(columna) if p[0] > 200 and p[1] < 60]
            azules = [y for y, p in enumerate(columna) if p[2] > 200 and p[1] < 60]
            self.assertTrue(rojos and azules)
            self.assertLess(max(rojos), min(azules) + 2, sentido)
    
    def test_agregar_y_con_errores(self):
        carpeta, original = carpeta_temporal(self), cover_templates.CARPETA_PLANTILLAS
        self.addCleanup(cover_templates.cargar_plantillas)
        self.addCleanup(setattr, cover_templates, "CARPETA_PLANTILLAS", original)
        plantilla = json.load(open(os.path.join(original, "minimal.json"), encoding="utf-8"))
        json.dump({**plantilla, "nombre": "Mía", "orden": 0}, open(os.path.join(carpeta, "mia.json"), "w"))
        json.dump({**plantilla, "tapa": [{"tipo": "raro"}]}, open(os.path.join(carpeta, "rara.json"), "w"))
        open(os.path.join(carpeta, "rota.json"), "w").write("{")
        shutil.copy(os.path.join(original, "clasica.json"), carpeta)
        cover_templates.CARPETA_PLANTILLAS = carpeta
        cover_templates.cargar_plantillas()
        self.assertEqual(list(cover_templates.PLANTILLAS), ["mia", "clasica", "imagen", "minimal"])
        self.assertEqual(len(cover_templates.ERRORES_PLANTILLAS), 2)
    
    def test_las_basicas_estan_siempre(self):
        """Sin carpeta o con su archivo dañado se usa la copia del código; si el archivo sirve, vale ese"""
        from ui.dialogs import BlankInsertionDialog
        basicas, original = list(plantillas_basicas.CLAVES), cover_templates.CARPETA_PLANTILLAS
        for clave in basicas:
            with open(os.path.join(original, clave + ".json"), encoding="utf-8-sig") as archivo:
                self.assertEqual(
                    json.load(archivo), plantillas_basicas.leer(clave), "Correr: python -m core.plantillas_basicas"
                )
        self.addCleanup(cover_templates.cargar_plantillas)
        self.addCleanup(setattr, cover_templates, "CARPETA_PLANTILLAS", original)
        carpeta = carpeta_temporal(self)
        cover_templates.CARPETA_PLANTILLAS = os.path.join(carpeta, "no existe")
        cover_templates.cargar_plantillas()
        self.assertEqual(list(cover_templates.PLANTILLAS), basicas)
        self.assertEqual(cover_templates.ERRORES_PLANTILLAS, [])
        # Un libro hecho con una que ya no está sigue teniendo tapa
        datos = {"plantilla": "cartel", "titulo": "Uno"}
        self.assertTrue(cover_templates.generar_cara(datos, "tapa").getbbox())
        BlankInsertionDialog({"libro": datos, "tapa": {"origen": "plantilla", "plantilla": datos}})
        
        with open(os.path.join(carpeta, "clasica.json"), "w") as archivo:
            archivo.write("{")
        with open(os.path.join(carpeta, "minimal.json"), "w") as archivo:
            json.dump({**plantillas_basicas.leer("minimal"), "nombre": "Cambiada"}, archivo)
        cover_templates.CARPETA_PLANTILLAS = carpeta
        cover_templates.cargar_plantillas()
        self.assertEqual(cover_templates.PLANTILLAS["clasica"], plantillas_basicas.leer("clasica"))
        self.assertEqual(cover_templates.PLANTILLAS["minimal"]["nombre"], "Cambiada")
        self.assertEqual(len(cover_templates.ERRORES_PLANTILLAS), 1)


class TestCodigos(unittest.TestCase):
    def test_isbn(self):
        self.assertEqual(normalizar_isbn("978-3-16-148410-0"), "9783161484100")
        self.assertEqual(normalizar_isbn("0-306-40615-2"), "9780306406157")
        self.assertEqual(normalizar_isbn("0-8044-2957-X"), "9780804429573")
        for mal in ("978-3-16-148410-1", "123", "0306406153", "hola"):
            self.assertIsNone(normalizar_isbn(mal), mal)
    
    def test_barras(self):
        """Se leen las barras dibujadas y tienen que dar los mismos números"""
        datos = {"plantilla": "minimal", "isbn": "978-3-16-148410-0"}
        imagen = cover_templates.generar_cara(datos, "contratapa").convert("L")
        por_mm = imagen.width / 210
        y = int(250 * por_mm)
        fila = [imagen.getpixel((x, y)) < 128 for x in range(int(106 * por_mm), int(182 * por_mm))]
        primero, ultimo = fila.index(True), len(fila) - fila[::-1].index(True)
        ancho = (ultimo - primero) / 95
        self.assertEqual(ancho, int(ancho))
        leidas = "".join("1" if fila[int(primero + (i + 0.5) * ancho)] else "0" for i in range(95))
        self.assertEqual(leidas, barras_ean13("9783161484100"))
        codigos = {c: str(d) for grupo in (CODIGO_L, CODIGO_G) for d, c in enumerate(grupo)}
        self.assertEqual("".join(codigos[leidas[3 + 7 * i:10 + 7 * i]] for i in range(6)), "783161")
    
    def test_qr(self):
        """El QR tiene sus tres esquinas marcadas y cambia con el texto"""
        def recorte(texto):
            imagen = cover_templates.generar_cara({"plantilla": "minimal", "qr": texto}, "contratapa")
            por_mm = imagen.width / 210
            return imagen.crop([int(v * por_mm) for v in (28, 226, 72, 270)]).convert("L")
        uno = recorte("https://www.aldo.net.ar")
        negros = uno.point(lambda v: 255 if v < 128 else 0).getbbox()
        lado = negros[2] - negros[0]
        self.assertAlmostEqual(lado, negros[3] - negros[1], delta=1)
        for x, y in ((0, 0), (lado - 1, 0), (0, lado - 1)):
            self.assertLess(uno.getpixel((negros[0] + x, negros[1] + y)), 128)
        self.assertIsNotNone(ImageChops.difference(uno, recorte("otro texto distinto")).getbbox())
    
    def test_qr_demasiado_largo(self):
        self.assertFalse(cover_templates.componer_cara({"plantilla": "minimal", "qr": "x" * 5000}, "contratapa")[2])
    
    def test_colores_de_imagen(self):
        carpeta = carpeta_temporal(self)
        for color in ((20, 40, 90), (240, 220, 180), (128, 128, 128), (255, 255, 255), (0, 0, 0)):
            ruta = os.path.join(carpeta, "%d%d%d.png" % color)
            imagen = Image.new("RGB", (80, 80), color)
            imagen.paste((220, 60, 40), (0, 0, 20, 20))
            imagen.save(ruta)
            colores = cover_templates.colores_de_imagen(ruta)
            brillo = lambda c: QColor(colores[c]).lightness()
            self.assertGreater(abs(brillo("color_fondo") - brillo("color_texto")), 150, color)
            self.assertGreater(abs(brillo("color_fondo") - brillo("color_acento")), 80, color)


class TestDatosDelLibro(unittest.TestCase):
    """Los datos que van debajo de otros, o en el mismo renglón"""
    CLAVES = ("clasica", "imagen", "minimal", "miniaturas")
    
    def cara(self, cara, **datos):
        imagen, _, entra = cover_templates.componer_cara(datos, cara)
        return bytes(imagen.constBits()), entra
    
    def test_cada_dato_se_dibuja_donde_se_tilda(self):
        for plantilla in self.CLAVES:
            posibles = cover_templates.lugares_posibles(plantilla)
            for campo in set(cover_templates.CAMPOS) - {"qr", "isbn"}:
                self.assertTrue(posibles[campo], f"{plantilla} no tiene lugar para {campo}")
                for cara in ("tapa", "contratapa"):
                    base = {"plantilla": plantilla, "lugares": {campo: [cara]}}
                    vacia, con_dato = self.cara(cara, **base), self.cara(cara, **base, **{campo: "Algo"})
                    self.assertEqual(vacia != con_dato, cara in posibles[campo], f"{plantilla}, {campo}, {cara}")
                    sin_tildar = self.cara(cara, plantilla=plantilla, lugares={campo: []}, **{campo: "Algo"})
                    self.assertEqual(sin_tildar, vacia)
    
    def test_todo_junto_entra(self):
        foto = os.path.join(carpeta_temporal(self), "foto.png")
        Image.new("RGB", (300, 400), "red").save(foto)
        datos = {campo: "Un texto breve" for campo in cover_templates.CAMPOS}
        datos.update(texto_contratapa="Una sinopsis común. " * 15, biografia="Nació y escribió. " * 8, isbn="978-3-16-148410-0")
        for plantilla in self.CLAVES:
            for cara in ("tapa", "contratapa"):
                self.assertTrue(self.cara(cara, **datos, plantilla=plantilla, foto_autor=foto)[1], (plantilla, cara))
            self.assertTrue(cover_templates.componer_lomo({**datos, "plantilla": plantilla}, 30)[2])
            self.assertFalse(self.cara("contratapa", **{**datos, "biografia": "Larguísima. " * 900}, plantilla=plantilla)[1])
    
    def test_foto_del_autor(self):
        foto = os.path.join(carpeta_temporal(self), "foto.png")
        Image.new("RGB", (300, 400), "red").save(foto)
        rojos = lambda imagen: sum(1 for p in imagen.resize((210, 297)).getdata() if p[0] > 230 and p[1] < 30)
        for datos in ({}, {"biografia": "Nació en 1970."}):
            caras = [
                cover_templates.generar_cara({"plantilla": "clasica", "foto_autor": foto, **datos}, cara)
                for cara in ("contratapa", "tapa")
            ]
            self.assertAlmostEqual(rojos(caras[0]), 34 * 42, delta=120)
            self.assertEqual(rojos(caras[1]), 0)
        self.assertEqual(cover_templates.imagenes_en_uso({"plantilla": "clasica", "foto_autor": foto}, "contratapa"), [foto])
        self.assertEqual(cover_templates.imagenes_en_uso({"plantilla": "clasica", "foto_autor": foto}, "tapa"), [])


class TestPliego(unittest.TestCase):
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        self.config = BlankInsertionConfig().get_config_dict()
        for cara, color in (("tapa", "red"), ("contratapa", "blue")):
            self.config[cara]["archivo"] = os.path.join(self.carpeta, cara + ".png")
            Image.new("RGB", (210, 297), color).save(self.config[cara]["archivo"])
        self.config["lomo"].update(agregar=True, ancho=10.0, plantilla={"color_fondo": "#00ff00"})
        self.salida = os.path.join(self.carpeta, "pliego.pdf")
    
    def test_medidas_reales(self):
        for formato in dict.fromkeys(f for hoja in HOJAS_LIBRO.values() for f in hoja.formatos):
            ancho_cara, alto_cara = (lado / PUNTOS_POR_MM for lado in medida_libro(formato))
            for cara, color in (("tapa", "red"), ("contratapa", "blue")):
                Image.new("RGB", (400, round(400 * proporcion(formato))), color).save(self.config[cara]["archivo"])
            for borde in (0, 12 if formato == "A4" else 15):
                with self.subTest(formato=formato, borde=borde):
                    self.config["lomo"]["borde"] = borde
                    crear_pliego_tapa(self.config, formato, self.salida)
                    hoja = pdf_to_images(self.salida, dpi=100)[0].convert("RGB")
                    medio = [hoja.getpixel((x, hoja.height // 2)) for x in range(hoja.width)]
                    anchos = [
                        sum(1 for p in medio if max(abs(a - b) for a, b in zip(p, color)) < 90) * 25.4 / 100
                        for color in ((0, 0, 255), (0, 255, 0), (255, 0, 0))
                    ]
                    for medido, esperado in zip(anchos, (ancho_cara + borde, 10, ancho_cara + borde)):
                        self.assertAlmostEqual(medido, esperado, delta=0.8)
                    columna = [hoja.getpixel((int(hoja.width * 0.5 + 12 * 100 / 25.4), y)) for y in range(hoja.height)]
                    alto = sum(1 for p in columna if p[0] > 160 and p[1] < 90) * 25.4 / 100
                    self.assertAlmostEqual(alto, alto_cara + 2 * borde, delta=0.8)
    
    def test_hojas(self):
        claves = lambda *a: [hoja[0] for hoja in hojas_posibles(*a)]
        self.assertEqual(claves("A5", 5), ["oficio", "a3"])
        self.assertEqual(claves("A6", 5), ["a4", "oficio", "a3"])
        self.assertEqual(claves("A5", 5, 15), ["a3"])
        self.assertEqual(claves("1/4 carta", 5), ["carta", "oficio", "doblecarta", "a3"])
        self.assertEqual(claves("1/2 carta", 5), ["doblecarta", "a3"])
        self.assertEqual(claves("A4", 5), ["a3mas"])  # Solo se ofrece si no hay otra
        self.config["lomo"].update(ancho=60, borde=30)
        with self.assertRaises(ValueError):
            crear_pliego_tapa(self.config, "A4", self.salida)
    
    def test_ancho_del_lomo(self):
        self.assertEqual(anchos_lomo(200), (10.0, 15.0))
        self.assertEqual(anchos_lomo(200, 120, 1.5), (14.0, 18.0))
    
    def test_hoja_del_lomo(self):
        from tests.ayudas import crear_pdf
        libro = crear_pdf(self.carpeta, 4)
        agregar_hoja_lomo(libro, self.config, "A6")
        self.assertEqual(len(PdfReader(libro).pages), 6)
        self.assertIsNone(ImageChops.invert(pdf_to_images(libro, dpi=30)[-1].convert("RGB")).getbbox())


class TestGrafica(unittest.TestCase):
    def test_medidas_sangrado_y_margen(self):
        salida = os.path.join(carpeta_temporal(self), "g.pdf")
        paginas = [marcar_pagina(Image.new("RGB", (210, 297), "red"), "tapa")]
        paginas += [Image.new("RGB", (210, 297), "red") for _ in range(3)]
        for sangrado, margen in ((3, 0), (5, 8)):
            crear_pdf_grafica(paginas, 4, PageNumberingConfig(), "A5", salida, sangrado, margen)
            hojas = PdfReader(salida).pages
            self.assertEqual(len(hojas), 4)
            corte, dibujo = hojas[0].trimbox, hojas[0].bleedbox
            self.assertAlmostEqual(float(corte.width) / PUNTOS_POR_MM, 148.5, delta=0.1)
            self.assertAlmostEqual(float(corte.height) / PUNTOS_POR_MM, 210, delta=0.1)
            self.assertAlmostEqual(float(corte.left - dibujo.left) / PUNTOS_POR_MM, sangrado, delta=0.1)
            imagenes = [p.convert("RGB") for p in pdf_to_images(salida, dpi=100)]
            por_mm = 100 / 25.4
            for imagen, lejos in ((imagenes[0], sangrado), (imagenes[1], -margen if margen else sangrado)):
                rojos = sum(1 for x in range(imagen.width) if es((255, 0, 0), imagen, x, imagen.height / 2))
                self.assertAlmostEqual(rojos / por_mm, 148.5 + 2 * lejos, delta=1)


class TestOtrasFormas(unittest.TestCase):
    """Tapas de libros que no tienen la forma de una A4"""
    
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        self.foto = os.path.join(self.carpeta, "foto.png")
        Image.new("RGB", (900, 900), "red").save(self.foto)
    
    def test_llenan_la_pagina(self):
        for formato in ("1/2 carta", "1/4 carta", "1/4 oficio", "A6 apaisado"):
            for plantilla in cover_templates.PLANTILLAS:
                with self.subTest(formato=formato, plantilla=plantilla):
                    datos = {"plantilla": plantilla, "titulo": "Título", "autor": "Autor", "imagen": self.foto, "color_fondo": "#102030"}
                    imagen, _, entra = cover_templates.componer_cara(datos, "tapa", medida_cara(formato))
                    self.assertTrue(entra)
                    self.assertAlmostEqual(imagen.height() / imagen.width(), proporcion(formato), delta=0.002)
                    # Lo que llega hasta el borde en la A4 sigue llegando
                    for x in (1, imagen.width() - 2):
                        for y in (1, imagen.height() - 2):
                            self.assertNotEqual(imagen.pixelColor(x, y).name(), "#ffffff")
                    if plantilla == "imagen":
                        self.assertEqual(imagen.pixelColor(1, 1).name(), "#ff0000")
                        self.assertEqual(imagen.pixelColor(imagen.width() - 2, imagen.height() - 2).name(), "#ff0000")
    
    def test_no_cambia_lo_de_siempre(self):
        for formato in ("A4", "A5", "A6", "A7", "A8"):
            self.assertEqual(medida_cara(formato), (210, 297))



class TestImprimirTapas(unittest.TestCase):
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        rojo = os.path.join(self.carpeta, "rojo.png")
        Image.new("RGB", (420, 594), "red").save(rojo)
        self.config = BlankInsertionConfig().get_config_dict()
        self.config["tapa"].update(agregar=True, archivo=rojo, origen="archivo")
        self.config["contratapa"].update(agregar=True, archivo=None, origen="archivo")
    
    def ruta(self, nombre):
        return os.path.join(self.carpeta, nombre)
    
    def test_caras_sueltas(self):
        """Solo las que tienen contenido, del tamaño del libro o centradas en una hoja donde entran"""
        self.assertEqual(caras_listas(self.config), ["tapa"])
        self.config["contratapa"]["archivo"] = self.config["tapa"]["archivo"]
        for hoja in HOJAS_LIBRO.values():
            for formato in hoja.formatos:
                with self.subTest(formato=formato):
                    ancho, alto = medida_libro(formato)
                    crear_pdf_caras(self.config, formato, self.ruta("caras.pdf"))
                    paginas = PdfReader(self.ruta("caras.pdf")).pages
                    self.assertEqual(len(paginas), 2)
                    self.assertAlmostEqual(float(paginas[0].mediabox.width), ancho, delta=0.5)
                    self.assertAlmostEqual(float(paginas[0].mediabox.height), alto, delta=0.5)
                    nombre, (w, h) = hoja_para_cara(formato)
                    self.assertTrue(nombre)
                    self.assertTrue(w > ancho and h > alto)
    
    def test_impresion_a_tamano_real(self):
        """Lo impreso mide lo mismo que en el PDF, también en una hoja más grande que la pedida"""
        crear_pdf_caras(self.config, "A5", self.ruta("caras.pdf"), en_hoja=True)
        crear_pliego_tapa(self.config, "A6", self.ruta("pliego.pdf"))
        for archivo, formato, caras in (("caras.pdf", "A5", 1), ("pliego.pdf", "A6", 1)):
            for papel in (None, QPageSize.PageSizeId.A3):
                with self.subTest(archivo=archivo, papel=papel):
                    medidas = printing.medida_paginas(self.ruta(archivo))
                    impresora = printing.preparar_impresora(*medidas)
                    self.assertTrue(printing.entra(impresora, *medidas))
                    if papel is not None:
                        impresora.setPageSize(QPageSize(papel))
                    impresora.setOutputFileName(self.ruta("impreso.pdf"))
                    self.assertTrue(printing.dibujar_pdf(self.ruta(archivo), impresora))
                    impreso = pdf_to_images(self.ruta("impreso.pdf"), dpi=72)
                    self.assertEqual(len(impreso), caras)
                    rojo = impreso[0].convert("RGB").split()
                    zona = ImageChops.subtract(rojo[0], rojo[1]).point(lambda v: 255 * (v > 128)).getbbox()
                    ancho, alto = medida_libro(formato)
                    self.assertAlmostEqual(zona[2] - zona[0], ancho, delta=2)
                    self.assertAlmostEqual(zona[3] - zona[1], alto, delta=2)
                    if caras == 1 and archivo == "caras.pdf":
                        self.assertAlmostEqual((zona[0] + zona[2]) / 2, impreso[0].width / 2, delta=2)
    
    def test_hoja_chica(self):
        impresora = printing.preparar_impresora(*medida_libro("A6"))
        impresora.setPageSize(QPageSize(QPageSize.PageSizeId.A6))
        self.assertFalse(printing.entra(impresora, *medida_libro("A5")))


class TestColoresYLetras(unittest.TestCase):
    def pares(self, plantilla):
        """(color del texto, color que tiene detrás) de cada texto de una plantilla"""
        for cara in ("tapa", "contratapa", "lomo"):
            fondos = []
            for e in cover_templates.PLANTILLAS[plantilla][cara]:
                if e["tipo"] == "rectangulo":
                    fondos.append((e["caja"], e["color"]))
                elif e["tipo"] in ("texto", "columna"):
                    x, y = e["caja"][0] + e["caja"][2] / 2, e["caja"][1] + e["caja"][3] / 2
                    detras = "fondo"
                    for (izquierda, arriba, ancho, alto), color in fondos:
                        if izquierda <= x <= izquierda + ancho and arriba <= y <= arriba + alto:
                            detras = color
                    for texto in e.get("textos", [e]):
                        yield texto.get("color", "texto"), detras, f"{plantilla}, {cara}: {texto}"
    
    def test_todo_se_lee_con_cualquier_paleta(self):
        for plantilla, datos in cover_templates.PLANTILLAS.items():
            for texto, detras, donde in self.pares(plantilla):
                for nombre, paleta in {"propia": datos["colores"], **PALETAS}.items():
                    contraste = cover_templates.contraste(paleta["color_" + texto], paleta["color_" + detras])
                    self.assertGreaterEqual(contraste, cover_templates.CONTRASTE_MINIMO, f"{nombre} en {donde}")
    
    def test_sobre_una_foto_tambien(self):
        """Los textos que caen sobre la imagen llevan respaldo; con cualquier foto se distinguen"""
        carpeta = carpeta_temporal(self)
        datos = {"plantilla": "imagen", "coleccion": "MMMMMMMM", "editorial": "MMMMMMMM"}
        for color in ("black", "white"):
            foto = os.path.join(carpeta, color + ".png")
            Image.new("RGB", (210, 297), color).save(foto)
            for paleta in PALETAS.values():
                cara = cover_templates.generar_cara({**datos, **paleta, "imagen": foto}, "tapa")
                for x, y in ((17, 18), (17, 280)):  # Justo a la izquierda de cada texto
                    punto = cara.getpixel((round(x * cover_templates.PX_POR_MM), round(y * cover_templates.PX_POR_MM)))
                    self.assertGreaterEqual(cover_templates.contraste(QColor(*punto), paleta["color_texto"]), 4.4)
    
    def test_colores_tomados_de_la_imagen(self):
        carpeta = carpeta_temporal(self)
        for claro in (30, 225):
            for tono in range(0, 360, 40):
                imagen = Image.new("RGB", (60, 60), (claro,) * 3)
                imagen.paste(QColor.fromHsl(tono, 255, 128).name(), (0, 0, 20, 60))
                ruta = os.path.join(carpeta, f"{claro}-{tono}.png")
                imagen.save(ruta)
                colores = cover_templates.colores_de_imagen(ruta)
                for clave in ("color_texto", "color_acento"):
                    self.assertGreaterEqual(cover_templates.contraste(colores[clave], colores["color_fondo"]), 4.4, (claro, tono))
    
    def test_letras_del_diseno(self):
        from ui.dialogs import BlankInsertionDialog
        letras = lambda d: [d.datos[clave] for clave in cover_templates.LETRAS]
        elegir = lambda d, plantilla: d.combo_plantilla.setCurrentIndex(d.combo_plantilla.findData(plantilla))
        d = BlankInsertionDialog({"libro": {"plantilla": "clasica"}})
        elegir(d, "cartel")
        self.assertEqual(letras(d), ["Impact", "Arial"])
        self.assertFalse(d.btn_letras.isEnabled())
        # Las que eligió el usuario no se cambian solas, y puede volver
        d.poner_letras({"fuente_titulo": "Verdana"})
        elegir(d, "etiqueta")
        self.assertEqual(letras(d), ["Verdana", "Arial"])
        d.btn_letras.click()
        self.assertEqual(letras(d), ["Arial", "Arial"])
        # Un libro guardado conserva las suyas; antes empezaban todos con Georgia
        guardado = {"plantilla": "cartel", "fuente_titulo": "Georgia", "fuente_texto": "Georgia"}
        d = BlankInsertionDialog({"libro": guardado})
        self.assertEqual(letras(d), ["Georgia", "Georgia"])
        elegir(d, "revista")
        self.assertEqual(letras(d), ["Cambria", "Calibri"])
    
    def test_avisa_lo_que_el_diseno_no_muestra(self):
        from ui.dialogs import BlankInsertionDialog
        completas = [p for p in cover_templates.PLANTILLAS if all(cover_templates.lugares_posibles(p).values())]
        self.assertEqual(completas, ["clasica", "imagen", "miniaturas", "revista"])
        libro = {"plantilla": "etiqueta", "titulo": "Uno", "precio": "$ 1"}
        self.assertEqual(cover_templates.datos_sin_lugar(libro), ["precio"])
        d = BlankInsertionDialog({"libro": libro, "tapa": {"origen": "plantilla", "plantilla": libro}})
        self.assertIn("no muestra: Precio", d.label_aviso.text())
        d.combo_plantilla.setCurrentIndex(d.combo_plantilla.findData("revista"))
        self.assertNotIn("no muestra", d.label_aviso.text())


if __name__ == "__main__":
    unittest.main()
