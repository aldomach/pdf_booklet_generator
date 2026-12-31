# Historial de Cambios

Todos los cambios notables en este proyecto serán documentados en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/),
y este proyecto adhiere a [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Sin publicar]

### Agregado
- "Ordenar páginas...", junto a "Seleccionar PDF": arrastrar las páginas para cambiar su orden, traer otras de más PDF, girarlas o quitarlas. Crea un PDF nuevo, que queda abierto como libro; los originales no cambian

### Cambiado
- La casilla y la ventana de tapas se llaman "Tapa, contratapa y lomo"
- La imagen de la plantilla, la foto del autor y el ajuste de la imagen son independientes: cambiarlos en la tapa, la contratapa o el lomo ya no cambia las otras. "La misma que el resto del libro" vuelve atrás

---

## [2.0.0] - 2026-12-31

### Agregado
- La versión se ve en "Ayuda > Acerca de"
- Ícono de modo lectura arriba a la derecha de la vista, en "Páginas del Libro" y en "Vista de Impresión"; ya en el modo lectura, íconos para volver a la ventana principal y para entrar o salir de pantalla completa
- Las listas de imágenes de tapa muestran siempre todo, también la que está en uso y la de internet ya descargada
- La imagen y la foto del autor también se eligen desde Tapa, Contratapa y Lomo, con una casilla para mostrarlas en esa cara
- "Usar una imagen o PDF" ofrece en una sola lista la portada encontrada en internet, la imagen del libro, la foto del autor y las que ya se usaron en esa cara
- La imagen de la plantilla y la foto del autor se eligen de una lista: las que ya se usaron en el libro, la encontrada en internet o un archivo; para la imagen, también la foto del autor
- "Abrir guardado...", junto al de seleccionar el PDF, reemplaza a "Abrir proyecto" y "Abrir configuración": si el archivo trae un libro, pregunta si seguir con él o usar solo sus opciones. "Recordar carpeta" vale para los dos botones
- Clic al lado de la tapa o de la contratapa: muestra el libro en 3D desde ese lado; otro clic vuelve al libro, por el lado que quedó a la vista
- Elegir en cada página si su número se imprime, si solo cuenta o si ni cuenta: con "Editar acá", el clic derecho o la ventana de numeración. También en las páginas insertadas
- "Archivo > Nuevo" (Ctrl+N) empieza de cero, y antes ofrece guardar el proyecto
- Botón "Restablecer" en numeración, exclusión, páginas insertadas, "Ajustar PDF" y tapas; en tapas se elige qué: datos, estilo, tapa, contratapa, lomo o todo
- Menú "Configuración": si las páginas en blanco nuevas cuentan y si se imprime su número
- La vista de impresión simulada se dibuja directo en pantalla, sin crear un PDF: aparece y se actualiza al instante
- Las páginas en blanco nuevas cuentan, pero no imprimen su número; se puede cambiar en cada una
- "Editar acá" y el clic derecho también insertan una hoja en blanco (2 páginas), siempre como frente y dorso de una misma hoja
- Clic derecho en una página del libro: insertar antes o después, excluirla o reemplazarla
- Las dos "Etiqueta de cuaderno" muestran la biografía con la foto del autor, y usan Arial
- Tres diseños de tapa están también en el código: si se pierden o se dañan los archivos de `plantillas/`, igual se puede hacer una tapa
- Instrucciones para imprimir, cortar, apilar, doblar y unir el libro elegido, con dibujos: botón "?", menú Ayuda o F1
- Diseño de tapa "Etiqueta de cuaderno, fondo blanco": como el otro, pero casi sin gastar tinta
- Cada plantilla de tapa tiene sus letras, además de sus colores; un botón vuelve a ellas. Los libros guardados conservan las suyas
- Cuatro paletas más: "Crema y verde agua", "Cuaderno azul", "Rojo cartel" y "Azul y amarillo"
- La lista de diseños de tapa dice cuáles muestran todos los datos, y se avisa si el elegido deja alguno afuera
- Vista "3D": el libro terminado, con sus medidas reales y el grosor de su lomo o de sus hojas. Se gira arrastrándolo
- "Solo las tapas", en la ventana principal: imprimir o guardar tapa, contratapa y lomo sin crear el libro
- El lomo se puede guardar en otro PDF, además de al final del mismo
- Las ventanas con muchos controles se pueden maximizar
- La vista del libro muestra los números de página donde van a salir. "Por fuera" muestra contratapa, lomo y tapa desplegados
- En la ventana de tapas, "Recordar carpetas": una para las imágenes, otra para los datos y otra para los PDF
- Modo lectura: la vista previa, con sus dos pestañas, en una ventana grande o en pantalla completa
- Las hojas se curvan al pasarlas, también en la ventana principal. Se maneja con el mouse o el teclado
- Ir a una página del libro escribiendo su número, en la vista y en el modo lectura
- "Ajustar PDF": ajustes propios para las páginas pares, las impares o las que se elijan
- Cuatro estilos de tapa: "Cartel", "Franja lateral", "Revista" y "Etiqueta de cuaderno"
- Imprimir o guardar en PDF la tapa y la contratapa, sueltas o en pliego, desde su ventana y a tamaño real
- "Seleccionar PDF" empieza en Documentos; con "Recordar carpeta", en la del último PDF
- Funciona en Linux (probado en Debian 12): `empaquetar.py` crea el programa del sistema donde se corre
- Imprimir en hoja carta y oficio, y libros apaisados en todas las hojas. Las tapas, las vistas y la salida para gráfica toman la forma de cada libro
- Programa para Windows que se usa sin instalar Python ni poppler (`empaquetar.py`)
- Al buscar en internet, la foto del autor llega antes que las tapas y no se descarga dos veces
- La búsqueda en internet muestra su avance en la misma ventana, y al volver a abrirla sigue con el mismo libro y edición, señalando lo que ya está cargado
- Paletas de colores para las tapas: 15 incluidas, se pueden guardar propias y volver a los colores del diseño
- En la ventana de tapas, una barra permite agrandar los controles o la vista; se recuerda el tamaño
- Cada tapa recuerda las imágenes que usó, con su ajuste, para alternar entre ellas
- Buscar en internet encuentra libros aunque estén mal escritos, con botones para marcar o desmarcar todo y la opción "Es otro libro", que borra los datos ya cargados
- Buscar en internet también trae imágenes de tapa, foto y biografía del autor (Wikipedia en español), y elige por cada cara si se crea con plantilla o usa la imagen completa. Las imágenes quedan en `Imágenes/PDF Booklet`
- Aviso si la imagen de una tapa es chica para el tamaño del libro
- Elegir qué se guarda y qué se abre, en configuraciones y proyectos; lo que no se marca queda como está
- Datos del libro: se guardan y se abren solos, y se pueden buscar en internet (Open Library) por ISBN, título o autor
- Imprimir en hoja A3: salen libros A4, A5, A6 y A7. El pliego de tapa de un libro A4 va en hoja A3+
- Dibujo de cómo se imprime, corta y dobla el libro elegido; la ayuda muestra todos, por hoja, y se abre con un ícono
- Datos del libro: tomo, colaboradores, frase, biografía con foto del autor, editorial, edición, lugar y año, web y precio
- Tapas: los datos del libro se cargan una sola vez, y con casillas se elige si van en tapa, contratapa o lomo
- Plantilla "Foto y miniaturas": la imagen de la tapa se repite chiquita en la contratapa y el lomo
- Las páginas insertadas pueden no llevar número, y contarse sobre el PDF original o sobre lo que queda después de excluir
- "Reemplazar por una en blanco", desde "Editar acá"
- Deshacer y rehacer (Ctrl+Z, Ctrl+Y) lo que se excluye, inserta o reemplaza
- "Texto nítido": usa las páginas originales sin convertirlas en imagen. En un libro de 300 páginas, menos de 1 s y 0,3 MB en lugar de 55 s y 155 MB
- Proyectos (opciones y archivos), menú Archivo completo con atajos, y "Guardar como" si el libro ya existe
- Insertar páginas en blanco o de otro PDF o imagen, antes o después de una página, desde el inicio o desde el final
- "Editar acá" en el visor: insertar o excluir páginas en el lugar que se está mirando
- "Comparar..." muestra cómo queda el libro con cada patrón y sugiere uno
- PDF para gráfica: páginas sueltas con sangrado, margen de seguridad y marcas de corte
- Tapas: código QR, ISBN, colección, colores tomados de la imagen y borde para doblar en tapa dura
- Botones Encajar, Cubrir, Al ancho y Al alto para ajustar imágenes
- Pruebas automáticas en `tests/`
- Ventana única de tapa, contratapa y lomo: cada cara usa una imagen, un PDF o una plantilla, con las tres partes a la vista
- Tres plantillas incluidas; se pueden agregar más como archivos en `plantillas/`
- Lomo con el diseño de la plantilla, y pliego de tapa en PDF a tamaño real con marcas de corte y doblez
- El lomo sugiere un ancho mínimo (tapa blanda) y máximo (tapa dura) según páginas, papel y cartón; el pliego de A5 sale en hoja oficio
- Al crear el PDF se elige si las tapas van dentro del libro (con el lomo en una hoja al final, si se quiere) o en un pliego aparte, y en qué hoja
- La app ya no se bloquea: las vistas preparan solo las páginas y hojas que se ven, y el libro se genera en segundo plano, con avance y botón para cancelar
- Calidad de vista rápida, normal o alta; no cambia el PDF final
- Vista de impresión: la simulación marca tapa, contratapa, blancas y relleno; líneas de corte y doblez en colores; el botón "Actualizar Vista" se resalta si hay cambios sin mostrar
- Mover la imagen dentro de la página, arrastrándola o con números, en tapas y en "Ajustar PDF"
- Documentación de trabajo AMDS (perfil básico) y guía técnica `CLAUDE.md`
- Menú Ver: tema claro, oscuro o igual que Windows, con atajo Ctrl+T; se recuerda al reabrir (requiere PySide6 6.8 o superior)

