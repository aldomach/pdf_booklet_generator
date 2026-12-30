"""Buscar los datos del libro en internet, con respuestas de ejemplo: no se conecta"""
import io
import os
import ssl
import time
import unittest
import urllib.error
from unittest import mock

from PIL import Image

from tests.ayudas import app, carpeta_temporal, esperar
from core import book_search
from ui.background import Trabajos
from ui.dialogs import book_search_dialog
from ui.dialogs.book_search_dialog import NO_CAMBIAR, PLANTILLA, BookSearchDialog

OBRA = {
    "key": "/works/OL1W", "title": "La obra", "authors": [{"author": {"key": "/authors/OL1A"}}],
    "covers": [12, -1, 11], "excerpts": [{"excerpt": "Había una vez."}],
    "description": {"value": "Una *gran* novela de [Pérez](http://x).\r\n\r\nSegundo.\r\n\r\n----------\r\nAlso in: otra"}
}
EDICIONES = [
    {"title": "The work", "publish_date": "May 2020", "languages": [{"key": "/languages/eng"}],
        "covers": [13], "contributions": ["Breccia, Alberto, 1919-", "Luis Sainz (Editor)"]},
    {
        "title": "La obra.", "subtitle": "Memorias", "publishers": ["Sello S.A."], "publish_date": "3 mar 1998",
        "publish_places": ["[Madrid]"], "languages": [{"key": "/languages/spa"}], "isbn_10": ["8437624746"],
        "edition_name": "2a ed.", "covers": [11], "contributors": [{"role": "Traductor", "name": "Ana"}, {"name": "Luis"}]
    }
]
RESPUESTAS = {
    "/search.json": {"docs": [
        {"key": "/works/OL1W", "title": "La obra", "author_name": ["Juan Pérez"], "first_publish_year": 1990, "edition_count": 2},
        {"key": "/works/OL2W", "title": "Otra"}
    ]},
    "/works/OL1W.json": {"type": {"key": "/type/redirect"}, "location": "/works/OL3W"},
    "/works/OL3W.json": {**OBRA, "key": "/works/OL3W"},
    "/works/OL3W/editions.json": {"entries": EDICIONES},
    "/authors/OL1A.json": {"name": "Juan Pérez", "photos": [21], "remote_ids": {"wikidata": "Q5"}, "bio": "Nació en 1950.\n([Source][1])\n\n[1]: http://x"},
    "/isbn/9788437624747.json": {**EDICIONES[1], "works": [{"key": "/works/OL3W"}]}
}
FOTO_WIKIPEDIA = "https://thumb.wikimedia.org/juan.jpg"
WIKIPEDIA = {
    book_search.WIKIDATA: {"entities": {"Q5": {"sitelinks": {"eswiki": {"title": "Juan Pérez"}}}}},
    book_search.WIKIPEDIA: {"query": {"pages": [{
        "extract": "Juan Pérez\u200b fue un escritor.[1]\nOtro párrafo.", "thumbnail": {"source": FOTO_WIKIPEDIA}
    }]}}
}


def jpg(ancho=300, alto=450, color="red"):
    archivo = io.BytesIO()
    Image.new("RGB", (ancho, alto), color).save(archivo, "JPEG")
    return archivo.getvalue()


def grande(numero, tipo="b"):
    return f"{book_search.IMAGENES}/{tipo}/id/{numero}.jpg?default=false"


