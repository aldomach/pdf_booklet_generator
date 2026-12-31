"""
Copia de las plantillas básicas, para que siempre haya con qué hacer una tapa aunque falten los
archivos de plantillas/. Si el archivo está y no tiene errores, vale el archivo.

No editar a mano: después de cambiar uno de esos archivos, correr
    python -m core.plantillas_basicas
"""
import json
import os

CLAVES = ("clasica", "imagen", "minimal")


def leer(clave):
    """La plantilla guardada acá, igual que si se leyera de su archivo"""
    return json.loads(TEXTOS[clave])


def _copiar_de_los_archivos():
    aqui = os.path.abspath(__file__)
    carpeta = os.path.join(os.path.dirname(os.path.dirname(aqui)), "plantillas")
    with open(aqui, encoding="utf-8") as archivo:
        codigo = archivo.read().split("\nTEXTOS = {")[0]
    copias = []
    for clave in CLAVES:
        with open(os.path.join(carpeta, clave + ".json"), encoding="utf-8-sig") as archivo:
            texto = archivo.read().strip()
        json.loads(texto)
        copias.append(f'    "{clave}": r"""\n{texto}\n"""')
    with open(aqui, "w", encoding="utf-8") as archivo:
        archivo.write(codigo + "\nTEXTOS = {\n" + ",\n".join(copias) + "\n}\n\n\nif __name__ == \"__main__\":\n    _copiar_de_los_archivos()\n")