### Corregido
- Tapas: en "Cartel" el autor no se leía con ninguna paleta, y en "Imagen completa" la colección y la editorial se perdían sobre la foto
- "Tomar colores de la imagen" podía dar un color de acento que no se leía
- Las vistas usaban mucha memoria con libros largos: en uno de 240 páginas en calidad Alta, de unos 2,1 GB a 0,65 GB
- Al abrir los datos del libro, su imagen se cargaba pero no se veía: ninguna cara quedaba usando la plantilla
- Los datos del libro se perdían al aceptar si ninguna cara usaba una plantilla
- Generar anverso y reverso por separado ya no borra el libro entero que existía
- Nunca se pisa un archivo que usa el libro, y se pregunta antes de reemplazar los que lo acompañan
- Un proyecto con archivos que faltan conserva sus rutas al guardarlo, y no toma el PDF que estaba abierto
- Excluir `-1` saca la última página del PDF abierto, también al cambiar de PDF
- Las fotos verticales de celular salen derechas como tapa
- Si falta la tapa o un archivo insertado, se avisa antes de generar
- Los PDF con páginas recortadas se ven como en cualquier visor, sin lo que el recorte oculta
- Los números de página salen derechos en A7 y A8
- Los rangos como `-5:-1` (las últimas cinco) no funcionaban
- El patrón de 2 hojas de A7 no hacía nada
- La configuración guarda y recupera todas las opciones, y avisa si el archivo no es compatible
- Cambiar una opción ya no devuelve la vista previa a la primera página
- El PDF original ya no se sobrescribe si su extensión no está en minúsculas (`.PDF`)
- Separar anverso y reverso ya no muestra un error falso en Windows ni deja un archivo sobrante
- El contador de páginas usa el cálculo propio de cada formato
- La línea de corte se deshabilita en A5 y recuerda la preferencia para los demás formatos
- La numeración respeta "Empezar a contar desde"
- Las páginas, la tapa y la contratapa ya no se estiran en A5 y A6
- La contratapa en PDF empieza en la última página
- El diálogo de tapa y contratapa conserva la página, el giro y los espejos al reabrirlo, y elegir un archivo ya no reinicia el otro
- Textos ilegibles con Windows en tema oscuro
- A6, A7 y A8 agregan como máximo 3 páginas en blanco (antes hasta 7, 15 y 31); las piezas sobrantes quedan vacías
- A6: las páginas que sobran forman un solo cuadernillo en vez de varios de 8
- A7: las líneas de corte ya no pasan por los dobleces
- A8: el libro se abre de izquierda a derecha
- A8: la opción "Doblado" dibuja la línea de doblez
- La vista de impresión ya no intercambia los rojos y los azules
- Las vistas previas muestran la página real, con la imagen adentro y sus márgenes
- La escala de "Ajustar" y de las tapas ahora cambia el PDF
- Girar una imagen ya no deja esquinas negras, y combinar giro con espejo da lo mismo que muestra el diálogo
- Las imágenes con transparencia usan fondo blanco
- Elegir la tapa o la contratapa de un PDF largo ya no bloquea la app: convierte solo la página elegida
- El PDF final pesa cerca de un 20 % menos, con el mismo dibujo