class TestBusqueda(unittest.TestCase):
    def setUp(self):
        self.pedidos, self.descargas, self.wikipedia = [], [], {}
        self.imagenes = {}  # Las que no estén acá "no existen"
        
        def descargar(direccion):
            self.descargas.append(direccion)
            contenido = self.imagenes.get(direccion)
            if isinstance(contenido, Exception):
                raise contenido
            return contenido
        
        self.carpeta = os.path.join(carpeta_temporal(self), "Imágenes")
        for lugar, nombre, nuevo in (
            (book_search, "_descargar", descargar), (book_search_dialog, "carpeta_imagenes", lambda: self.carpeta)
        ):
            reemplazo = mock.patch.object(lugar, nombre, nuevo)
            reemplazo.start()
            self.addCleanup(reemplazo.stop)
        
        self.busquedas = {}  # Resultados según el texto; si no está, los de RESPUESTAS
        
        def pedir(ruta, sitio=book_search.SITIO, **parametros):
            self.pedidos.append(ruta)
            if parametros.get("q") in self.busquedas:
                return {"docs": self.busquedas[parametros["q"]]}
            if sitio in self.wikipedia:
                return self.wikipedia[sitio]
            respuesta = RESPUESTAS.get(ruta, {})
            if isinstance(respuesta, Exception):
                raise respuesta
            return respuesta
        
        reemplazo = mock.patch.object(book_search, "_pedir", pedir)
        reemplazo.start()
        self.addCleanup(reemplazo.stop)
        self.trabajos = Trabajos()
        self.addCleanup(self.trabajos.cerrar)
    
    def test_datos_por_isbn(self):
        libro, = book_search.buscar_libros("84-376-2474-6")
        traido = book_search.traer_libro(libro)
        self.assertEqual(book_search.datos_de_edicion(traido, traido["ediciones"][0]), {
            "titulo": "La obra", "subtitulo": "Memorias", "autor": "Juan Pérez", "colaboradores": "Traductor: Ana; Luis",
            "editorial": "Sello S.A.", "edicion": "2a ed.", "lugar_fecha": "Madrid, 1998", "isbn": "9788437624747",
            "texto_contratapa": "Una gran novela de Pérez.\n\nSegundo.", "biografia": "Nació en 1950.",
            "frase": "Había una vez."
        })
    
    def abierto(self, actuales=None, **opciones):
        """Ventana con la primera obra ya elegida"""
        campos = {"titulo": "Título", "autor": "Autor", "frase": "Frase"}
        dialogo = BookSearchDialog(self.trabajos, campos, actuales or {}, **opciones)
        dialogo.texto.setText("la obra")
        dialogo.buscar()
        esperar(dialogo)
        dialogo.lista.setCurrentRow(0)
        esperar(dialogo)
        return dialogo
    
    def test_mal_escrito(self):
        """Usa la ortografía corregida y, si no alcanza, libros con palabras parecidas"""
        otros = [{"key": f"/works/OL{n}W", "title": t} for n, t in ((7, "Cosas"), (8, "El principio"), (9, "El Principito"))]
        self.busquedas = {"el prinsipito": [], "el principito": otros[2:], "prinsipito OR principito": otros}
        self.wikipedia = {book_search.WIKIPEDIA: {"query": {"searchinfo": {"suggestion": "el principito"}}}}
        libros = book_search.buscar_libros("¡el prinsipito!")
        self.assertEqual([libro["titulo"] for libro in libros], ["El Principito", "El principio", "Cosas"])
        self.assertTrue(all(libro["parecido"] for libro in libros))
        # Sin corrección también encuentra, y no repite los que coinciden
        self.wikipedia = {book_search.WIKIPEDIA: {}}
        self.busquedas = {"el principito": otros[2:], "principito": [], "principito~2": otros}
        libros = book_search.buscar_libros("el principito")
        self.assertEqual([(libro["titulo"], libro["parecido"]) for libro in libros], [
            ("El Principito", False), ("El principio", True), ("Cosas", True)
        ])
        self.assertEqual(book_search.buscar_libros("¿?"), [])
    
    def test_parecidos_en_la_ventana(self):
        self.busquedas = {"rayela": []}
        dialogo = BookSearchDialog(self.trabajos, {}, {"titulo": "rayela"})
        dialogo.buscar()
        esperar(dialogo)
        self.assertGreater(dialogo.lista.count(), 0)
        self.assertIn("más parecidos", dialogo.estado.text())
    
    def test_volver_a_la_ultima_busqueda(self):
        """Al abrir de nuevo sigue el mismo libro y edición, y se ve qué falta cargar"""
        recuerdo = {}
        dialogo = self.abierto(recuerdo=recuerdo)
        dialogo.combo_edicion.setCurrentIndex(1)
        dialogo.casillas["autor"].setChecked(False)
        dialogo.combos["foto_autor"].setCurrentIndex(0)
        dialogo.accept()
        self.assertEqual(dialogo.result, {"titulo": "The work"})
        self.pedidos.clear()
        campos = {"titulo": "Título", "autor": "Autor", "frase": "Frase"}
        otro = BookSearchDialog(self.trabajos, campos, dict(dialogo.result), recuerdo=recuerdo)
        esperar(otro)
        self.assertEqual(self.pedidos, [])  # No vuelve a consultar
        self.assertEqual(otro.texto.text(), "la obra")
        self.assertEqual((otro.lista.count(), otro.lista.currentRow(), otro.combo_edicion.currentIndex()), (2, 0, 1))
        self.assertEqual(otro.datos["titulo"], "The work")
        self.assertFalse(otro.casillas["titulo"].isChecked())
        self.assertTrue(otro.casillas["autor"].isChecked())
        self.assertFalse(otro.check_nuevo.isChecked())
        
        # Cerrar sin usar nada también la conserva; una búsqueda sin resultados no la borra
        with mock.patch.dict(RESPUESTAS, {"/search.json": {}}):
            otro.buscar()
            esperar(otro)
        otro.reject()
        self.assertEqual(BookSearchDialog(self.trabajos, campos, {}, recuerdo=recuerdo).lista.currentRow(), 0)
    
    def test_recordar_sin_haber_elegido(self):
        recuerdo = {}
        dialogo = BookSearchDialog(self.trabajos, {}, {"titulo": "x"}, recuerdo=recuerdo)
        dialogo.buscar()
        esperar(dialogo)
        dialogo.reject()
        otro = BookSearchDialog(self.trabajos, {}, {}, recuerdo=recuerdo)
        self.assertEqual((otro.lista.count(), otro.lista.currentRow()), (2, -1))
        self.assertFalse(otro.btn_usar.isEnabled())
        otro.lista.setCurrentRow(0)
        esperar(otro)
        self.assertGreater(otro.combo_edicion.count(), 0)
    
    def test_la_foto_llega_antes_que_las_tapas(self):
        """Se puede aceptar con la foto y los textos sin esperar las tapas, y no se descarga dos veces"""
        chica = lambda n, tipo="b": grande(n, tipo).replace(".jpg", "-M.jpg")
        self.wikipedia = WIKIPEDIA
        self.imagenes = {FOTO_WIKIPEDIA: jpg(), chica(21, "a"): jpg(9, 9), chica(11): jpg(9, 9)}
        dialogo = self.abierto()
        fotos = [self.descargas.index(d) for d in (FOTO_WIKIPEDIA, chica(21, "a"))]
        tapas = [self.descargas.index(chica(n)) for n in (11, 12, 13)]
        self.assertLess(max(fotos), min(tapas))
        dialogo.accept()
        esperar(dialogo)
        self.assertEqual(self.descargas.count(FOTO_WIKIPEDIA), 1)
        self.assertTrue(os.path.exists(dialogo.result["foto_autor"]))
    
    def test_aceptar_sin_esperar_las_tapas(self):
        """Lo que falta de las tapas se abandona"""
        import threading
        seguir = threading.Event()
        self.wikipedia, self.imagenes = WIKIPEDIA, {FOTO_WIKIPEDIA: jpg()}
        descargar = book_search._descargar
        with mock.patch.object(
            book_search, "_descargar", lambda d: seguir.wait(10) and None if "/b/" in d else descargar(d)
        ):
            dialogo = BookSearchDialog(self.trabajos, {"titulo": "Título"}, {"titulo": ""})
            dialogo.texto.setText("la obra")
            dialogo.buscar()
            esperar(dialogo)
            dialogo.lista.setCurrentRow(0)
            inicio = time.time()
            while FOTO_WIKIPEDIA not in dialogo.miniaturas and time.time() - inicio < 10:
                app.processEvents()
            self.assertTrue(dialogo.btn_usar.isEnabled())
            dialogo.accept()
            while not dialogo.result and time.time() - inicio < 10:
                app.processEvents()
            self.assertIn("foto_autor", dialogo.result)  # Con las tapas todavía en camino
            self.assertFalse(seguir.is_set())
            seguir.set()
            esperar(dialogo)
    
    def test_muestra_el_progreso(self):
        dialogo = BookSearchDialog(self.trabajos, {}, {"titulo": "x"})
        self.assertTrue(dialogo.progreso.isHidden())
        dialogo.buscar()
        self.assertFalse(dialogo.progreso.isHidden())
        self.assertEqual(dialogo.texto_progreso.text(), "Buscando...")
        esperar(dialogo)
        self.assertTrue(dialogo.progreso.isHidden())
        dialogo.lista.setCurrentRow(0)
        self.assertEqual(dialogo.texto_progreso.text(), "Trayendo los datos...")
        esperar(dialogo)
        self.assertTrue(dialogo.progreso.isHidden())
        with mock.patch.dict(RESPUESTAS, {"/search.json": book_search.SinConexion("x")}):
            dialogo.buscar()
            esperar(dialogo)
        self.assertTrue(dialogo.progreso.isHidden())
    
    def test_marcar_todo(self):
        dialogo = self.abierto({"titulo": "Mío"})
        marcar, desmarcar = dialogo.botones_marcar
        marcar.click()
        self.assertTrue(all(c.isChecked() for c in dialogo.casillas.values()))
        self.assertIn("frase", dialogo.casillas)
        desmarcar.click()
        self.assertFalse(any(c.isChecked() for c in dialogo.casillas.values()))
    
    def test_otro_libro(self):
        self.assertTrue(BookSearchDialog(self.trabajos, {}, {"titulo": " "}).check_nuevo.isHidden())
        dialogo = self.abierto({"titulo": "Mío", "foto_autor": "vieja.jpg"}, caras_propias={
            "tapa": "archivo", "contratapa": "desactivada"
        })
        self.assertEqual(dialogo.combos["foto_autor"].currentData(), NO_CAMBIAR)
        self.assertEqual(dialogo.combos["tapa"].currentData(), NO_CAMBIAR)
        dialogo.check_nuevo.setChecked(True)
        self.assertTrue(all(c.isChecked() for c in dialogo.casillas.values()))
        self.assertEqual(dialogo.combos["foto_autor"].currentData(), grande(21, "a"))
        self.assertEqual(dialogo.combos["tapa"].currentData(), PLANTILLA)
        self.assertEqual(dialogo.combos["contratapa"].currentData(), NO_CAMBIAR)
        dialogo.check_nuevo.setChecked(False)
        self.assertFalse(dialogo.casillas["titulo"].isChecked())
        self.assertFalse(dialogo.libro_nuevo)
    
    def test_wikipedia(self):
        self.wikipedia = WIKIPEDIA
        libro = book_search.traer_libro(book_search.buscar_libros("obra")[0])
        self.assertEqual(book_search.datos_de_edicion(libro, {})["biografia"], "Juan Pérez fue un escritor.")
        tapas, fotos = book_search.imagenes_de(libro, EDICIONES[1])
        self.assertEqual([t["grande"] for t in tapas], [grande(11), grande(12), grande(13)])  # Primero la propia
        self.assertEqual([f["grande"] for f in fotos], [FOTO_WIKIPEDIA, grande(21, "a")])
        # Una dirección de otro sitio no se usa, y si falla queda lo del catálogo
        paginas = {"query": {"pages": [{"extract": "x", "thumbnail": {"source": "https://wikimedia.org.malo.com/a.jpg"}}]}}
        self.wikipedia = {**WIKIPEDIA, book_search.WIKIPEDIA: paginas}
        self.assertIsNone(book_search.traer_libro(book_search.buscar_libros("obra")[0])["wikipedia"]["foto"])
        self.wikipedia = {}
        with mock.patch.dict(RESPUESTAS, {"/w/api.php": book_search.SinConexion("x")}):
            libro = book_search.traer_libro(book_search.buscar_libros("obra")[0])
        self.assertEqual(book_search.datos_de_edicion(libro, {})["biografia"], "Nació en 1950.")
    
    def test_resumen_y_colaboradores(self):
        largo = "Una oración. " * 100
        self.assertLessEqual(len(book_search._resumen(largo)), book_search.LARGO_BIOGRAFIA)
        self.assertTrue(book_search._resumen(largo).endswith("oración."))
        libro = {"obra": {}, "autores": [], "ediciones": [], "wikipedia": {}}
        self.assertEqual(
            book_search.datos_de_edicion(libro, EDICIONES[0])["colaboradores"], "Alberto Breccia; Luis Sainz (Editor)"
        )
    
    def test_plantilla_o_como_estaba(self):
        dialogo = self.abierto(caras_propias={"contratapa": "archivo"})
        self.assertEqual(dialogo.combos["tapa"].currentData(), PLANTILLA)
        self.assertEqual(dialogo.combos["contratapa"].currentData(), NO_CAMBIAR)
        self.assertFalse(dialogo.casillas["frase"].isChecked())
        dialogo.combos["foto_autor"].setCurrentIndex(0)
        dialogo.accept()
        self.assertEqual(dialogo.caras, {"tapa": PLANTILLA})
        self.assertEqual(dialogo.result, {"titulo": "La obra", "autor": "Juan Pérez"})
        self.assertFalse(os.path.exists(self.carpeta))
    
    def test_imagenes_elegidas(self):
        self.imagenes = {grande(11): jpg(), grande(21, "a"): jpg(color="blue"), grande(11).replace(".jpg", "-M.jpg"): jpg(20, 30)}
        dialogo = self.abierto()
        tapa = dialogo.combos["tapa"]
        tapa.setCurrentIndex(tapa.findData(grande(11)))
        self.assertFalse(tapa.itemIcon(tapa.currentIndex()).isNull())
        dialogo.combo_edicion.setCurrentIndex(1)
        self.assertEqual(tapa.currentData(), grande(11))  # Cambiar de edición conserva lo elegido
        dialogo.combo_edicion.setCurrentIndex(0)
        dialogo.accept()
        esperar(dialogo)
        self.assertEqual(dialogo.caras["contratapa"], PLANTILLA)
        self.assertEqual(os.path.basename(dialogo.caras["tapa"]), "La obra - tapa.jpg")
        self.assertEqual(os.path.basename(dialogo.result["foto_autor"]), "La obra - autor.jpg")
        with open(dialogo.caras["tapa"], "rb") as archivo:
            self.assertEqual(archivo.read(), jpg())
    
    def test_imagen_que_no_llega(self):
        self.imagenes = {grande(11): jpg(), grande(21, "a"): b"<html>"}
        dialogo = self.abierto()
        dialogo.combos["tapa"].setCurrentIndex(dialogo.combos["tapa"].findData(grande(11)))
        for contenido in (b"<html>", jpg()[:400], None, book_search.SinConexion("Sin internet")):
            self.imagenes[grande(21, "a")] = contenido
            dialogo.accept()
            self.assertFalse(dialogo.btn_usar.isEnabled())
            esperar(dialogo)
            self.assertIn("⚠", dialogo.estado.text())
            self.assertTrue(dialogo.btn_usar.isEnabled())
            self.assertEqual(dialogo.result, {})
        self.assertFalse(os.path.exists(self.carpeta))  # No deja una sola de las dos
    
    def test_guardar_sin_pisar(self):
        rutas = []
        for color in ("red", "blue", "red"):
            self.imagenes["x"] = jpg(color=color)
            rutas += book_search.guardar_imagenes({"x": 'A: ¿"qué"? / b...'}, self.carpeta).values()
        self.assertEqual([os.path.basename(ruta) for ruta in rutas], ["A ¿ qué b.jpg", "A ¿ qué b (2).jpg", "A ¿ qué b.jpg"])
    
    def test_ventana(self):
        campos = {"titulo": "Título", "autor": "Autor", "editorial": "Editorial", "isbn": "ISBN"}
        dialogo = BookSearchDialog(self.trabajos, campos, {"titulo": "Mi título"})
        self.assertFalse(dialogo.btn_usar.isEnabled())
        dialogo.buscar()
        esperar(dialogo)
        self.assertEqual(dialogo.lista.count(), 2)
        self.assertIn("2 ediciones", dialogo.lista.item(0).text())
        dialogo.lista.setCurrentRow(0)
        esperar(dialogo)
        self.assertIn("español", dialogo.combo_edicion.itemText(0))  # Primero las que están en español
        # Lo que ya estaba cargado no se reemplaza si no se marca
        self.assertFalse(dialogo.casillas["titulo"].isChecked())
        dialogo.casillas["isbn"].setChecked(False)
        self.assertEqual(dialogo.combos["foto_autor"].currentData(), grande(21, "a"))  # Se propone sola
        dialogo.combos["foto_autor"].setCurrentIndex(0)
        dialogo.accept()
        self.assertEqual(dialogo.result, {"autor": "Juan Pérez", "editorial": "Sello S.A."})
    
    def test_otra_edicion(self):
        dialogo = BookSearchDialog(self.trabajos, {"titulo": "Título"}, {"titulo": "x"})
        dialogo.buscar()
        esperar(dialogo)
        dialogo.lista.setCurrentRow(0)
        esperar(dialogo)
        dialogo.combo_edicion.setCurrentIndex(1)
        self.assertEqual(dialogo.datos["titulo"], "The work")
        dialogo.lista.setCurrentRow(1)  # Una obra sin ficha ni ediciones no rompe nada
        esperar(dialogo)
        self.assertEqual(dialogo.casillas, {})
    
    def test_sin_conexion_y_sin_resultados(self):
        dialogo = BookSearchDialog(self.trabajos, {}, {"titulo": "x"})
        with mock.patch.dict(RESPUESTAS, {"/search.json": book_search.SinConexion("Sin internet")}):
            dialogo.buscar()
            esperar(dialogo)
        self.assertIn("Sin internet", dialogo.estado.text())
        with mock.patch.dict(RESPUESTAS, {"/search.json": {}}):
            dialogo.buscar()
            esperar(dialogo)
        self.assertIn("No se encontró", dialogo.estado.text())
    
    def test_cerrar_mientras_busca(self):
        dialogo = BookSearchDialog(self.trabajos, {}, {"titulo": "x"})
        dialogo.buscar()
        dialogo.reject()
        esperar(dialogo)
        self.assertEqual(dialogo.lista.count(), 0)


