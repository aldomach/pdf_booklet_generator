"""La ventana principal: abrir, generar, guardar y recuperar"""
import copy
import io
import json
import os
import shutil
import time
import unittest
from unittest import mock

from core import pdf_to_images
from core.formatos import HOJAS_LIBRO
from core.cover_templates import elemento_imagen, generar_cara
from core.pdf_utils import crear_cara
from core.image_transform_utils import SIN_AJUSTES, ajuste_de, limpiar_ajuste
from tests.ayudas import app, carpeta_temporal, crear_pdf, esperar, usar_preferencias_en
from PIL import Image
from pypdf import PdfReader
from PySide6.QtCore import QPoint, QRect, QStandardPaths, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox
import ui.main_window as modulo
from ui import file_dialogs


def elegir_en_menu(visor, *textos):
    """Elige en "Editar acá" la primera opción que tenga todos los textos, también en los submenús"""
    visor.armar_menu_editar()
    opciones = [a for menu in (visor.menu_editar, *visor.submenus) for a in menu.actions()]
    next(a for a in opciones if all(texto in a.text() for texto in textos)).trigger()


class PruebaVentana(unittest.TestCase):
    """Base: una ventana con preferencias propias, y los avisos anotados en self.avisos"""
    
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        usar_preferencias_en(os.path.join(self.carpeta, "preferencias.ini"))
        self.avisos, self.abiertos = [], []
        self.partes = None  # Qué marcar al guardar o abrir; None deja lo que viene marcado
        for reemplazo in (
            mock.patch.object(modulo.QDesktopServices, "openUrl", lambda url: self.abiertos.append(url.toLocalFile())),
            *(mock.patch.object(QMessageBox, tipo, lambda *a, t=tipo: self.avisos.append((t, a[1], a[2])))
              for tipo in ("information", "warning", "critical")),
            mock.patch.object(modulo.PartsDialog, "exec", lambda dialogo: self.contestar_partes(dialogo))
        ):
            reemplazo.start()
            self.addCleanup(reemplazo.stop)
        self.pdf = crear_pdf(self.carpeta, 6)
        self.ventana = self.nueva_ventana()
    
    def contestar_partes(self, dialogo):
        self.dialogo_partes = dialogo
        if self.partes is not None:
            for clave, casilla in dialogo.casillas.items():
                casilla.setChecked(clave in self.partes)
        return bool(dialogo.elegidas())
    
    def nueva_ventana(self):
        ventana = modulo.MainWindow()
        self.addCleanup(ventana.trabajos.cerrar)
        ventana.output_section.set_open_pdf(False)
        return ventana
    
    def ruta(self, nombre):
        return os.path.join(self.carpeta, nombre)
    
    def generar(self, **opciones):
        self.ventana.procesar_pdf(**opciones)
        esperar(self.ventana)
    
    def elegir_para_guardar(self, ruta):
        return mock.patch.object(QFileDialog, "getSaveFileName", lambda *a: (ruta, ""))
    
    def elegir_para_abrir(self, ruta):
        return mock.patch.object(QFileDialog, "getOpenFileName", lambda *a: (ruta, ""))


class TestGenerar(PruebaVentana):
    def test_el_original_no_se_toca(self):
        for nombre in ("libro.PDF", "otro.Pdf"):
            with self.subTest(nombre=nombre):
                carpeta = os.path.join(self.carpeta, "carpeta.pdf " + nombre)
                os.mkdir(carpeta)
                ruta = shutil.copy(self.pdf, os.path.join(carpeta, nombre))
                antes = open(ruta, "rb").read()
                self.ventana.pdf_section.abrir(ruta)
                self.generar()
                self.assertEqual(open(ruta, "rb").read(), antes)
                self.assertEqual(self.avisos.pop()[0], "information")
    
    def test_si_existe_pregunta_y_no_pisa(self):
        self.ventana.pdf_section.abrir(self.pdf)
        self.generar()
        fecha = os.path.getmtime(self.ruta("libro_booklet.pdf"))
        propuestas = []
        with mock.patch.object(QFileDialog, "getSaveFileName", lambda *a: propuestas.append(a[2]) or (a[2], "")):
            self.generar()
        self.assertEqual(os.path.basename(propuestas[0]), "libro_booklet (2).pdf")
        self.assertTrue(os.path.exists(propuestas[0]))
        with self.elegir_para_guardar(""):
            self.generar()
        self.assertEqual(os.path.getmtime(self.ruta("libro_booklet.pdf")), fecha)
        with self.elegir_para_guardar(self.pdf):
            self.generar()
        self.assertEqual(self.avisos[-1][0], "warning")
        self.assertEqual(len(PdfReader(self.pdf).pages), 6)
    
    def test_sobrescribir_no_pregunta(self):
        self.ventana.pdf_section.abrir(self.pdf)
        open(self.ruta("libro_booklet.pdf"), "w").close()
        self.generar(sobrescribir=True)
        self.assertEqual(len(PdfReader(self.ruta("libro_booklet.pdf")).pages), 4)
    
    def test_separar_caras_y_abrir(self):
        self.ventana.pdf_section.abrir(self.pdf)
        seccion = self.ventana.output_section
        self.assertTrue(seccion.reverso_inverso_checkbox.isChecked())
        self.assertFalse(seccion.is_reverse_order_enabled())
        seccion.set_split_enabled(True)
        seccion.set_open_pdf(True)
        self.generar()
        esperados = [self.ruta("libro_anverso.pdf"), self.ruta("libro_reverso.pdf")]
        self.assertEqual([os.path.normpath(r) for r in self.abiertos], esperados)
        self.assertEqual(self.avisos, [])
        self.assertFalse(os.path.exists(self.ruta("libro_booklet.pdf")))
        self.assertTrue(all(len(PdfReader(r).pages) == 2 for r in esperados))
    
    def test_todas_las_salidas_juntas(self):
        self.ventana.pdf_section.abrir(self.pdf)
        self.ventana.pages_section.set_covers_enabled(True)
        self.ventana.output_section.combo_tapas.setCurrentIndex(1)
        self.ventana.output_section.check_grafica.setChecked(True)
        self.generar()
        self.assertEqual(self.avisos[-1][0], "information")
        paginas = {n: len(PdfReader(self.ruta(f"libro_{n}.pdf")).pages) for n in ("booklet", "tapa", "grafica")}
        self.assertEqual(paginas, {"booklet": 4, "tapa": 1, "grafica": 8})
    
    def test_cancelar_no_deja_archivos(self):
        self.ventana.pdf_section.abrir(self.pdf)
        self.ventana.procesar_pdf()
        self.assertFalse(self.ventana.output_section.process_button.isEnabled())
        self.ventana.trabajos.cancelar("generar")
        esperar(self.ventana)
        self.assertTrue(self.ventana.output_section.process_button.isEnabled())
        self.assertFalse(os.path.exists(self.ruta("libro_booklet.pdf")))
    
    def test_pdf_roto(self):
        roto = self.ruta("roto.pdf")
        open(roto, "w").write("no soy un pdf")
        self.assertFalse(self.ventana.pdf_section.abrir(roto))
        self.assertEqual(self.avisos[-1][0], "warning")
        self.assertIsNone(self.ventana.fuente)


