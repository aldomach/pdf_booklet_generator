"""La ventana principal: abrir, generar, guardar y recuperar"""
import json
import os
import shutil
import unittest
from unittest import mock

from tests.ayudas import carpeta_temporal, crear_pdf, esperar
from PIL import Image
from PyPDF2 import PdfReader
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QMessageBox
import ui.main_window as modulo


class PruebaVentana(unittest.TestCase):
    """Base: una ventana con preferencias propias, y los avisos anotados en self.avisos"""
    
    def setUp(self):
        self.carpeta = carpeta_temporal(self)
        preferencias = os.path.join(self.carpeta, "preferencias.ini")
        self.avisos, self.abiertos = [], []
        for reemplazo in (
            mock.patch.object(modulo, "QSettings", lambda *a: QSettings(preferencias, QSettings.Format.IniFormat)),
            mock.patch.object(modulo.QDesktopServices, "openUrl", lambda url: self.abiertos.append(url.toLocalFile())),
            *(mock.patch.object(QMessageBox, tipo, lambda *a, t=tipo: self.avisos.append((t, a[1], a[2])))
              for tipo in ("information", "warning", "critical"))
        ):
            reemplazo.start()
            self.addCleanup(reemplazo.stop)
        self.pdf = crear_pdf(self.carpeta, 6)
        self.ventana = self.nueva_ventana()
    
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


class TestGuardar(PruebaVentana):
    def configurar(self):
        """Cambia todas las opciones de su valor inicial"""
        tapa = self.ruta("tapa.png")
        Image.new("RGB", (50, 50), "blue").save(tapa)
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.booklet_section.set_type_index(1)
        v.booklet_section.set_pattern_index(2)
        v.blank_insertion_config.modules = [{"cantidad": 2, "pagina": 3, "lado": "antes", "inversa": True}]
        v.blank_insertion_config.tapa.update(archivo=tapa, adjustment={"scale": 1.4})
        v.blank_insertion_config.contratapa.update(plantilla={"titulo": "Hola", "imagen": tapa})
        v.blank_insertion_config.lomo.update(agregar=True, ancho=7.5, hoja="a3")
        v.page_numbering_config.start_number = 9
        v.pages_exclusion_config.excluded_pages = [2]
        for casilla in ("exclusion", "modules", "covers", "numbering"):
            getattr(v.pages_section, f"set_{casilla}_enabled")(True)
        v.output_section.set_opciones({
            "cut_line": False, "fold_line": False, "bordes": True, "separar_caras": True,
            "reverso_al_reves": False, "abrir_pdf": False, "salida_tapas": {"tapas": "aparte", "lomo_al_final": True}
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
            otra.abrir_configuracion()
        self.assertEqual(otra.reunir_opciones(False), self.ventana.reunir_opciones(False))
        self.assertTrue(otra.pages_section.is_numbering_enabled())
        self.assertEqual(self.avisos, [])
    
    def test_configuracion_conserva_los_archivos_abiertos(self):
        tapa = self.configurar()
        ruta = self.ruta("c.json")
        with self.elegir_para_guardar(ruta), self.elegir_para_abrir(ruta):
            self.ventana.guardar_configuracion()
            self.ventana.abrir_configuracion()
        self.assertEqual(self.ventana.file_path, self.pdf)
        self.assertEqual(self.ventana.blank_insertion_config.tapa["archivo"], tapa)
        self.assertEqual(self.ventana.blank_insertion_config.contratapa["plantilla"]["imagen"], tapa)
    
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
            otra.abrir_proyecto()
        self.assertEqual(self.avisos, [])
        self.assertEqual(otra.total_paginas_original, 6)
        self.assertEqual(otra.booklet_section.get_pattern_index(), 1)
        self.assertEqual(otra.adjustment_config["rotation"], 90)
        self.assertEqual(os.path.dirname(otra.blank_insertion_config.tapa["archivo"]), movida)
        
        os.remove(os.path.join(movida, "tapa.png"))
        with self.elegir_para_abrir(os.path.join(movida, "p.json")):
            otra.abrir_proyecto()
        self.assertEqual(self.avisos[-1][1], "Faltan archivos")
        self.assertEqual(self.avisos[-1][2].count("tapa.png"), 1)
    
    def test_archivos_incompatibles(self):
        ruta = self.ruta("mal.json")
        for contenido in ("{", "[1, 2]", '{"otra": 1}', "", '"texto"'):
            with self.subTest(contenido=contenido), self.elegir_para_abrir(ruta):
                open(ruta, "w").write(contenido)
                self.ventana.abrir_configuracion()
                self.assertEqual(self.avisos.pop()[1], "Archivo incompatible")
    
    def test_archivo_parcialmente_incompatible(self):
        ruta = self.ruta("medio.json")
        json.dump({"tipo": 2, "patron": "x", "numbering": {"enabled": 5, "start_number": 7}, "bordes": True}, open(ruta, "w"))
        for respuesta, tipo in ((QMessageBox.StandardButton.Cancel, 0), (QMessageBox.StandardButton.Ok, 2)):
            preguntas = []
            with self.elegir_para_abrir(ruta), mock.patch.object(
                QMessageBox, "question", lambda *a: preguntas.append(a[2]) or respuesta
            ):
                self.ventana.abrir_configuracion()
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
            self.ventana.abrir_configuracion()
        self.assertEqual(self.avisos, [])
        self.assertEqual(self.ventana.total_paginas_final, 8)
        self.assertEqual(self.ventana.prepare_pages_for_booklet()[0][0].info["tipo_pagina"], "blanca")


if __name__ == "__main__":
    unittest.main()
