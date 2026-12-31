"""La vista del libro: hojear, ir a una página, números, lomo, editar en el lugar y modo lectura"""
import math
import unittest

from core.pdf_utils import numero_en_libro
from tests.test_ventana import PruebaVentana, elegir_en_menu
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from ui.dialogs import PageNumberingDialog
from ui.dialogs.modules_dialog import ModulesDialog
from tests.ayudas import app, crear_pdf, esperar
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QContextMenuEvent, QMouseEvent
from PySide6.QtTest import QTest
from ui.viewers.book_3d import INCLINACION_MAXIMA, caras_visibles
from ui.viewers.book_canvas import curvar_hoja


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


class TestLectura(PruebaVentana):
    def setUp(self):
        super().setUp()
        self.ventana.pdf_section.abrir(crear_pdf(self.carpeta, 10, "diez.pdf"))
        self.visor = self.ventana.preview_section.viewer
        self.visor.ir_a_pagina(4)
        self.visor.lienzo.terminar()
        self.addCleanup(lambda: self.ventana.lectura and self.ventana.lectura.close())
    
    def donde(self):
        return self.visor.info_label.text()
    
    def esperar_hoja(self):
        esperar(self.ventana, lambda: self.visor.lienzo.anteriores is None)
    
    def test_icono_en_la_vista(self):
        """Arriba a la derecha de cada vista, sin tapar la barra; no está cuando ya se está leyendo"""
        seccion = self.ventana.preview_section
        self.ventana.show()
        for i, visor in enumerate((seccion.viewer, seccion.sheet_viewer)):
            seccion.tabs.setCurrentIndex(i)
            for ancho in (1300, 950):
                self.ventana.resize(ancho, 750)
                app.processEvents()
                boton, visible = seccion.botones_leer[i + 1], visor.scroll_area.viewport().geometry()
                self.assertTrue(boton.isVisible() and visible.contains(boton.geometry()))
                self.assertLess(visible.right() - boton.geometry().right(), 15)
            QTest.mouseClick(boton, Qt.MouseButton.LeftButton)
            self.assertIsNotNone(self.ventana.lectura)
            self.assertEqual(seccion.tabs.currentIndex(), i)  # Sigue en la misma pestaña
            self.assertFalse(boton.isVisible())
            
            # Ya adentro: pantalla completa, ida y vuelta, y volver a la chica desde cualquiera de las dos
            pantalla, volver = seccion.botones_pantalla[i], seccion.botones_volver[i]
            for desde_completa in (False, True):
                if not self.ventana.lectura:
                    QTest.mouseClick(boton, Qt.MouseButton.LeftButton)
                lectura = self.ventana.lectura
                for completa in (True, False, True)[:3 if desde_completa else 2]:
                    app.processEvents()
                    self.assertTrue(pantalla.isVisible() and volver.isVisible())
                    self.assertFalse(pantalla.geometry().intersects(volver.geometry()))
                    QTest.mouseClick(pantalla, Qt.MouseButton.LeftButton)
                    self.assertEqual(lectura.isFullScreen(), completa)
                    self.assertEqual("Salir" in pantalla.toolTip(), completa)
                QTest.mouseClick(volver, Qt.MouseButton.LeftButton)
                app.processEvents()
                self.assertIsNone(self.ventana.lectura)
                self.assertIs(seccion.tabs.window(), self.ventana)
                self.assertEqual(seccion.tabs.currentIndex(), i)
                self.assertTrue(boton.isVisible())
                self.assertFalse(pantalla.isVisible() or volver.isVisible())
    
    def test_ventana_grande(self):
        """Son las mismas pestañas: van a la ventana grande y vuelven, en la misma página"""
        seccion = self.ventana.preview_section
        self.ventana.show()
        for con_vista in (True, False):
            with self.subTest(con_vista=con_vista):
                self.ventana.toggle_preview_visibility(con_vista)
                self.ventana.abrir_lectura()
                lectura = self.ventana.lectura
                for parte in (seccion.tabs, seccion.trabajos):
                    self.assertIs(parte.window(), lectura)
                self.assertTrue(seccion.tabs.isVisible() and self.visor.lienzo.isVisible())
                self.assertEqual(seccion.tabs.count(), 2)
                self.assertFalse(self.visor.btn_leer.isVisible())
                seccion.sheet_viewer.on_update_clicked()
                seccion.tabs.setCurrentIndex(1)
                app.processEvents()
                self.assertTrue(seccion.sheet_viewer.items[0].isVisible())
                seccion.tabs.setCurrentIndex(0)
                self.visor.ir_a_pagina(9)
                
                lectura.alternar_pantalla_completa()
                self.assertTrue(lectura.isFullScreen())
                lectura.salir()
                self.assertFalse(lectura.isFullScreen())
                self.assertIsNotNone(self.ventana.lectura)
                lectura.salir()
                self.assertIsNone(self.ventana.lectura)
                self.assertIs(seccion.tabs.window(), self.ventana)
                self.assertEqual(seccion.tabs.isVisible(), con_vista)
                self.assertEqual(self.donde(), "Pág. 8-9 de 12")
                self.assertEqual(seccion.fila_esquina.count(), 2)
    
    def test_hojear(self):
        lienzo = self.visor.lienzo
        antes = lienzo.derecha
        QTest.keyClick(lienzo, Qt.Key.Key_Right)
        self.assertEqual(self.donde(), "Pág. 6-7 de 12")
        self.assertIs(lienzo.anteriores[1], antes)  # La hoja que se da vuelta es la que se veía
        self.assertTrue(lienzo.esta_animando())
        self.visor.grab()  # A mitad de la vuelta
        self.esperar_hoja()
        QTest.keyClick(lienzo, Qt.Key.Key_PageUp)
        self.assertFalse(lienzo.adelante)
        self.assertEqual(self.donde(), "Pág. 4-5 de 12")
        for tecla, esperado in ((Qt.Key.Key_End, "Pág. 12 de 12"), (Qt.Key.Key_Home, "Pág. 1 de 12")):
            QTest.keyClick(lienzo, tecla)
            self.assertEqual(self.donde(), esperado)
            self.visor.grab()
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


