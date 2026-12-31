# Documento maestro
Estado: borrador evolutivo, armado desde el código y `notas/`; pendiente de revisión del usuario.

## Objetivo
App de escritorio que convierte un PDF en un booklet listo para imprimir en A4 o A3, cortar y doblar.

## Alcance actual (ya existe en la app)
| ID | Requisito | Aceptación |
|---|---|---|
| RF-001 | Formatos A5, A6, A7 y A8 en hoja A4; A4, A5, A6 y A7 en hoja A3; medios a dieciseisavos en carta y oficio; apaisados en todas (aprobado 2026-12-30) | Las hojas dobladas quedan en orden de lectura. En los que se cortan, alcanza con cortar el cuadernillo entero, apilar las partes como se lee la hoja y doblar: sin ordenarlas ni darlas vuelta (2026-12-30) |
| RF-002 | Relleno automático: el mínimo que permite el armado físico | Múltiplo de 4 en todos los formatos; las piezas sobrantes se descartan; contratapa siempre última. Las blancas que agrega el usuario no tienen límite ni cuentan para esta regla |
| RF-003 | Excluir páginas | No aparecen en el libro; se eligen por texto, en miniaturas o desde el visor |
| RF-004 | Insertar blancas o páginas de otros archivos, tapa y contratapa | Aparecen en la posición pedida, contada sobre el PDF original desde el inicio o desde el final |
| RF-005 | Numeración configurable | Tapas, sus blancas y el relleno no se numeran ni cuentan; las páginas insertadas de un archivo sí; las blancas nuevas cuentan sin imprimirlo, y se cambia en «Configuración». En cada página se puede elegir: se imprime; no se imprime, pero cuenta; o ni se imprime ni cuenta (2026-12-30). `{COUNT}` es el último número impreso. El número sale derecho en todos los formatos |
| RF-006 | Anverso y reverso por separado | Dos PDF, sin archivo sobrante |
| RF-007 | Vista previa de libro y de hojas | Coincide con el PDF generado |
| RF-008 | Configuraciones y proyectos | Recuperan todas las opciones; el proyecto, también los archivos. Al guardar y al abrir se eligen las partes; las no marcadas no cambian (2026-12-30). Uno incompatible se avisa y no cambia nada. Se abren con un solo botón; si trae un PDF, se elige seguir con ese libro o usar solo sus opciones |
| RF-009 | Crear tapa y contratapa con plantillas, hoy 9 (aprobado 2026-12-29) | Llenan la página en los 4 formatos, la vista previa coincide con el PDF y los datos se conservan |
| RF-010 | Lomo con plantilla y pliego de tapa (aprobado 2026-12-29) | Usa los mismos colores, letras y textos; el pliego sale a tamaño real, con marcas de corte y doblez, en la hoja que elija el usuario. Las tapas van dentro del libro o aparte, a elección |
| RF-011 | Agregar plantillas sin tocar la app (aprobado 2026-12-29) | Un archivo nuevo en `plantillas/` aparece en la ventana; uno con errores se saltea y se avisa. Tres básicas funcionan aunque falten los archivos (2026-12-30) |
| RF-012 | La app responde siempre (aprobado 2026-12-29) | Las vistas convierten solo lo visible; generar muestra el avance, se puede cancelar y deja seguir configurando. La calidad de vista no cambia el PDF |
| RF-013 | PDF para gráfica | Páginas sueltas a tamaño final, con sangrado, margen de seguridad y marcas de corte |
| RF-014 | Comparar patrones | Muestra cuadernillos, hojas y blancas de cada uno, y sugiere uno |
| RF-015 | Texto nítido, opcional | Se ve igual que con imágenes, pero con el texto original; si una página no lo permite (notas, formularios, protección), va como imagen |
| RF-016 | Dibujo de cómo se imprime y se arma el libro elegido (aprobado 2026-12-30) | Cambia con la hoja y el libro; coincide con el armado real |
| RF-017 | Más datos del libro: tomo, colaboradores, frase, biografía con foto, editorial, edición, lugar y año, web y precio (aprobado 2026-12-30) | Se eligen por cara con casillas; los vacíos no dejan hueco y las tapas ya hechas no cambian |
| RF-018 | Buscar los datos del libro en un catálogo abierto (2026-12-30) | Solo consulta cuando el usuario lo pide; se elige qué dato e imagen usar, y si cada cara va con plantilla o imagen completa; no se reemplaza lo cargado, ni una cara con archivo, sin marcarlo. Muestra parecidos si está mal escrito. "Es otro libro" vacía todo lo que no se traiga, sin tocar el diseño |
| RF-019 | Programa para Windows sin instalar Python ni poppler (aprobado 2026-12-30) | `empaquetar.py` lo crea y comprueba que haga un libro sin usar nada de la computadora |
| RF-020 | Modo lectura (pedido 2026-12-30) | Es la misma vista previa, con sus dos pestañas, en una ventana grande; al cerrar vuelve a la principal en la misma página. Muestra números, tapas por fuera y el libro en 3D |
| RF-021 | Ajustes por página (pedido 2026-12-30) | Mandan las elegidas, después pares o impares y al final el general; se cuentan sobre el PDF original. Vistas y libro coinciden |
| RF-022 | Imprimir o guardar las tapas y el lomo sin crear el libro, desde su ventana o la principal (pedido 2026-12-30) | Salen a tamaño real; si la hoja elegida es chica, avisa |
| RF-023 | Libro en 3D (pedido 2026-12-30) | Ancho, alto y grosor en proporción real: el grosor es el del lomo o, sin lomo, el que suman las hojas según el papel elegido |
| RF-024 | Instrucciones de armado dentro de la app (pedido 2026-12-30) | Cambian con el libro, el patrón y la cantidad de páginas, y coinciden con el armado simulado |
| RF-025 | Ordenar páginas de uno o varios PDF para armar la base del libro (aprobado 2026-12-31) | Se arrastran entre franjas: desde otro PDF se copian. Crea un PDF nuevo con las páginas originales, sin perder calidad, y lo abre. Avisa si hay opciones que van por número de página |
| SEG-001 | No dañar el PDF original | El archivo de origen nunca se modifica |

## Fuera de alcance
Lo que figure en INBOX sin aprobar.

## Decisiones
- Interfaz PySide6. La nota que pide un editor en Tkinter vale por sus funciones, no por la herramienta.
- 2026-12-29: `{COUNT}` muestra el último número impreso (elegido por el usuario).
- 2026-12-29: A6 se rellena a múltiplo de 4, no de 8 como decían las notas (elegido por el usuario).
- 2026-12-29: las páginas insertadas son como parte del PDF: cuentan y llevan número, salvo que el usuario destilde «Llevan número» (elegido por el usuario).
- 2026-12-29: las posiciones se cuentan sobre el PDF original, o sobre lo que queda después de excluir, a elección. Por defecto, el original.
- 2026-12-29: los datos del libro se cargan una sola vez para tapa, contratapa y lomo (elegido por el usuario).

- 2026-12-30: la ubicación de las páginas en A6, A7 y A8 la decide el agente (elegido por el usuario; la anterior venía de una fórmula hecha con ChatGPT).
- 2026-12-31: el formato inicial es hoja A4 doblada a la mitad, o sea libro A5 (elegido por el usuario).

## Preguntas pendientes
- ¿«Texto nítido» activado por defecto? Hoy viene apagado hasta que el usuario lo pruebe en papel.
- El PDF para gráfica son páginas sueltas, que es lo más común. ¿Tu gráfica las pide así o ya armadas en pliegos?
