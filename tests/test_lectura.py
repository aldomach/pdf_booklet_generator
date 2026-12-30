"""Ir a una página y modo lectura"""
import math
import unittest

from tests.test_ventana import PruebaVentana
from tests.ayudas import app, crear_pdf, esperar
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from ui.viewers.reading_viewer import curvar_hoja


class TestIrAPagina(PruebaVentana):
    def setUp(self):
        super().setUp()
        self.ventana.pdf_section.abrir(crear_pdf(self.carpeta, 10, "diez.pdf"))  # Con el relleno, 12
        self.visor = self.ventana.preview_section.viewer
    
    def ir(self, texto):
        self.visor.campo_ir.setText(texto)
        self.visor.campo_ir.returnPressed.emit()
        return self.visor.info_label.text()
    
    def test_escribiendo_el_numero(self):
        for texto, esperado in (
            ("7", "Pág. 6-7 de 12"), ("6", "Pág. 6-7 de 12"), ("2", "Pág. 2-3 de 12"), ("1", "Pág. 1 de 12"),
            ("12", "Pág. 12 de 12"), ("11", "Pág. 10-11 de 12"), ("999", "Pág. 12 de 12"), ("0", "Pág. 1 de 12")
        ):
            with self.subTest(texto=texto):
                self.assertEqual(self.ir(texto), esperado)
        self.assertEqual(self.ir("hola"), "Pág. 1 de 12")
        self.assertEqual(self.visor.campo_ir.text(), "")
    
    def test_es_la_del_libro_y_no_la_del_pdf(self):
        self.ventana.on_exclusion_from_preview(1)
        self.ventana.on_exclusion_from_preview(2)
        self.ir("4")
        self.assertEqual(self.visor.pages[self.visor.current_left_page_num - 1].numero, 6)
    
    def test_sin_paginas(self):
        self.visor.load_pages([])
        self.assertFalse(self.visor.campo_ir.isEnabled())
        self.assertFalse(self.visor.btn_leer.isEnabled())
        self.ventana.abrir_lectura()
        self.assertIsNone(self.ventana.lectura)


class TestLectura(PruebaVentana):
    def setUp(self):
        super().setUp()
        self.ventana.pdf_section.abrir(crear_pdf(self.carpeta, 10, "diez.pdf"))
        self.principal = self.ventana.preview_section.viewer
        self.principal.ir_a_pagina(4)
        self.principal.btn_leer.click()
        self.lectura = self.ventana.lectura
        self.addCleanup(lambda: self.ventana.lectura and self.ventana.lectura.close())
        self.visor = self.lectura.visor
        esperar(self.ventana, lambda: self.visor._conseguir(self.visor.pages[3]) is not None)
    
    def donde(self):
        return self.visor.info_label.text()
    
    def esperar_hoja(self):
        esperar(self.ventana, lambda: self.visor.lienzo.anteriores is None)
    
    def test_empieza_y_termina_donde_se_estaba(self):
        self.assertEqual(self.donde(), "Pág. 4-5 de 12")
        self.visor.ir_a_pagina(9)
        self.lectura.close()
        self.assertIsNone(self.ventana.lectura)
        self.assertEqual(self.principal.info_label.text(), "Pág. 8-9 de 12")
        self.ventana.update_preview()  # Ya no le habla a la ventana cerrada
    
    def test_hojear(self):
        lienzo = self.visor.lienzo
        antes = lienzo.derecha
        QTest.keyClick(lienzo, Qt.Key.Key_Right)
        self.assertEqual(self.donde(), "Pág. 6-7 de 12")
        self.assertIs(lienzo.anteriores[1], antes)  # La hoja que se da vuelta es la que se veía
        self.assertTrue(lienzo.esta_animando())
        self.lectura.grab()  # A mitad de la vuelta
        self.esperar_hoja()
        QTest.keyClick(lienzo, Qt.Key.Key_PageUp)
        self.assertFalse(lienzo.adelante)
        self.assertEqual(self.donde(), "Pág. 4-5 de 12")
        for tecla, esperado in ((Qt.Key.Key_End, "Pág. 12 de 12"), (Qt.Key.Key_Home, "Pág. 1 de 12")):
            QTest.keyClick(lienzo, tecla)
            self.assertEqual(self.donde(), esperado)
            self.lectura.grab()
        # Antes de la tapa no hay nada, y no queda una vuelta pendiente
        self.esperar_hoja()
        QTest.keyClick(lienzo, Qt.Key.Key_Left)
        self.assertFalse(lienzo.va_a_animar)
        
        for x, esperado in ((0.9, "Pág. 2-3 de 12"), (0.9, "Pág. 4-5 de 12"), (0.1, "Pág. 2-3 de 12")):
            punto = QPointF(lienzo.width() * x, lienzo.height() / 2).toPoint()
            QTest.mouseClick(lienzo, Qt.MouseButton.LeftButton, pos=punto)
            self.assertEqual(self.donde(), esperado)
    
    def test_si_llega_la_pagina_en_medio_la_hoja_sigue(self):
        lienzo = self.visor.lienzo
        self.visor.go_next()
        lienzo.animacion.setCurrentTime(300)
        self.visor.update_display()
        self.assertGreaterEqual(lienzo.animacion.currentTime(), 300)
        self.assertIsNotNone(lienzo.anteriores)
    
    def test_editar_desde_la_lectura(self):
        self.visor.armar_menu_editar()
        accion = next(a for a in self.visor.menu_editar.actions() if a.text() == "Excluir la página 4 del PDF")
        accion.trigger()
        self.assertEqual(self.ventana.excluidas(), [4])
        for visor in (self.visor, self.principal):
            self.assertEqual(visor.pages[3].numero, 5)
        self.ventana.accion_deshacer.trigger()
        self.assertEqual(self.visor.pages[3].numero, 4)
        self.assertEqual(self.donde(), "Pág. 4-5 de 12")
    
    def test_calidad_y_pantalla_completa(self):
        combo = self.ventana.preview_section.combo_calidad
        self.ventana.preview_section.combo_calidad.setCurrentIndex(0)
        self.assertEqual(self.ventana.calidad, combo.currentData())
        self.esperar_hoja()
        self.visor.go_next()
        self.lectura.alternar_pantalla_completa()
        self.assertTrue(self.lectura.isFullScreen())
        self.lectura.salir()
        self.assertFalse(self.lectura.isFullScreen())
        self.assertIsNotNone(self.ventana.lectura)
        self.lectura.salir()
        self.assertIsNone(self.ventana.lectura)
    
    def test_forma_de_la_hoja(self):
        """Apoyada es plana, de un lado o del otro; en el aire se levanta y nunca se estira"""
        self.assertAlmostEqual(curvar_hoja(0)[-1][0], 1)
        self.assertAlmostEqual(curvar_hoja(math.pi)[-1][0], -1)
        for paso in range(1, 20):
            puntos = curvar_hoja(math.pi * paso / 20)
            largo = sum(math.dist(a[:2], b[:2]) for a, b in zip(puntos, puntos[1:]))
            self.assertAlmostEqual(largo, 1)
            self.assertTrue(all(z >= 0 for _, z, _ in puntos))
            self.assertGreater(puntos[-1][1], 0)


# Las de la ventana ya corren en su archivo
del PruebaVentana

if __name__ == "__main__":
    unittest.main()
