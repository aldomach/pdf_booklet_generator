"""Ordenar páginas: armar el PDF del libro con páginas de varios"""
import os
import unittest
from unittest import mock

from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QDrag, QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog
from reportlab.pdfgen import canvas

from core.image_utils import abrir_pagina_pdf
from core.page_order import crear_pdf_ordenado
from tests.ayudas import app, carpeta_temporal, crear_pdf, esperar
from tests.test_ventana import PruebaVentana
from ui import messages
from ui.dialogs.page_order_dialog import BORRAR, CONSERVAR, LIBRO, PageOrderDialog
from ui.widgets.page_strip import FranjaPaginas


class TestCrear(unittest.TestCase):
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        self.uno = crear_pdf(self.carpeta, 4, "uno.pdf")
        self.dos = crear_pdf(self.carpeta, 2, "dos.pdf", (400, 300), rojo=True)
        self.destino = os.path.join(self.carpeta, "nuevo.pdf")
    
    def test_orden_giro_y_repetidas(self):
        antes = [open(ruta, "rb").read() for ruta in (self.uno, self.dos)]
        self.assertEqual(crear_pdf_ordenado(
            [(self.uno, 3, 0), (self.dos, 2, 0), (self.uno, 1, 90), (self.uno, 1, 0), (self.uno, 1, 270)], self.destino
        ), [])
        paginas = PdfReader(self.destino).pages
        self.assertEqual([p.extract_text().strip() for p in paginas], ["3", "2", "1", "1", "1"])  # Sigue siendo texto
        self.assertEqual([p.rotation % 360 for p in paginas], [0, 0, 90, 0, 270])
        self.assertEqual([abrir_pagina_pdf(self.destino, n, 36).size for n in (2, 3, 4)], [(200, 150), (421, 298), (298, 421)])
        self.assertEqual([open(ruta, "rb").read() for ruta in (self.uno, self.dos)], antes)
        self.assertEqual(sorted(os.listdir(self.carpeta)), ["dos.pdf", "nuevo.pdf", "uno.pdf"])
    
    def test_se_ve_igual_aunque_tenga_formulario(self):
        ruta = os.path.join(self.carpeta, "ficha.pdf")
        c = canvas.Canvas(ruta, (300, 200))
        c.acroForm.textfield(name="n", value="Escrito", x=50, y=80, width=200, height=40, fontSize=24)
        c.showPage()
        c.save()
        crear_pdf_ordenado([(self.uno, 1, 0), (ruta, 1, 0)], self.destino)
        self.assertEqual(abrir_pagina_pdf(self.destino, 2, 72).tobytes(), abrir_pagina_pdf(ruta, 1, 72).tobytes())
        self.assertLess(min(abrir_pagina_pdf(self.destino, 2, 72).convert("L").crop((55, 85, 240, 115)).tobytes()), 100)
    
    def test_protegido_y_si_falla(self):
        """El que no se deja copiar va como imagen; si algo falla no queda nada a medio hacer"""
        with mock.patch("core.page_order.pypdf.PdfReader.decrypt", lambda *_: 0):
            w = PdfWriter(clone_from=self.uno)
            w.encrypt("", "dueño", algorithm="RC4-128")
            protegido = os.path.join(self.carpeta, "protegido.pdf")
            w.write(protegido)
            self.assertEqual(crear_pdf_ordenado([(protegido, 2, 0), (self.uno, 1, 0)], self.destino), ["protegido.pdf"])
        medidas = [[round(float(v)) for v in p.mediabox[2:]] for p in PdfReader(self.destino).pages]
        self.assertEqual(medidas, [[595, 842]] * 2)
        antes = open(self.destino, "rb").read()
        
        def cancelar(hecho, total):
            if hecho:
                raise RuntimeError
        with self.assertRaises(RuntimeError):
            crear_pdf_ordenado([(self.uno, 1, 0)] * 3, self.destino, cancelar)
        self.assertEqual(open(self.destino, "rb").read(), antes)
        self.assertFalse(any(n.endswith(".parcial") for n in os.listdir(self.carpeta)))


