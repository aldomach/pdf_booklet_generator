"""
Códigos para la contratapa: QR e ISBN (código de barras EAN-13)
"""
import logging
import re

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont

# Barras de cada dígito según su grupo (norma EAN-13): 1 es negro
CODIGO_L = ("0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011")
CODIGO_R = tuple("".join("10"[int(b)] for b in c) for c in CODIGO_L)
CODIGO_G = tuple(c[::-1] for c in CODIGO_R)
# Qué grupo usa cada dígito de la mitad izquierda, según el primero
PARIDAD = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def digito_control(doce):
    """Último dígito de un EAN-13, a partir de los doce primeros"""
    suma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(doce))
    return str(-suma % 10)


def normalizar_isbn(texto):
    """
    Retorna los 13 dígitos de un ISBN escrito con o sin guiones (los de 10 se convierten), o None
    si está mal escrito.
    """
    limpio = re.sub(r"[\s-]", "", texto.upper())
    if re.fullmatch(r"\d{9}[\dX]", limpio):
        valores = [10 if d == "X" else int(d) for d in limpio]
        if sum(v * (10 - i) for i, v in enumerate(valores)) % 11:
            return None
        doce = "978" + limpio[:9]
        return doce + digito_control(doce)
    if re.fullmatch(r"97[89]\d{10}", limpio) and digito_control(limpio[:12]) == limpio[12]:
        return limpio
    return None


def barras_ean13(digitos):
    """Las 95 barras de un EAN-13, como texto de unos (negro) y ceros"""
    izquierda = "".join(
        (CODIGO_L if grupo == "L" else CODIGO_G)[int(d)] for d, grupo in zip(digitos[1:7], PARIDAD[int(digitos[0])])
    )
    return "101" + izquierda + "01010" + "".join(CODIGO_R[int(d)] for d in digitos[7:]) + "101"


def dibujar_isbn(p, caja, texto):
    """Dibuja un ISBN sobre fondo blanco. Retorna False si está mal escrito"""
    digitos = normalizar_isbn(texto)
    if not digitos:
        return False
    p.save()
    p.fillRect(caja, QColor("white"))
    # Sin suavizado y con barras de píxeles enteros, para que el lector las distinga
    p.setRenderHint(p.RenderHint.Antialiasing, False)
    barras = barras_ean13(digitos)
    ancho = int(caja.width() // (len(barras) + 14))  # 7 espacios libres a cada lado
    x = int(caja.center().x() - ancho * len(barras) / 2)
    letra = caja.height() * 0.13
    alto = caja.height() - letra * 2.9
    for i, barra in enumerate(barras):
        if barra == "1":
            p.fillRect(QRectF(x + i * ancho, int(caja.top() + letra * 1.5), ancho, int(alto)), QColor("black"))
    fuente = QFont("Arial")
    fuente.setPixelSize(max(1, round(letra)))
    p.setFont(fuente)
    p.setPen(QColor("black"))
    franja = QRectF(caja.left(), caja.top(), caja.width(), letra * 1.5)
    p.drawText(franja, Qt.AlignmentFlag.AlignCenter, f"ISBN {texto.strip()}")
    franja.moveBottom(caja.bottom())
    p.drawText(franja, Qt.AlignmentFlag.AlignCenter, digitos)
    p.restore()
    return True


def dibujar_qr(p, caja, texto):
    """
    Dibuja un código QR, cuadrado y centrado, sobre fondo blanco. Retorna False si el texto es
    demasiado largo
    """
    from reportlab.graphics.barcode.qrencoder import QR8bitByte, QRCode, QRErrorCorrectLevel
    
    qr = QRCode(None, QRErrorCorrectLevel.M)
    try:
        qr.addData(QR8bitByte(texto))
        qr.make()
    except Exception as e:
        logging.error(f"No se pudo crear el QR: {e}")
        return False
    cantidad = qr.getModuleCount()
    lado = min(caja.width(), caja.height())
    modulo = int(lado // (cantidad + 8))  # 4 espacios libres a cada lado, como pide la norma
    if modulo < 1:
        return False
    total = modulo * (cantidad + 8)
    x, y = int(caja.center().x() - total / 2), int(caja.center().y() - total / 2)
    p.save()
    p.setRenderHint(p.RenderHint.Antialiasing, False)
    p.fillRect(QRectF(x, y, total, total), QColor("white"))
    for fila in range(cantidad):
        for columna in range(cantidad):
            if qr.isDark(fila, columna):
                p.fillRect(QRectF(x + (columna + 4) * modulo, y + (fila + 4) * modulo, modulo, modulo), QColor("black"))
    p.restore()
    return True
