"""Empezar de nuevo: todo con "Nuevo", o solo una ventana con su botón"""
import os
import unittest
from unittest import mock

from PySide6.QtWidgets import QPushButton

from config.page_numbering import CON_NUMERO, OCULTO, SIN_CONTAR
from core.image_transform_utils import SIN_AJUSTES
from core.pdf_utils import estado_de_modulo
from tests.test_ventana import PruebaVentana
from ui import messages
from ui.dialogs import BlankInsertionDialog, PageNumberingDialog, PagesExclusionDialog
from ui.dialogs.modules_dialog import ModulesDialog
from ui.dialogs.pdf_adjustment_dialog import PDFAdjustmentDialog


class PruebaRestablecer(PruebaVentana):
    def setUp(self):
        super().setUp()
        self.preguntas, self.respuesta = [], None  # None es "Cancelar"
        reemplazo = mock.patch.object(messages, "preguntar", self.contestar)
        reemplazo.start()
        self.addCleanup(reemplazo.stop)
    
    def contestar(self, _parent, titulo, texto, *opciones):
        self.preguntas.append(texto)
        self.assertTrue(self.respuesta is None or self.respuesta in opciones)
        return self.respuesta
    
    def apretar(self, dialogo, respuesta="Restablecer"):
        """Aprieta el botón. Retorna si preguntó"""
        self.respuesta, antes = respuesta, len(self.preguntas)
        next(b for b in dialogo.findChildren(QPushButton) if b.text().startswith("Restablecer") and b.toolTip()).click()
        return len(self.preguntas) > antes