class TestPedir(unittest.TestCase):
    def pedir(self, respuesta):
        with mock.patch.object(book_search.urllib.request, "urlopen", side_effect=[respuesta]) as abrir:
            try:
                return book_search._pedir("/search.json", q="ñandú & cía")
            finally:
                self.pedido = abrir.call_args[0][0]
    
    def test_certificado_vencido_en_windows(self):
        """Prueba con los certificados del sistema, pero nunca deja de comprobarlos"""
        vencido = urllib.error.URLError(ssl.SSLCertVerificationError("vencido"))
        with mock.patch.object(book_search.urllib.request, "urlopen", side_effect=[vencido, io.BytesIO(b"{}")]) as abrir:
            self.assertEqual(book_search._pedir("/x"), {})
        contexto = abrir.call_args_list[0][1]["context"]
        self.assertEqual((contexto.verify_mode, contexto.check_hostname), (ssl.CERT_REQUIRED, True))
        self.assertNotIn("context", abrir.call_args_list[1][1])
        with mock.patch.object(book_search.urllib.request, "urlopen", side_effect=[vencido, vencido]):
            with self.assertRaises(book_search.SinConexion):
                book_search._pedir("/x")
    
    def test_respuestas(self):
        self.assertEqual(self.pedir(io.BytesIO(b'{"a": 1}')), {"a": 1})
        self.assertEqual(self.pedido.full_url, "https://openlibrary.org/search.json?q=%C3%B1and%C3%BA+%26+c%C3%ADa")
        self.assertEqual(self.pedir(urllib.error.HTTPError("u", 404, "", {}, None)), {})
        for error in (urllib.error.HTTPError("u", 500, "", {}, None), urllib.error.URLError("x"), TimeoutError(), io.BytesIO(b"<html>")):
            with self.subTest(error=error), self.assertRaises(book_search.SinConexion):
                self.pedir(error)


if __name__ == "__main__":
    unittest.main()
