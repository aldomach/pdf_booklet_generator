"""
Lectura y escritura de listas de páginas como "1-3, 8, -5:-1"
"""
import re

# Un número o un rango; los negativos cuentan desde el final. El rango va con "-" o con ":"
PARTE = re.compile(r"(-?\d+)(?:\s*[-:]\s*(-?\d+))?")


def leer_rangos(texto, total):
    """
    Retorna (páginas ordenadas y sin repetir, lista de errores para mostrar).
    
    Args:
        total: Páginas del documento; las que no existen se ignoran o se informan
    """
    paginas, errores = set(), []
    for parte in (p.strip() for p in texto.split(",")):
        if not parte:
            continue
        partes = PARTE.fullmatch(parte)
        if not partes:
            errores.append(f"Formato inválido: '{parte}'")
            continue
        extremos = [int(n) for n in partes.groups() if n is not None]
        desde, hasta = sorted((n + total + 1 if n < 0 else n) for n in (extremos[0], extremos[-1]))
        validas = range(max(1, desde), min(total, hasta) + 1)
        if not validas:
            errores.append(f"Página fuera de rango: {parte}")
        paginas.update(validas)
    return sorted(paginas), errores


def escribir_rangos(paginas):
    """Escribe una lista de páginas con los rangos agrupados: [1, 2, 3, 8] -> "1-3, 8" """
    tramos = []
    for pagina in sorted(paginas):
        if tramos and pagina == tramos[-1][1] + 1:
            tramos[-1][1] = pagina
        else:
            tramos.append([pagina, pagina])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in tramos)
