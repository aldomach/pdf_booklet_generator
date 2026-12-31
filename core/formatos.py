"""
Hojas para imprimir y tamaños de libro que salen de cada una.

Hay cuatro armados, según cómo se corta y se dobla la hoja. Cada uno lleva el nombre del libro
que da en una A4. En una A3 el mismo armado da el tamaño siguiente: doblarla da un A4. Los que
terminan en "H" son iguales, con la hoja acostada: dan un libro más ancho que alto.

La forma de la página depende del libro: ver medida_cara.
"""
from dataclasses import dataclass

from reportlab.lib.pagesizes import A3, A4, LEGAL, LETTER
from reportlab.lib.units import mm


@dataclass(frozen=True)
class Armado:
    """Cómo se pasa de la hoja impresa al libro"""
    paginas_por_hoja: int  # Contando las dos caras
    hojas_maximas: int  # Por cuadernillo
    piezas: tuple  # (columnas, filas) en que se corta la hoja
    apaisada: bool
    dobla_al_ancho: bool  # True si el doblez de cada pieza es una línea vertical
    gira_papel: bool = False  # Usar el dibujo de siempre con la hoja acostada
    
    @property
    def cantidad_piezas(self):
        return self.piezas[0] * self.piezas[1]


ARMADOS = {
    "A5": Armado(4, 8, (1, 1), True, True),
    "A6": Armado(8, 4, (1, 2), False, True),
    "A7": Armado(16, 2, (2, 2), False, False),
    "A8": Armado(32, 1, (2, 4), False, True),
    "A6H": Armado(8, 4, (1, 2), True, True, True),
    "A8H": Armado(32, 1, (2, 4), True, True, True)
}


@dataclass(frozen=True)
class Hoja:
    nombre: str
    medidas: tuple  # En pt, vertical
    formatos: tuple  # Libros que da, en el orden de ARMADOS. Los nuevos van al final: se guarda su posición


def _formatos(*nombres):
    """Los cuatro libros de una hoja, y los dos apaisados que salen de cortarla igual pero acostada"""
    return (*nombres, f"{nombres[1]} apaisado", f"{nombres[3]} apaisado")


HOJAS_LIBRO = {
    "a4": Hoja("A4", A4, _formatos("A5", "A6", "A7", "A8")),
    "a3": Hoja("A3", A3, _formatos("A4", "A5", "A6", "A7")),
    "carta": Hoja("Carta", LETTER, _formatos("1/2 carta", "1/4 carta", "1/8 carta", "1/16 carta")),
    "oficio": Hoja("Oficio", LEGAL, _formatos("1/2 oficio", "1/4 oficio", "1/8 oficio", "1/16 oficio"))
}

MEDIDA_A4 = (210, 297)
NOMBRES_LIBRO = {"A7": "Pocket", "A8": "Mini"}  # Los demás son "Libro"

# Reducción de cada formato respecto de una A4: las medidas y letras de las tapas se piensan en A4
ESCALA_FORMATO = {"A4": 1, "A5": 0.5 ** 0.5, "A6": 0.5, "A7": 0.5 ** 1.5, "A8": 0.25}
_MEDIDAS_CARA = {formato: MEDIDA_A4 for formato in ESCALA_FORMATO}


def _medida_en_hoja(armado, hoja):
    """Página que da un armado, en mm"""
    ancho, alto = (lado / mm for lado in (hoja.medidas[::-1] if armado.apaisada else hoja.medidas))
    ancho, alto = ancho / armado.piezas[0], alto / armado.piezas[1]
    return (ancho / 2, alto) if armado.dobla_al_ancho else (alto / 2, ancho)


for _hoja in HOJAS_LIBRO.values():
    for _formato, _armado in zip(_hoja.formatos, ARMADOS.values()):
        if _formato not in ESCALA_FORMATO:
            _ancho, _alto = _medida_en_hoja(_armado, _hoja)
            _escala = min(_ancho / MEDIDA_A4[0], _alto / MEDIDA_A4[1])
            ESCALA_FORMATO[_formato] = _escala
            _MEDIDAS_CARA[_formato] = (_ancho / _escala, _alto / _escala)


def medida_cara(formato):
    """
    Ancho y alto de una página, en mm y a escala de una A4: el rectángulo con la forma de ese libro
    donde entra justo una A4. Por ESCALA_FORMATO da la medida real.
    """
    return _MEDIDAS_CARA[formato]


def proporcion(formato):
    """Alto dividido ancho de la página"""
    ancho, alto = medida_cara(formato)
    return alto / ancho


def medida_libro(formato):
    """Ancho y alto reales del libro cerrado, en pt"""
    ancho, alto = medida_cara(formato)
    return ancho * mm * ESCALA_FORMATO[formato], alto * mm * ESCALA_FORMATO[formato]


def texto_medidas(formato):
    """Por ejemplo "14,8 × 21 cm" """
    # Las medidas A se nombran redondeadas para abajo: la A5 es de 148 mm, no 148,5
    redondear = (lambda lado: int(lado + 0.01)) if formato.startswith("A") else round
    ancho, alto = (redondear(lado / mm) / 10 for lado in medida_libro(formato))
    return f"{ancho:g} × {alto:g} cm".replace(".", ",")