TEXTOS = {
    "clasica": r"""
{
  "nombre": "Clásica centrada",
  "orden": 1,
  "colores": {"color_fondo": "#f7f1e3", "color_texto": "#2b2b2b", "color_acento": "#8c2f2b"},
  "fuentes": {"fuente_titulo": "Georgia", "fuente_texto": "Georgia"},
  "tapa": [
    {"tipo": "marco", "margen": 12, "grosor": 0.9, "color": "acento"},
    {"tipo": "marco", "margen": 14.5, "grosor": 0.3, "color": "acento"},
    {"tipo": "texto", "campo": "titulo", "caja": [25, 40, 160, 62], "tamano": 48, "alinear": "centro abajo", "negrita": true, "si_imagen": true},
    {"tipo": "rectangulo", "caja": [85, 107, 40, 1], "color": "acento", "si_imagen": true},
    {"tipo": "columna", "caja": [30, 113, 150, 24], "alinear": "centro arriba", "si_imagen": true, "separacion": 2, "textos": [{"campo": "subtitulo", "tamano": 20, "cursiva": true}, {"campo": "tomo", "tamano": 16}]},
    {"tipo": "imagen", "caja": [45, 142, 120, 95], "modo": "entera"},
    {"tipo": "texto", "campo": "titulo", "caja": [25, 75, 160, 62], "tamano": 48, "alinear": "centro abajo", "negrita": true, "si_imagen": false},
    {"tipo": "rectangulo", "caja": [85, 142, 40, 1], "color": "acento", "si_imagen": false},
    {"tipo": "columna", "caja": [30, 148, 150, 24], "alinear": "centro arriba", "si_imagen": false, "separacion": 2, "textos": [{"campo": "subtitulo", "tamano": 20, "cursiva": true}, {"campo": "tomo", "tamano": 16}]},
    {"tipo": "columna", "caja": [25, 246, 160, 24], "alinear": "centro medio", "separacion": 1, "textos": [{"campo": "autor", "tamano": 22}, {"campo": "colaboradores", "tamano": 14}]},
    {"tipo": "texto", "campo": "coleccion", "caja": [25, 20, 160, 14], "tamano": 16, "color": "acento", "alinear": "centro medio"},
    {"tipo": "texto", "campo": "editorial", "caja": [25, 271, 160, 9], "tamano": 13, "alinear": "centro medio"}
  ],
  "contratapa": [
    {"tipo": "marco", "margen": 12, "grosor": 0.9, "color": "acento"},
    {"tipo": "marco", "margen": 14.5, "grosor": 0.3, "color": "acento"},
    {"tipo": "columna", "caja": [28, 48, 154, 180], "alinear": "centro medio", "si_codigo": false, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 240, 154, 30], "alinear": "centro abajo", "si_codigo": false, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "columna", "caja": [28, 48, 154, 140], "alinear": "centro medio", "si_codigo": true, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 196, 154, 24], "alinear": "centro abajo", "si_codigo": true, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "qr", "caja": [28, 226, 44, 44]},
    {"tipo": "isbn", "caja": [106, 232, 76, 38]},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [28, 22, 154, 12], "tamano": 22, "alinear": "centro medio", "negrita": true},
    {"tipo": "texto", "campo": "autor", "caja": [28, 35, 154, 9], "tamano": 15, "alinear": "centro medio"},
    {"tipo": "texto", "campo": "coleccion", "caja": [28, 272, 154, 8], "tamano": 12, "color": "acento", "alinear": "centro medio"}
  ],
  "lomo": [
    {"tipo": "rectangulo", "caja": [12, 0, 0.9, 100], "color": "acento"},
    {"tipo": "rectangulo", "caja": [14.5, 0, 0.3, 100], "color": "acento"},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [22, 12, 165, 76], "tamano": 40, "alinear": "centro medio", "negrita": true},
    {"tipo": "texto", "campos": ["autor", "editorial"], "caja": [195, 18, 80, 64], "tamano": 24, "alinear": "centro medio"},
    {"tipo": "rectangulo", "caja": [282.2, 0, 0.3, 100], "color": "acento"},
    {"tipo": "rectangulo", "caja": [284.1, 0, 0.9, 100], "color": "acento"}
  ]
}
""",
    "imagen": r"""
{
  "nombre": "Imagen completa con franja",
  "orden": 2,
  "colores": {"color_fondo": "#14213d", "color_texto": "#ffffff", "color_acento": "#fca311"},
  "fuentes": {"fuente_titulo": "Franklin Gothic Medium", "fuente_texto": "Segoe UI"},
  "tapa": [
    {"tipo": "imagen", "caja": [0, 0, 210, 297], "modo": "cubrir"},
    {"tipo": "rectangulo", "caja": [0, 180, 210, 85], "color": "fondo", "opacidad": 0.9},
    {"tipo": "rectangulo", "caja": [0, 180, 210, 2], "color": "acento"},
    {"tipo": "texto", "campo": "titulo", "caja": [18, 188, 174, 40], "tamano": 44, "alinear": "izquierda medio"},
    {"tipo": "texto", "campos": ["subtitulo", "tomo"], "caja": [18, 230, 174, 14], "tamano": 18, "alinear": "izquierda medio"},
    {"tipo": "texto", "campo": "autor", "caja": [18, 247, 174, 12], "tamano": 18, "color": "acento", "alinear": "izquierda medio", "negrita": true},
    {"tipo": "texto", "campo": "coleccion", "caja": [18, 12, 174, 12], "tamano": 16, "alinear": "izquierda medio", "respaldo": 0.9},
    {"tipo": "texto", "campo": "colaboradores", "caja": [18, 257.5, 174, 7], "tamano": 12, "alinear": "izquierda medio"},
    {"tipo": "texto", "campo": "editorial", "caja": [18, 275, 174, 10], "tamano": 14, "alinear": "izquierda medio", "respaldo": 0.9}
  ],
  "contratapa": [
    {"tipo": "imagen", "caja": [0, 0, 210, 297], "modo": "cubrir"},
    {"tipo": "rectangulo", "caja": [0, 0, 210, 297], "color": "fondo", "opacidad": 0.88, "si_imagen": true},
    {"tipo": "rectangulo", "caja": [28, 38, 45, 2], "color": "acento"},
    {"tipo": "columna", "caja": [28, 48, 154, 180], "alinear": "izquierda arriba", "si_codigo": false, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 240, 154, 30], "alinear": "izquierda abajo", "si_codigo": false, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "columna", "caja": [28, 48, 154, 140], "alinear": "izquierda arriba", "si_codigo": true, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 196, 154, 24], "alinear": "izquierda abajo", "si_codigo": true, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "qr", "caja": [28, 226, 44, 44]},
    {"tipo": "isbn", "caja": [106, 232, 76, 38]},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [28, 12, 154, 12], "tamano": 22, "alinear": "izquierda medio", "negrita": true},
    {"tipo": "texto", "campo": "autor", "caja": [28, 25, 154, 9], "tamano": 15, "alinear": "izquierda medio"},
    {"tipo": "texto", "campo": "coleccion", "caja": [28, 272, 154, 8], "tamano": 12, "color": "acento", "alinear": "izquierda medio"}
  ],
  "lomo": [
    {"tipo": "rectangulo", "caja": [32, 0, 2, 100], "color": "acento"},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [42, 12, 150, 76], "tamano": 40, "alinear": "izquierda medio", "negrita": true},
    {"tipo": "texto", "campos": ["autor", "editorial"], "caja": [198, 18, 85, 64], "tamano": 24, "color": "acento", "alinear": "derecha medio", "negrita": true}
  ]
}
""",
    "minimal": r"""
{
  "nombre": "Minimal tipográfica",
  "orden": 3,
  "colores": {"color_fondo": "#ffffff", "color_texto": "#111111", "color_acento": "#d62828"},
  "fuentes": {"fuente_titulo": "Segoe UI", "fuente_texto": "Segoe UI"},
  "tapa": [
    {"tipo": "texto", "campo": "titulo", "caja": [20, 30, 170, 120], "tamano": 72, "alinear": "izquierda abajo", "negrita": true},
    {"tipo": "rectangulo", "caja": [20, 158, 45, 4], "color": "acento"},
    {"tipo": "columna", "caja": [20, 170, 160, 40], "alinear": "izquierda arriba", "separacion": 4, "textos": [{"campo": "subtitulo", "tamano": 24}, {"campo": "tomo", "tamano": 18}, {"campo": "frase", "tamano": 16, "cursiva": true}]},
    {"tipo": "columna", "caja": [20, 250, 170, 22], "alinear": "izquierda abajo", "separacion": 1, "textos": [{"campo": "autor", "tamano": 22}, {"campo": "colaboradores", "tamano": 14}]},
    {"tipo": "texto", "campo": "coleccion", "caja": [20, 18, 170, 12], "tamano": 16, "color": "acento", "alinear": "izquierda medio"},
    {"tipo": "texto", "campo": "editorial", "caja": [20, 275, 170, 9], "tamano": 14, "alinear": "izquierda medio", "color": "acento"}
  ],
  "contratapa": [
    {"tipo": "rectangulo", "caja": [28, 36, 45, 4], "color": "acento"},
    {"tipo": "columna", "caja": [28, 48, 154, 180], "alinear": "izquierda arriba", "si_codigo": false, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 240, 154, 30], "alinear": "izquierda abajo", "si_codigo": false, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "columna", "caja": [28, 48, 154, 140], "alinear": "izquierda arriba", "si_codigo": true, "textos": [{"campo": "frase", "cursiva": true}, {"campo": "texto_contratapa"}, {"campo": "biografia", "foto": true}]},
    {"tipo": "columna", "caja": [28, 196, 154, 24], "alinear": "izquierda abajo", "si_codigo": true, "separacion": 1, "textos": [{"campo": "creditos", "tamano": 14}, {"campo": "colaboradores", "tamano": 14}, {"campos": ["editorial", "edicion", "lugar_fecha"], "tamano": 14}, {"campos": ["web", "precio"], "tamano": 14}]},
    {"tipo": "qr", "caja": [28, 226, 44, 44]},
    {"tipo": "isbn", "caja": [106, 232, 76, 38]},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [28, 12, 154, 12], "tamano": 22, "alinear": "izquierda medio", "negrita": true},
    {"tipo": "texto", "campo": "autor", "caja": [28, 25, 154, 9], "tamano": 15, "alinear": "izquierda medio"},
    {"tipo": "texto", "campo": "coleccion", "caja": [28, 272, 154, 8], "tamano": 12, "color": "acento", "alinear": "izquierda medio"}
  ],
  "lomo": [
    {"tipo": "rectangulo", "caja": [20, 0, 10, 100], "color": "acento"},
    {"tipo": "texto", "campos": ["titulo", "tomo"], "caja": [38, 10, 155, 80], "tamano": 48, "alinear": "izquierda medio", "negrita": true},
    {"tipo": "texto", "campos": ["autor", "editorial"], "caja": [198, 18, 80, 64], "tamano": 24, "alinear": "derecha medio"}
  ]
}
"""
}


if __name__ == "__main__":
    _copiar_de_los_archivos()
