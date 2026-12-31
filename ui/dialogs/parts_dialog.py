"""
Elegir qué partes guardar o abrir de una configuración o un proyecto
"""
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QRadioButton, QVBoxLayout


class PartsDialog(QDialog):
    """Lista de casillas; elegidas() retorna las claves marcadas"""
    
    def __init__(self, titulo, partes, parent=None, modos=()):
        """
        Args:
            titulo: Empieza con el verbo del botón, como "Guardar proyecto"
            partes: Lista de (clave, nombre, detalle, marcada)
            modos: Para marcar varias de una vez: lista de (texto, claves). Empieza elegido el primero
        """
        super().__init__(parent)
        self.setWindowTitle(titulo)
        accion = titulo.split()[0]
        layout = QVBoxLayout(self)
        self.modos = []
        for texto, claves in modos:
            radio = QRadioButton(texto.replace("&", "&&"))
            radio.setChecked(not self.modos)
            radio.toggled.connect(lambda elegido, c=claves: elegido and self.marcar_solo(c))
            self.modos.append(radio)
            layout.addWidget(radio)
        if modos:
            layout.addSpacing(8)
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
    
    def marcar_solo(self, claves):
        for clave, casilla in self.casillas.items():
            casilla.setChecked(clave in claves)
    
    def actualizar(self):
        self.btn_aceptar.setEnabled(bool(self.elegidas()))
    
    def elegidas(self):
        return [clave for clave, casilla in self.casillas.items() if casilla.isChecked()]