class TestInsertarEnElLugar(PruebaVentana):
    def libro(self):
        return [getattr(p, "numero", "-") for p in self.visor.pages[:self.reales()]]
    
    def reales(self):
        return self.ventana.prepare_pages_for_booklet()[1]
    
    def test_cada_opcion_cae_donde_dice(self):
        """También al lado de otras insertadas, y contando sobre lo que queda después de excluir"""
        for sobre in ("original", "restantes"):
            with self.subTest(sobre=sobre):
                v = self.ventana = self.nueva_ventana()
                self.visor = visor = v.preview_section.viewer
                v.pdf_section.abrir(self.pdf)
                v.blank_insertion_config.modulos_sobre = sobre
                v.on_exclusion_from_preview(3)  # Quedan 1 2 4 5 6
                visor.ir_a_pagina(2)
                elegir_en_menu(visor, "Entre la página 2 y la página 3")
                self.assertEqual(self.libro(), [1, 2, "-", 4, 5, 6])
                
                def insertar(texto):
                    antes = [id(m) for m in v.blank_insertion_config.modules]
                    elegir_en_menu(visor, texto)
                    nuevo = next(i for i, m in enumerate(v.blank_insertion_config.modules) if id(m) not in antes)
                    return next(i for i, p in enumerate(visor.pages, 1) if p.info.get("modulo") == nuevo)
                self.assertEqual(insertar("Entre la página 2 y la página 3"), 3)
                self.assertEqual(self.libro(), [1, 2, "-", "-", 4, 5, 6])
                self.assertEqual(insertar("Después de la página 3"), 4)
                self.assertEqual(insertar("Antes de la página 2"), 2)
                self.assertEqual(self.libro(), [1, "-", 2, "-", "-", "-", 4, 5, 6])
                visor.go_first()
                self.assertEqual(insertar("Antes de la página 1"), 1)
                self.assertEqual(self.libro()[:3], ["-", 1, "-"])
    
    def test_clic_derecho(self):
        """Cada página ofrece solo lo suyo, y no se pasa la hoja"""
        v, visor = self.ventana, self.ventana.preview_section.viewer
        v.pdf_section.abrir(self.pdf)
        visor.ir_a_pagina(2)
        visor.lienzo.terminar()
        lienzo = visor.lienzo
        
        def clic(x):
            punto = QPointF(lienzo.width() * x, lienzo.height() / 2).toPoint()
            QTest.mouseClick(lienzo, Qt.MouseButton.RightButton, pos=punto)
            app.sendEvent(lienzo, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, punto, lienzo.mapToGlobal(punto)))
            visor.menu_pagina.close()
            textos = [a.text() for menu in (visor.menu_pagina, *visor.submenus[:1]) for a in menu.actions() if a.text()]
            return " | ".join(textos)
        
        izquierda, derecha = clic(0.3), clic(0.7)
        self.assertEqual(visor.current_spread, 1)
        for texto, si, no in ((izquierda, 2, 3), (derecha, 3, 2)):
            self.assertIn(f"Excluir esta página (página {si} del PDF)", texto)
            self.assertNotIn(f"página {no} del PDF", texto)
            self.assertIn("Entre la página 2 y la página 3", texto)
        self.assertIn("Antes de la página 2", izquierda)
        self.assertNotIn("Después", izquierda)
        self.assertIn("Después de la página 3", derecha)
        visor.go_first()
        visor.lienzo.terminar()
        self.assertIn("página 1 del PDF", clic(0.1))  # Hay una sola, se apriete donde se apriete
        clic(0.7)
        next(a for a in visor.menu_pagina.actions() if a.text().startswith("Excluir")).trigger()
        self.assertEqual(v.excluidas(), [1])
        visor.btn_3d.click()
        visor.menu_pagina.clear()
        clic(0.5)
        self.assertEqual(visor.menu_pagina.actions(), [])  # En 3D no hay páginas para editar
    
    def test_hoja_en_blanco(self):
        """Las dos páginas son el frente y el dorso de la misma hoja: la de la derecha y la que sigue"""
        v = self.ventana
        self.visor = visor = v.preview_section.viewer
        v.pdf_section.abrir(self.pdf)
        visor.ir_a_pagina(4)
        elegir_en_menu(visor, "hoja en blanco (2 páginas) entre la 4 y la 5")
        self.assertEqual(self.libro(), [1, 2, 3, 4, "-", "-", 5, 6])
        elegir_en_menu(visor, "hoja en blanco (2 páginas) entre la 4 y la 5")  # Pegada a la anterior
        self.assertEqual(self.libro(), [1, 2, 3, 4, "-", "-", "-", "-", 5, 6])
        self.assertEqual(v.accion_deshacer.text(), "Deshacer: insertar una hoja")
        v.accion_deshacer.trigger()
        v.accion_deshacer.trigger()
        self.assertEqual(self.libro(), [1, 2, 3, 4, 5, 6])
        visor.go_first()
        for lado in (None, "derecha"):
            visor.armar_menu_editar(lado)
            menu = visor.menu_pagina if lado else visor.menu_editar
            self.assertEqual(sum("hoja en blanco" in a.text() for a in menu.actions()), 1)
        elegir_en_menu(visor, "hoja en blanco (2 páginas) antes de la 1")
        self.assertEqual(self.libro(), ["-", "-", 1, 2, 3, 4, 5, 6])
    
    def test_no_parte_lo_de_un_archivo(self):
        v, visor = self.ventana, self.ventana.preview_section.viewer
        v.pdf_section.abrir(self.pdf)
        otro = crear_pdf(self.carpeta, 3, "otro.pdf")
        visor.ir_a_pagina(2)
        with self.elegir_para_abrir(otro):
            elegir_en_menu(visor, "Antes de la página 2", "...")
        self.assertEqual([p.info.get("modulo") for p in visor.pages[:5]], [None, 0, 0, 0, None])
        self.assertEqual([texto for texto, _ in visor.lugares_para_insertar()], ["Antes de la página 2 (la de la izquierda)"])