### Cambiado
- Las imágenes de tapa y contratapa empiezan encajadas: enteras, sin recortes. Para llenar el espacio está el botón "Cubrir". Los libros ya guardados no cambian
- Los botones que eligen una imagen tienen un tono apenas distinto
- La ventana principal se acomoda según su ancho: en una pantalla grande, los controles van a la izquierda y la vista previa a la derecha, a todo lo alto
- Libros que se cortan (A6, A7, A8 y equivalentes): las páginas van en otro lugar de la hoja, para que al cortar y apilar las partes queden en orden. Antes había que ordenarlas por número y, en A7 y A8, dar vuelta la mitad. **No mezclar hojas impresas con una versión anterior**
- En la ventana de tapas, el estilo de la plantilla queda en el mismo lugar al pasar entre tapa, contratapa y lomo
- En los ajustes de imágenes y del PDF, la escala va arriba y el giro abajo
- La vista de impresión se actualiza sola mientras está a la vista; sin la casilla "Actualizar sola" vuelve el botón
- El número de página de la vista del libro es más chico, sin negrita ni recuadro
- La ventana de tapas se abre en "Datos del libro"
- La pestaña elegida se pinta con el color de resalte, para distinguirla en cualquier pantalla
- La numeración muestra por defecto solo el número, y no "número/total". Lo ya guardado no cambia
- "Editar acá" dice dónde inserta: antes, entre o después de qué páginas
- Ventana de tapas: tapa, contratapa y lomo en una sola pestaña, junto con el diseño, las letras y los colores. Los controles tienen más lugar y no se pueden achicar hasta cortarse
- Ventana principal: el archivo PDF ocupa un renglón a todo el ancho, y "Crear PDF" pasa abajo, también a lo ancho
- `pypdf` reemplaza a `PyPDF2`, que ya no tiene mantenimiento; los libros salen iguales

