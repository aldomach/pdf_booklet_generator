"""
Elegir qué partes guardar o abrir de una configuración o un proyecto
"""
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class PartsDialog(QDialog):
    """Lista de casillas; elegidas() retorna las claves marcadas"""
    
    def __init__(self, titulo, partes, parent=None):
        """
        Args:
            titulo: Empieza con el verbo del botón, como "Guardar proyecto"
            partes: Lista de (clave, nombre, detalle, marcada)
        """
        super().__init__(parent)
        self.setWindowTitle(titulo)
        accion = titulo.split()[0]
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"¿Qué querés {accion.lower()}?"))
        self.casillas = {}
        for clave, nombre, detalle, marcada in partes:
            casilla = QCheckBox((f"{nombre}: {detalle}" if detalle else nombre).replace("&", "&&"))
            casilla.setChecked(marcada)
            casilla.toggled.connect(self.actualizar)
            self.casillas[clave] = casilla
            layout.addWidget(casilla)
        if accion == "Abrir":
            layout.addWidget(QLabel("Lo que no marques queda como está."))
        
        fila = QHBoxLayout()
        for texto, valor in (("Todo", True), ("Nada", False)):
            boton = QPushButton(texto)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, v=valor: self.marcar(v))
            fila.addWidget(boton)
        fila.addStretch()
        botones = QDialogButtonBox()
        self.btn_aceptar = botones.addButton("Guardar..." if accion == "Guardar" else accion, QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_aceptar.setDefault(True)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        fila.addWidget(botones)
        layout.addLayout(fila)
        self.actualizar()
    
    def marcar(self, valor):
        for casilla in self.casillas.values():
            casilla.setChecked(valor)
    
    def actualizar(self):
        self.btn_aceptar.setEnabled(bool(self.elegidas()))
    
    def elegidas(self):
        return [clave for clave, casilla in self.casillas.items() if casilla.isChecked()]