class TestNumeroDeCadaPagina(PruebaVentana):
    def setUp(self):
        super().setUp()
        vacio = self.ruta("vacio.pdf")
        c = canvas.Canvas(vacio)
        for _ in range(8):
            c.showPage()
        c.save()
        self.v, self.visor = self.ventana, self.ventana.preview_section.viewer
        self.v.pdf_section.abrir(vacio)
        self.v.pages_section.set_numbering_enabled(True)
    
    def elegir(self, pagina, texto, lado=None):
        """Elige como lo haría el usuario, en la página del libro"""
        self.visor.ir_a_pagina(pagina)
        self.visor.armar_menu_editar(lado)
        menu = next(m for m in self.visor.submenus if m.title().startswith("Número") and (
            f"página {pagina}" in m.title() or "juntas" in m.title()
        ))
        next(a for a in menu.actions() if a.text() == texto).trigger()
        return menu.title()
    
    def numeros(self):
        """Lo que se ve en cada página del libro, y lo que sale en el PDF: tiene que ser lo mismo"""
        vista = [numero_en_libro(i, self.visor.reales, self.visor.numeracion) for i in range(1, self.visor.reales + 1)]
        self.v.output_section.check_grafica.setChecked(True)  # Páginas sueltas y en orden
        self.generar(sobrescribir=True)
        impresas = [p.extract_text().strip() or None for p in PdfReader(self.ruta("vacio_grafica.pdf")).pages]
        self.assertEqual(impresas[:len(vista)], vista)
        libro = " ".join(p.extract_text() for p in PdfReader(self.ruta("vacio_booklet.pdf")).pages).split()
        self.assertEqual(sorted(libro, key=int), [n for n in vista if n])
        return vista
    
    def test_ocultar_o_no_contar(self):
        self.elegir(1, "No se imprime ni cuenta")
        self.elegir(2, "No se imprime ni cuenta")
        self.elegir(3, "No se imprime, pero cuenta")
        self.elegir(6, "No se imprime, pero cuenta", "izquierda")
        self.assertEqual(self.numeros(), [None, None, None, "2", "3", None, "5", "6"])
        config = self.v.page_numbering_config
        self.assertEqual((config.ocultas, config.sin_contar), ([3, 6], [1, 2]))
        self.elegir(2, "Se imprime")
        self.assertEqual(self.numeros(), [None, "1", None, "3", "4", None, "6", "7"])
        self.assertEqual(self.v.accion_deshacer.text(), "Deshacer: cambiar el número de una página")
        self.v.accion_deshacer.trigger()
        self.assertEqual(config.sin_contar, [1, 2])
        # Cuando se corre de lugar, sigue siendo la misma página
        self.v.on_exclusion_from_preview(4)
        self.assertEqual(self.numeros(), [None, None, None, "2", None, "4", "5"])
    
    def test_blancas_insertadas(self):
        self.visor.ir_a_pagina(4)
        elegir_en_menu(self.visor, "Insertar una hoja en blanco")
        self.assertEqual(self.numeros()[3:7], ["4", None, None, "7"])  # Así empiezan
        self.elegir(5, "Se imprime")
        self.assertEqual(self.numeros()[3:7], ["4", "5", "6", "7"])
        titulo = self.elegir(5, "No se imprime, pero cuenta")
        self.assertEqual(titulo, "Número de las 2 páginas insertadas juntas")
        self.assertEqual(self.numeros()[3:7], ["4", None, None, "7"])
        self.elegir(5, "No se imprime ni cuenta")
        self.assertEqual(self.numeros()[3:7], ["4", None, None, "5"])
        self.v.accion_deshacer.trigger()
        self.assertEqual(self.numeros()[3:7], ["4", None, None, "7"])
        # La ventana de insertar lo muestra y lo conserva
        dialogo = ModulesDialog({"modules": self.v.blank_insertion_config.modules}, self.v, 8)
        dialogo.accept()
        self.assertTrue(dialogo.result["modules"][0]["numero_oculto"])
    
    def test_sin_numeracion_se_avisa(self):
        self.v.pages_section.set_numbering_enabled(False)
        self.visor.armar_menu_editar("derecha")
        menu = self.visor.submenus[-1]
        self.assertFalse(menu.isEnabled())
        self.assertIn("apagada", menu.title())
        self.v.pages_section.set_covers_enabled(True)  # La tapa nunca lleva
        self.visor.go_first()
        self.visor.armar_menu_editar("derecha")
        self.assertFalse(any("Número" in m.title() for m in self.visor.submenus))
    
    def test_se_escribe_y_se_guarda(self):
        config = self.v.page_numbering_config
        dialogo = PageNumberingDialog(config, self.v, 8)
        dialogo.edit_ocultas.setText("3-5, 1")
        dialogo.edit_sin_contar.setText("1, -1")
        dialogo.accept()
        self.assertEqual((config.ocultas, config.sin_contar), ([3, 4, 5], [1, 8]))
        dialogo = PageNumberingDialog(config, self.v, 8)
        self.assertEqual(dialogo.edit_ocultas.text(), "3-5")
        dialogo.edit_ocultas.setText("nada")
        dialogo.accept()
        self.assertEqual(self.avisos[-1][0], "warning")
        self.assertEqual(config.ocultas, [3, 4, 5])
        
        with self.elegir_para_guardar(self.ruta("p.json")):
            self.v.guardar_proyecto_como()
        otra = self.nueva_ventana()
        with self.elegir_para_abrir(self.ruta("p.json")):
            otra.abrir_guardado()
        self.assertEqual((otra.page_numbering_config.ocultas, otra.page_numbering_config.sin_contar), ([3, 4, 5], [1, 8]))
        # En otro libro no: son de aquellas páginas
        otra.pdf_section.abrir(self.pdf)
        self.assertEqual(otra.page_numbering_config.ocultas, [])
        self.partes = ("numeracion",)
        with self.elegir_para_abrir(self.ruta("p.json")):
            otra.abrir_guardado()
        self.assertTrue(otra.page_numbering_config.enabled)
        self.assertEqual(otra.page_numbering_config.ocultas, [])