### Eliminado
- Código que ya no se usaba (ventanas y secciones viejas) y la dependencia `pymupdf`; la app funciona igual

---

## [1.4.0] - 2026-04-25

### Cambiado
- **Migración de PyQt6 a PySide6** como framework de interfaz gráfica
  - Compatibilidad mejorada en Windows, Linux y macOS
  - Licencia más permisiva (LGPL) para distribución
- Actualización de dependencias en `requirements.txt`
- Limpieza general del proyecto: eliminación de archivos de desarrollo y contexto internos (`PROJECT_CONTEXT.md`, `arbol_directorio.txt`)

### Eliminado
- Scripts de prueba (`booklet_test_script.py`, `test_workflow.py`) — movidos fuera del árbol de distribución
- Archivos de contexto de desarrollo no destinados al usuario final

---

## [1.3.4] - 2026-02-09

### Agregado
- **`core/image_transform_utils.py`**: utilidades de transformación de imagen
  - Rotación (0°, 90°, 180°, 270° en sentido horario)
  - Espejo horizontal y vertical
  - Escala configurable con calidad bicúbica
- **`ui/dialogs/pdf_adjustment_dialog.py`**: diálogo de ajuste de PDF con botones Aceptar/Cancelar
- **`ui/widgets/pdf_adjustment_widget.py`**: widget reutilizable de ajuste visual de páginas PDF
- **`ui/widgets/custom_widgets.py`**: colección de widgets personalizados reutilizables
- Opción de abrir el PDF generado automáticamente al terminar