class TestNoPerderArchivos(PruebaVentana):
    def opciones(self, **cambios):
        seccion = self.ventana.output_section
        seccion.set_opciones({**seccion.get_opciones(), **cambios})
    
    def responder(self, respuesta):
        """Contesta las preguntas y las anota en self.preguntas"""
        self.preguntas = []
        return mock.patch.object(QMessageBox, "question", lambda *a: self.preguntas.append(a[2]) or respuesta)
    
    def poner_tapa(self, archivo):
        self.ventana.blank_insertion_config.tapa.update(archivo=archivo, origen="archivo")
        self.ventana.pages_section.set_covers_enabled(True)
        self.ventana.update_preview()
    
    def test_separar_no_toca_el_libro_entero(self):
        self.ventana.pdf_section.abrir(self.pdf)
        libro = self.ruta("libro_booklet.pdf")
        open(libro, "w").write("de antes")
        self.opciones(separar_caras=True)
        for nitido in (False, True):
            self.opciones(nitido=nitido)
            self.generar(sobrescribir=True)
            self.assertEqual(open(libro).read(), "de antes")
            for cara in ("anverso", "reverso"):
                self.assertEqual(len(PdfReader(self.ruta(f"libro_{cara}.pdf")).pages), 2)
        self.assertEqual([n for n in os.listdir(self.carpeta) if n.endswith(".tmp")], [])
    
    def test_si_falla_no_quedan_restos(self):
        self.ventana.pdf_section.abrir(self.pdf)
        self.opciones(separar_caras=True)
        with mock.patch("core.booklet_builder.separar_caras", side_effect=OSError("disco lleno")):
            self.generar()
        self.assertEqual(self.avisos[-1][0], "critical")
        self.assertEqual([n for n in os.listdir(self.carpeta) if n.endswith(".tmp")], [])
    
    def test_no_pisa_los_archivos_que_usa(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        tapa = crear_pdf(self.carpeta, 1, "libro_tapa.pdf", rojo=True)
        antes = open(tapa, "rb").read()
        self.poner_tapa(tapa)
        self.opciones(salida_tapas={"tapas": "aparte", "lomo_al_final": False})
        self.assertTrue(v.output_section.son_tapas_aparte())
        with self.elegir_para_guardar(self.ruta("libro.pdf")):
            self.generar(sobrescribir=True)
        self.assertEqual(self.avisos[-1][0], "warning")
        with self.elegir_para_guardar(self.ruta("nuevo.pdf")):
            self.generar(sobrescribir=True)
        self.assertTrue(os.path.exists(self.ruta("nuevo_tapa.pdf")))
        self.assertEqual(open(tapa, "rb").read(), antes)
    
    def test_el_pliego_no_pisa_el_original(self):
        from ui.dialogs import BlankInsertionDialog
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        antes = open(self.pdf, "rb").read()
        
        def guardar_encima(dialogo):
            dialogo.salida.guardar_pliego()
            return False
        
        with mock.patch.object(BlankInsertionDialog, "exec", guardar_encima), self.elegir_para_guardar(self.pdf):
            v.abrir_config_tapas()
        self.assertEqual(self.avisos[-1][0], "warning")
        self.assertEqual(open(self.pdf, "rb").read(), antes)
    
    def test_pregunta_por_los_que_acompanan(self):
        self.ventana.pdf_section.abrir(self.pdf)
        self.generar()
        grafica = self.ruta("nuevo_grafica.pdf")
        open(grafica, "w").write("importante")
        self.ventana.output_section.check_grafica.setChecked(True)
        with self.elegir_para_guardar(self.ruta("nuevo.pdf")):
            with self.responder(QMessageBox.StandardButton.No):
                self.generar()
            self.assertIn("nuevo_grafica.pdf", self.preguntas[0])
            self.assertEqual(open(grafica).read(), "importante")
            self.assertFalse(os.path.exists(self.ruta("nuevo.pdf")))
            with self.responder(QMessageBox.StandardButton.Yes):
                self.generar()
        self.assertEqual(len(PdfReader(grafica).pages), 8)
    
    def test_proyecto_con_faltantes_conserva_las_rutas(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        tapa, extra, proyecto = self.ruta("tapa.png"), crear_pdf(self.carpeta, 2, "extra.pdf"), self.ruta("p.json")
        Image.new("RGB", (50, 70), "red").save(tapa)
        v.blank_insertion_config.modules = [{"archivo": extra, "pagina": 2}]
        v.pages_section.set_modules_enabled(True)
        self.poner_tapa(tapa)
        with self.elegir_para_guardar(proyecto):
            v.guardar_proyecto()
        original = json.load(open(proyecto, encoding="utf-8"))
        for ruta in (tapa, extra, self.pdf):
            os.rename(ruta, ruta + ".guardado")
        
        otra = self.nueva_ventana()
        otra.pdf_section.abrir(crear_pdf(self.carpeta, 3, "otro.pdf"))
        with self.elegir_para_abrir(proyecto):
            otra.abrir_guardado()
        self.assertEqual(otra.file_path, "")  # No queda abierto un PDF que no es del proyecto
        esperar(otra)
        otra.guardar_proyecto()
        guardado = json.load(open(proyecto, encoding="utf-8"))
        self.assertEqual(guardado["archivo"], original["archivo"])
        self.assertEqual(guardado["blank_insertion"]["tapa"]["archivo"], tapa)
        self.assertEqual(guardado["blank_insertion"]["modules"][0]["archivo"], extra)
        
        for ruta in (tapa, extra, self.pdf):
            os.rename(ruta + ".guardado", ruta)
        with self.elegir_para_abrir(proyecto):
            otra.abrir_guardado()
        self.assertEqual(otra.file_path, original["archivo"])
        self.assertEqual(otra.total_paginas_final, 12)  # 6 + 2 insertadas + tapas y sus blancas
    
    def test_excluir_la_ultima_en_otro_pdf(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.pages_exclusion_config.exclusion_text, v.pages_exclusion_config.excluded_pages = "2, -1", [2, 6]
        v.pages_section.set_exclusion_enabled(True)
        ruta = self.ruta("c.json")
        with self.elegir_para_guardar(ruta):
            v.guardar_configuracion()
        diez = crear_pdf(self.carpeta, 10, "diez.pdf")
        v.pdf_section.abrir(diez)
        self.assertEqual(v.excluidas(), [2, 10])
        otra = self.nueva_ventana()
        otra.pdf_section.abrir(diez)
        with self.elegir_para_abrir(ruta):
            otra.abrir_guardado()
        self.assertEqual(otra.excluidas(), [2, 10])
    
    def test_avisa_si_falta_un_archivo(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        tapa, extra = self.ruta("tapa.png"), crear_pdf(self.carpeta, 2, "extra.pdf")
        Image.new("RGB", (50, 70), "red").save(tapa)
        v.blank_insertion_config.modules = [{"archivo": extra, "pagina": 2}]
        v.pages_section.set_modules_enabled(True)
        self.poner_tapa(tapa)
        os.remove(tapa)
        os.remove(extra)
        libro = self.ruta("libro_booklet.pdf")
        with self.responder(QMessageBox.StandardButton.No):
            self.generar()
        self.assertIn("tapa.png", self.preguntas[0])
        self.assertIn("extra.pdf", self.preguntas[0])
        self.assertFalse(os.path.exists(libro))
        with self.responder(QMessageBox.StandardButton.Yes):
            self.generar()
        self.assertTrue(os.path.exists(libro))
        # Lo que está apagado no importa
        v.pages_section.set_modules_enabled(False)
        v.pages_section.set_covers_enabled(False)
        with self.responder(QMessageBox.StandardButton.No):
            self.generar(sobrescribir=True)
        self.assertEqual(self.preguntas, [])


class TestInsertar(PruebaVentana):
    def colores(self, imagenes):
        """Inicial del color del borde de cada página: r(ojo), a(zul) o b(lanco)"""
        nombres = {(255, 0, 0): "r", (0, 0, 255): "a", (255, 255, 255): "b"}
        return "".join(nombres[tuple(round(v / 255) * 255 for v in i.convert("RGB").getpixel((9, 9)))] for i in imagenes)
    
    def test_paginas_de_otros_archivos(self):
        """Lo que se inserta sale en el libro, en la vista de hojas y en la del libro"""
        otro = crear_pdf(self.carpeta, 5, "otro.pdf", rojo=True)
        foto = self.ruta("foto.png")
        Image.new("RGB", (210, 297), "blue").save(foto)
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.blank_insertion_config.modules = [
            {"pagina": 2, "lado": "despues", "archivo": otro, "paginas": "2, -1"},
            {"pagina": 1, "lado": "antes", "archivo": foto}, {"pagina": 6, "cantidad": 1}
        ]
        v.pages_section.set_modules_enabled(True)
        v.adjustment_config["scale"] = 0.5  # Vale para el PDF original, no para lo insertado
        self.assertEqual(v.total_paginas_final, 12)
        v.output_section.check_grafica.setChecked(True)
        self.generar()
        self.assertEqual(self.avisos[-1][0], "information")
        from core import pdf_to_images
        paginas = [p.crop((45, 45, p.width - 45, p.height - 45)) for p in pdf_to_images(self.ruta("libro_grafica.pdf"), dpi=50)]
        self.assertEqual(self.colores(paginas), "abbrrbbbbbbb")
        
        visor = v.preview_section.sheet_viewer
        visor.rad_real.setChecked(True)
        v.on_sheet_preview_requested(False)
        for i in range(3):
            visor.hojas.obtener(i)
        esperar(v, lambda: len(visor.hojas.hechos) == 3)
        libro = pdf_to_images(self.ruta("libro_booklet.pdf"), dpi=72)
        for i in range(3):
            caras = [Image.open(io.BytesIO(cara)) for cara in visor.hojas.hechos[i]]
            self.assertEqual(self.colores(caras), self.colores(libro[i * 2:i * 2 + 2]))
        
        numero = v.prepare_pages_for_booklet()[0][3].numero
        esperar(v, lambda: v.fuente.imagen(numero) is not None)
        self.assertEqual(self.colores([v.fuente.imagen(numero)]), "r")
    
    def test_desde_el_visor(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        visor = v.preview_section.viewer
        visor.go_next()
        self.assertEqual(visor.info_label.text(), "Pág. 2-3 de 8")
        
        def elegir(*textos):
            elegir_en_menu(visor, *textos)
        
        elegir("Entre la página 2 y la página 3")
        resumen = [getattr(p, "numero", "-") for p in v.prepare_pages_for_booklet()[0]]
        self.assertEqual(resumen, [1, 2, "-", 3, 4, 5, 6, "-"])
        self.assertTrue(v.pages_section.is_modules_enabled())
        self.assertEqual(visor.current_spread, 1)
        elegir("Excluir la de la ", "(página 2 del PDF)")
        self.assertEqual(v.pages_exclusion_config.exclusion_text, "2")
        self.assertEqual([getattr(p, "numero", "-") for p in v.prepare_pages_for_booklet()[0]][:3], [1, "-", 3])
        otro = crear_pdf(self.carpeta, 3, "otro.pdf")
        with self.elegir_para_abrir(otro):
            elegir("Después de la página 3 (la de la derecha)...")
        self.assertEqual(v.total_paginas_final, 12)
    
    def test_reemplazar_por_blanca(self):
        """La blanca ocupa el lugar exacto de la página, se cuente como se cuente"""
        for sobre in ("original", "restantes"):
            with self.subTest(sobre=sobre):
                v = self.nueva_ventana()
                v.pdf_section.abrir(self.pdf)
                v.blank_insertion_config.modulos_sobre = sobre
                for pagina, esperado in ((3, [1, 2, "-", 4, 5, 6]), (1, ["-", 2, "-", 4, 5, 6])):
                    v.on_reemplazo_desde_vista(pagina)
                    self.assertEqual([getattr(p, "numero", "-") for p in v.prepare_pages_for_booklet()[0]][:6], esperado)
    
    def test_deshacer(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        visor = v.preview_section.viewer
        visor.go_next()
        
        def libro():
            return [getattr(p, "numero", "-") for p in v.prepare_pages_for_booklet()[0]][:6]
        
        def elegir(*textos):
            elegir_en_menu(visor, *textos)
        
        self.assertFalse(v.accion_deshacer.isEnabled())
        for sobre in ("original", "restantes"):
            with self.subTest(sobre=sobre):
                v.blank_insertion_config.modulos_sobre = sobre
                v.olvidar_cambios()
                inicio = v.estado_paginas()
                elegir("Reemplazar la de la ", "(página 2 del PDF)")
                self.assertEqual(libro(), [1, "-", 3, 4, 5, 6])
                elegir("Excluir la de la ", "(página 3 del PDF)")
                self.assertEqual(libro()[:4], [1, "-", 4, 5])
                self.assertEqual(len(v.hechos), 2)  # Cada acción es un solo paso
                elegir("Deshacer: excluir la página 3")
                self.assertEqual(libro(), [1, "-", 3, 4, 5, 6])
                self.assertEqual(visor.current_spread, 1)
                v.accion_deshacer.trigger()
                self.assertEqual(libro(), [1, 2, 3, 4, 5, 6])
                self.assertEqual(v.estado_paginas(), inicio)  # También las casillas
                self.assertFalse(v.accion_deshacer.isEnabled())
                v.accion_rehacer.trigger()
                self.assertEqual(libro(), [1, "-", 3, 4, 5, 6])
                v.pages_section.check_modules.setChecked(False)
                self.assertFalse(v.accion_rehacer.isEnabled())
                v.accion_deshacer.trigger()
                v.accion_deshacer.trigger()
                self.assertEqual(v.estado_paginas(), inicio)
        elegir("Excluir la de la ", "(página 2 del PDF)")
        v.pdf_section.abrir(self.pdf)
        self.assertFalse(v.accion_deshacer.isEnabled())
    
    def test_datos_del_libro(self):
        from ui.dialogs import BlankInsertionDialog
        dialogo = BlankInsertionDialog({}, self.ventana)
        self.assertEqual((dialogo.pestana, dialogo.cara), ("libro", "tapa"))
        dialogo.elegir_cara("tapa")
        dialogo.radio_plantilla.setChecked(True)
        dialogo.btn_ir_a_datos.click()
        self.assertEqual(dialogo.pestana, "libro")
        self.assertIn("contratapa", dialogo.label_aviso.text())  # Todavía usa un archivo
        dialogo.campos["titulo"].setText("Uno solo")
        self.assertFalse(dialogo.casillas["subtitulo", "lomo"].isEnabled())
        dialogo.casillas["titulo", "contratapa"].setChecked(True)
        dialogo.casillas["titulo", "lomo"].setChecked(False)
        dialogo.elegir_cara("contratapa")
        dialogo.radio_plantilla.setChecked(True)
        dialogo.accept()
        for cara in ("tapa", "contratapa"):
            datos = dialogo.result[cara]["plantilla"]
            self.assertEqual(datos["titulo"], "Uno solo")
            self.assertEqual(sorted(datos["lugares"]["titulo"]), ["contratapa", "tapa"])
        otro = BlankInsertionDialog(dialogo.result, self.ventana)
        self.assertTrue(otro.casillas["titulo", "contratapa"].isChecked())
        self.assertFalse(otro.casillas["titulo", "lomo"].isChecked())
        otro.accept()
        self.assertEqual(otro.result, dialogo.result)
    
    def test_sin_tapas_no_dice_tapa(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        self.assertEqual(v.preview_section.viewer.info_label.text(), "Pág. 1 de 8")
        v.pages_section.set_covers_enabled(True)
        self.assertEqual(v.preview_section.viewer.info_label.text(), "Tapa")
    
    def test_dialogo(self):
        from ui.dialogs.modules_dialog import ModulesDialog
        otro = crear_pdf(self.carpeta, 5, "otro.pdf")
        dialogo = ModulesDialog({"modules": []}, None, 6)
        self.assertEqual(len(dialogo.modulos), 1)
        modulo = dialogo.modulos[0]
        with self.elegir_para_abrir(otro):
            modulo.combo_tipo.setCurrentIndex(1)
        modulo.texto_paginas.setText("1-2, 9")
        self.assertIn("fuera de rango", modulo.label_resultado.text())
        self.assertIn("Se agregan 2 páginas", modulo.label_resultado.text())
        dialogo.agregar_modulo({"archivo": None, "cantidad": 1})
        dialogo.modulos[1].combo_tipo.blockSignals(True)
        dialogo.modulos[1].combo_tipo.setCurrentIndex(1)
        dialogo.accept()
        self.assertEqual([m["archivo"] for m in dialogo.result["modules"]], [otro])


class TestHoja(PruebaVentana):
    def test_cambiar_de_hoja_mantiene_el_libro(self):
        seccion = self.ventana.booklet_section
        elegido = lambda: (seccion.get_formato(), seccion.get_firma())
        self.assertEqual(elegido(), ("A5", 32))
        seccion.set_hoja("a3")
        self.assertEqual(elegido(), ("A5", 32))
        self.assertEqual(seccion.pattern_combo.currentText(), "4 hojas A3 (32 páginas)")
        self.assertTrue(self.ventana.output_section.cut_checkbox.isEnabled())
        seccion.set_type_index(0)
        self.assertEqual(elegido(), ("A4", 4))
        self.assertFalse(self.ventana.output_section.cut_checkbox.isEnabled())
        seccion.set_hoja("a4")
        self.assertEqual(elegido(), ("A5", 4))  # Una A4 no da un libro A4
        seccion.set_type_index(3)
        seccion.set_hoja("a3")
        self.assertEqual(elegido(), ("A7", 32))
    
    def test_generar_y_ver_en_a3(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.on_sheet_preview_requested(True)
        antes = v.estado_hojas()
        v.booklet_section.set_hoja("a3")
        self.assertNotEqual(v.estado_hojas(), antes)
        v.booklet_section.set_type_index(0)
        v.on_sheet_preview_requested(False)
        self.generar()
        hojas = PdfReader(self.ruta("libro_booklet.pdf")).pages
        self.assertEqual(len(hojas), 4)
        self.assertAlmostEqual(float(hojas[0].mediabox.width) / 72 * 25.4, 420, delta=0.5)
    
    def test_configuracion_sin_hoja_es_a4(self):
        """Las guardadas antes de que existiera la A3"""
        ruta = self.ruta("vieja.json")
        json.dump({"tipo": 1, "patron": 3}, open(ruta, "w"))
        self.ventana.booklet_section.set_hoja("a3")
        with self.elegir_para_abrir(ruta):
            self.ventana.abrir_guardado()
        seccion = self.ventana.booklet_section
        self.assertEqual((seccion.get_hoja(), seccion.get_formato(), seccion.get_firma()), ("a4", "A6", 32))


class TestGuardar(PruebaVentana):
    def configurar(self):
        """Cambia todas las opciones de su valor inicial"""
        tapa = self.ruta("tapa.png")
        Image.new("RGB", (50, 50), "blue").save(tapa)
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.booklet_section.set_hoja("a3")
        v.booklet_section.set_type_index(1)
        v.booklet_section.set_pattern_index(2)
        v.blank_insertion_config.modules = [{"cantidad": 2, "pagina": 3, "lado": "antes", "inversa": True}]
        v.blank_insertion_config.tapa.update(archivo=tapa, adjustment={"scale": 1.4})
        v.blank_insertion_config.contratapa.update(plantilla={"titulo": "Hola", "imagen": tapa, "foto_autor": tapa})
        v.blank_insertion_config.lomo.update(agregar=True, ancho=7.5, hoja="a3")
        v.page_numbering_config.start_number = 9
        v.pages_exclusion_config.excluded_pages = [2]
        for casilla in ("exclusion", "modules", "covers", "numbering"):
            getattr(v.pages_section, f"set_{casilla}_enabled")(True)
        v.output_section.set_opciones({
            "cut_line": False, "fold_line": False, "bordes": True, "separar_caras": True,
            "reverso_al_reves": False, "abrir_pdf": False, "salida_tapas": {"tapas": "aparte", "lomo_al_final": True, "lomo_aparte": False}
        })
        v.adjustment_config.update(rotation=90, x=5)
        return tapa
    
    def test_configuracion_completa(self):
        self.configurar()
        ruta = self.ruta("c.json")
        with self.elegir_para_guardar(ruta):
            self.ventana.guardar_configuracion()
        texto = open(ruta, encoding="utf-8").read()
        self.assertNotIn("tapa.png", texto)
        self.assertNotIn("libro.pdf", texto)
        
        otra = self.nueva_ventana()
        with self.elegir_para_abrir(ruta):
            otra.abrir_guardado()
        self.assertEqual(otra.reunir_opciones(False), self.ventana.reunir_opciones(False))
        self.assertTrue(otra.pages_section.is_numbering_enabled())
        self.assertEqual(self.avisos, [])
    
    def test_configuracion_conserva_los_archivos_abiertos(self):
        tapa = self.configurar()
        ruta = self.ruta("c.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            self.ventana.guardar_configuracion()
            self.ventana.abrir_guardado()
        self.assertEqual(self.ventana.file_path, self.pdf)
        self.assertEqual(self.ventana.blank_insertion_config.tapa["archivo"], tapa)
        for clave in ("imagen", "foto_autor"):
            self.assertEqual(self.ventana.blank_insertion_config.contratapa["plantilla"][clave], tapa)
    
    def test_proyecto(self):
        self.configurar()
        ruta = self.ruta("p.json")
        with self.elegir_para_guardar(ruta):
            self.ventana.guardar_proyecto()
        self.ventana.booklet_section.set_pattern_index(1)
        self.ventana.guardar_proyecto()  # Ya tiene nombre: no pregunta
        self.assertIn("p.json", self.ventana.windowTitle())
        
        # Funciona aunque se mueva la carpeta completa
        movida = self.ruta("movida")
        os.mkdir(movida)
        for nombre in ("p.json", "libro.pdf", "tapa.png"):
            shutil.move(self.ruta(nombre), movida)
        otra = self.nueva_ventana()
        with self.elegir_para_abrir(os.path.join(movida, "p.json")):
            otra.abrir_guardado()
        self.assertEqual(self.avisos, [])
        self.assertEqual(otra.total_paginas_original, 6)
        self.assertEqual(otra.booklet_section.get_pattern_index(), 1)
        self.assertEqual(otra.adjustment_config["rotation"], 90)
        self.assertEqual(os.path.dirname(otra.blank_insertion_config.tapa["archivo"]), movida)
        
        os.remove(os.path.join(movida, "tapa.png"))
        with self.elegir_para_abrir(os.path.join(movida, "p.json")):
            otra.abrir_guardado()
        self.assertEqual(self.avisos[-1][1], "Faltan archivos")
        self.assertEqual(self.avisos[-1][2].count("tapa.png"), 1)
    
    def test_archivos_incompatibles(self):
        ruta = self.ruta("mal.json")
        for contenido in ("{", "[1, 2]", '{"otra": 1}', "", '"texto"'):
            with self.subTest(contenido=contenido), self.elegir_para_abrir(ruta):
                open(ruta, "w").write(contenido)
                self.ventana.abrir_guardado()
                self.assertEqual(self.avisos.pop()[1], "Archivo incompatible")
    
    def test_archivo_parcialmente_incompatible(self):
        ruta = self.ruta("medio.json")
        json.dump({"tipo": 2, "patron": "x", "numbering": {"enabled": 5, "start_number": 7}, "bordes": True}, open(ruta, "w"))
        for respuesta, tipo in ((QMessageBox.StandardButton.Cancel, 0), (QMessageBox.StandardButton.Ok, 2)):
            preguntas = []
            with self.elegir_para_abrir(ruta), mock.patch.object(
                QMessageBox, "question", lambda *a: preguntas.append(a[2]) or respuesta
            ):
                self.ventana.abrir_guardado()
            self.assertIn("patrón", preguntas[0])
            self.assertIn("numeración", preguntas[0])
            self.assertEqual(self.ventana.booklet_section.get_type_index(), tipo)
        self.assertEqual(self.ventana.page_numbering_config.start_number, 7)
        self.assertTrue(self.ventana.output_section.border_checkbox.isChecked())
    
    def test_configuracion_de_versiones_anteriores(self):
        ruta = self.ruta("vieja.json")
        json.dump({
            "tipo": 0, "patron": 3, "cut_line": False, "fold_line": True, "modules_enabled": True,
            "blank_insertion": {
                "modules": [{"despues_de": 0, "cantidad": 2, "inversa": False}],
                "tapa": {"agregar": True, "pagina_blanco_despues": True}, "contratapa": {"agregar": False}
            }
        }, open(ruta, "w"))
        self.ventana.pdf_section.abrir(self.pdf)
        with self.elegir_para_abrir(ruta):
            self.ventana.abrir_guardado()
        self.assertEqual(self.avisos, [])
        self.assertEqual(self.ventana.total_paginas_final, 8)
        self.assertEqual(self.ventana.prepare_pages_for_booklet()[0][0].info["tipo_pagina"], "blanca")


class TestPartes(PruebaVentana):
    """Guardar y abrir solo una parte"""
    configurar = TestGuardar.configurar
    
    def guardar(self, nombre, *partes):
        self.partes = partes or None
        with self.elegir_para_guardar(self.ruta(nombre)):
            self.ventana.guardar_configuracion()
        return json.load(open(self.ruta(nombre), encoding="utf-8"))
    
    def abrir(self, ventana, nombre, *partes, proyecto=False):
        self.partes = partes or None
        with self.elegir_para_abrir(self.ruta(nombre)):
            ventana.abrir_guardado()
    
    def test_solo_los_datos_del_libro(self):
        tapa = self.configurar()
        guardado = self.guardar("d.json", "datos", "archivos")
        self.assertEqual(set(guardado), {"partes", "blank_insertion"})
        self.assertEqual(guardado["blank_insertion"], {"libro": {"titulo": "Hola", "imagen": tapa, "foto_autor": tapa}})
        
        otra = self.nueva_ventana()
        otra.booklet_section.set_type_index(2)
        otra.blank_insertion_config.tapa["plantilla"] = {"plantilla": "minimal", "titulo": "Viejo", "color_fondo": "#123456"}
        antes = otra.reunir_opciones(True)
        self.abrir(otra, "d.json")
        self.assertEqual(list(self.dialogo_partes.casillas), ["datos", "archivos"])
        self.assertIn("Hola", self.dialogo_partes.casillas["datos"].text())
        plantilla = otra.blank_insertion_config.tapa["plantilla"]
        self.assertEqual((plantilla["titulo"], plantilla["imagen"]), ("Hola", tapa))
        self.assertEqual((plantilla["plantilla"], plantilla["color_fondo"]), ("minimal", "#123456"))
        despues = otra.reunir_opciones(True)
        for datos in (antes, despues):
            datos.pop("blank_insertion")
        self.assertEqual(antes, despues)
    
    def test_solo_el_diseno(self):
        self.ventana.blank_insertion_config.tapa["plantilla"] = {"plantilla": "minimal", "titulo": "A", "color_fondo": "#123456"}
        self.assertNotIn("titulo", json.dumps(self.guardar("t.json", "tapas")))
        otra = self.nueva_ventana()
        otra.blank_insertion_config.libro = {"plantilla": "clasica", "titulo": "B", "color_fondo": "#ffffff"}
        self.abrir(otra, "t.json")
        for datos in (otra.blank_insertion_config.tapa["plantilla"], otra.blank_insertion_config.libro):
            self.assertEqual(datos, {"plantilla": "minimal", "titulo": "B", "color_fondo": "#123456"})
    
    def test_cada_parte_no_toca_las_demas(self):
        """Guardando todo y abriendo de a una parte, al final queda todo igual"""
        self.configurar()
        self.partes = list(modulo.PARTES)
        self.guardar("todo.json", *modulo.PARTES)
        otra, inicial = self.nueva_ventana(), self.nueva_ventana().reunir_opciones(True)
        for parte in ("libro", "ajuste", "paginas", "exclusion", "numeracion", "salida"):
            with self.subTest(parte=parte):
                sola = self.nueva_ventana()
                self.abrir(sola, "todo.json", parte)
                claves = modulo.PARTES[parte][1]
                quedo = sola.reunir_opciones(True)
                for clave, valor in inicial.items():
                    if clave not in claves and clave != "blank_insertion":
                        self.assertEqual(quedo[clave], valor, clave)
            self.abrir(otra, "todo.json", parte)
        self.abrir(otra, "todo.json", "tapas", "datos", "archivos")
        self.abrir(otra, "todo.json", "pdf")
        # Abrir un PDF, como siempre, limpia los ajustes de página
        self.abrir(otra, "todo.json", "ajuste")
        self.assertEqual(otra.reunir_opciones(True), self.ventana.reunir_opciones(True))
        self.assertEqual(self.avisos, [])
    
    def test_no_duplica_las_insertadas(self):
        otro = crear_pdf(self.carpeta, 2, "otro.pdf")
        self.ventana.blank_insertion_config.modules = [{"archivo": otro, "paginas": "", "pagina": 1, "lado": "despues"}]
        self.guardar("n.json", "numeracion", "paginas")
        for partes in (("numeracion",), ("numeracion", "paginas")):
            self.abrir(self.ventana, "n.json", *partes)
            self.assertEqual(len(self.ventana.blank_insertion_config.modules), 1)
    
    def test_configuracion_sin_datos_no_borra_los_cargados(self):
        self.guardar("v.json")
        self.ventana.blank_insertion_config.libro = {"titulo": "Cargado"}
        self.abrir(self.ventana, "v.json")
        self.assertFalse(self.dialogo_partes.casillas["datos"].isChecked())
        self.assertEqual(self.ventana.blank_insertion_config.libro["titulo"], "Cargado")
    
    def test_proyecto_en_partes(self):
        self.configurar()
        ruta = self.ruta("p.json")
        self.partes = ("datos", "libro", "pdf", "archivos")
        with self.elegir_para_guardar(ruta):
            self.ventana.guardar_proyecto()
        self.partes = ()
        self.ventana.guardar_proyecto()  # Sin preguntar, guarda las mismas
        self.assertEqual(json.load(open(ruta, encoding="utf-8"))["partes"], ["datos", "libro", "archivos", "pdf"])
        # Si se abre una parte sola, Ctrl+S no puede pisar el proyecto
        otra = self.nueva_ventana()
        self.abrir(otra, "p.json", "datos", proyecto=True)
        self.assertIsNone(otra.ruta_proyecto)
        self.assertEqual(otra.file_path, "")
        self.abrir(otra, "p.json", proyecto=True)
        self.assertEqual((otra.ruta_proyecto, otra.file_path), (ruta, self.pdf))
        self.assertEqual(otra.partes_proyecto, ["datos", "libro", "archivos", "pdf"])
    
    def test_cancelar_no_cambia_nada(self):
        self.configurar()
        self.guardar("c.json", *modulo.PARTES)
        otra = self.nueva_ventana()
        antes = otra.reunir_opciones(True)
        with mock.patch.object(modulo.PartsDialog, "exec", lambda d: False), self.elegir_para_abrir(self.ruta("c.json")):
            otra.abrir_guardado()
            otra.abrir_guardado()
        self.assertEqual(otra.reunir_opciones(True), antes)
    
    def test_no_pisa_el_pdf(self):
        self.ventana.pdf_section.abrir(self.pdf)
        with self.elegir_para_guardar(self.pdf):
            self.ventana.guardar_configuracion()
        self.assertEqual(self.avisos[-1][1], "Advertencia")
        self.assertEqual(len(PdfReader(self.pdf).pages), 6)


class TestDatosDelLibro(PruebaVentana):
    def dialogo(self, config=None):
        from ui.dialogs import BlankInsertionDialog
        return BlankInsertionDialog(config or {}, self.ventana, trabajos=self.ventana.trabajos)
    
    def test_no_se_pierden_sin_plantilla(self):
        """Cargar los datos sin elegir "Crear con plantilla" y aceptar los borraba"""
        dialogo = self.dialogo()
        dialogo.campos["titulo"].setText("Mío")
        dialogo.accept()
        self.ventana.blank_insertion_config.from_dict(dialogo.result)
        ruta = self.ruta("p.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            self.ventana.guardar_proyecto()
            otra = self.nueva_ventana()
            otra.abrir_guardado()
        nuevo = self.dialogo(otra.blank_insertion_config.get_config_dict())
        self.assertEqual(nuevo.campos["titulo"].text(), "Mío")
        self.assertFalse(nuevo.radio_plantilla.isChecked())
    
    def test_guardar_y_abrir_desde_la_ventana(self):
        foto = self.ruta("foto.png")
        Image.new("RGB", (50, 50), "blue").save(foto)
        uno = self.dialogo()
        uno.campos["titulo"].setText("Uno")
        uno.campos["texto_contratapa"].setPlainText("Dos\nrenglones")
        uno.set_imagen(foto)
        uno.casillas["titulo", "contratapa"].setChecked(True)
        ruta = self.ruta("datos.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            uno.guardar_datos()
            dos = self.dialogo()
            dos.campos["autor"].setText("De otro libro")
            color = dos.datos["color_fondo"] = "#123456"
            dos.abrir_datos()
        self.assertEqual(self.avisos.pop()[1], "Datos guardados")
        self.assertEqual(self.avisos, [])
        self.assertEqual(dos.datos, {**uno.datos, "color_fondo": color})
        self.assertEqual(dos.campos["texto_contratapa"].toPlainText(), "Dos\nrenglones")
        self.assertEqual(dos.campos["autor"].text(), "")
        self.assertTrue(dos.casillas["titulo", "contratapa"].isChecked())
    
    def menu(self, dialogo, clave="imagen"):
        """Abre el menú de una imagen: {texto: acción}"""
        (dialogo.btn_archivo if clave == "cara" else dialogo.botones_imagen[clave][0]).click()
        self.addCleanup(dialogo.menu_imagen.close)
        return {a.text(): a for a in dialogo.menu_imagen.actions() if a.text()}
    
    def test_imagenes_a_mano(self):
        """Se puede ir y volver entre la foto del autor y las que ya se usaron, sin buscarlas de nuevo"""
        rutas = {n: self.ruta(n + ".png") for n in ("autor", "otra", "cara")}
        for ruta in rutas.values():
            Image.new("RGB", (60, 80), "blue").save(ruta)
        d = self.dialogo({"tapa": {"archivo": rutas["cara"], "origen": "archivo"}, "contratapa": {"archivo": self.pdf}})
        d.set_imagen(rutas["autor"], "foto_autor")
        with self.elegir_para_abrir(rutas["otra"]):
            self.assertEqual(list(self.menu(d)), ["Foto del autor", "cara.png", "Elegir un archivo..."])  # Los PDF no sirven
            d.menu_imagen.actions()[-1].trigger()
        self.assertEqual(d.datos["imagen"], rutas["otra"])
        d.datos["ajuste_imagen"] = {"scale": 2}
        self.menu(d)["Foto del autor"].trigger()
        self.assertEqual((d.datos["imagen"], d.datos["ajuste_imagen"]), (rutas["autor"], {}))
        opciones = self.menu(d)
        self.assertEqual(list(opciones), ["Foto del autor (en uso)", "otra.png", "cara.png", "Elegir un archivo..."])
        opciones["otra.png"].trigger()
        self.assertEqual(d.datos["imagen"], rutas["otra"])
        d.set_imagen(None)
        self.assertIn("otra.png", self.menu(d))
        
        # Se guarda con los datos, pero solo si se guardan las rutas; una borrada no se ofrece
        with self.elegir_para_guardar(self.ruta("d.json")), self.elegir_para_abrir(self.ruta("d.json")):
            d.guardar_datos()
            e = self.dialogo()
            e.abrir_datos()
        self.assertIn("otra.png", self.menu(e))
        os.remove(rutas["otra"])
        self.assertNotIn("otra.png", self.menu(e))
        config = self.ventana.blank_insertion_config
        d.accept()
        config.from_dict(d.result)
        self.assertNotIn("otras_imagenes", config.to_dict(include_files=False)["libro"])
    
    def test_imagenes_desde_cada_cara(self):
        """Tapa, contratapa y lomo muestran las mismas imágenes; la casilla vale solo para esa cara"""
        ruta = self.imagen("una.png")
        d = self.dialogo({"tapa": {"origen": "plantilla", "plantilla": {"plantilla": "miniaturas"}}})
        for cara in ("tapa", "contratapa", "lomo"):
            d.elegir_cara(cara)
            if cara != "lomo":
                d.radio_plantilla.setChecked(True)
            self.assertFalse(d.grupo_imagenes.isHidden())
            self.assertTrue(d.grupo_imagenes.isEnabled() and d.contenido.isEnabled())  # El lomo no está agregado
            self.assertTrue(d.casillas_en_cara["imagen"].text().endswith(cara))
            self.assertEqual(d.casillas_en_cara["foto_autor"].isEnabled(), cara == "contratapa")
        self.assertFalse(d.grupo_lomo.isEnabled())
        with self.elegir_para_abrir(ruta):
            d.botones_en_cara["imagen"][0].click()
        self.assertEqual(d.datos["imagen"], ruta)
        self.assertEqual(d.botones_imagen["imagen"][0].text(), d.botones_en_cara["imagen"][0].text())
        d.casillas_en_cara["imagen"].setChecked(False)
        self.assertEqual(sorted(d.datos["lugares"]["imagen"]), ["contratapa", "tapa"])
        self.assertFalse(d.casillas["imagen", "lomo"].isChecked())
        d.elegir_cara("tapa")
        self.assertTrue(d.casillas_en_cara["imagen"].isChecked())
        d.botones_en_cara["imagen"][1].click()
        self.assertIsNone(d.datos["imagenes_caras"]["tapa"]["imagen"])
        self.assertEqual(d.datos["imagen"], ruta)  # La contratapa la sigue mostrando
        d.radio_archivo.setChecked(True)
        self.assertTrue(d.grupo_imagenes.isHidden())
    
    def con_plantilla(self, diseno="miniaturas"):
        """Tapa y contratapa con plantilla, y las dos muestran la imagen"""
        return self.dialogo({c: {"origen": "plantilla", "plantilla": {"plantilla": diseno}} for c in ("tapa", "contratapa")})
    
    def en_cara(self, dialogo, cara, clave="imagen"):
        """Menú de una imagen desde la pestaña de una cara"""
        dialogo.elegir_cara(cara)
        dialogo.botones_en_cara[clave][0].click()
        self.addCleanup(dialogo.menu_imagen.close)
        return {a.text(): a for a in dialogo.menu_imagen.actions() if a.text()}
    
    def color(self, dialogo, cara):
        """Color en el medio de la imagen de una cara, como se va a imprimir"""
        datos = dialogo.armar_resultado()[cara]["plantilla"]
        x, y, ancho, alto = elemento_imagen(datos, cara)["caja"]
        return generar_cara(datos, cara).getpixel((int((x + ancho / 2) * 1654 / 210), int((y + alto / 2) * 1654 / 210)))
    
    def test_imagen_distinta_en_cada_cara(self):
        """Cambiar la de la contratapa cambiaba también la de la tapa"""
        roja, verde, azul = (self.imagen(f"{c}.png", c) for c in ("red", "lime", "blue"))
        d = self.con_plantilla()
        for cara, ruta in (("tapa", roja), ("contratapa", verde)):
            d.elegir_cara(cara)
            with self.elegir_para_abrir(ruta):
                d.seleccionar_imagen("imagen", cara)
        self.assertEqual([self.color(d, c) for c in ("tapa", "contratapa")], [(255, 0, 0), (0, 255, 0)])
        self.assertEqual(d.botones_en_cara["imagen"][0].text(), "lime.png  ▾")
        self.assertEqual(d.botones_imagen["imagen"][0].text(), "red.png  ▾")
        d.elegir_pestana("libro")
        self.assertIn("Con imágenes propias: contratapa", d.label_aviso.text())
        d.set_imagen(azul)  # Desde los datos del libro: la que tiene la suya no cambia
        self.assertEqual([self.color(d, c) for c in ("tapa", "contratapa")], [(0, 0, 255), (0, 255, 0)])
        self.assertTrue(d.lo_usa_el_libro(verde))
        self.avisos.clear()
        
        # Se guarda y se abre; sin rutas, no queda ninguna, y al abrirlo así se conservan las que había
        config = self.ventana.blank_insertion_config
        d.accept()
        config.from_dict(d.result)
        self.assertIn(verde, [lugar[clave] for lugar, clave in config.archivos()])
        self.assertIn(verde, config.archivos_del_libro(True, False))
        sin_rutas = config.to_dict(include_files=False)
        self.assertNotIn("lime.png", json.dumps(sin_rutas))
        otra = type(config)()
        otra.from_dict(sin_rutas)
        otra.conservar_archivos(config)
        for guardada in (config, otra):
            e = self.dialogo(json.loads(json.dumps(guardada.get_config_dict())))
            self.assertEqual([self.color(e, c) for c in ("tapa", "contratapa")], [(0, 0, 255), (0, 255, 0)])
        
        # Se puede volver a la del libro; y quitarla en una no la saca de la otra
        self.en_cara(e, "contratapa")["La misma que el resto del libro"].trigger()
        self.assertEqual(self.color(e, "contratapa"), (0, 0, 255))
        self.assertNotIn("La misma que el resto del libro", self.en_cara(e, "contratapa"))
        self.assertIn("lime.png", self.en_cara(e, "contratapa"))
        e.elegir_cara("tapa")
        e.botones_en_cara["imagen"][1].click()
        self.assertNotEqual(self.color(e, "tapa"), (0, 0, 255))
        self.assertEqual(self.color(e, "contratapa"), (0, 0, 255))
        e.restablecer("tapa")
        self.assertEqual(e.datos["imagenes_caras"], {})
    
    def test_ajuste_distinto_en_cada_cara(self):
        d = self.con_plantilla()
        d.set_imagen(self.imagen("red.png", "red"))
        d.elegir_cara("tapa")
        d.ajuste.mover(60, 0)
        self.assertNotEqual(self.color(d, "tapa"), (255, 0, 0))
        self.assertEqual(self.color(d, "contratapa"), (255, 0, 0))
        d.elegir_cara("contratapa")
        self.assertEqual(d.ajuste.config["x"], 0)
        d.elegir_cara("tapa")
        self.assertEqual(d.ajuste.config["x"], 60)
        d.elegir_pestana("libro")
        d.set_imagen(self.imagen("lime.png", "lime"))  # El ajuste era para la otra
        self.assertEqual(self.color(d, "tapa"), (0, 255, 0))
    
    def test_si_ninguna_otra_la_muestra_es_la_del_libro(self):
        """Así los datos del libro no quedan con una imagen que ya no se ve en ningún lado"""
        d = self.con_plantilla("clasica")  # Solo la tapa tiene lugar para la imagen
        una, otra = self.imagen("una.png"), self.imagen("otra.png")
        for ruta in (una, otra):
            d.elegir_cara("tapa")
            d.set_imagen(ruta, "imagen", "tapa")
        self.assertEqual((d.datos["imagen"], d.datos["imagenes_caras"]), (otra, {}))
        d.elegir_cara("contratapa")
        d.set_imagen(una, "imagen", "contratapa")
        self.assertEqual(d.datos["imagen"], otra)
        
        # Si mientras se descarga se mira otra cara, llega a la que la pidió
        d = self.con_plantilla()
        d.set_imagen(una)
        d.busqueda.update(libro={
            "obra": {"covers": [7]}, "autores": [], "ediciones": [], "wikipedia": {}
        }, edicion=-1, miniaturas={})
        with mock.patch("ui.dialogs.insertion_dialog.guardar_imagenes", lambda imagenes, _: {u: otra for u in imagenes}):
            self.en_cara(d, "tapa")["Portada encontrada en internet"].trigger()
            d.elegir_cara("contratapa")
            self.assertTrue(d.botones_en_cara["imagen"][0].isEnabled())
            esperar(self.ventana, lambda: not d.trayendo)
        self.assertEqual((d.datos["imagen"], d.datos["imagenes_caras"]["tapa"]["imagen"]), (una, otra))
        self.assertNotIn("contratapa", d.datos["imagenes_caras"])
    
    def test_imagen_del_libro_como_tapa_entera(self):
        """Con "Usar una imagen o PDF" se ofrecen las del libro y la portada de internet, solo para esa cara"""
        libro, autor, traida = self.imagen("libro.png"), self.imagen("autor.png"), self.imagen("Uno - tapa.png")
        d = self.dialogo()
        d.elegir_cara("tapa")
        d.set_imagen(libro)
        d.set_imagen(autor, "foto_autor")
        d.busqueda.update(libro={
            "obra": {"covers": [7]}, "autores": [], "ediciones": [], "wikipedia": {}
        }, edicion=-1, miniaturas={})
        fijas = ["Portada encontrada en internet", "Imagen del libro", "Foto del autor", "Elegir un archivo o PDF..."]
        self.assertEqual(list(self.menu(d, "cara")), fijas)
        antes = copy.deepcopy(d.datos)
        with mock.patch("ui.dialogs.insertion_dialog.guardar_imagenes", lambda imagenes, _: {u: traida for u in imagenes}):
            self.menu(d, "cara")["Portada encontrada en internet"].trigger()
            self.assertFalse(d.btn_archivo.isEnabled())
            d.elegir_cara("contratapa")  # Aunque se cambie de cara, va a la que la pidió
            self.assertTrue(d.btn_archivo.isEnabled())
            esperar(self.ventana, lambda: d.caras["tapa"]["archivo"])
        self.assertEqual((d.caras["tapa"]["archivo"], d.caras["contratapa"]["archivo"]), (traida, None))
        self.assertEqual(d.datos, antes)
        self.assertEqual(list(self.menu(d, "cara")), fijas)  # Ya descargada, sirve también para la otra
        self.menu(d, "cara")["Portada encontrada en internet"].trigger()
        self.assertEqual(d.caras["contratapa"]["archivo"], traida)
        d.elegir_cara("tapa")
        d.ajuste.mover(10, 5)
        ajuste = dict(d.caras["tapa"]["adjustment"])
        self.menu(d, "cara")["Imagen del libro"].trigger()
        self.assertEqual((d.caras["tapa"]["archivo"], d.caras["tapa"]["adjustment"]), (libro, {}))
        self.menu(d, "cara")["Portada encontrada en internet"].trigger()
        self.assertEqual(d.caras["tapa"]["adjustment"], ajuste)  # Vuelve como estaba
        self.menu(d, "cara")["Olvidar las otras"].trigger()
        self.assertEqual(d.caras["tapa"]["otros_archivos"], [])
    
    def test_foto_del_autor_a_mano(self):
        """Como la imagen: las que ya se usaron, la de internet o un archivo; cada una con su lista"""
        una, otra, traida = (self.ruta(n) for n in ("una.png", "otra.png", "Uno - autor.png"))
        for ruta in (una, otra, traida):
            Image.new("RGB", (60, 80), "blue").save(ruta)
        d = self.dialogo()
        with self.elegir_para_abrir(una):
            d.botones_imagen["foto_autor"][0].click()  # Sin nada a mano, directo
        self.assertEqual(d.datos["foto_autor"], una)
        d.set_imagen(otra)
        d.busqueda.update(libro={
            "obra": {}, "autores": [], "ediciones": [], "wikipedia": {"foto": "https://ejemplo.com/f.jpg"}
        }, edicion=-1, miniaturas={})
        self.assertEqual(
            list(self.menu(d, "foto_autor")), ["Foto encontrada en internet", "una.png (en uso)", "Elegir un archivo..."]
        )
        self.assertNotIn("Portada encontrada en internet", self.menu(d))
        with mock.patch("ui.dialogs.insertion_dialog.guardar_imagenes", lambda imagenes, _: {d: traida for d in imagenes}):
            self.menu(d, "foto_autor")["Foto encontrada en internet"].trigger()
            esperar(self.ventana, lambda: d.datos["foto_autor"] == traida)
        self.assertEqual(d.datos["imagen"], otra)  # La de la tapa no se toca
        # Ya traída, sigue en la lista: también desde las caras, y aunque se la haya traído al buscar el libro
        for cara in ("tapa", "contratapa", "lomo"):
            d.elegir_cara(cara)
            d.botones_en_cara["foto_autor"][0].click()
            self.assertEqual(
                [a.text() for a in d.menu_imagen.actions() if a.text()],
                ["Foto encontrada en internet (en uso)", "una.png", "Elegir un archivo..."]
            )
            d.menu_imagen.close()
        d.datos["otras_fotos"] = []
        self.assertEqual(
            list(self.menu(d, "foto_autor")), ["Foto encontrada en internet (en uso)", "Elegir un archivo..."]
        )
        d.datos["otras_fotos"] = [una]
        self.menu(d, "foto_autor")["una.png"].trigger()
        self.assertEqual((d.datos["foto_autor"], d.datos["otras_fotos"], d.datos["otras_imagenes"]), (una, [traida], []))
    
    def test_escala_arriba_del_giro(self):
        from ui.widgets.image_adjust_panel import ImageAdjustPanel
        panel = ImageAdjustPanel()
        filas = {clave: panel.layout().getItemPosition(panel.layout().indexOf(panel.controles[clave][0]))[0] for clave in panel.controles}
        self.assertLess(filas["scale"], filas["rotation"])
    
    def test_sin_nada_a_mano_va_directo_al_archivo(self):
        d = self.dialogo()
        foto = self.ruta("f.png")
        Image.new("RGB", (60, 80), "blue").save(foto)
        with self.elegir_para_abrir(foto):
            d.botones_imagen["imagen"][0].click()
        self.assertEqual(d.datos["imagen"], foto)
    
    def test_tapa_encontrada_en_internet(self):
        """Se ofrece la primera del último libro buscado; se trae al elegirla y después queda a mano"""
        ruta = self.ruta("Uno - tapa.png")
        Image.new("RGB", (60, 80), "green").save(ruta)
        libro = {"obra": {"covers": [7]}, "autores": [], "ediciones": [{"covers": [5]}, {"covers": [9]}], "wikipedia": {}}
        d = self.dialogo()
        d.busqueda.update(libro=libro, edicion=1, miniaturas={})
        pedidas = []
        with mock.patch("ui.dialogs.insertion_dialog.guardar_imagenes", lambda imagenes, carpeta: pedidas.extend(imagenes) or {
            direccion: ruta for direccion in imagenes
        }):
            self.menu(d)["Portada encontrada en internet"].trigger()
            esperar(self.ventana, lambda: d.datos["imagen"])
        self.assertEqual(d.datos["imagen"], ruta)
        self.assertIn("/9.jpg", pedidas[0])  # La de la edición elegida
        self.assertTrue(d.botones_imagen["imagen"][0].isEnabled())
        d.set_imagen(None)
        self.assertEqual(list(self.menu(d)), ["Portada encontrada en internet", "Elegir un archivo..."])
        
        def fallar(*_):
            raise OSError("sin conexión")
        os.remove(ruta)
        with mock.patch("ui.dialogs.insertion_dialog.guardar_imagenes", fallar):
            self.menu(d)["Portada encontrada en internet"].trigger()
            esperar(self.ventana, lambda: self.avisos)
        self.assertEqual(self.avisos[-1][1], "No se pudo traer")
        self.assertEqual(d.botones_imagen["imagen"][0].text(), "Seleccionar...  ▾")
    
    def test_al_abrir_los_datos_se_ve_la_imagen(self):
        """La cara sin archivo propio pasa a usar la plantilla; la que tiene uno queda como está"""
        foto, propia, ruta = self.ruta("foto.png"), self.ruta("propia.png"), self.ruta("datos.json")
        Image.new("RGB", (60, 80), "blue").save(foto)
        Image.new("RGB", (60, 80), "red").save(propia)
        uno = self.dialogo()
        uno.elegir_cara("tapa")
        uno.radio_plantilla.setChecked(True)
        uno.set_imagen(foto)
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            uno.guardar_datos()
            dos = self.dialogo({"contratapa": {"archivo": propia, "origen": "archivo"}})
            dos.abrir_datos()
            dos.accept()
        self.assertEqual((dos.caras["tapa"]["origen"], dos.caras["contratapa"]["origen"]), ("plantilla", "archivo"))
        self.assertEqual(crear_cara(dos.result["tapa"], "tapa").getpixel((826, 1490)), (0, 0, 255))
    
    def buscar(self, dialogo, result, caras, nuevo=False):
        """Reemplaza la ventana de búsqueda por lo que el usuario habría elegido; retorna sus argumentos"""
        from unittest import mock
        with mock.patch("ui.dialogs.insertion_dialog.BookSearchDialog") as busqueda:
            busqueda.return_value.exec.return_value = True
            busqueda.return_value.result, busqueda.return_value.caras = result, caras
            busqueda.return_value.libro_nuevo = nuevo
            dialogo.buscar_datos()
        return busqueda.call_args[0][:5]  # Sin el recuerdo: lo último son las caras propias
    
    def test_buscar_marca_la_plantilla(self):
        dialogo = self.dialogo()
        propias = self.buscar(dialogo, {"titulo": "Hallado"}, {"tapa": "plantilla", "contratapa": "plantilla"})[-1]
        self.assertEqual(propias, {})
        self.assertEqual(dialogo.campos["titulo"].text(), "Hallado")
        dialogo.elegir_cara("contratapa")
        self.assertTrue(dialogo.radio_plantilla.isChecked())
        dialogo.accept()
        self.assertEqual(dialogo.result["tapa"]["plantilla"]["titulo"], "Hallado")
    
    def test_buscar_con_imagen_completa(self):
        ruta, cuadrada = self.ruta("t.jpg"), self.ruta("c.png")
        Image.new("RGB", (300, 450), "red").save(ruta)
        Image.new("RGB", (3000, 3000), "blue").save(cuadrada)
        dialogo = self.dialogo()
        self.buscar(dialogo, {"foto_autor": cuadrada}, {"tapa": ruta, "contratapa": cuadrada})
        self.assertEqual(dialogo.caras["tapa"]["origen"], "archivo")
        self.assertEqual(dialogo.datos["foto_autor"], cuadrada)
        for cara in ("tapa", "contratapa"):  # Entran completas: agrandarlas es decisión del usuario
            self.assertEqual(dialogo.caras[cara]["adjustment"], {})
        self.assertIn("imagen de tapa es chica", dialogo.label_aviso.text())
        self.assertNotIn("imagen de contratapa es chica", dialogo.label_aviso.text())
        # Buscar de nuevo no propone cambiar lo que ya tiene archivo
        self.assertEqual(self.buscar(dialogo, {}, {})[-1], {"tapa": "archivo", "contratapa": "archivo"})
        self.assertEqual(dialogo.caras["tapa"]["archivo"], ruta)
    
    def test_la_imagen_empieza_encajada(self):
        foto = self.ruta("f.png")
        Image.new("RGB", (900, 300), "blue").save(foto)
        # Un libro guardado antes de esta opción sigue igual, hasta que se le cambia la imagen
        viejo = {"plantilla": "imagen", "titulo": "Viejo", "imagen": foto}
        dialogo = self.dialogo({"tapa": {"plantilla": viejo, "origen": "plantilla"}})
        self.assertFalse(dialogo.datos["imagen_entera"])
        dialogo.elegir_cara("tapa")
        self.assertTrue(dialogo.medidas_imagen()[-1])
        dialogo.set_imagen(foto)
        self.assertTrue(dialogo.datos["imagen_entera"])
        self.assertFalse(dialogo.medidas_imagen()[-1])
        self.assertEqual(dialogo.datos["ajuste_imagen"], {})
        dialogo.ajuste.ajustar("cubrir")  # Con el botón se puede llenar igual
        self.assertGreater(dialogo.datos["ajuste_imagen"]["scale"], 2)
        dialogo.ajuste.ajustar("encajar")
        self.assertAlmostEqual(dialogo.datos["ajuste_imagen"]["scale"], 1)
        dialogo.accept()
        self.assertTrue(dialogo.result["tapa"]["plantilla"]["imagen_entera"])
    
    def test_buscar_otro_libro_borra_lo_cargado(self):
        foto = self.ruta("f.png")
        Image.new("RGB", (50, 50), "blue").save(foto)
        for nuevo in (False, True):
            dialogo = self.dialogo()
            dialogo.campos["autor"].setText("Anterior")
            dialogo.campos["biografia"].setPlainText("De otro")
            dialogo.set_imagen(foto)
            dialogo.poner_archivo("tapa", foto)
            dialogo.datos["color_fondo"] = "#123456"
            self.buscar(dialogo, {"titulo": "Nuevo"}, {"tapa": "plantilla"}, nuevo)
            self.assertEqual(dialogo.campos["titulo"].text(), "Nuevo")
            self.assertEqual(dialogo.campos["autor"].text(), "" if nuevo else "Anterior")
            self.assertEqual(dialogo.campos["biografia"].toPlainText(), "" if nuevo else "De otro")
            self.assertEqual(dialogo.datos["imagen"], None if nuevo else foto)
            self.assertEqual(dialogo.caras["tapa"]["archivo"], None if nuevo else foto)
            self.assertEqual(dialogo.datos["color_fondo"], "#123456")
        self.assertTrue(os.path.exists(foto))
    
    def test_abrir_algo_sin_datos(self):
        ruta = self.ruta("c.json")
        json.dump({"tipo": 1}, open(ruta, "w"))
        dialogo = self.dialogo()
        dialogo.campos["titulo"].setText("Queda")
        with self.elegir_para_abrir(ruta):
            dialogo.abrir_datos()
        self.assertEqual(self.avisos[-1][1], "Sin datos")
        self.assertEqual(dialogo.datos["titulo"], "Queda")

    
    def imagen(self, nombre, color="blue"):
        Image.new("RGB", (300, 450), color).save(self.ruta(nombre))
        return self.ruta(nombre)
    
    def test_volver_a_la_imagen_anterior(self):
        """Traer una tapa de internet no olvida la que se había elegido, ni su ajuste"""
        local, internet = self.imagen("local.png"), self.imagen("internet.png", "red")
        dialogo = self.dialogo()
        dialogo.show()
        with self.elegir_para_abrir(local):
            dialogo.seleccionar_archivo()
        dialogo.ajuste.mover(10, 5)
        ajuste = dict(dialogo.caras["tapa"]["adjustment"])
        self.buscar(dialogo, {}, {"tapa": internet})
        self.assertEqual(dialogo.caras["tapa"]["archivo"], internet)
        dialogo.elegir_cara("tapa")
        opciones = self.menu(dialogo, "cara")
        self.assertEqual(list(opciones), ["internet.png (en uso)", "local.png", "Olvidar las otras", "Elegir un archivo o PDF..."])
        opciones["local.png"].trigger()
        self.assertEqual(dialogo.caras["tapa"]["archivo"], local)
        self.assertEqual(dialogo.caras["tapa"]["adjustment"], ajuste)
        self.assertEqual([o["archivo"] for o in dialogo.caras["tapa"]["otros_archivos"]], [internet])
        self.assertTrue(dialogo.lo_usa_el_libro(internet))  # Tampoco se puede pisar
        self.avisos.clear()
        dialogo.accept()
        
        # Se guarda con el proyecto. Si después falta la que no se usa, no molesta con un aviso
        self.ventana.blank_insertion_config.from_dict(dialogo.result)
        ruta = self.ruta("p.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            self.ventana.guardar_proyecto()
            os.remove(internet)
            otra = self.nueva_ventana()
            otra.abrir_guardado()
        self.assertEqual(self.avisos, [])
        self.assertEqual(otra.blank_insertion_config.tapa["otros_archivos"][0]["archivo"], internet)
        sin_rutas = otra.blank_insertion_config.to_dict(include_files=False)
        self.assertNotIn("otros_archivos", sin_rutas["tapa"])
        nuevo = self.dialogo(otra.blank_insertion_config.get_config_dict())
        nuevo.elegir_cara("tapa")
        nuevo.guardar("otros_archivos", [])
        self.assertEqual(nuevo.caras["tapa"]["otros_archivos"], [])
        self.assertEqual(nuevo.caras["tapa"]["archivo"], local)
    
    def test_la_busqueda_se_olvida_con_otro_libro(self):
        dialogo = self.dialogo()
        dialogo.campos["titulo"].setText("Uno")
        ruta = self.ruta("d.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            dialogo.guardar_datos()
            dialogo.busqueda["texto"] = "otro"
            dialogo.abrir_datos()
            self.assertEqual(dialogo.busqueda, {})
            for partes, queda in ((["libro"], {"texto": "otro"}), (["datos"], {})):
                self.ventana.ultima_busqueda["texto"] = "otro"
                self.ventana.abrir_partes(ruta, {"blank_insertion": {"libro": {"titulo": "Dos"}}}, partes)
                self.assertEqual(self.ventana.ultima_busqueda, queda)
    
    def test_otros_archivos_danados(self):
        config = self.ventana.blank_insertion_config
        config.from_dict({"tapa": {"otros_archivos": [1, {"x": 2}, {"archivo": "a.png"}]}, "contratapa": {"otros_archivos": 5}})
        self.assertEqual(config.tapa["otros_archivos"], [{"page_number": 1, "adjustment": {}, "archivo": "a.png"}])
        self.dialogo(config.get_config_dict())
    
    def test_recuerda_el_tamano_de_los_lados(self):
        dialogo = self.dialogo()
        dialogo.show()
        dialogo.resize(900, 600)  # La pantalla de las pruebas es chica
        dialogo.columnas.setSizes([500, 380])
        antes = dialogo.columnas.sizes()
        dialogo.columnas.setSizes([antes[0] - 110, antes[1] + 110])
        elegidos = dialogo.columnas.sizes()
        self.assertGreater(elegidos[1], antes[1] + 80)
        dialogo.reject()
        otro = self.dialogo()
        otro.show()
        self.assertEqual(otro.columnas.sizes(), elegidos)


class TestOtrasHojas(PruebaVentana):
    def test_carta_y_apaisado(self):
        from core.formatos import medida_libro
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.pages_section.set_covers_enabled(True)
        esperar(v)
        for hoja, formato in (("carta", "1/2 carta"), ("oficio", "1/4 oficio"), ("a4", "A6 apaisado")):
            with self.subTest(formato=formato):
                v.booklet_section.set_hoja(hoja)
                v.booklet_section.type_combo.setCurrentIndex(HOJAS_LIBRO[hoja].formatos.index(formato))
                ancho, alto = medida_libro(formato)
                esperar(v, lambda: v.fuente.imagen(1) is not None)
                pagina = v.fuente.imagen(1)
                self.assertAlmostEqual(pagina.height / pagina.width, alto / ancho, delta=0.01)
                self.assertAlmostEqual(v.preview_section.viewer.pages[0].size[1] / 420, alto / ancho, delta=0.01)
                v.preview_section.sheet_viewer.rad_real.setChecked(True)
                v.on_sheet_preview_requested(False)
                esperar(v)
                v.procesar_pdf(sobrescribir=True)
                esperar(v)
                self.assertEqual(self.avisos.pop()[0], "information")
        # Al volver a una hoja común, el libro más parecido
        v.booklet_section.set_hoja("a3")
        self.assertEqual(v.booklet_section.get_formato(), "A7 apaisado")
    
    def test_se_guarda_en_el_proyecto(self):
        self.ventana.booklet_section.set_hoja("oficio")
        self.ventana.booklet_section.set_type_index(4)
        ruta = self.ruta("o.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            self.ventana.guardar_proyecto()
            otra = self.nueva_ventana()
            otra.abrir_guardado()
        self.assertEqual(otra.booklet_section.get_formato(), "1/4 oficio apaisado")


class TestPestanasDeTapas(PruebaVentana):
    def test_estilo_junto_a_las_caras(self):
        from ui.dialogs import BlankInsertionDialog
        d = BlankInsertionDialog({}, self.ventana, trabajos=self.ventana.trabajos)
        self.assertEqual(d.tabs.count(), 2)
        d.selector_cara.setCurrentIndex(1)
        self.assertEqual(d.cara, "contratapa")
        self.assertTrue(d.grupo_estilo.isHidden())
        d.radio_plantilla.setChecked(True)
        self.assertFalse(d.grupo_estilo.isHidden())
        d.tabs.setCurrentIndex(0)
        self.assertEqual((d.pestana, d.cara), ("libro", "contratapa"))
        d.tabs.setCurrentIndex(1)
        self.assertEqual((d.pestana, d.selector_cara.currentIndex()), ("contratapa", 1))
    
    def test_el_estilo_no_se_mueve(self):
        """Al pasar de una cara a otra queda en el mismo lugar, también si el lomo no se agrega"""
        from ui.dialogs import BlankInsertionDialog
        plantilla = {"plantilla": "clasica", "titulo": "Uno"}
        d = BlankInsertionDialog(
            {cara: {"origen": "plantilla", "plantilla": plantilla} for cara in ("tapa", "contratapa")}, self.ventana,
            trabajos=self.ventana.trabajos
        )
        d.show()
        lugares = set()
        for cara in ("tapa", "contratapa", "lomo"):
            d.elegir_cara(cara)
            app.processEvents()
            lugares.add((d.grupo_estilo.mapTo(d.panel, QPoint(0, 0)).y(), d.grupo_estilo.height()))
        self.assertEqual(len(lugares), 1)
        self.assertFalse(d.radio_archivo.isEnabled())  # El lomo no puede ser un archivo
        self.assertTrue(d.radio_plantilla.isChecked())
        d.elegir_cara("tapa")
        self.assertTrue(d.radio_archivo.isEnabled())
        d.reject()
    
    def test_ningun_control_queda_cortado(self):
        from PySide6.QtWidgets import QPushButton
        from ui.dialogs import BlankInsertionDialog
        d = BlankInsertionDialog({}, self.ventana, trabajos=self.ventana.trabajos)
        d.ancho_pantalla = lambda: 1920  # La de las pruebas es de 800
        d.show()
        d.columnas.setSizes([5000, 1])  # Todo lo que deje achicar los controles
        for pestana in ("libro", "tapa", "contratapa", "lomo"):
            d.elegir_pestana(pestana)
            app.processEvents()
            self.assertLessEqual(d.panel.minimumSizeHint().width(), d.scroll.viewport().width())
            for boton in d.panel.findChildren(QPushButton):
                if boton.isVisible():
                    self.assertGreaterEqual(boton.width(), boton.minimumSizeHint().width(), boton.text())


class TestPaletas(PruebaVentana):
    def setUp(self):
        super().setUp()
        from ui.dialogs import BlankInsertionDialog
        self.dialogo = BlankInsertionDialog({}, self.ventana, trabajos=self.ventana.trabajos)
        self.paletas = self.dialogo.paletas
        self.originales = self.colores()
    
    def colores(self):
        return {clave: self.dialogo.datos[clave] for clave in ("color_fondo", "color_texto", "color_acento")}
    
    def elegir(self, nombre):
        self.paletas.combo.setCurrentIndex(self.paletas.combo.findText(nombre))
        self.paletas.combo.activated.emit(self.paletas.combo.currentIndex())
    
    def cambiar_fondo(self, color):
        self.dialogo.datos["color_fondo"] = color
        self.dialogo.mostrar_controles()
    
    def test_elegir_y_volver(self):
        self.assertEqual(self.paletas.combo.currentText(), "Colores del diseño")
        self.cambiar_fondo("#010203")
        propios = self.colores()
        self.assertEqual(self.paletas.combo.currentText(), "Mis colores (sin guardar)")
        self.elegir("Mar")
        self.assertEqual(self.dialogo.datos["color_fondo"], "#0b3c5d")
        self.assertEqual(self.paletas.combo.currentText(), "Mar")
        self.elegir("Mis colores (sin guardar)")  # Probar una paleta no pierde lo que había
        self.assertEqual(self.colores(), propios)
        self.elegir("Colores del diseño")
        self.assertEqual(self.colores(), self.originales)
    
    def test_guardar_y_borrar(self):
        from unittest import mock
        from PySide6.QtWidgets import QInputDialog
        from ui.widgets.palette_picker import paletas_propias
        si = mock.patch.object(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
        no = mock.patch.object(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
        self.cambiar_fondo("#010203")
        with mock.patch.object(QInputDialog, "getText", lambda *a: (" Mía ", True)):
            self.paletas.guardar()
            self.assertEqual(self.paletas.combo.currentText(), "Mía")
            self.cambiar_fondo("#040506")
            with no:
                self.paletas.guardar()
            self.assertEqual(paletas_propias()["Mía"]["color_fondo"], "#010203")
        with mock.patch.object(QInputDialog, "getText", lambda *a: ("Mar", True)):
            self.paletas.guardar()
        self.assertEqual(self.avisos[-1][1], "Nombre en uso")
        
        from ui.dialogs import BlankInsertionDialog  # Queda para otros libros
        self.dialogo = BlankInsertionDialog({}, self.ventana, trabajos=self.ventana.trabajos)
        self.paletas = self.dialogo.paletas
        self.assertFalse(self.paletas.btn_borrar.isEnabled())
        self.elegir("Mía")
        self.assertEqual(self.dialogo.datos["color_fondo"], "#010203")
        with si:
            self.paletas.btn_borrar.click()
        self.assertEqual(paletas_propias(), {})
        self.assertEqual(self.dialogo.datos["color_fondo"], "#010203")
    
    def test_preferencias_danadas(self):
        from ui import preferencias
        from ui.widgets.palette_picker import paletas_propias
        for roto in ("{", "[]", '{"x": 1}', '{"x": {"color_fondo": "nada"}}'):
            preferencias.abrir().setValue("paletas", roto)
            self.assertEqual(paletas_propias(), {})
    
    def test_se_leen(self):
        """El texto y el acento contrastan con el fondo en todas las paletas"""
        from core.palettes import PALETAS
        
        def luz(color):
            partes = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            partes = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in partes]
            return 0.2126 * partes[0] + 0.7152 * partes[1] + 0.0722 * partes[2]
        
        def contraste(uno, otro):
            menor, mayor = sorted((luz(uno), luz(otro)))
            return (mayor + 0.05) / (menor + 0.05)
        
        for nombre, colores in PALETAS.items():
            with self.subTest(nombre=nombre):
                self.assertGreater(contraste(colores["color_fondo"], colores["color_texto"]), 7)
                self.assertGreater(contraste(colores["color_fondo"], colores["color_acento"]), 4.5)


if __name__ == "__main__":
    unittest.main()


class TestCarpetaInicial(PruebaVentana):
    def test_abrir_desde_la_ventana(self):
        """El botón de abrir lo guardado empieza en la carpeta recordada"""
        v, vistas = self.ventana, []
        v.pdf_section.check_recordar.setChecked(True)
        v.pdf_section.abrir(self.pdf)
        with self.elegir_para_guardar(self.ruta("p.json")):
            v.guardar_proyecto_como()
        otra = self.nueva_ventana()
        with mock.patch.object(QFileDialog, "getOpenFileName", lambda *a: vistas.append(a[2]) or (self.ruta("p.json"), "")):
            otra.pdf_section.btn_guardado.click()
        self.assertEqual(os.path.normpath(otra.file_path), os.path.normpath(self.pdf))
        self.assertEqual([os.path.normpath(carpeta) for carpeta in vistas], [os.path.normpath(self.carpeta)])
    
    def test_seguir_el_libro_o_usar_sus_opciones(self):
        """Un archivo con PDF pregunta para qué se abre; uno sin PDF, no"""
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.blank_insertion_config.libro = {"plantilla": "minimal", "titulo": "Uno"}
        v.booklet_section.set_type_index(2)
        v.on_exclusion_from_preview(2)
        with self.elegir_para_guardar(self.ruta("p.json")):
            v.guardar_proyecto_como()
        with self.elegir_para_guardar(self.ruta("c.json")):
            v.guardar_configuracion()
        otro = crear_pdf(self.carpeta, 9, "otro.pdf")
        
        def abrir(nombre, modo=0):
            ventana, vistos = self.nueva_ventana(), []
            ventana.pdf_section.abrir(otro)
            
            def contestar(dialogo):
                vistos.append([radio.text() for radio in dialogo.modos])
                if modo:
                    dialogo.modos[modo].setChecked(True)
                return True
            
            with self.elegir_para_abrir(self.ruta(nombre)), mock.patch.object(modulo.PartsDialog, "exec", contestar):
                ventana.abrir_guardado()
            return ventana, vistos[0]
        
        ventana, modos = abrir("p.json")
        self.assertEqual(modos, ["Seguir con ese libro", "Usar solo sus opciones, en el libro que tengo abierto"])
        self.assertEqual(os.path.normpath(ventana.file_path), os.path.normpath(self.pdf))
        self.assertEqual((ventana.excluidas(), ventana.ruta_proyecto), ([2], self.ruta("p.json")))
        
        ventana, _ = abrir("p.json", modo=1)
        self.assertEqual(os.path.normpath(ventana.file_path), os.path.normpath(otro))
        self.assertEqual(ventana.booklet_section.get_type_index(), 2)
        self.assertEqual(ventana.excluidas(), [])  # Era de las páginas del otro libro
        self.assertFalse((ventana.blank_insertion_config.libro or {}).get("titulo"))
        self.assertIsNone(ventana.ruta_proyecto)  # Guardar no pisa el proyecto del que salieron
        
        ventana, modos = abrir("c.json")
        self.assertEqual(modos, [])
        self.assertEqual(ventana.booklet_section.get_type_index(), 2)
        self.assertEqual(os.path.normpath(ventana.file_path), os.path.normpath(otro))
        self.assertIsNone(ventana.ruta_proyecto)
    
    def carpeta_al_elegir(self, ventana):
        carpetas = []
        with mock.patch.object(QFileDialog, "getOpenFileName", lambda *a: carpetas.append(a[2]) or ("", "")):
            ventana.pdf_section.seleccionar_archivo()
        return os.path.normpath(carpetas[0])
    
    def test_documentos_o_la_ultima(self):
        documentos = os.path.normpath(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        self.ventana.pdf_section.abrir(self.pdf)
        self.assertEqual(self.carpeta_al_elegir(self.ventana), documentos)
        self.ventana.pdf_section.check_recordar.setChecked(True)
        self.assertEqual(self.carpeta_al_elegir(self.ventana), os.path.normpath(self.carpeta))
        
        # Se acuerda al volver a abrir la aplicación, y también si cambia de carpeta
        otra = self.nueva_ventana()
        self.assertTrue(otra.pdf_section.check_recordar.isChecked())
        self.assertEqual(self.carpeta_al_elegir(otra), os.path.normpath(self.carpeta))
        nueva = os.path.join(self.carpeta, "nueva")
        os.mkdir(nueva)
        otra.pdf_section.abrir(shutil.copy(self.pdf, nueva))
        self.assertEqual(self.carpeta_al_elegir(otra), nueva)
        
        # Si la carpeta ya no está, o se destilda, vuelve a Documentos
        shutil.rmtree(nueva)
        self.assertEqual(self.carpeta_al_elegir(otra), documentos)
        otra.pdf_section.check_recordar.setChecked(False)
        self.assertEqual(self.carpeta_al_elegir(self.nueva_ventana()), documentos)


class TestAjustesPorPagina(PruebaVentana):
    def widget(self, config=None):
        from ui.widgets.pdf_adjustment_widget import PDFAdjustmentWidget
        self.ventana.pdf_section.abrir(self.pdf)
        return PDFAdjustmentWidget(self.ventana.fuente, config or self.ventana.adjustment_config)
    
    def opcion(self, w, clave):
        """Elige en la lista como lo haría el usuario"""
        w.combo_grupo.setCurrentIndex(w.combo_grupo.findData(clave))
        w.on_grupo_elegido()
    
    def escalas(self, config):
        return [ajuste_de(config, n)["scale"] for n in range(1, 7)]
    
    def test_pares_impares_y_especiales(self):
        w = self.widget()
        w.panel._cambiar("scale", 0.9)
        self.opcion(w, "pares")
        self.assertEqual(w.current_page_index, 1)
        self.assertNotIn("pares", w.get_config())  # Mirar no cambia nada
        w.panel._cambiar("scale", 0.5)
        self.assertEqual(self.escalas(w.get_config()), [0.9, 0.5] * 3)
        w.next_page()
        self.assertEqual(w.current_page_index, 3)
        
        w.poner_paginas([1, 4])
        self.assertEqual(w.grupo, 0)
        w.panel._cambiar("scale", 2)
        self.assertEqual(self.escalas(w.get_config()), [2, 0.5, 0.9, 2, 0.9, 0.5])
        # Una página que se elige de nuevo sale del ajuste anterior
        w.poner_paginas([4, 5])
        w.panel._cambiar("scale", 3)
        self.assertEqual(self.escalas(w.get_config()), [2, 0.5, 0.9, 3, 3, 0.5])
        w.poner_paginas([1, 4, 5], 1)
        self.assertEqual(len(w.get_config()["especiales"]), 1)
        self.assertEqual(self.escalas(w.get_config()), [3, 0.5, 0.9, 3, 3, 0.5])
        w.quitar_grupo()
        self.assertEqual(self.escalas(w.get_config()), [0.9, 0.5] * 3)
        self.opcion(w, "pares")
        w.quitar_grupo()
        self.assertEqual(w.get_config(), {**SIN_AJUSTES, "scale": 0.9})
    
    def test_general_sin_paginas(self):
        w = self.widget({"impares": {"scale": 2}, "pares": {"scale": 3}})
        self.assertEqual(w.grupo, "impares")
        self.opcion(w, "todas")
        self.assertFalse(w.panel.isEnabled())
        self.assertIn("todas tienen uno propio", w.label_grupo.text())
        self.assertFalse(w.btn_next.isEnabled())
    
    def test_elegir_escribiendo(self):
        w, respuestas = self.widget(), [("nada", True), ("9", True), ("2, -1", True), ("", False)]
        with mock.patch.object(QInputDialog, "getText", lambda *a, **k: respuestas.pop(0)):
            self.opcion(w, "elegir")
            self.assertEqual([a[0] for a in self.avisos], ["warning", "warning"])
            self.assertEqual(w.get_config()["especiales"][0]["paginas"], [2, 6])
            self.opcion(w, "elegir")  # Cancelar deja todo como estaba
        self.assertEqual((w.grupo, w.combo_grupo.currentData()), (0, 0))
    
    def test_llega_al_libro_y_al_proyecto(self):
        """La vista, el libro impreso y el proyecto usan el mismo ajuste en cada página"""
        rojo = crear_pdf(self.carpeta, 4, "rojo.pdf", rojo=True)
        self.ventana.pdf_section.abrir(rojo)
        config = {**SIN_AJUSTES, "pares": {**SIN_AJUSTES, "scale": 0.4}, "especiales": [
            {**SIN_AJUSTES, "scale": 0.4, "paginas": [1]}
        ]}
        self.ventana.adjustment_config = config
        self.ventana.apply_current_adjustments()
        
        def llena(imagen):
            return imagen.convert("RGB").getpixel((imagen.width // 8, imagen.height // 8))[1] < 100
        
        fuente = self.ventana.fuente
        for n in range(1, 5):
            fuente.imagen(n)
            fuente.miniaturas.obtener(n)
        esperar(self.ventana, lambda: all(n in fuente.miniaturas.hechos and fuente.imagen(n) for n in range(1, 5)))
        self.assertEqual([llena(fuente.imagen(n)) for n in range(1, 5)], [False, False, True, False])
        self.assertEqual([llena(fuente.miniaturas.hechos[n]) for n in range(1, 5)], [False, False, True, False])
        self.generar()
        hoja = pdf_to_images(self.ruta("rojo_booklet.pdf"), dpi=60)
        # Una hoja A4: 4 y 1 adelante, 2 y 3 atrás
        mitades = [cara.crop((x, 0, x + cara.width // 2, cara.height)) for cara in hoja for x in (0, cara.width // 2)]
        self.assertEqual([llena(m) for m in mitades], [False, False, False, True])
        
        with self.elegir_para_guardar(self.ruta("p.json")):
            self.ventana.guardar_proyecto_como()
        otra = self.nueva_ventana()
        with self.elegir_para_abrir(self.ruta("p.json")):
            otra.abrir_guardado()
        self.assertEqual(otra.adjustment_config, config)
    
    def test_guardado_danado(self):
        limpio = limpiar_ajuste({
            "scale": "x", "pares": {"scale": 2, "otro": 1}, "impares": 3, "especiales": [1, {"paginas": 2}, {"paginas": ["a"]}]
        })
        self.assertEqual(limpio, {**SIN_AJUSTES, "pares": {**SIN_AJUSTES, "scale": 2}})


class TestElegirArchivos(PruebaVentana):
    def test_como_en_linux(self):
        """Ahí la extensión distingue mayúsculas y no se agrega sola"""
        self.assertEqual(file_dialogs.filtro("PDF", "pdf"), "PDF (*.pdf)" if os.name == "nt" else "PDF (*.pdf *.PDF)")
        with mock.patch.object(file_dialogs.os, "name", "posix"):
            self.assertEqual(file_dialogs.filtro("PDF", "pdf"), "PDF (*.pdf *.PDF)")
        
        def guardar(ruta, contestar=None):
            respuesta = mock.patch.object(QMessageBox, "question", lambda *a: contestar)
            with self.elegir_para_guardar(ruta), respuesta:
                return file_dialogs.guardar_como(self.ventana, "", "", "PDF", "pdf")
        
        self.assertEqual(guardar(""), "")
        self.assertEqual(guardar(self.pdf), self.pdf)  # Con extensión ya preguntó el sistema
        self.assertEqual(guardar(self.ruta("nuevo")), self.ruta("nuevo.pdf"))
        self.assertEqual(guardar(self.ruta("libro"), QMessageBox.StandardButton.No), "")
        self.assertEqual(guardar(self.ruta("libro"), QMessageBox.StandardButton.Yes), self.pdf)
    
    def test_carpetas_de_las_tapas(self):
        """Cada clase de archivo recuerda la suya, y sin la casilla se vuelve a Documentos"""
        from ui.dialogs import BlankInsertionDialog
        documentos = os.path.normpath(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        fotos, otra = os.path.join(self.carpeta, "fotos"), os.path.join(self.carpeta, "otra")
        os.mkdir(fotos)
        os.mkdir(otra)
        foto, datos = os.path.join(fotos, "f.png"), os.path.join(otra, "d.json")
        Image.new("RGB", (40, 40), "blue").save(foto)
        empezaron = []
        abrir = lambda ruta: mock.patch.object(QFileDialog, "getOpenFileName", lambda *a: empezaron.append(a[2]) or (ruta, ""))
        guardar = lambda ruta: mock.patch.object(QFileDialog, "getSaveFileName", lambda *a: empezaron.append(a[2]) or (ruta, ""))
        
        d = BlankInsertionDialog({}, self.ventana)
        with abrir(foto), guardar(datos):
            d.seleccionar_imagen()
            d.guardar_datos()
        d = BlankInsertionDialog({}, self.ventana)
        with abrir(""), guardar(""):
            d.seleccionar_archivo()
            d.abrir_datos()
            d.salida.guardar_pliego()
            d.check_recordar.setChecked(False)
            d.seleccionar_imagen("foto_autor")
        self.assertEqual([os.path.normpath(r) for r in empezaron], [
            documentos, os.path.join(documentos, "datos_libro.json"), fotos, otra,
            os.path.join(documentos, "pliego_tapa.pdf"), documentos
        ])
        self.assertFalse(BlankInsertionDialog({}, self.ventana).check_recordar.isChecked())


class TestTapasSolas(PruebaVentana):
    def con_tapas(self, lomo=True):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        datos, config = {"plantilla": "minimal", "titulo": "Uno"}, v.blank_insertion_config
        for cara in (config.tapa, config.contratapa):
            cara.update(origen="plantilla", plantilla=datos)
        config.lomo.update(agregar=lomo, ancho=8, plantilla=datos)
        v.pages_section.set_covers_enabled(True)
        v.update_preview()
        return v
    
    def medidas(self, nombre):
        return [tuple(round(float(m)) for m in p.mediabox[2:]) for p in PdfReader(self.ruta(nombre)).pages]
    
    def test_lomo_en_otro_pdf_o_al_final(self):
        v = self.con_tapas()
        seccion = v.output_section
        self.assertFalse(seccion.check_lomo.isChecked())  # Solo si se pide
        self.generar(sobrescribir=True)
        self.assertFalse(os.path.exists(self.ruta("libro_lomo.pdf")))
        solo = len(self.medidas("libro_booklet.pdf"))
        
        seccion.check_lomo.setChecked(True)
        self.generar(sobrescribir=True)
        self.assertEqual(self.medidas("libro_lomo.pdf"), [(595, 842)])
        self.assertEqual(len(self.medidas("libro_booklet.pdf")), solo)
        self.assertIn("libro_lomo.pdf", self.avisos[-1][2])
        
        os.remove(self.ruta("libro_lomo.pdf"))
        seccion.combo_lomo.setCurrentIndex(1)
        self.generar(sobrescribir=True)
        self.assertEqual(len(self.medidas("libro_booklet.pdf")), solo + 2)  # La hoja y su reverso
        self.assertFalse(os.path.exists(self.ruta("libro_lomo.pdf")))
        for indice in (0, 1):  # Se recuerda en la configuración
            seccion.combo_lomo.setCurrentIndex(indice)
            otra = self.nueva_ventana()
            otra.output_section.set_opciones(seccion.get_opciones())
            self.assertEqual(otra.output_section.get_opciones_tapas(), seccion.get_opciones_tapas())
    
    def test_desde_la_ventana_principal(self):
        v = self.con_tapas()
        boton, propuestas = v.output_section.btn_tapas, []
        self.assertTrue(boton.isVisibleTo(v))
        opciones = {a.text(): a for a in boton.menu().actions() if a.text()}
        elegir = mock.patch.object(QFileDialog, "getSaveFileName", lambda *a: propuestas.append(a[2]) or (a[2], ""))
        with elegir:
            for texto in opciones:
                if texto.startswith("Guardar"):
                    opciones[texto].trigger()
        self.assertEqual([os.path.basename(r) for r in propuestas], ["libro_tapas.pdf", "libro_pliego_tapa.pdf", "libro_lomo.pdf"])
        self.assertEqual([len(self.medidas(os.path.basename(r))) for r in propuestas], [2, 1, 1])
        self.assertEqual([a[0] for a in self.avisos], ["information"] * 3)
        with self.elegir_para_guardar(self.pdf):
            v.salida_tapas.guardar_caras()
        self.assertEqual((self.avisos[-1][0], len(PdfReader(self.pdf).pages)), ("warning", 6))
        
        impresos = []
        with mock.patch("ui.cover_output.imprimir_pdf", lambda archivo, titulo, hoja, padre: impresos.append(
            (titulo, hoja, len(PdfReader(archivo).pages))
        )):
            for texto in opciones:
                if texto.startswith("Imprimir"):
                    opciones[texto].trigger()
        self.assertEqual(impresos, [
            ("Tapa y contratapa", "A4", 2), ("Pliego de tapa", "oficio (Legal, 216 × 356 mm)", 1), ("Lomo", "A4", 1)
        ])
        v.blank_insertion_config.lomo["agregar"] = False
        boton.menu().aboutToShow.emit()
        self.assertEqual([t for t, a in opciones.items() if not a.isEnabled()], [
            "Imprimir el lomo solo...", "Guardar el lomo solo (PDF)..."
        ])
        v.pages_section.set_covers_enabled(False)
        self.assertFalse(boton.isVisibleTo(v))


class TestMemoriaYVentanas(PruebaVentana):
    def test_las_hojas_que_no_se_ven_se_sueltan(self):
        v = self.ventana
        v.resize(900, 900)
        v.show()
        v.pdf_section.abrir(crear_pdf(self.carpeta, 80, "largo.pdf"))
        v.preview_section.tabs.setCurrentIndex(1)
        visor = v.preview_section.sheet_viewer
        visor.on_update_clicked()
        esperar(v, lambda: visor.items[0].pixmap)
        barra = visor.scroll_area.verticalScrollBar()
        alto = visor.items[0].height()
        barra.setValue(barra.maximum())
        esperar(v, lambda: visor.items[-1].pixmap)
        self.assertIsNone(visor.items[0].pixmap)
        self.assertEqual(visor.items[0].height(), alto)
        self.assertLess(sum(1 for item in visor.items if item.pixmap), 12)
        barra.setValue(0)
        esperar(v, lambda: visor.items[0].pixmap)
        self.assertIsNone(visor.items[-1].pixmap)
    
    def test_la_vista_de_impresion_se_actualiza_sola(self):
        """Solo si se ve, una vez por tanda de cambios, y sin moverse de la hoja que se miraba"""
        v, hechas = self.ventana, []
        original = v.on_sheet_preview_requested
        v.on_sheet_preview_requested = lambda simulada: (hechas.append(simulada), original(simulada))
        visor = v.preview_section.sheet_viewer
        al_dia = lambda: v.estado_hojas() == v.estado_hojas_mostrado and visor.items and visor.items[0].lista
        v.resize(900, 900)
        v.show()
        v.pdf_section.abrir(crear_pdf(self.carpeta, 60, "largo.pdf"))
        esperar(v)
        self.assertEqual(hechas, [])  # Está en la otra pestaña
        v.preview_section.tabs.setCurrentIndex(1)
        esperar(v, al_dia)
        self.assertEqual(hechas, [True])
        self.assertFalse(visor.btn_update.isVisible())
        
        for tipo in (1, 2, 1):  # Varios cambios seguidos
            v.booklet_section.set_type_index(tipo)
        visor.scroll_area.verticalScrollBar().setValue(300)
        esperar(v, lambda: len(hechas) == 2 and v.estado_hojas() == v.estado_hojas_mostrado)
        app.processEvents()
        self.assertEqual(visor.scroll_area.verticalScrollBar().value(), 300)
        
        # Sin la marca vuelve el botón, y se recuerda
        visor.check_auto.setChecked(False)
        v.booklet_section.set_type_index(0)
        esperar(v)
        time.sleep(0.5)
        app.processEvents()
        self.assertEqual(len(hechas), 2)
        self.assertTrue(visor.btn_update.isVisible())
        self.assertIn("Hay cambios", visor.btn_update.toolTip())
        self.assertFalse(self.nueva_ventana().preview_section.sheet_viewer.check_auto.isChecked())
        visor.check_auto.setChecked(True)
        esperar(v, lambda: len(hechas) == 3)
    
    def test_las_ventanas_grandes_se_pueden_maximizar(self):
        from PySide6.QtCore import Qt
        from ui.dialogs import BlankInsertionDialog, BookletHelpDialog, PageNumberingDialog, PagesExclusionDialog
        from ui.dialogs.book_search_dialog import BookSearchDialog
        from ui.dialogs.modules_dialog import ModulesDialog
        from ui.dialogs.pdf_adjustment_dialog import PDFAdjustmentDialog
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        for dialogo in (
            BlankInsertionDialog({}, v), PDFAdjustmentDialog(v.fuente, v.adjustment_config, v), BookletHelpDialog(v, "a4"),
            PageNumberingDialog(v.page_numbering_config, v), PagesExclusionDialog({}, 6, v.fuente.miniaturas, v),
            ModulesDialog({"modules": [], "modulos_sobre": "original"}, v, 6, []), BookSearchDialog(v.trabajos, {}, {}, v)
        ):
            with self.subTest(dialogo=type(dialogo).__name__):
                self.assertTrue(dialogo.windowFlags() & Qt.WindowType.WindowMaximizeButtonHint)
    
    def test_ayuda_del_libro_elegido(self):
        """Abre con los pasos del libro que está elegido, y se dibuja en todos"""
        from PySide6.QtWidgets import QLabel
        v, textos = self.ventana, []
        v.pdf_section.abrir(self.pdf)
        
        def mirar(dialogo):
            dialogo.show()
            dialogo.grab()
            textos.append(" ".join(e.text() for e in dialogo.findChildren(QLabel)))
        
        with mock.patch.object(modulo.BookletHelpDialog, "exec", mirar):
            for tipo in range(v.booklet_section.type_combo.count()):
                v.booklet_section.set_type_index(tipo)
                v.show_booklet_help()
        self.assertNotIn("Apilar las partes", textos[0])
        self.assertTrue(all("Apilar las partes" in texto for texto in textos[1:]))
        self.assertIn("Este libro lleva 1 hoja en 1 cuadernillo.", textos[1])
    
    def test_las_pestanas_siguen_el_tema(self):
        """Al cambiar de tema con la ventana abierta, todo lo de adentro toma los colores nuevos"""
        v = self.ventana
        v.show()
        for color in ("#101010", "#fafafa"):
            paleta = app.palette()
            paleta.setColor(QPalette.ColorRole.WindowText, QColor(color))
            app.setPalette(paleta)
            self.addCleanup(app.setPalette, QPalette())
            v.refrescar_estilos()
            app.processEvents()
            self.assertEqual(v.preview_section.tabs.palette().windowText().color().name(), color)


class TestDisposicion(PruebaVentana):
    def lugares(self, ancho, alto=950):
        v = self.ventana
        v.resize(ancho, alto)
        app.processEvents()
        app.processEvents()
        return [QRect(p.mapTo(v, QPoint(0, 0)), p.size()) for p in (
            v.pdf_section, v.pages_section, v.booklet_section, v.output_section, v.preview_section
        )]
    
    def test_segun_el_ancho(self):
        """Va y vuelve entre las dos disposiciones, con todas las opciones a la vista"""
        v = self.ventana
        v.pages_section.set_covers_enabled(True)
        v.output_section.combo_tapas.setCurrentIndex(1)
        v.output_section.check_grafica.setChecked(True)
        v.show()
        limite = v.ancho_dos_columnas()
        for _ in range(2):
            pdf, paginas, opciones, crear, vista = self.lugares(limite + 20)
            for arriba, abajo in ((pdf, paginas), (paginas, opciones), (opciones, crear)):
                self.assertLess(arriba.bottom(), abajo.top())
                self.assertEqual(arriba.left(), abajo.left())
            self.assertGreater(vista.left(), crear.right())
            self.assertAlmostEqual(vista.top(), pdf.top(), delta=2)
            self.assertGreater(vista.bottom(), crear.bottom() - 1)
            self.assertGreater(vista.width(), crear.width())
            
            pdf, paginas, opciones, crear, vista = self.lugares(limite - 20)
            self.assertEqual(paginas.top(), opciones.top())
            self.assertLess(paginas.right(), opciones.left())
            self.assertLess(crear.bottom(), vista.top())
            for ancho_completo in (pdf, crear, vista):
                self.assertEqual((ancho_completo.left(), ancho_completo.right()), (paginas.left(), opciones.right()))
    
    def test_en_una_pantalla_baja_generar_queda_a_la_vista(self):
        v = self.ventana
        v.pages_section.set_covers_enabled(True)
        v.show()
        self.lugares(v.ancho_dos_columnas() + 20)
        crear = self.lugares(v.ancho_dos_columnas() + 20, 560)[3]
        self.assertTrue(v.rect().contains(crear))
        self.assertGreater(v.columna.verticalScrollBar().maximum(), 0)  # Lo demás se desplaza
    
    def test_las_barras_de_la_vista(self):
        """Se parten si falta lugar; en la ventana grande no, y al volver quedan como estaban"""
        from PySide6.QtWidgets import QBoxLayout
        v, seccion = self.ventana, self.ventana.preview_section
        v.show()
        partida = lambda: {b.barra.direction() for b in (seccion.viewer, seccion.sheet_viewer)} == {QBoxLayout.Direction.TopToBottom}
        self.lugares(v.ancho_dos_columnas() + 5)
        self.assertTrue(partida())
        v.abrir_lectura()
        v.lectura.setWindowState(v.lectura.windowState() & ~Qt.WindowState.WindowMaximized)
        v.lectura.resize(seccion.ancho_barras + 50, 700)
        app.processEvents()
        self.assertFalse(partida())
        v.lectura.close()
        self.assertTrue(partida())
        self.lugares(v.ancho_dos_columnas() + seccion.ancho_barras)
        self.assertFalse(partida())
    
    def test_achicar_de_golpe_no_corta(self):
        v = self.ventana
        v.show()
        self.lugares(v.ancho_dos_columnas() + 100)
        self.lugares(300)
        self.assertFalse(v.dos_columnas)
        self.assertGreaterEqual(v.width(), v.minimumSizeHint().width())
