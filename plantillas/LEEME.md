# Plantillas de tapa y contratapa

Cada archivo `.json` de esta carpeta es una plantilla. Para agregar una, copiá un archivo existente, cambiale el nombre y editalo. Aparece al volver a abrir la ventana "Tapa y contratapa". Si tiene un error, la app la saltea y lo avisa en esa ventana.

- **nombre** y **orden:** cómo y en qué lugar aparece en la lista.
- **colores:** los iniciales de `color_fondo`, `color_texto` y `color_acento`; se pueden cambiar en la ventana.
- **tapa** y **contratapa:** lista de elementos, dibujados de atrás hacia adelante.
- **lomo:** igual, pero acostado (ver abajo). Si falta, la app arma uno simple con título y autor.

Las medidas están en milímetros sobre una A4 (210 × 297). `caja` es `[izquierda, arriba, ancho, alto]`.

| tipo | Opciones |
|---|---|
| `rectangulo` | `caja`, `color`, `opacidad` (0 a 1) |
| `marco` | `margen`, `grosor`, `color` |
| `imagen` | `caja`, `modo`: `entera` o `cubrir` |
| `qr`, `isbn` | `caja`. Se dibujan solo si el usuario los completó |
| `texto` | `campo`, `caja`, `tamano`, `alinear`, `color`, `fuente`, `negrita`, `cursiva` |

- `color`: `fondo`, `texto` o `acento`.
- `campo`: `titulo`, `subtitulo`, `autor`, `coleccion`, `texto_contratapa` o `creditos`.
- `tamano`: en puntos; el texto se achica solo si no entra. Sin `tamano`, usa el "Tamaño" de la ventana.
- `alinear`: `izquierda`, `centro` o `derecha`, más `arriba`, `medio` o `abajo`.
- `fuente`: `titulo` o `texto`. Si falta, el título usa la suya y el resto la del texto.
- `si_codigo`: igual que `si_imagen`, según haya o no QR o ISBN.
- `si_imagen`: `true` dibuja el elemento solo si hay imagen; `false`, solo si no hay.

## Lomo

Se diseña acostado, como una tira de 297 mm de largo que se lee de izquierda a derecha; la app lo gira. Como el grosor cambia con cada libro, en `caja` el segundo y el cuarto número son **porcentajes del grosor**: `[inicio en mm, arriba en %, largo en mm, alto en %]`.

El texto va en un solo renglón y se achica para entrar. Si el lomo es demasiado angosto, no se dibuja. Acá solo se usan `rectangulo` y `texto`.