### Cambiado
- Integración del ajuste de imagen en el flujo de generación de booklets
- `PDFAdjustmentDialog` redimensionable (1200×800 por defecto)
- Mejoras de estilo en botones de acción primaria

---

## [1.3.3] - 2026-02-08

### Agregado
- **`core/booklet_a8.py`**: formato Mini (A8) — 8 páginas por hoja A4
  - Lógica basada en `pstops`, múltiplos de 32 páginas
  - Re-implementación corregida respecto a versión experimental anterior
- **`core/simulation_utils.py`**: generación de páginas simuladas con números grandes centrados para previsualización y pruebas
- **`ui/viewers/sheet_viewer.py`**: visor de hoja impresa completa, muestra anverso y reverso de cada hoja física

### Corregido
- Errores críticos en la implementación inicial de BookletA8 (orden de páginas y cálculo de múltiplos)
- Cálculo de paginación para booklets con base ≥ 32

---

## [1.3.2] - 2026-02-07 / 2026-02-08

### Agregado
- **`core/booklet_a7.py`**: formato Pocket (A7) — hoja A4 dividida en 4 cuadrantes, cada uno plegado
  - Múltiplos de 16 páginas por hoja A4
- **`ui/dialogs/booklet_help_dialog.py`**: diálogo de ayuda contextual sobre los tipos de booklet disponibles
- **`ui/widgets/pages_section.py`**: sección de UI para gestionar el rango de páginas del PDF fuente

### Cambiado
- Menú de selección de tipo de booklet ampliado para incluir A7 (Pocket)
- Reorganización interna de la ventana principal para acomodar nuevas secciones

### Corregido
- Fallo en el menú de selección de tipo de booklet (`menu_fail`) — se restauró la funcionalidad correcta de selección

---

## [1.3.1] - 2026-01-25

### Agregado
- **Sistema de visores de PDF** (`ui/viewers/`):
  - `basic_viewer.py`: visor en cuadrícula de miniaturas de páginas, con soporte para marcar páginas excluidas (click para incluir/excluir)
  - `advanced_viewer.py`: visor en formato libro abierto con **animación flip 3D** para pasar páginas
  - `sheet_viewer.py` (base): estructura inicial del visor de hoja
- **`ui/widgets/preview_section.py`**: sección de previsualización del booklet integrada en la ventana principal
- **`ui/viewers/__init__.py`**: inicialización del módulo de visores

### Cambiado
- Ventana principal refactorizada en secciones de widget independientes para mejor mantenibilidad

---

## [1.3.0] - 2026-01-25 (refactorización de UI)

### Agregado
- **Exclusión de páginas** (`config/pages_exclusion.py`, `ui/dialogs/pages_exclusion_dialog.py`, `ui/widgets/pages_exclusion_section.py`):
  - Filtrado de páginas del PDF original antes de generar el booklet
  - Sintaxis flexible: páginas individuales (`3, 7`), rangos (`1-5`), combinaciones (`1-3, 8, 10-12`)
  - Soporte para conteo inverso desde el final (`-1`, `-5:-1`)
  - Vista previa en tiempo real de páginas excluidas
