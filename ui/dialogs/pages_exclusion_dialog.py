"""
Diálogo de configuración de exclusión de páginas - ACTUALIZADO con visor básico
"""
import copy
import re
import sys
import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, 
    QTextEdit, QDialogButtonBox, QTextBrowser, QTabWidget, QWidget
)
from PySide6.QtCore import Qt

# Agregar el path del módulo viewers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from ui.viewers import BasicViewer


class PagesExclusionDialog(QDialog):
    """Diálogo para configurar qué páginas excluir del PDF original"""
    
    def __init__(self, current_config=None, total_pages=0, miniaturas=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar Exclusión de Páginas")
        self.setMinimumSize(800, 600)
        
        self.total_pages = total_pages
        self.miniaturas = miniaturas
        
        # Guardar configuración
        if current_config is not None:
            self.original_config = current_config
            self.config = copy.deepcopy(current_config)
        else:
            self.original_config = {}
            self.config = {
                "exclusion_text": "",
                "excluded_pages": []
            }
        
        self.init_ui()
    
    def init_ui(self):
        """Inicializa la interfaz del diálogo"""
        main_layout = QVBoxLayout(self)
        
        # Pestañas: Texto vs Visual
        tabs = QTabWidget()
        
        # ===== TAB 1: Modo Texto =====
        text_tab = QWidget()
        text_layout = QVBoxLayout()
        
        # Información de ayuda
        info_group = QGroupBox("Sintaxis")
        info_layout = QVBoxLayout()
        
        info_text = QTextBrowser()
        info_text.setMaximumHeight(120)
        info_text.setOpenExternalLinks(False)
        info_text.setHtml("""
        <style>
            body { font-family: Arial; font-size: 10pt; }
            code { background-color: #f0f0f0; color: black; padding: 2px 4px; border-radius: 2px; }
            ul { margin-top: 5px; margin-bottom: 5px; }
            li { margin-bottom: 3px; }
        </style>
        <b>Sintaxis soportada:</b>
        <ul>
            <li><code>1-5</code> → Páginas de la 1 a la 5</li>
            <li><code>3, 7, 10</code> → Páginas individuales 3, 7 y 10</li>
            <li><code>1-3, 8, 10-12</code> → Combinado</li>
            <li><code>-1</code> → Última página</li>
            <li><code>-2</code> → Penúltima página</li>
            <li><code>-5:-1</code> → Últimas 5 páginas</li>
        </ul>
        <b>Nota:</b> Los números negativos cuentan desde el final del documento.
        """)
        info_layout.addWidget(info_text)
        info_group.setLayout(info_layout)
        text_layout.addWidget(info_group)
        
        # Grupo de entrada
        input_group = QGroupBox("Páginas a Excluir")
        input_layout = QVBoxLayout()
        
        label = QLabel("Ingrese las páginas o rangos a excluir:")
        input_layout.addWidget(label)
        
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("Ejemplo: 1-2, 5, 8-10, -3:-1")
        self.text_edit.setMaximumHeight(80)
        self.text_edit.setText(self.config.get("exclusion_text", ""))
        self.text_edit.textChanged.connect(self.on_text_changed)
        input_layout.addWidget(self.text_edit)
        
        input_group.setLayout(input_layout)
        text_layout.addWidget(input_group)
        
        # Grupo de vista previa
        preview_group = QGroupBox("Vista Previa")
        preview_layout = QVBoxLayout()
        
        self.preview_label = QLabel("Páginas que serán excluidas:")
        preview_layout.addWidget(self.preview_label)
        
        self.preview_text = QTextBrowser()
        self.preview_text.setMaximumHeight(120)
        preview_layout.addWidget(self.preview_text)
        
        preview_group.setLayout(preview_layout)
        text_layout.addWidget(preview_group)
        
        text_tab.setLayout(text_layout)
        tabs.addTab(text_tab, "📝 Modo Texto")
        
        # ===== TAB 2: Modo Visual (Grid) =====
        visual_tab = QWidget()
        visual_layout = QVBoxLayout()
        
        info_visual = QLabel("Haga clic en las páginas para excluirlas/incluirlas")
        info_visual.setStyleSheet("background-color: #e7f3ff; color: black; padding: 8px; border: 1px solid #0066cc;")
        visual_layout.addWidget(info_visual)
        
        # Visor básico
        self.basic_viewer = BasicViewer()
        self.basic_viewer.page_exclusion_toggled.connect(self.on_visual_exclusion_toggled)
        visual_layout.addWidget(self.basic_viewer)
        
        visual_tab.setLayout(visual_layout)
        tabs.addTab(visual_tab, "🖼️ Modo Visual")
        
        # Establecer pestaña visual como predeterminada
        tabs.setCurrentIndex(1)
        
        main_layout.addWidget(tabs)
        
        # Cargar imágenes en el visor si están disponibles
        if self.miniaturas:
            excluded_set = set(self.config.get("excluded_pages", []))
            self.basic_viewer.load_pages(self.total_pages, self.miniaturas, excluded_set)
        
        # Actualizar vista previa inicial
        self.on_text_changed()
        
        # Botones Aceptar/Cancelar
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
        
        self.setLayout(main_layout)
    
    def parse_exclusion_text(self, text, total_pages):
        """
        Parsea el texto de exclusión y retorna lista de páginas a excluir
        
        Args:
            text: Texto con la sintaxis de exclusión
            total_pages: Total de páginas del documento
            
        Returns:
            (excluded_pages, errors) - Lista de páginas y lista de errores
        """
        excluded = set()
        errors = []
        
        if not text.strip():
            return [], []
        
        # Separar por comas
        parts = [p.strip() for p in text.split(',') if p.strip()]
        
        for part in parts:
            try:
                # Verificar si es un rango (contiene '-' pero no al inicio)
                if '-' in part and not part.startswith('-'):
                    # Puede ser rango normal o rango con negativos
                    range_parts = part.split('-')
                    
                    # Caso especial: rangos negativos como "-5:-1"
                    if part.count('-') >= 2:
                        # Detectar patrón -N:-M
                        match = re.match(r'^(-\d+):(-\d+)$', part)
                        if match:
                            start = int(match.group(1))
                            end = int(match.group(2))
                            
                            # Convertir negativos a positivos
                            if start < 0:
                                start = total_pages + start + 1
                            if end < 0:
                                end = total_pages + end + 1
                            
                            if start > end:
                                start, end = end, start
                            
                            for page in range(start, end + 1):
                                if 1 <= page <= total_pages:
                                    excluded.add(page)
                        else:
                            errors.append(f"Formato inválido: '{part}'")
                    else:
                        # Rango normal
                        if len(range_parts) == 2:
                            start = int(range_parts[0])
                            end = int(range_parts[1])
                            
                            # Convertir negativos
                            if start < 0:
                                start = total_pages + start + 1
                            if end < 0:
                                end = total_pages + end + 1
                            
                            if start > end:
                                start, end = end, start
                            
                            for page in range(start, end + 1):
                                if 1 <= page <= total_pages:
                                    excluded.add(page)
                        else:
                            errors.append(f"Rango inválido: '{part}'")
                
                else:
                    # Página individual
                    page = int(part)
                    
                    # Convertir negativos
                    if page < 0:
                        page = total_pages + page + 1
                    
                    if 1 <= page <= total_pages:
                        excluded.add(page)
                    else:
                        errors.append(f"Página fuera de rango: {page}")
            
            except ValueError:
                errors.append(f"Formato inválido: '{part}'")
            except Exception as e:
                errors.append(f"Error en '{part}': {str(e)}")
        
        return sorted(list(excluded)), errors
    
    def on_text_changed(self):
        """Actualiza la vista previa cuando cambia el texto"""
        text = self.text_edit.toPlainText()
        
        if not text.strip():
            self.preview_text.setHtml("<i>No se excluirá ninguna página</i>")
            # Sincronizar con visor visual
            self.basic_viewer.update_excluded_pages([])
            return
        
        excluded_pages, errors = self.parse_exclusion_text(text, self.total_pages)
        
        html = "<style>body { font-family: Arial; font-size: 10pt; }</style>"
        
        if excluded_pages:
            pages_str = ", ".join(str(p) for p in excluded_pages)
            html += f"<b>✓ Páginas a excluir ({len(excluded_pages)}):</b><br>"
            html += f"<span style='color: #2b88d8;'>{pages_str}</span>"
        else:
            html += "<i>No se encontraron páginas válidas</i>"
        
        if errors:
            html += "<br><br><b style='color: #e04040;'>⚠ Errores:</b><br>"
            html += "<br>".join(f"<span style='color: #e04040;'>• {err}</span>" for err in errors)
        
        if self.total_pages > 0:
            html += f"<br><br><small><i>Total de páginas del documento: {self.total_pages}</i></small>"
        
        self.preview_text.setHtml(html)
        
        # Sincronizar con visor visual
        self.basic_viewer.update_excluded_pages(excluded_pages)
    
    def on_visual_exclusion_toggled(self, page_number, excluded):
        """Maneja el cambio de exclusión desde el visor visual"""
        # Obtener lista actual de exclusiones
        current_text = self.text_edit.toPlainText()
        current_excluded, _ = self.parse_exclusion_text(current_text, self.total_pages)
        
        # Modificar la lista
        if excluded:
            if page_number not in current_excluded:
                current_excluded.append(page_number)
        else:
            if page_number in current_excluded:
                current_excluded.remove(page_number)
        
        # Reconstruir el texto
        current_excluded.sort()
        new_text = self._build_exclusion_text(current_excluded)
        
        # Actualizar el campo de texto (esto disparará on_text_changed)
        self.text_edit.blockSignals(True)
        self.text_edit.setPlainText(new_text)
        self.text_edit.blockSignals(False)
        
        # Actualizar manualmente la vista previa
        self.on_text_changed()
    
    def _build_exclusion_text(self, pages):
        """
        Construye el texto de exclusión desde una lista de páginas
        
        Args:
            pages: Lista ordenada de números de página
            
        Returns:
            String con formato de rangos optimizado
        """
        if not pages:
            return ""
        
        ranges = []
        i = 0
        
        while i < len(pages):
            start = pages[i]
            end = start
            
            # Buscar rango consecutivo
            while i + 1 < len(pages) and pages[i + 1] == pages[i] + 1:
                i += 1
                end = pages[i]
            
            # Agregar rango o página individual
            if start == end:
                ranges.append(str(start))
            else:
                ranges.append(f"{start}-{end}")
            
            i += 1
        
        return ", ".join(ranges)
    
    def accept(self):
        """Guarda la configuración y acepta"""
        text = self.text_edit.toPlainText().strip()
        excluded_pages, _ = self.parse_exclusion_text(text, self.total_pages)
        
        self.config["exclusion_text"] = text
        self.config["excluded_pages"] = excluded_pages
        
        self.result = self.config
        super().accept()
    
    def reject(self):
        """Rechaza los cambios"""
        self.result = self.original_config
        super().reject()