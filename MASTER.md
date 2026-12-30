# Documento maestro
Estado: borrador evolutivo, armado desde el código y `notas/`; pendiente de revisión del usuario.

## Objetivo
App de escritorio que convierte un PDF en un booklet listo para imprimir en A4, cortar y doblar.

## Alcance actual (ya existe en la app)
| ID | Requisito | Aceptación |
|---|---|---|
| RF-001 | Formatos A5, A6, A7 y A8 | Las hojas dobladas quedan en orden de lectura |
| RF-002 | Relleno automático: el mínimo que permite el armado físico | Múltiplo de 4 en todos los formatos; las piezas sobrantes se descartan; contratapa siempre última. Las blancas que agrega el usuario no tienen límite ni cuentan para esta regla |
| RF-003 | Excluir páginas | Se quitan antes de cualquier otro paso |
| RF-004 | Insertar blancas, tapa y contratapa | Aparecen en la posición pedida |
| RF-005 | Numeración configurable | Tapas, sus blancas y el relleno no se numeran ni cuentan; `{COUNT}` es el último número impreso |
| RF-006 | Anverso y reverso por separado | Dos PDF, sin archivo sobrante |
| RF-007 | Vista previa de libro y de hojas | Coincide con el PDF generado |
| RF-008 | Guardar y abrir configuración | Recupera las opciones, sin rutas de archivos |
| RF-009 | Crear tapa y contratapa con plantillas (aprobado 2026-12-29) | Llenan la página en los 4 formatos, la vista previa coincide con el PDF y los datos se conservan |
| RF-010 | Lomo con plantilla y pliego de tapa (aprobado 2026-12-29) | Usa los mismos colores, letras y textos; el pliego sale a tamaño real, con marcas de corte y doblez, en la hoja que elija el usuario. Las tapas van dentro del libro o aparte, a elección |
| RF-011 | Agregar plantillas sin tocar la app (aprobado 2026-12-29) | Un archivo nuevo en `plantillas/` aparece en la ventana; uno con errores se saltea y se avisa |
| RF-012 | La app responde siempre (aprobado 2026-12-29) | Las vistas convierten solo lo visible; generar muestra el avance, se puede cancelar y deja seguir configurando. La calidad de vista no cambia el PDF |
| SEG-001 | No dañar el PDF original | El archivo de origen nunca se modifica |

## Fuera de alcance
Lo que figure en INBOX sin aprobar.

## Decisiones
- Interfaz PySide6. La nota que pide un editor en Tkinter vale por sus funciones, no por la herramienta.
- 2026-12-29: `{COUNT}` muestra el último número impreso (elegido por el usuario).
- 2026-12-29: A6 se rellena a múltiplo de 4, no de 8 como decían las notas (elegido por el usuario).

## Preguntas pendientes
- ¿Formato inicial A6 con 4 hojas, como piden las notas, o A5 como hoy?
