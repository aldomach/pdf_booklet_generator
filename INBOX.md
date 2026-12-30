# Bandeja de ideas
Una idea registrada no autoriza ejecución. Todas en estado **propuesta**, ordenadas por prioridad sugerida. IDE-002 a IDE-004, IDE-007, IDE-021 a IDE-023, IDE-025, IDE-027, IDE-029 e IDE-030 y IDE-032 pasaron a HANDOFF.

## Anotaciones rápidas del usuario
Escribir acá sin formato, una por línea. El agente las pasa a las tablas con su ID y las quita de esta lista.
quitar la palabra spread del navegador de la vista previa. que quede selo los botones de navegar y el numero de la pagina.
- 

## 1. Da un resultado incorrecto
| ID | Problema | Dónde |
|---|---|---|
| IDE-001 | Módulos de blancas: elegir **antes o después** de una página, contando **desde el inicio o desde el final** (hoy «Contar inversa» se guarda pero no se aplica). Se aplican sobre el PDF original antes de numerar: esas blancas cuentan y llevan número | `core/pdf_utils.py` `apply_module_insertions`; `modules_dialog.py` |
| IDE-005 | Las notas viejas pedían no numerar las blancas anteriores a la pág. 1 o posteriores a la última; la anotación nueva de IDE-001 parece decir que sí. Confirmar con el usuario antes de tocarlo | `calculate_numbering_range` |
| IDE-006 | Config incompleta: anverso/reverso, orden inverso, bordes, abrir PDF, ajustes, casilla de numeración | `main_window.py` `guardar_configuracion` y `abrir_configuracion` |
| IDE-028 | En A7 y A8 el número de página sale girado 90° respecto de la página | `draw_page_number` no recibe el giro de la celda |

## 2. Tapas e imprenta
| ID | Idea |
|---|---|
| IDE-024 | Salida para gráfica: sangrado, margen de seguridad y marcas de corte |
| IDE-031 | Ventana única de tapa y contratapa: usar un archivo o crear con plantilla, con las dos caras a la vista y los mismos ajustes (pedido 2026-12-29; propuesta de diseño en el chat, falta aprobar) |
| IDE-012 | Ajuste: botones Encajar, Cubrir, Ancho y Alto. La posición X/Y ya está hecha (T-006) |
| IDE-026 | Tapas con plantilla, segunda etapa: QR/ISBN, bio con foto, colección, paleta automática, punto focal, pliego con lomo |
| IDE-033 | Pliego para tapa dura: que el color o la imagen sigan en el borde que se dobla (hoy queda blanco) |

## 3. Archivos y proyectos
| ID | Idea |
|---|---|
| IDE-009 | «Guardar como» si el PDF de salida ya existe |
| IDE-008 | Menú Archivo: Generar, Generar (sobrescribir), Abrir/Guardar proyecto con archivos, Salir |
| IDE-010 | Avisar «Archivo incompatible» o «parcialmente incompatible» al abrir configuración |

## 4. Detalles de la interfaz
| ID | Idea |
|---|---|
| IDE-019 | Con «Abrir PDF» no mostrar aviso final; abrir también los separados |
| IDE-018 | «Reverso en orden inversa» tildado por defecto |
| IDE-016 | Botones «Config» de tapa y módulos deshabilitados si la casilla está sin tildar |
| IDE-017 | Diálogo de módulos con uno cargado por defecto |
| IDE-020 | Ventana principal más chica (hoy mínimo 900×900) |
| IDE-034 | «Páginas del Libro» llama «Tapa» y «Contratapa» a la primera y la última página aunque no lo sean |

## 5. Funciones grandes, para más adelante
| ID | Idea |
|---|---|
| IDE-011 | Calcular patrón óptimo con resumen de blancas |
| IDE-013 | Insertar páginas de otro PDF o fusionar |
| IDE-014 | Agregar páginas con «+» desde el visor |
| IDE-015 | Hoja horizontal y otros tamaños (oficio, etc.) |
