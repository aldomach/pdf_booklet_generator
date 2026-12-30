"""Buscar los datos del libro en internet, con respuestas de ejemplo: no se conecta"""
import io
import unittest
import urllib.error
from unittest import mock

from tests.ayudas import app, esperar
from core import book_search
from ui.background import Trabajos
from ui.dialogs.book_search_dialog import BookSearchDialog

OBRA = {
    "key": "/works/OL1W", "title": "La obra", "authors": [{"author": {"key": "/authors/OL1A"}}],
    "description": {"value": "Una *gran* novela de [Pérez](http://x).\r\n\r\nSegundo.\r\n\r\n----------\r\nAlso in: otra"}
}
EDICIONES = [
    {"title": "The work", "publish_date": "May 2020", "languages": [{"key": "/languages/eng"}]},
    {
        "title": "La obra.", "subtitle": "Memorias", "publishers": ["Sello S.A."], "publish_date": "3 mar 1998",
        "publish_places": ["[Madrid]"], "languages": [{"key": "/languages/spa"}], "isbn_10": ["8437624746"],
        "edition_name": "2a ed.", "contributors": [{"role": "Traductor", "name": "Ana"}, {"name": "Luis"}]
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
    "/authors/OL1A.json": {"name": "Juan Pérez", "bio": "Nació en 1950.\n([Source][1])\n\n[1]: http://x"},
    "/isbn/9788437624747.json": {**EDICIONES[1], "works": [{"key": "/works/OL3W"}]}
}


class TestBusqueda(unittest.TestCase):
    def setUp(self):
        self.pedidos = []
        
        def pedir(ruta, **_parametros):
            self.pedidos.append(ruta)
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
            "texto_contratapa": "Una gran novela de Pérez.\n\nSegundo.", "biografia": "Nació en 1950."
        })
    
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
    
    def test_respuestas(self):
        self.assertEqual(self.pedir(io.BytesIO(b'{"a": 1}')), {"a": 1})
        self.assertEqual(self.pedido.full_url, "https://openlibrary.org/search.json?q=%C3%B1and%C3%BA+%26+c%C3%ADa")
        self.assertEqual(self.pedir(urllib.error.HTTPError("u", 404, "", {}, None)), {})
        for error in (urllib.error.HTTPError("u", 500, "", {}, None), urllib.error.URLError("x"), TimeoutError(), io.BytesIO(b"<html>")):
            with self.subTest(error=error), self.assertRaises(book_search.SinConexion):
                self.pedir(error)


if __name__ == "__main__":
    unittest.main()
