# Generador de Booklet PDF

Aplicación de escritorio que convierte un PDF en un librito listo para imprimir en hojas A4, A3, carta u oficio, cortar y doblar.

Versión 2.0.0 · Autor: [https://www.aldo.net.ar](https://www.aldo.net.ar)

![Ventana principal con un libro abierto](docs/principal.png)

## Qué hace

- **Cuatro tamaños:** A5 (hoja doblada), A6, A7 y A8 (hoja cortada y doblada), con cuadernillos del tamaño que elijas. En hoja A3 salen libros A4, A5, A6 y A7; en carta y oficio, medios, cuartos, octavos y dieciseisavos. También libros apaisados (más anchos que altos).
- **Tapa, contratapa y lomo:** con una imagen, un PDF o una plantilla. Las plantillas llevan título, autor, sinopsis, biografía con foto, editorial, código QR, ISBN y más; con casillas se elige qué va en cada parte.
- **Ordenar páginas:** arrastrarlas para cambiar su orden y traer páginas de varios PDF, para armar la base del libro.
- **Páginas:** excluir, insertar en blanco o de otros archivos, y numerar.
- **Salidas:** el libro, anverso y reverso por separado, un pliego de tapa para envolver el libro, y un PDF para gráfica con sangrado y marcas de corte.
- **Texto nítido:** opción que conserva el texto original, sin convertirlo en imagen. El archivo pesa mucho menos y se crea en segundos.
- **Vista previa** del libro abierto y de las hojas como se imprimen, y **modo lectura** para hojearlo en pantalla completa (F11). Muestra también los números de página, las tapas por fuera y el libro terminado en 3D.
- **Ajustar las páginas:** giro, escala y posición para todas, las pares, las impares o las que se elijan.
- **Proyectos y configuraciones:** se elige qué partes guardar y qué partes abrir; los datos del libro también se guardan solos.
- **Buscar el libro en internet:** trae título, autor, sinopsis, editorial, ISBN, tapas y más desde Open Library, y la biografía y foto del autor desde Wikipedia. Cada cara se crea con plantilla o usa la imagen completa.

El PDF original nunca se modifica.

| Las hojas, como se imprimen | Tapa, contratapa y lomo |
|---|---|
| ![Vista de impresión](docs/hojas.png) | ![Ventana de tapas](docs/tapas.png) |

## Instalación

Hace falta Python 3.9 o superior y **poppler**:

- **Windows:** descargar [poppler para Windows](https://github.com/oschwartz10612/poppler-windows/releases/), extraerlo y agregar su carpeta `bin` a la variable PATH.
- **Linux:** `sudo apt-get install poppler-utils`
- **macOS:** `brew install poppler`

Después, en la carpeta del proyecto:

```bash
pip install -r requirements.txt
python main.py
```

### Programa listo para usar

`python empaquetar.py` (con `pip install pyinstaller` y poppler instalado) crea la carpeta `dist/PDFBooklet` y comprueba que funcione. Se usa abriendo `PDFBooklet.exe`; para llevarla a otra computadora hay que copiar la carpeta entera. Incluye poppler, que es software libre con licencia GPL: tenerlo en cuenta si se distribuye.

El mismo comando en Linux crea el programa para Linux (`dist/PDFBooklet/PDFBooklet`), que sí necesita `poppler-utils`; en escritorios X11, también `libxcb-cursor0`. Probado en Debian 12. Las letras Georgia y Arial no suelen estar: se usan otras parecidas, o se instalan con `ttf-mscorefonts-installer`.

## Uso rápido

1. **Seleccionar PDF.** Si hay que cambiar el orden o juntar varios, **Ordenar páginas...** crea uno nuevo; conviene hacerlo antes que lo demás.
2. Elegir la **hoja** de la impresora, el **libro** y el **patrón** (cuántas hojas lleva cada cuadernillo). "Comparar..." muestra cómo queda con cada uno.
3. Tildar lo que haga falta en **Páginas** y completar cada "Config".
4. Revisar la vista previa. En "Páginas del Libro", el botón **Editar acá** (o el clic derecho en una página) inserta o excluye páginas en ese lugar, e "Ir a..." lleva a una página del libro.
5. **Generar PDF Booklet.** Se guarda al lado del original, como `nombre_booklet.pdf`.

### Imprimir y armar

Imprimir doble faz **al 100 %**, sin "ajustar a la página".

El dibujo de "Opciones de Booklet" muestra los pasos del libro elegido, y el botón **?** (o F1), las instrucciones completas de ese libro y un resumen de todos. En hoja A4:

| Tipo | Voltear por | Cortar | Doblar |
|---|---|---|---|
| A5 | borde corto | no se corta | cada hoja al medio |
| A6 | borde largo | en 2, por la línea horizontal | cada mitad al medio |
| A7 | borde largo | en 4, por los centros | cada pieza al medio |
| A8 | borde largo | en 8 | cada pieza al medio |

En A3 los pasos son los mismos y sale el libro del tamaño siguiente: la fila de A5 da un A4, la de A6 un A5, y así. En carta y oficio también: 1/2, 1/4, 1/8 y 1/16 se arman como A5, A6, A7 y A8. Los apaisados se cortan igual que A6 y A8, con la hoja acostada, y se voltean por el borde corto.

Se corta cada cuadernillo entero y se apilan las piezas como se lee la hoja (de izquierda a derecha y de arriba a abajo, la primera encima): así quedan en orden. Se doblan todas juntas, con la página 1 hacia afuera. Las piezas que salgan vacías se descartan.

### Elegir páginas

En "Excluir Páginas" y al insertar de otro archivo se escriben así:

| Texto | Significa |
|---|---|
| `3, 7, 10` | esas páginas |
| `1-5` | de la 1 a la 5 |
| `-1` | la última |
| `-5:-1` | las últimas cinco |

### Numeración

`{NUM}` es el número de página y `{COUNT}` el último número impreso: `Página {NUM} de {COUNT}`. Las tapas y el relleno no se numeran; las páginas insertadas sí.

### Tapa dura y lomo

En la ventana de tapas, la pestaña **Lomo** sugiere el ancho según la cantidad de páginas, el papel y el cartón. "Borde para doblar" hace que el diseño siga en la parte que se pega hacia adentro.

### Agregar plantillas

Cada plantilla es un archivo en la carpeta `plantillas/`. El formato está en [plantillas/LEEME.md](plantillas/LEEME.md).

## Atajos

| Atajo | Acción |
|---|---|
| Ctrl+N | Nuevo: empezar de cero |
| Ctrl+O | Abrir PDF |
| Ctrl+G | Generar |
| Ctrl+Shift+G | Generar y sobrescribir |
| Ctrl+Shift+O | Abrir un proyecto o una configuración |
| Ctrl+S | Guardar proyecto |
| Ctrl+Shift+S | Guardar proyecto con otro nombre |
| Ctrl+Z / Ctrl+Y | Deshacer y rehacer cambios de páginas |
| F1 | Cómo imprimir y armar el libro |
| F5 | Actualizar la vista |
| F11 | Modo lectura; ahí dentro, pantalla completa |
| Ctrl+T | Cambiar entre tema claro y oscuro |
| Ctrl+Q | Salir |

## Problemas comunes

- **No se puede abrir ningún PDF:** falta poppler, o su carpeta `bin` no está en el PATH.
- **No se puede guardar:** cerrar el PDF generado antes de volver a crearlo.
- **El archivo pesa mucho o tarda en crearse:** probar con "Texto nítido".
- **La vista previa va lenta:** elegir "Rápida" en "Calidad de vista". El PDF final sale igual.

## Desarrollo

```bash
python -m unittest discover -s tests -t .
```

Los cambios de cada versión están en [CHANGELOG.md](CHANGELOG.md).
