# Plantillas de tapa y contratapa

Cada archivo `.json` de esta carpeta es una plantilla. Para agregar una, copiá un archivo existente, cambiale el nombre y editalo. Aparece al volver a abrir la ventana "Tapa, contratapa y lomo". Si tiene un error, la app la saltea y lo avisa en esa ventana.

Tres (`clasica`, `imagen` y `minimal`) están además copiadas en el código, por si se pierden los archivos: borrarlas de acá no las saca de la lista, pero editarlas sí las cambia. Para quien programa: después de cambiarlas, correr `python -m core.plantillas_basicas`.

- **nombre** y **orden:** cómo y en qué lugar aparece en la lista.
- **colores:** los iniciales de `color_fondo`, `color_texto` y `color_acento`; se pueden cambiar en la ventana.
- **fuentes** (opcional): las letras del diseño, `fuente_titulo` y `fuente_texto`. Si en una computadora no están instaladas, se usa una parecida.
- **tapa** y **contratapa:** lista de elementos, dibujados de atrás hacia adelante.
- **lomo:** igual, pero acostado (ver abajo). Si falta, la app arma uno simple con título y autor.

Un mismo dato puede tener lugar en varias caras: el usuario elige en cuáles va con las casillas de "Datos del libro". Si una plantilla no le da lugar en una cara, esa casilla aparece apagada. Al principio, el título y el autor van en tapa y lomo; el texto, los créditos y los códigos, en la contratapa; y la imagen, en todas las que la usen.

Las medidas están en milímetros sobre una A4 (210 × 297). `caja` es `[izquierda, arriba, ancho, alto]`.

| tipo | Opciones |
|---|---|
| `rectangulo` | `caja`, `color`, `opacidad` (0 a 1) |
| `marco` | `margen`, `grosor`, `color` |
| `imagen` | `caja`, `modo`: `entera` o `cubrir` (solo en libros guardados antes del 2026-12-31; una imagen nueva siempre empieza entera) |
| `qr`, `isbn` | `caja`. Se dibujan solo si el usuario los completó |
| `columna` | `caja`, `alinear`, `separacion` (mm) y `textos`: varios textos uno debajo del otro, salteando los vacíos. Si no entran, se achican todos. Cada uno lleva lo mismo que `texto`, menos `caja` y `alinear`; con `"foto": true` va al lado la foto del autor |
| `texto` | `campo` (o `campos`, para poner varios en el mismo renglón), `caja`, `tamano`, `alinear`, `color`, `fuente`, `negrita`, `cursiva` |

- `color`: `fondo`, `texto` o `acento`. Para que se lea con cualquier paleta: sobre el fondo van `texto` o `acento`; sobre el acento, solo `fondo`.
- `campo`: `titulo`, `subtitulo`, `autor`, `tomo`, `coleccion`, `colaboradores`, `frase`, `texto_contratapa`, `biografia`, `creditos`, `editorial`, `edicion`, `lugar_fecha`, `web` o `precio`.
- `tamano`: en puntos; el texto se achica solo si no entra. Sin `tamano`, usa el "Tamaño" de la ventana.
- `alinear`: `izquierda`, `centro` o `derecha`, más `arriba`, `medio` o `abajo`.
- `fuente`: `titulo` o `texto`. Si falta, el título usa la suya y el resto la del texto.
- `respaldo` (en `texto`): pinta detrás el color de fondo, con esa opacidad (0 a 1). Para textos sobre una foto.
- `si_codigo`: igual que `si_imagen`, según haya o no QR o ISBN.
- `si_imagen`: `true` dibuja el elemento solo si hay imagen; `false`, solo si no hay.

## Lomo

Se diseña acostado, como una tira de 297 mm de largo que se lee de izquierda a derecha; la app lo gira. Como el grosor cambia con cada libro, en `caja` el segundo y el cuarto número son **porcentajes del grosor**: `[inicio en mm, arriba en %, largo en mm, alto en %]`.

El texto va en un solo renglón y se achica para entrar. Si el lomo es demasiado angosto, no se dibuja. Acá se usan `rectangulo`, `texto` e `imagen` (queda derecha con el libro parado).