- **`ui/dialogs/modules_dialog.py`**: diálogo de gestión de módulos de inserción de páginas en blanco
- **Widgets de sección** (`ui/widgets/`):
  - `booklet_section.py`: selección de tipo y patrón de booklet
  - `counter_section.py`: recuento en tiempo real de páginas con botón de actualización
  - `covers_section.py`: configuración de tapa y contratapa
  - `lines_section.py`: opciones de líneas de corte y doblado
  - `modules_section.py`: módulos de inserción de páginas en blanco
  - `numbering_section.py`: configuración de numeración de páginas
  - `output_section.py`: opciones de salida (anverso/reverso, abrir PDF)
  - `pdf_section.py`: selector y visualizador de PDF de entrada

### Cambiado
- Ventana principal (`main_window.py`) reescrita usando los nuevos widgets de sección
- Flujo de procesamiento documentado explícitamente: exclusión → inserción → numeración → tapas → ajuste → generación

---

## [1.2.8] - 2026-01-19

### Agregado
- Proyecto completamente modularizado en `core/`, `config/` y `ui/`
- `core/booklet_a5.py`: generación de booklets A5 (hojas cortadas, 4 páginas por hoja)
- `core/booklet_a4.py`: generación de booklets A4 (hojas dobladas, 2 páginas por hoja)
- `core/pdf_utils.py`: utilidades de PDF (carga, numeración)
- `core/image_utils.py`: utilidades de imagen (renderizado de páginas)
- `config/page_numbering.py`: configuración de numeración de páginas
- `config/blank_insertion.py`: configuración de inserción de páginas en blanco
- `config/project_config.py`: guardado/carga de configuraciones de proyecto
- `ui/dialogs/numbering_dialog.py`: diálogo de configuración de numeración
- `ui/dialogs/insertion_dialog.py`: diálogo de configuración de inserción
- `ui/dialogs/image_position_dialog.py`: diálogo de posicionamiento de imagen de tapa
- `setup.py`: script de instalación formal
- `INSTALL.md`: guía de instalación detallada por sistema operativo
- `CONTRIBUTING.md`: guía de contribución
- `LICENSE.md`: Licencia MIT
- `.gitignore`: configuración para control de versiones
- Scripts de prueba de integración (`booklet_test_script.py`, `test_workflow.py`)

### Cambiado
- Refactorización completa del código monolítico original
- Separación clara de responsabilidades: lógica de negocio / configuración / interfaz
- Mejor manejo de errores y excepciones en toda la aplicación

### Corregido
- Bugs en la numeración de páginas al usar tapas/contratapas
- Problemas con la inserción de tapa y contratapa simultáneas
- Errores en el manejo de archivos PDF protegidos o corruptos

---

## [1.2.7] - Versiones anteriores (código monolítico)

### Características presentes
- Generación de booklets A5 (hojas cortadas)
- Generación de booklets A4 (hojas dobladas)
- Numeración de páginas personalizable
- Inserción de páginas en blanco
- Tapa y contratapa con imágenes o PDF
- Líneas de corte y doblado
- Separación de anverso/reverso
- Guardar y cargar configuraciones

### Problemas conocidos (resueltos en 1.2.8)
- Código monolítico difícil de mantener y extender
- Falta de modularización y separación de capas
- Documentación limitada
- Sin pruebas automatizadas

---

## Formato de entradas

- **Agregado** — nuevas funcionalidades
- **Cambiado** — cambios en funcionalidad existente
- **Obsoleto** — funcionalidades que serán eliminadas próximamente
- **Eliminado** — funcionalidades eliminadas en esta versión
- **Corregido** — corrección de errores
- **Seguridad** — corrección de vulnerabilidades

## Contacto

Sitio web del autor: [https://www.aldo.net.ar](https://www.aldo.net.ar)