class TestVentanaOrdenar(PruebaVentana):
    def dialogo(self, archivo=None, **opciones):
        d = PageOrderDialog(self.ventana.trabajos, self.pdf if archivo is None else archivo, parent=self.ventana, **opciones)
        self.addCleanup(d.miniaturas.cerrar)
        return d
    
    def libro(self, d):
        """Páginas del libro: (nombre del archivo, número, giro), o solo el número si es el PDF base"""
        return [n if a == 0 and not giro else (os.path.basename(d.archivos[a]), n, giro) for a, n, giro in d.estado[LIBRO]]
    
    def elegir(self, franja, *filas):
        franja.clearSelection()
        for fila in filas:
            franja.item(fila).setSelected(True)
    
    def test_mover_copiar_girar_quitar_y_deshacer(self):
        otro = crear_pdf(self.carpeta, 3, "otro.pdf")
        d = self.dialogo()
        libro = d.grupos[LIBRO].franja
        self.assertEqual(self.libro(d), [1, 2, 3, 4, 5, 6])
        d.soltar(LIBRO, libro, [0, 3], 5)  # Dos separadas, hacia adelante: quedan juntas y elegidas
        self.assertEqual(self.libro(d), [2, 3, 5, 1, 4, 6])
        self.assertEqual(libro.elegidas(), [3, 4])
        d.soltar(LIBRO, libro, [3, 4], 0)
        self.assertEqual(self.libro(d), [1, 4, 2, 3, 5, 6])
        d.soltar(LIBRO, libro, [0], 1)  # En el mismo lugar no es un cambio
        self.assertEqual(len(d.hechos), 2)
        
        d.agregar_archivos([otro])
        abajo = d.grupos[1].franja
        d.soltar(LIBRO, abajo, [2], 1)
        self.assertEqual(self.libro(d), [1, ("otro.pdf", 3, 0), 4, 2, 3, 5, 6])
        self.assertEqual(abajo.count(), 3)  # Se copia: el de abajo queda entero
        self.elegir(libro, 1)
        d.grupos[LIBRO].botones["girar"].click()
        self.assertEqual(self.libro(d)[1], ("otro.pdf", 3, 90))
        self.elegir(libro, 0, 2, 3)
        QTest.keyClick(libro, Qt.Key.Key_Delete)
        self.assertEqual(self.libro(d), [("otro.pdf", 3, 90), 3, 5, 6])
        d.btn_deshacer.click()
        d.btn_deshacer.click()
        self.assertEqual(self.libro(d), [1, ("otro.pdf", 3, 0), 4, 2, 3, 5, 6])
        d.btn_rehacer.click()
        self.assertEqual(self.libro(d)[1], ("otro.pdf", 3, 90))
        
        # Sin elegir nada agrega todo, después de la elegida en el libro; al cerrar el de abajo, lo copiado queda
        abajo.clearSelection()
        self.elegir(libro, 0)
        d.grupos[1].botones["agregar"].click()
        self.assertEqual(self.libro(d)[1:4], [("otro.pdf", n, 0) for n in (1, 2, 3)])
        d.grupos[1].botones["cerrar"].click()
        self.assertEqual((d.grupos[1].isHidden(), len(self.libro(d))), (True, 10))
        d.btn_deshacer.click()
        self.assertFalse(d.grupos[1].isHidden())
    
    def test_arrastrar(self):
        d = self.dialogo()
        d.agregar_archivos([crear_pdf(self.carpeta, 3, "otro.pdf")])
        d.show()
        app.processEvents()
        libro, abajo = d.grupos[LIBRO].franja, d.grupos[1].franja
        
        def arrastrar(desde, fila, hasta, lugar, a_la_derecha=False):
            """Como con el mouse, sin el sistema: acá no hay con qué arrastrar de verdad"""
            destino = hasta.visualItemRect(hasta.item(lugar))
            punto = QPoint(destino.right() - 8 if a_la_derecha else destino.left() + 8, destino.center().y())
            self.elegir(desde, fila)
            
            def soltar(arrastre, _acciones):
                datos = arrastre.mimeData()
                resto = datos, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
                for evento in (
                    QDragEnterEvent(punto, Qt.DropAction.CopyAction, *resto), QDragMoveEvent(punto, Qt.DropAction.CopyAction, *resto)
                ):
                    app.sendEvent(hasta.viewport(), evento)
                    self.assertTrue(evento.isAccepted())
                self.marca = hasta.marca
                hasta.viewport().grab()
                app.sendEvent(hasta.viewport(), QDropEvent(QPointF(punto), Qt.DropAction.CopyAction, *resto))
            with mock.patch.object(QDrag, "exec", soltar), \
                    mock.patch.object(FranjaPaginas, "_origen", staticmethod(lambda _: desde)):
                desde.startDrag(Qt.DropAction.MoveAction)
        
        arrastrar(libro, 0, libro, 3)
        self.assertEqual((self.marca, self.libro(d)), (3, [2, 3, 1, 4, 5, 6]))
        arrastrar(abajo, 1, libro, 5, a_la_derecha=True)
        self.assertEqual((self.marca, self.libro(d)), (6, [2, 3, 1, 4, 5, 6, ("otro.pdf", 2, 0)]))
        self.assertIsNone(libro.marca)
    
    def test_lugar_donde_cae(self):
        d = self.dialogo()
        d.resize(700, 700)  # Entran cinco o menos por renglón
        d.show()
        app.processEvents()
        libro = d.grupos[LIBRO].franja
        rects = [libro.visualItemRect(libro.item(i)) for i in range(6)]
        ultima = max(i for i in range(6) if rects[i].top() == rects[0].top())
        self.assertLess(ultima, 5)
        self.assertEqual(libro.lugar_en(rects[ultima].topRight() + QPoint(2, 20)), ultima + 1)  # Al final del renglón
        self.assertEqual(libro.lugar_en(rects[5].center() + QPoint(200, 0)), 6)
        self.assertEqual(libro.lugar_en(rects[5].bottomLeft() + QPoint(5, 30)), 6)  # Debajo de todo
        d.cambiar({LIBRO: ()})
        self.assertEqual(libro.lugar_en(QPoint(50, 50)), 0)
        self.assertFalse(d.btn_crear.isEnabled())
    
    def usar(self, preparar, destino, respuesta=None):
        """Abre la ventana desde la principal, hace algo y la acepta"""
        def exec(d):
            preparar(d)
            d.crear()
            esperar(self.ventana, lambda: d.result() or d.ruta is None)
            return d.result()
        preguntas = []
        with mock.patch.object(PageOrderDialog, "exec", exec), self.elegir_para_guardar(destino), \
                mock.patch.object(messages, "preguntar", lambda *a: preguntas.append(a[2]) or respuesta):
            self.ventana.pdf_section.btn_ordenar.click()
        return preguntas
    
    def test_el_resultado_queda_abierto(self):
        v, otro, nuevo = self.ventana, crear_pdf(self.carpeta, 2, "otro.pdf"), self.ruta("nuevo.pdf")
        v.pdf_section.abrir(self.pdf)
        antes = open(self.pdf, "rb").read()
        
        def preparar(d):
            d.agregar_archivos([otro])
            d.soltar(LIBRO, d.grupos[1].franja, [1], 0)
        self.assertEqual(self.usar(preparar, nuevo), [])
        self.assertEqual((v.file_path, v.total_paginas_original), (nuevo, 7))
        self.assertEqual([p.extract_text().strip() for p in PdfReader(nuevo).pages], ["2", "1", "2", "3", "4", "5", "6"])
        self.assertEqual(open(self.pdf, "rb").read(), antes)
        v.procesar_pdf()
        esperar(v)
        self.assertTrue(os.path.exists(self.ruta("nuevo_booklet.pdf")))
        
        # No se puede pisar ninguno de los que se usan
        self.usar(lambda d: d.soltar(LIBRO, d.grupos[LIBRO].franja, [0], 3), nuevo)
        self.assertIn("Elegí otro nombre", self.avisos[-1][2])
        self.assertEqual(v.total_paginas_original, 7)
    
    def test_avisa_lo_que_va_por_numero(self):
        v = self.ventana
        invertir = lambda d: d.soltar(LIBRO, d.grupos[LIBRO].franja, [0], 6)
        for respuesta, quedan in ((None, True), (CONSERVAR, True), (BORRAR, False)):
            v.pdf_section.abrir(self.pdf)
            v.on_exclusion_from_preview(2)
            v.page_numbering_config.ocultas = [3]
            aviso, = self.usar(invertir, self.ruta(f"{quedan}{respuesta}.pdf"), respuesta)
            self.assertIn("las páginas excluidas", aviso)
            self.assertIn("los números quitados", aviso)
            self.assertEqual(v.file_path == self.pdf, respuesta is None)
            self.assertEqual(list(v.excluidas()) == [2], quedan)
    
    def test_sin_pdf_abierto(self):
        """El primero que se agrega es la base; si no se cambia nada, se abre ese mismo sin crear otro"""
        rotos = self.ruta("roto.pdf")
        open(rotos, "w").close()
        with mock.patch.object(QFileDialog, "getOpenFileNames", lambda *a: ([rotos, self.pdf, self.pdf], "")):
            self.usar(lambda d: d.btn_sumar.click(), self.ruta("no.pdf"))
        self.assertIn("roto.pdf", self.avisos[-1][2])
        self.assertEqual(self.ventana.file_path, os.path.abspath(self.pdf))
        self.assertFalse(os.path.exists(self.ruta("no.pdf")))
    
    def test_cancelar_pregunta_solo_si_se_pierde_algo(self):
        preguntas = []
        with mock.patch.object(messages, "preguntar", lambda *a: preguntas.append(a[2])):
            d = self.dialogo()
            d.show()
            d.reject()
            self.assertEqual((preguntas, d.isVisible()), ([], False))
            d = self.dialogo()
            d.show()
            d.soltar(LIBRO, d.grupos[LIBRO].franja, [0], 3)
            d.reject()
        self.assertEqual((len(preguntas), d.isVisible()), (1, True))
        open(self.ruta("libro_ordenado.pdf"), "w").close()
        self.assertEqual(os.path.basename(d.nombre_sugerido()), "libro_ordenado_2.pdf")


if __name__ == "__main__":
    unittest.main()