def clave_armado(formato, hoja="a4"):
    """Armado que da ese libro en esa hoja (clave de ARMADOS)"""
    return list(ARMADOS)[HOJAS_LIBRO[hoja].formatos.index(formato)]


def tipo_libro(formato):
    return NOMBRES_LIBRO.get(formato, "Libro")


def nombre_libro(formato):
    """Texto para elegir un libro, por ejemplo "Libro (A5) (14,8 × 21 cm)" """
    return f"{tipo_libro(formato)} ({formato}) ({texto_medidas(formato)})"


def patrones(formato, hoja="a4"):
    """Cuadernillos posibles: lista de (texto, páginas por cuadernillo)"""
    armado, nombre = ARMADOS[clave_armado(formato, hoja)], HOJAS_LIBRO[hoja].nombre
    return [
        (f"{n} {'hoja' if n == 1 else 'hojas'} {nombre} ({n * armado.paginas_por_hoja} páginas)",
         n * armado.paginas_por_hoja)
        for n in range(1, armado.hojas_maximas + 1)
    ]


def pasos(formato, hoja="a4"):
    """Qué hacer con la hoja impresa: (cómo darla vuelta, cómo cortarla, cómo doblarla)"""
    armado = ARMADOS[clave_armado(formato, hoja)]
    piezas = armado.cantidad_piezas
    return (
        f"Doble faz, volteando por el borde {'corto' if armado.apaisada else 'largo'}",
        "No se corta" if piezas == 1 else f"Cortar en {piezas}",
        "Doblar al medio" if piezas == 1 else "Apilar y doblar todo junto"
    )


def instrucciones(formato, hoja, firma, paginas=0, separadas=False, tapas_aparte=False):
    """
    Todo lo que hay que hacer con el PDF para llegar al libro: lista de (qué hacer, cómo).
    
    Args:
        firma: Páginas por cuadernillo
        paginas: Las del libro, con el relleno; 0 si todavía no se sabe
        separadas: Si el anverso y el reverso se guardan en dos PDF
        tapas_aparte: Si las tapas van en un pliego
    """
    armado, nombre = ARMADOS[clave_armado(formato, hoja)], HOJAS_LIBRO[hoja].nombre
    piezas, por_cuadernillo = armado.cantidad_piezas, max(1, firma // armado.paginas_por_hoja)
    cuadernillos = -(-paginas // firma) if paginas else 0
    hojas = sum(-(-min(firma, paginas - i) // armado.paginas_por_hoja) for i in range(0, paginas, firma))
    borde = "corto" if armado.apaisada else "largo"
    
    def contar(cantidad, cosa):
        return f"{cantidad} {cosa}" + ("" if cantidad == 1 else "s")
    
    imprimir = f"En hoja {nombre}, al 100 % o «tamaño real», nunca «ajustar a la página». "
    if separadas:
        imprimir += (
            "Primero el PDF del anverso; después volvé a poner esas hojas y mandá el del reverso. Cada impresora las "
            "toma distinto: probá antes con una sola hoja, hasta que el dorso quede derecho."
        )
    else:
        imprimir += (
            f"Doble faz, volteando por el borde {borde}. Si la impresora no hace doble faz, marcá «Anverso y reverso "
            "por separado» al crear el PDF. Conviene probar antes con una sola hoja."
        )
    lista = [("Imprimir", imprimir)]
    
    total = f" Este libro lleva {contar(hojas, 'hoja')} en {contar(cuadernillos, 'cuadernillo')}." if paginas else ""
    if por_cuadernillo == 1:
        separar = f"Con el patrón elegido, cada hoja es un cuadernillo.{total}"
    else:
        separar = f"Con el patrón elegido, cada {por_cuadernillo} hojas forman un cuadernillo.{total}"
        separar += " El último puede tener menos." if cuadernillos != 1 else ""
    lista.append(("Separar los cuadernillos", f"{separar} Dejá las hojas en el orden en que salieron, con la página 1 a la vista."))
    
    juntas = "la hoja" if por_cuadernillo == 1 else "juntas todas las hojas de un cuadernillo"
    if piezas > 1:
        lista.append((f"Cortar en {piezas}", f"Cortá {juntas}, por las líneas de corte."))
        lista.append((
            "Apilar las partes",
            "Como se lee la hoja: de izquierda a derecha y de arriba a abajo. La primera queda encima y las demás van "
            "debajo, sin girarlas ni darlas vuelta. Así ya están en orden. Si alguna salió vacía, se tira."
        ))
        lista.append(("Doblar", "Todo el cuadernillo junto, al medio, con la página 1 (o la tapa) hacia afuera."))
    else:
        lista.append(("Doblar", f"Doblá {juntas} al medio, con la página 1 (o la tapa) hacia afuera."))
    
    solo = "Con un solo cuadernillo alcanza con abrochar en el doblez."
    varios = (
        "van uno al lado del otro, en orden y con los dobleces del mismo lado, y se cosen o se pegan por ahí. No se "
        "meten uno adentro de otro."
    )
    unir = solo if cuadernillos == 1 else f"Los cuadernillos {varios}" if cuadernillos else f"{solo} Si son varios, {varios}"
    lista.append(("Unir", unir))
    if tapas_aparte:
        lista.append((
            "Poner la tapa",
            "El pliego de tapa se imprime de un solo lado, al 100 %. Se corta por las marcas llenas, se dobla por las "
            "punteadas y se pega al lomo."
        ))
    return lista
