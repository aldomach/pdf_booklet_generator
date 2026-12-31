"""
Armado del libro: del PDF original a las hojas impuestas. No usa la ventana, así que puede
correr en segundo plano; lo que el usuario eligió llega en OpcionesLibro.
"""
import copy
import functools
import itertools
import logging
import os
import tempfile
from dataclasses import dataclass, field, replace

from pdf2image import convert_from_path
from PIL import Image

from config.page_numbering import CON_NUMERO, OCULTO, SIN_CONTAR
from .booklet_a4 import BookletA4
from .booklet_a5 import BookletA5
from .booklet_a7 import BookletA7
from .booklet_a8 import BookletA8
from .cover_sheet import agregar_hoja_lomo, crear_pdf_lomo, crear_pliego_tapa
from .formatos import ARMADOS, HOJAS_LIBRO, clave_armado, medida_cara, proporcion
from .image_transform_utils import ajuste_de
from .print_shop import crear_pdf_grafica
from .image_utils import contar_paginas_pdf
from .pdf_loader import (
    SEPARACION, ConversorPorBloques, PaginaPdf, PaginasBajoDemanda, es_del_libro, ubicar
)
from .pdf_utils import (
    COLORES_LINEAS, add_cover_pages, apply_module_insertions, calculate_numbering_range,
    compute_position, crear_cara, cantidad_de_modulo, numero_en_libro, pagina_blanca
)
from .vector_pages import FuenteVectorial, NoSePuedeIncrustar, incrustar

# El nombre de la clase no coincide con el del formato: viene de un esquema anterior
CLASES = {"A5": BookletA4, "A6": BookletA5, "A7": BookletA7, "A8": BookletA8, "A6H": BookletA5, "A8H": BookletA8}

# Páginas en cada hoja (dos caras) y en cada firma (None: la elige el usuario)
PAGINAS_POR_HOJA = {"A5": (4, None), "A6": (8, None), "A7": (16, None), "A8": (32, 32), "A6H": (8, None), "A8H": (32, 32)}

# Las dos tablas van por armado (ver formatos.py), que coincide con el formato solo en hoja A4


# Puntos por pulgada de las páginas en el PDF final. Las demás se achican, y eso las hace más nítidas
DPI_FINAL = {"A4": 200}


@dataclass(frozen=True)
class Calidad:
    """Calidad de las vistas previas. El PDF final no depende de esto"""
    nombre: str
    dpi_paginas: int
    pagina_en_hoja: tuple  # Tamaño de cada página al armar las hojas
    dpi_hojas: int


CALIDADES = {
    "rapida": Calidad("Rápida", 36, (210, 297), 50),
    "normal": Calidad("Normal", 100, (420, 594), 72),
    "alta": Calidad("Alta", 150, (595, 842), 110)
}


@dataclass
class OpcionesLibro:
    """Copia de lo elegido en la ventana en un momento dado"""
    formato: str  # Tamaño del libro terminado
    firma: int
    excluidas: list = field(default_factory=list)
    modulos: list = field(default_factory=list)
    modulos_tras_excluir: bool = False  # Contar las posiciones sobre lo que queda, no sobre el original
    tapas: dict = None  # Configuración de "tapa" y "contratapa", o None si no van en el libro
    numeracion: object = None
    linea_corte: bool = False
    linea_doblez: bool = False
    bordes: bool = False
    hoja: str = "a4"  # Dónde se imprime: una de HOJAS_LIBRO
    
    @property
    def armado(self):
        """Cómo se corta y se dobla: clave de CLASES y PAGINAS_POR_HOJA"""
        return clave_armado(self.formato, self.hoja)


def preparar_paginas(paginas, opciones, crear=None):
    """
    Aplica blancas, exclusiones, tapas y relleno.
    
    Args:
        crear: Función que genera la tapa y la contratapa; si no, crear_cara
        
    Returns:
        (páginas, cantidad antes del relleno, que no se numera)
    """
    # Lo normal es ubicar las insertadas sobre el PDF original, para que "después de la 10" sea
    # siempre la 10 del PDF aunque se excluyan páginas anteriores
    excluidas = set(opciones.excluidas)
    if opciones.modulos_tras_excluir:
        paginas = [pagina for i, pagina in enumerate(paginas, 1) if i not in excluidas]
        paginas = apply_module_insertions(paginas, opciones.modulos)
    else:
        # "originales" sigue viva mientras se compara, así ninguna página nueva repite un id
        originales = paginas
        quitar = {id(pagina) for i, pagina in enumerate(originales, 1) if i in excluidas}
        paginas = [p for p in apply_module_insertions(originales, opciones.modulos) if id(p) not in quitar]
    
    tapas = opciones.tapas
    crear = crear or functools.partial(crear_cara, medida=medida_cara(opciones.formato))
    if tapas:
        paginas = add_cover_pages(paginas, tapas["tapa"], tapas["contratapa"], crear)
    
    reales = len(paginas)
    relleno = CLASES[opciones.armado].calcular_paginacion(reales, opciones.firma) - reales
    size = paginas[0].size if paginas else (595, 842)
    # La contratapa tiene que quedar siempre última
    con_contratapa = tapas and tapas["contratapa"].get("agregar", False) and paginas
    posicion = reales - 1 if con_contratapa else reales
    paginas[posicion:posicion] = [pagina_blanca(size, "relleno") for _ in range(relleno)]
    return paginas, reales