class TestNumerosYLomo(PruebaVentana):
    def preparar(self, **lomo):
        v = self.ventana
        v.pdf_section.abrir(crear_pdf(self.carpeta, 9, "nueve.pdf"))
        datos = {"plantilla": "minimal", "titulo": "Uno"}
        config = v.blank_insertion_config
        for cara in (config.tapa, config.contratapa):
            cara.update(origen="plantilla", plantilla=datos)
        config.lomo.update(plantilla=datos, **lomo)
        v.pages_section.set_covers_enabled(True)
        v.update_preview()
        return v, v.preview_section.viewer
    
    def test_por_defecto_solo_el_numero(self):
        self.assertEqual(self.ventana.page_numbering_config.pattern, "{NUM}")
    
    def test_que_paginas_llevan_numero(self):
        """Las mismas que en el PDF. Dónde cae cada número no se prueba acá: no hay letras instaladas"""
        v, visor = self.preparar()
        config = v.page_numbering_config
        config.font_size, config.omit_first, config.start_number = 40, 1, 7
        esperar(v, lambda: all(v.fuente.imagen(n) for n in range(1, 10)))
        
        def dibujadas(con_numero):
            v.pages_section.set_numbering_enabled(con_numero)
            return [visor._con_numero(visor._conseguir(p), i).toImage() for i, p in enumerate(visor.pages, 1)]
        
        numerados = [i for i, (a, b) in enumerate(zip(dibujadas(False), dibujadas(True)), 1) if a != b]
        # No llevan la tapa, su blanca y la primera del PDF; tampoco la contratapa, su blanca y el relleno
        self.assertEqual(numerados, list(range(4, 12)))
        self.assertEqual([numero_en_libro(n, visor.reales, visor.numeracion) for n in (3, 4, 11, 12)], [None, "7", "14", None])
    
    def test_tapas_por_fuera(self):
        v, visor = self.preparar(agregar=True, ancho=14.85)
        lienzo = visor.lienzo
        self.assertAlmostEqual(lienzo.ancho_lomo, 0.1, places=2)  # Una A5 mide 148,5 mm
        visor.btn_afuera.click()
        self.assertEqual(visor.info_label.text(), "Tapas por fuera")
        self.assertEqual(len(lienzo.afuera), 2)
        visor.grab()
        # Cualquier forma de pasar la hoja vuelve al libro
        QTest.keyClick(lienzo, Qt.Key.Key_Right)
        self.assertIsNone(lienzo.afuera)
        self.assertEqual(visor.info_label.text(), "Tapa")
        QTest.keyClick(lienzo, Qt.Key.Key_Right)
        visor.grab()
        
        # Con las tapas aparte el libro no las lleva, pero por fuera se siguen viendo
        v.output_section.combo_tapas.setCurrentIndex(1)
        visor.btn_afuera.click()
        self.assertIsNotNone(lienzo.lomo)
        v.blank_insertion_config.lomo["agregar"] = False
        v.update_preview()
        self.assertIsNone(lienzo.lomo)
        self.assertIsNotNone(lienzo.afuera)
        v.pages_section.set_covers_enabled(False)
        self.assertIsNone(lienzo.afuera)
        self.assertFalse(visor.btn_afuera.isVisibleTo(visor))
    
    def test_3d_con_medidas_reales(self):
        """El grosor es el del lomo; sin lomo, lo que suman las hojas. Sigue los cambios del libro"""
        v, visor = self.preparar(agregar=True, ancho=12)
        lienzo = visor.lienzo
        visor.btn_afuera.click()
        visor.btn_3d.click()
        self.assertFalse(visor.btn_afuera.isChecked())
        self.assertIsNone(lienzo.afuera)
        for medida, esperada in zip(lienzo.medidas_3d, (148.5, 210, 12)):
            self.assertAlmostEqual(medida, esperada, delta=0.1)
        self.assertIn("lomo de 12 mm (las hojas suman 0,8 mm)", lienzo.texto_3d)  # 16 páginas de 80 g
        visor.grab()
        v.blank_insertion_config.lomo["agregar"] = False
        v.update_preview()
        self.assertAlmostEqual(lienzo.medidas_3d[2], 0.8)
        v.booklet_section.set_type_index(1)
        self.assertAlmostEqual(lienzo.medidas_3d[1], 148.5, delta=0.1)
        
        # Arrastrar gira, y no sale ni pasa la hoja
        inicial, centro = lienzo.angulos, lienzo.rect().center()
        QTest.mousePress(lienzo, Qt.MouseButton.LeftButton, pos=centro)
        QTest.mouseMove(lienzo, centro + QPoint(50, 1000))
        QTest.mouseRelease(lienzo, Qt.MouseButton.LeftButton, pos=centro + QPoint(50, 1000))
        self.assertAlmostEqual(lienzo.angulos[0], inicial[0] + 20)
        self.assertEqual(lienzo.angulos[1], INCLINACION_MAXIMA)
        self.assertEqual(visor.current_spread, 0)
        visor.grab()
        visor.go_next()
        self.assertIsNone(lienzo.caras_3d)
        self.assertFalse(visor.btn_3d.isChecked())
        
        # Sin tapas se arma con la primera y la última página
        v.pages_section.set_covers_enabled(False)
        visor.btn_3d.click()
        self.assertIsNone(lienzo.caras_3d["lomo"])
        esperar(v, lambda: v.fuente.imagen(1) is not None)
        visor.grab()
    
    def test_clic_en_la_mesa_pasa_a_3d(self):
        """Al lado de la tapa o de la contratapa; muestra ese lado, y el clic siguiente vuelve"""
        v, visor = self.preparar()
        lienzo, ultima = visor.lienzo, visor.total_spreads - 1
        clic = lambda x: QTest.mouseClick(
            lienzo, Qt.MouseButton.LeftButton, pos=QPointF(lienzo.width() * x, lienzo.height() / 2).toPoint()
        )
        for abertura, mesa, cara in ((0, 0.05, "tapa"), (ultima, 0.95, "contratapa")):
            with self.subTest(cara=cara):
                visor.ir_a_abertura(abertura)
                lienzo.terminar()
                clic(mesa)
                self.assertTrue(visor.btn_3d.isChecked())
                self.assertEqual({n for n, *_ in caras_visibles(148, 210, 5, *lienzo.angulos)}, {cara, "lomo", "arriba"})
                clic(0.5)
                self.assertFalse(visor.btn_3d.isChecked())
                self.assertIsNone(lienzo.caras_3d)
                self.assertEqual(visor.current_spread, abertura)
                # Un doble clic entra, sin salir ni pasar la hoja por el segundo
                clic(mesa)
                app.sendEvent(lienzo, QMouseEvent(
                    QEvent.Type.MouseButtonDblClick, QPointF(5, 5), QPointF(5, 5), Qt.MouseButton.LeftButton,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
                ))
                QTest.mouseRelease(lienzo, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
                self.assertTrue(visor.btn_3d.isChecked())
                clic(0.5)
        # Si se giró, vuelve del lado que quedó a la vista; un giro chico no alcanza
        for entrada, mesa, giro, salida in (
            (ultima, 0.95, 20, 0), (0, 0.05, 170, ultima), (ultima, 0.95, 100, ultima), (0, 0.05, 280, 0)
        ):
            with self.subTest(entrada=entrada, giro=giro):
                visor.ir_a_abertura(entrada)
                lienzo.terminar()
                clic(mesa)
                lienzo.angulos = giro, 10
                clic(0.5)
                self.assertEqual(visor.current_spread, salida)
                self.assertFalse(lienzo.esta_animando())
                self.assertEqual(visor.info_label.text(), "Contratapa" if salida else "Tapa")
        # Desde el medio del libro no se pierde la página
        visor.ir_a_abertura(2)
        lienzo.terminar()
        visor.btn_3d.click()
        lienzo.angulos = 170, 10
        clic(0.5)
        self.assertEqual(visor.current_spread, 2)
        # Del lado de la página sigue pasando la hoja
        visor.go_first()
        lienzo.terminar()
        clic(0.55)
        self.assertEqual(visor.current_spread, 1)
        self.assertFalse(visor.btn_3d.isChecked())
    
    def test_3d_que_caras_se_ven(self):
        def ver(giro, inclinacion):
            return {nombre for nombre, *_ in caras_visibles(148, 210, 12, giro, inclinacion)}
        
        self.assertEqual(ver(0, 0), {"tapa"})
        self.assertEqual(ver(180, 0), {"contratapa"})
        self.assertEqual(ver(30, 10), {"tapa", "lomo", "arriba"})
        self.assertEqual(ver(-30, -10), {"tapa", "canto", "abajo"})
        self.assertEqual(ver(150, 10), {"contratapa", "lomo", "arriba"})
        # De frente conserva las proporciones y no se espeja
        _, plano, luz = caras_visibles(148, 210, 12, 0, 0)[0]
        (x1, y1), (x2, _), (_, y3), _ = plano
        self.assertAlmostEqual((x2 - x1) / (y3 - y1), 148 / 210)
        self.assertTrue(x1 < x2 and y1 < y3)
        self.assertAlmostEqual(luz, 1)


# Las de la ventana ya corren en su archivo
del PruebaVentana

if __name__ == "__main__":
    unittest.main()