class TestNuevo(PruebaRestablecer):
    def llenar(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        v.booklet_section.set_hoja("a3")
        v.booklet_section.set_type_index(1)
        v.pages_section.set_numbering_enabled(True)
        v.page_numbering_config.pattern = "- {NUM} -"
        v.page_numbering_config.ocultas = [2]
        v.on_exclusion_from_preview(3)
        v.on_insercion_desde_vista({"pagina": 1, "lado": "despues"}, False)
        v.pages_section.set_covers_enabled(True)
        v.blank_insertion_config.tapa["archivo"] = self.pdf
        v.blank_insertion_config.libro = {"titulo": "Algo"}
        v.adjustment_config["scale"] = 0.5
        v.ultima_busqueda["libro"] = {}
        v.output_section.check_nitido.setChecked(True)
        v.output_section.set_split_enabled(True)
    
    def test_queda_como_recien_abierta(self):
        v = self.ventana
        v.output_section.set_open_pdf(True)
        self.llenar()
        self.assertNotEqual(v.reunir_opciones(True), v.opciones_iniciales)
        v.nuevo()  # Cancelar: nada cambia
        self.assertEqual((v.file_path, v.page_numbering_config.pattern), (self.pdf, "- {NUM} -"))
        self.respuesta = "Empezar sin guardar"
        v.nuevo()
        self.assertEqual(v.reunir_opciones(True), v.opciones_iniciales)
        self.assertEqual(self.nueva_ventana().opciones_iniciales, v.opciones_iniciales)
        self.assertEqual((v.file_path, v.fuente, v.ultima_busqueda), ("", None, {}))
        self.assertEqual(v.preview_section.sheet_viewer.get_manual_page_count(), 32)
        self.assertFalse(v.accion_deshacer.isEnabled())
        self.assertTrue(os.path.exists(self.pdf))
        # Sin nada para perder no pregunta, y se puede seguir trabajando
        antes = len(self.preguntas)
        v.nuevo()
        self.assertEqual(len(self.preguntas), antes)
        v.output_section.set_open_pdf(False)
        v.pdf_section.abrir(self.pdf)
        self.generar()
        self.assertEqual(self.avisos[-1][0], "information")
    
    def test_guardar_antes(self):
        v = self.ventana
        self.llenar()
        self.respuesta = "Guardar y empezar"
        with self.elegir_para_guardar(""):  # Se arrepiente al elegir dónde: no se pierde nada
            v.nuevo()
        self.assertEqual(v.file_path, self.pdf)
        with self.elegir_para_guardar(self.ruta("p.json")):
            v.nuevo()
        self.assertEqual((v.file_path, v.ruta_proyecto), ("", None))
        self.assertNotIn("p.json", v.windowTitle())
        with self.elegir_para_abrir(self.ruta("p.json")):
            v.abrir_guardado()
        self.assertEqual((v.file_path, v.page_numbering_config.pattern), (self.pdf, "- {NUM} -"))
        self.assertEqual(v.page_numbering_config.ocultas, [2])


class TestRestablecerVentanas(PruebaRestablecer):
    def test_numeracion(self):
        config = self.ventana.page_numbering_config
        self.assertFalse(self.apretar(PageNumberingDialog(config, self.ventana, 6)))
        inicial = config.to_dict()
        config.pattern, config.omit_first, config.pos_mode, config.ocultas, config.font_size = "x{NUM}", 3, 2, [1], 30
        dialogo = PageNumberingDialog(config, self.ventana, 6)
        self.assertTrue(self.apretar(dialogo, None))
        self.assertEqual(dialogo.pattern_edit.text(), "x{NUM}")
        self.assertTrue(self.apretar(dialogo))
        self.assertEqual(config.pattern, "x{NUM}")  # Recién al aceptar
        dialogo.accept()
        self.assertEqual(config.to_dict(), inicial)
    
    def test_exclusion_y_modulos(self):
        dialogo = PagesExclusionDialog({"exclusion_text": "2-3", "excluded_pages": [2, 3]}, 6, None, self.ventana)
        self.assertTrue(self.apretar(dialogo))
        dialogo.accept()
        self.assertEqual(dialogo.result["excluded_pages"], [])
        self.assertFalse(self.apretar(dialogo))
        
        self.assertFalse(self.apretar(ModulesDialog({}, self.ventana, 6)))
        dialogo = ModulesDialog({"modules": [{"pagina": 2}, {"pagina": 3}], "modulos_sobre": "restantes"}, self.ventana, 6)
        self.assertTrue(self.apretar(dialogo))
        dialogo.accept()
        self.assertEqual(dialogo.result, {"modulos_sobre": "original", "modules": []})
    
    def test_ajustes_del_pdf(self):
        self.ventana.pdf_section.abrir(self.pdf)
        ajuste = {**SIN_AJUSTES, "pares": {**SIN_AJUSTES, "scale": 2}, "especiales": [{**SIN_AJUSTES, "x": 5, "paginas": [1]}]}
        dialogo = PDFAdjustmentDialog(self.ventana.fuente, ajuste, self.ventana)
        self.assertTrue(self.apretar(dialogo))
        self.assertEqual(dialogo.get_config(), SIN_AJUSTES)
        self.assertFalse(self.apretar(dialogo))
    
    def tapas(self, config=None):
        dialogo = BlankInsertionDialog(config, self.ventana, trabajos=self.ventana.trabajos)
        self.addCleanup(dialogo.deleteLater)
        return dialogo
    
    def habilitadas(self, dialogo):
        dialogo.habilitar_restablecer()
        return {clave for clave, accion in dialogo.restablecibles.items() if accion.isEnabled()}
    
    def test_tapas(self):
        d = self.tapas(self.ventana.blank_insertion_config.get_config_dict())
        self.assertEqual(self.habilitadas(d), set())
        inicial = d.armar_resultado()
        
        def llenar():
            d.poner_archivo("tapa", self.pdf)
            d.poner_archivo("contratapa", self.pdf)
            d.caras["contratapa"]["agregar"] = False
            d.caras["lomo"].update(agregar=True, ancho=9.0)
            d.spin_borde.setValue(15)
            d.campos["titulo"].setText("Un título")
            d.set_imagen(self.pdf, "foto_autor")
            d.on_lugar_cambiado("titulo", "contratapa", True)
            d.combo_plantilla.setCurrentIndex(2)
            d.usar_colores({"color_fondo": "#123456"})
            d.spin_texto.setValue(33)
        
        llenar()
        self.assertEqual(self.habilitadas(d), {"datos", "estilo", "tapa", "contratapa", "lomo", "todo"})
        d.restablecibles["tapa"].trigger()  # Cancelar
        self.assertEqual(d.caras["tapa"]["archivo"], self.pdf)
        self.respuesta = "Restablecer"
        quedan = {"datos", "estilo", "tapa", "contratapa", "lomo"}
        for clave in ("tapa", "datos", "lomo", "estilo", "contratapa"):  # Cada una, solo lo suyo
            d.restablecibles[clave].trigger()
            quedan.discard(clave)
            self.assertEqual(self.habilitadas(d) - {"todo"}, quedan, clave)
        self.assertEqual((d.campos["titulo"].text(), d.spin_borde.value(), d.spin_texto.value()), ("", 0, 20))
        self.assertEqual(self.habilitadas(d), set())
        
        llenar()
        self.assertIn("todo", self.habilitadas(d))
        d.restablecibles["todo"].trigger()
        self.assertEqual(self.habilitadas(d), set())
        
        def comparable(resultado):
            return {cara: {k: v for k, v in resultado[cara].items() if v != []} for cara in ("tapa", "contratapa", "lomo", "libro")}
        self.assertEqual(comparable(d.armar_resultado()), comparable(inicial))
        d.accept()
        self.assertTrue(os.path.exists(self.pdf))


class TestConfiguracion(PruebaVentana):
    def test_numero_de_las_blancas(self):
        v = self.ventana
        v.pdf_section.abrir(self.pdf)
        self.assertTrue(v.acciones_blancas[OCULTO].isChecked())
        modulos = lambda: [estado_de_modulo(m) for m in v.blank_insertion_config.modules]
        esperado = []
        for estado in (OCULTO, CON_NUMERO, SIN_CONTAR):
            v.acciones_blancas[estado].trigger()
            v.on_insercion_desde_vista({"pagina": 6, "lado": "despues"}, False, 2)
            esperado.append(estado)
            self.assertEqual(modulos(), esperado)  # Las de antes quedan como estaban
            self.assertEqual(ModulesDialog({}, v, 6).modulos[0].combo_numero.currentData(), estado)
        for sobre in ("original", "restantes"):
            v.blank_insertion_config.modules, v.blank_insertion_config.modulos_sobre = [], sobre
            v.on_reemplazo_desde_vista(2 if sobre == "original" else 3)
            self.assertEqual(modulos(), [SIN_CONTAR])
        self.assertTrue(self.nueva_ventana().acciones_blancas[SIN_CONTAR].isChecked())  # Se recuerda
        # Las de un archivo llevan número igual
        with self.elegir_para_abrir(self.pdf):
            v.on_insercion_desde_vista({"pagina": 5, "lado": "despues"}, True)
        self.assertEqual(modulos()[-1], CON_NUMERO)


if __name__ == "__main__":
    unittest.main()