def contar_paginas(total_pdf, opciones):
    """
    Cuenta las páginas del libro sin armarlo.
    
    Returns:
        (agregadas por el usuario, de relleno, total)
    """
    originales = total_pdf - sum(1 for n in set(opciones.excluidas) if 1 <= n <= total_pdf)
    agregadas = sum(cantidad_de_modulo(modulo) for modulo in opciones.modulos)
    if opciones.tapas:
        agregadas += sum(calculate_numbering_range(opciones.tapas["tapa"], opciones.tapas["contratapa"]))
    reales = originales + agregadas
    total = CLASES[opciones.armado].calcular_paginacion(reales, opciones.firma)
    return agregadas, total - reales, total


def contar_hojas(total, armado, firma):
    """Hojas de papel que ocupa un libro de 'total' páginas (ya con el relleno)"""
    por_hoja, firma_fija = PAGINAS_POR_HOJA[armado]
    firma = firma_fija or firma
    return sum(-(-min(firma, total - desde) // por_hoja) for desde in range(0, total, firma))


def comparar_patrones(total_pdf, opciones, firmas):
    """
    Resume cómo queda el libro con cada tamaño de cuadernillo.
    
    Returns:
        Lista de diccionarios con "hojas", "cuadernillos", "ultimo" (páginas del último),
        "blancas" (de relleno) y "recomendado"
    """
    resumen = []
    for firma in firmas:
        _, relleno, total = contar_paginas(total_pdf, replace(opciones, firma=firma))
        resumen.append({
            "hojas": contar_hojas(total, opciones.armado, firma), "cuadernillos": -(-total // firma),
            "ultimo": (total - 1) % firma + 1 if total else 0, "blancas": relleno
        })
    # Menos blancas y, a igualdad, menos cuadernillos; pero sin que el último quede raquítico
    mejor = min(
        range(len(firmas)),
        key=lambda i: (resumen[i]["blancas"], resumen[i]["ultimo"] * 2 < firmas[i] and resumen[i]["cuadernillos"] > 1,
                       resumen[i]["cuadernillos"], firmas[i])
    )
    for i, fila in enumerate(resumen):
        fila["recomendado"] = i == mejor
    return resumen


def preparar_numeracion(opciones, paginas):
    """Copia la numeración, sumando a lo que se omite las tapas, sus blancas y lo que no lleva número"""
    numeracion = copy.deepcopy(opciones.numeracion)
    numeracion.saltear, numeracion.no_imprimir = set(), set()
    for i, pagina in enumerate(paginas, 1):
        estado = CON_NUMERO
        if isinstance(pagina, PaginaPdf) and es_del_libro(pagina.numero):
            estado = numeracion.estado_de(pagina.numero)
        if pagina.info.get("sin_numero") or estado == SIN_CONTAR:
            numeracion.saltear.add(i)
        elif pagina.info.get("numero_oculto") or estado == OCULTO:
            numeracion.no_imprimir.add(i)
    if opciones.tapas:
        primeras, ultimas = calculate_numbering_range(opciones.tapas["tapa"], opciones.tapas["contratapa"])
        numeracion.omit_first += primeras
        numeracion.omit_last += ultimas
    return numeracion


def dibujar_hojas(paginas, reales, opciones, salida, colores_lineas=None, solo_hoja=None):
    """Impone las páginas y las guarda en un PDF: todas las hojas, o solo una (desde 0)"""
    papel = HOJAS_LIBRO[opciones.hoja].medidas
    if ARMADOS[opciones.armado].gira_papel:
        papel = papel[::-1]
    CLASES[opciones.armado].crear_pdf(
        None, salida, opciones.firma, opciones.linea_corte, opciones.linea_doblez, opciones.bordes,
        preparar_numeracion(opciones, paginas), paginas, total_real_pages=reales, colores_lineas=colores_lineas,
        solo_hoja=solo_hoja, papel=papel
    )


@dataclass(frozen=True)
class PaginaSimulada:
    """Una página en su lugar de la hoja. Medidas en pt, desde abajo a la izquierda"""
    numero: int  # En el libro
    tipo: str  # Ver simulation_utils.ETIQUETAS; None si es del PDF
    x: float
    y: float
    ancho: float
    alto: float
    giro: int  # Antihorario
    impreso: tuple  # (texto, x, y) del número que se imprime, dentro de la página; None si no lleva


@dataclass(frozen=True)
class CaraSimulada:
    ancho: float
    alto: float
    paginas: list
    lineas: list  # (tipo, x1, y1, x2, y2)


class _Testigo:
    """Ocupa el lugar de una página al imponer, y anota dónde la pusieron (ver draw_image)"""
    
    def __init__(self, size, anotar, giro=0):
        self.size, self.anotar, self.giro = size, anotar, giro
    
    def rotate(self, angulo, expand=False):
        size = self.size[::-1] if angulo % 180 else self.size
        return _Testigo(size, self.anotar, self.giro + angulo)
    
    def dibujar(self, canvas, x, y, ancho, alto):
        self.anotar(canvas.getPageNumber(), x, y, ancho, alto, self.giro)


class VistaHojas:
    """Arma, de a una, las hojas impuestas para la vista de impresión"""
    
    def __init__(self, documento, ajuste, paginas, opciones, simulada, calidad, crear=None):
        """
        Args:
            paginas: Páginas del libro original
            simulada: True si se va a usar caras_simuladas, y no crear
            calidad: Una de CALIDADES
            crear: Función que genera las tapas (ver preparar_paginas)
        """
        self.documento, self.ajuste = documento, ajuste
        self.opciones, self.calidad = opciones, calidad
        self.proporcion = proporcion(opciones.formato)
        ancho = calidad.pagina_en_hoja[0]
        self.pagina_en_hoja = ancho, round(ancho * self.proporcion)
        # Para la simulación alcanza con saber qué va en cada lugar: no hace falta generar las tapas
        crear = (lambda config, cara, size: pagina_blanca(size)) if simulada else crear
        self.paginas, self.reales = preparar_paginas(paginas, opciones, crear)
        
        self.cantidad = contar_hojas(len(self.paginas), opciones.armado, opciones.firma)
        ancho, alto = HOJAS_LIBRO[opciones.hoja].medidas
        self.forma_hoja = ancho / alto if ARMADOS[opciones.armado].apaisada else alto / ancho  # Alto / ancho
    
    def crear(self, indice):
        """Retorna (anverso, reverso) de una hoja, desde 0"""
        with tempfile.TemporaryDirectory() as carpeta:
            pdf = os.path.join(carpeta, "hoja.pdf")
            # Primero averiguar qué páginas lleva, para convertirlas todas juntas
            usadas, vacia = {}, Image.new("RGB", (1, 1))
            self._dibujar(indice, pdf, lambda pagina, i: usadas.update({i: pagina}) or vacia)
            imagenes = self._conseguir_paginas(usadas)
            self._dibujar(indice, pdf, lambda pagina, i: imagenes[i], COLORES_LINEAS)
            # En pantalla todas las hojas se ven del mismo tamaño: una más grande no necesita más puntos
            reduccion = HOJAS_LIBRO["a4"].medidas[0] / HOJAS_LIBRO[self.opciones.hoja].medidas[0]
            return tuple(convert_from_path(pdf, dpi=round(self.calidad.dpi_hojas * reduccion)))
    
    def _dibujar(self, indice, pdf, conseguir, colores=None):
        dibujar_hojas(
            PaginasBajoDemanda(self.paginas, conseguir), self.reales, self.opciones, pdf, colores, indice
        )
    
    def caras_simuladas(self):
        """
        Todas las caras de las hojas, en orden, sin contenido: qué página va en cada lugar. Las
        ubica el mismo código que hace el PDF.
        """
        opciones, armado = self.opciones, ARMADOS[self.opciones.armado]
        ancho, alto = HOJAS_LIBRO[opciones.hoja].medidas
        if armado.apaisada:
            ancho, alto = alto, ancho
        numeracion, caras = preparar_numeracion(opciones, self.paginas), [[] for _ in range(self.cantidad * 2)]
        
        def conseguir(pagina, i):
            def anotar(cara, x, y, w, h, giro):
                texto, impreso = numero_en_libro(i + 1, self.reales, numeracion), None
                if texto:
                    medidas = (h, w) if giro % 180 else (w, h)
                    impreso = texto, *compute_position(numeracion.pos_mode, *medidas, numeracion.margin)
                caras[cara - 1].append(
                    PaginaSimulada(i + 1, pagina.info.get("tipo_pagina"), x, y, w, h, giro, impreso)
                )
            return _Testigo(self.pagina_en_hoja, anotar)
        
        with tempfile.TemporaryDirectory() as carpeta:
            self._dibujar(None, os.path.join(carpeta, "hojas.pdf"), conseguir)
        
        columnas, filas = armado.piezas
        lineas = []
        if opciones.linea_corte:
            lineas += [("corte", ancho * i / columnas, 0, ancho * i / columnas, alto) for i in range(1, columnas)]
            lineas += [("corte", 0, alto * i / filas, ancho, alto * i / filas) for i in range(1, filas)]
        if opciones.linea_doblez and armado.dobla_al_ancho:
            lineas += [("doblez", ancho * (i + 0.5) / columnas, 0, ancho * (i + 0.5) / columnas, alto) for i in range(columnas)]
        elif opciones.linea_doblez:
            lineas += [("doblez", 0, alto * (i + 0.5) / filas, ancho, alto * (i + 0.5) / filas) for i in range(filas)]
        return [CaraSimulada(ancho, alto, paginas, lineas) for paginas in caras]
    
    def _conseguir_paginas(self, usadas):
        tamano = self.pagina_en_hoja
        numeros = [pagina.numero for pagina in usadas.values() if isinstance(pagina, PaginaPdf)]
        # Convertir al tamaño en que se van a ver: 11,7 pulgadas es el alto de una A4
        del_pdf = self.documento.convertir(numeros, round(max(tamano) / 11.7))
        return {
            i: ubicar(del_pdf[pagina.numero], pagina.numero, self.ajuste, self.proporcion)
            if isinstance(pagina, PaginaPdf) else pagina.resize(tamano, reducing_gap=2.0)
            for i, pagina in usadas.items()
        }


def crear_libro(documento, ajuste, opciones, salida, avance):
    """
    Genera el libro y, si se pidió, la versión para gráfica (ver SalidaLibro).
    
    Returns:
        Aviso para el usuario, o ""
    """
    if salida.nitido:
        try:
            _crear_libro(documento, ajuste, opciones, salida, avance, FuenteVectorial(documento, SEPARACION))
            return ""
        except NoSePuedeIncrustar as e:
            logging.warning(f"No se puede usar texto nítido: {e}")
            _crear_libro(documento, ajuste, opciones, salida, avance)
            return "\nEste PDF no permite texto nítido: se guardó como imagen."
    _crear_libro(documento, ajuste, opciones, salida, avance)
    return ""


def _crear_libro(documento, ajuste, opciones, salida, avance, vectorial=None):
    """
    Args:
        vectorial: FuenteVectorial para colocar las páginas originales, o None para convertirlas
                   en imágenes
    """
    total = contar_paginas_pdf(documento.archivo)
    forma = proporcion(opciones.formato)
    paginas, reales = preparar_paginas([PaginaPdf(i) for i in range(1, total + 1)], opciones)
    convertir = ConversorPorBloques(documento, total, DPI_FINAL.get(opciones.formato, 150), ajuste, forma)
    # Cada página se dibuja una vez por archivo; las originales, además, se incrustan
    pasos, a_dibujar = itertools.count(1), len(paginas) * (2 if salida.grafica else 1) * (2 if vectorial else 1)
    registro = []
    
    def avanzar():
        avance(min(next(pasos), a_dibujar), a_dibujar)
    
    def conseguir(pagina, _indice):
        avanzar()
        if not isinstance(pagina, PaginaPdf):
            return pagina
        numero = pagina.numero
        if vectorial and vectorial.sirve(numero):
            propio = ajuste_de(ajuste, numero) if es_del_libro(numero) else None
            # Para los bordes alcanza con poca calidad
            return vectorial.pagina(
                numero, propio, registro, lambda: ubicar(documento.convertir([numero], 50)[numero], numero, ajuste, forma),
                forma
            )
        return convertir(numero)
    
    def terminar(pdf):
        if registro:
            incrustar(pdf, registro, vectorial, avanzar)
            os.replace(pdf + ".tmp", pdf)
            registro.clear()
    
    paginas = PaginasBajoDemanda(paginas, conseguir)
    dibujar_hojas(paginas, reales, opciones, salida.armado)
    terminar(salida.armado)
    if salida.grafica:
        crear_pdf_grafica(
            paginas, reales, preparar_numeracion(opciones, paginas), opciones.formato, salida.ruta_grafica, *salida.grafica
        )
        terminar(salida.ruta_grafica)


def separar_caras(pdf, anverso, reverso, reverso_al_reves):
    """Separa un PDF en dos: las caras del frente y las del dorso"""
    import pypdf
    
    with open(pdf, "rb") as f:
        paginas = list(pypdf.PdfReader(f).pages)
        dorso = paginas[1::2]
        for destino, caras in ((anverso, paginas[::2]), (reverso, dorso[::-1] if reverso_al_reves else dorso)):
            writer = pypdf.PdfWriter()
            for cara in caras:
                writer.add_page(cara)
            with open(destino, "wb") as f_out:
                writer.write(f_out)
    # Eliminar solo con el archivo ya cerrado: Windows no permite borrar archivos abiertos
    os.remove(pdf)


@dataclass
class SalidaLibro:
    """Dónde guardar el libro y qué archivos crear además"""
    libro: str
    pliego: bool = False
    lomo_al_final: bool = False
    lomo_aparte: bool = False
    separar: bool = False
    reverso_al_reves: bool = False
    nitido: bool = False  # Colocar las páginas originales en lugar de convertirlas en imagen
    grafica: tuple = None  # (sangrado, margen) en mm, para crear también el PDF para gráfica
    
    def _junto_al_libro(self, final):
        base = os.path.splitext(self.libro)[0]
        return (base[:-len("_booklet")] if base.endswith("_booklet") else base) + final
    
    @property
    def ruta_pliego(self):
        return self._junto_al_libro("_tapa.pdf")
    
    @property
    def ruta_lomo(self):
        return self._junto_al_libro("_lomo.pdf")
    
    @property
    def ruta_grafica(self):
        return self._junto_al_libro("_grafica.pdf")
    
    @property
    def rutas_caras(self):
        return self._junto_al_libro("_anverso.pdf"), self._junto_al_libro("_reverso.pdf")
    
    @property
    def armado(self):
        """
        Dónde se arma el libro. Para separar las caras se usa un archivo de paso: el libro entero
        puede existir de antes, y no hay que tocarlo.
        """
        return self.libro + ".tmp" if self.separar else self.libro
    
    def archivos(self):
        """Todos los que van a quedar guardados, primero el libro"""
        return [
            *(self.rutas_caras if self.separar else [self.libro]),
            *([self.ruta_pliego] if self.pliego else []), *([self.ruta_lomo] if self.lomo_aparte else []), *([self.ruta_grafica] if self.grafica else [])
        ]


def guardar_libro(documento, ajuste, opciones, config_tapas, salida, avance):
    """
    Genera el libro y los archivos que lo acompañan.
    
    Args:
        config_tapas: Configuración de tapa, contratapa y lomo, para el pliego y la hoja del lomo
        
    Returns:
        Mensaje para el usuario
    """
    try:
        return _guardar_libro(documento, ajuste, opciones, config_tapas, salida, avance)
    finally:
        # Si se canceló o falló, no dejar el archivo de paso
        if salida.separar and os.path.exists(salida.armado):
            os.remove(salida.armado)


def _guardar_libro(documento, ajuste, opciones, config_tapas, salida, avance):
    nombre = os.path.basename
    libro = salida.armado
    aviso = crear_libro(documento, ajuste, opciones, salida, avance)
    avance(0, 0)
    
    if salida.grafica:
        aviso = f"\nPara gráfica: {nombre(salida.ruta_grafica)}{aviso}"
    if salida.lomo_al_final:
        agregar_hoja_lomo(libro, config_tapas, opciones.formato)
        aviso += "\nEl lomo está en la última hoja."
    if salida.lomo_aparte:
        crear_pdf_lomo(config_tapas, opciones.formato, salida.ruta_lomo, HOJAS_LIBRO[opciones.hoja].medidas)
        aviso += f"\nLomo: {nombre(salida.ruta_lomo)}. Imprimilo al 100 % (sin ajustar a la página)."
    if salida.pliego:
        pliego = salida.ruta_pliego
        hoja = crear_pliego_tapa(config_tapas, opciones.formato, pliego)
        aviso += (
            f"\nPliego de tapa: {nombre(pliego)}\n"
            f"Imprimilo en hoja {hoja}, horizontal, al 100 % (sin ajustar a la página)."
        )
    if salida.separar:
        anverso, reverso = salida.rutas_caras
        separar_caras(libro, anverso, reverso, salida.reverso_al_reves)
        return f"Booklets creados: {nombre(anverso)} y {nombre(reverso)}{aviso}"
    return f"Booklet creado: {nombre(libro)}{aviso}"
