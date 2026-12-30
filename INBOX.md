# Bandeja de ideas
Una idea registrada no autoriza ejecución. Todas en estado **propuesta**, ordenadas por prioridad sugerida. IDE-001 a IDE-014, IDE-016 a IDE-035 ya se hicieron (ver CHANGELOG).

## Anotaciones rápidas del usuario
Escribir acá sin formato, una por línea. El agente las pasa a las tablas con su ID y las quita de esta lista.

- 

## Pendientes
| ID | Idea |
|---|---|
| IDE-040 | **Error, se pierden archivos.** Con «Anverso y reverso por separado», el libro entero que ya existía (`_booklet.pdf`) se pisa y se borra sin preguntar: `SalidaLibro.archivos()` no lo incluye |
| IDE-041 | **Error, se pierden archivos.** Al guardar se puede pisar un archivo que el libro usa: la tapa cargada, si se llama `libro_tapa.pdf` y se genera con «sobrescribir»; o el PDF original, con «Guardar pliego» de la ventana de tapas |
| IDE-042 | **Error, se pierden archivos.** Al elegir otro nombre para el libro, los que lo acompañan (`_grafica`, `_tapa`, `_anverso`, `_reverso`) se pisan sin preguntar |
| IDE-043 | **Error.** Al abrir un proyecto con archivos que faltan y guardarlo, se pierden esas rutas; si falta el PDF, queda el que estaba abierto y se guarda ese en su lugar |
| IDE-044 | **Error.** Al abrir otro PDF, la exclusión `-1` sigue excluyendo la página del anterior (la 6 de un PDF de 6), no la última del nuevo. Hay que volver a leer el texto |
| IDE-045 | **Error.** Una foto vertical de celular sale acostada como tapa. En plantillas e insertadas sale bien |
| IDE-046 | **Error.** Si se borró la tapa o un archivo insertado, el libro se genera sin eso y dice «Completado», sin avisar |
| IDE-015 | Hoja horizontal y otros tamaños (A3, oficio, carta). A3 es lo más fácil: tiene la misma proporción que A4. Oficio y carta cambian la forma de la página, y eso afecta tapas, vistas y armado. Definir con el usuario qué tamaños usa de verdad |
| IDE-036 | Empaquetar la app como `.exe`, para usarla sin instalar Python ni poppler |
| IDE-037 | Borrar código que no se usa (unas 550 líneas, y `pymupdf` de `requirements.txt`, que nadie importa): los widgets viejos que reemplazaron `PagesSection` y `OutputSection`, `ImagePositionDialog` y `apply_blank_insertion_config` |
| IDE-038 | Pasar de `PyPDF2` (abandonada) a `pypdf`, su reemplazo directo |
| IDE-039 | Tapas: biografía con foto del autor |
