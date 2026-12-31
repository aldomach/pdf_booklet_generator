"""
Preguntas con los botones en español, y el botón para volver una ventana a sus valores iniciales
"""
from PySide6.QtWidgets import QDialogButtonBox, QMessageBox, QPushButton


def preguntar(parent, titulo, texto, *opciones):
    """
    Pregunta algo antes de seguir. "Cancelar" se agrega solo, y es lo que se elige con Escape o Enter.
    Las pruebas la reemplazan: llamarla siempre como messages.preguntar()
    
    Returns:
        La opción elegida, o None si se cancela
    """
    caja = QMessageBox(QMessageBox.Icon.Question, titulo, texto, QMessageBox.StandardButton.NoButton, parent)
    botones = {caja.addButton(opcion, QMessageBox.ButtonRole.AcceptRole): opcion for opcion in opciones}
    cancelar = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    caja.setDefaultButton(cancelar)
    caja.setEscapeButton(cancelar)
    caja.exec()
    return botones.get(caja.clickedButton())


def confirmar_restablecer(dialogo, texto):
    return preguntar(
        dialogo, "Restablecer", f"{texto}\n\nSi después cancelás esta ventana, queda todo como estaba.", "Restablecer"
    ) is not None


def crear_boton_restablecer(dialogo, texto, hay_cambios, restablecer, nombre="Restablecer"):
    """
    Botón que vuelve los controles de una ventana a sus valores iniciales.
    
    Args:
        texto: Qué se pierde
        hay_cambios: Función que dice si hay algo que perder; si no, no pregunta ni hace nada
        restablecer: Función que lo hace
    """
    boton = QPushButton(nombre)
    boton.setToolTip(texto)
    boton.setAutoDefault(False)
    boton.clicked.connect(lambda: hay_cambios() and confirmar_restablecer(dialogo, texto) and restablecer())
    return boton


def agregar_restablecer(botonera, *datos):
    """Suma el botón a los de abajo de una ventana (ver crear_boton_restablecer)"""
    boton = crear_boton_restablecer(*datos)
    botonera.addButton(boton, QDialogButtonBox.ButtonRole.ResetRole)
    return boton
