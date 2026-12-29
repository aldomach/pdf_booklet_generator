# Bandeja de ideas
Una idea registrada no autoriza ejecución. Origen: comparación de `notas/` con la app, 2026-12-29. Todas en estado **propuesta**.

## Defectos comprobados
| ID | Problema | Dónde |
|---|---|---|
| IDE-001 | «Contar inversa» se guarda pero no se aplica | `core/pdf_utils.py` `apply_module_insertions` |
| IDE-002 | A5 y A6 estiran páginas y tapas (A7 y A8 no) | `draw_image` sin `maintain_aspect_ratio` en `booklet_a4.py` y `booklet_a5.py` |
| IDE-003 | La escala de «Ajustar» no cambia el PDF | `apply_image_adjustments` cambia píxeles y `draw_image` reajusta a la celda |
| IDE-004 | Contratapa PDF no empieza en la última página; al reabrir vuelve a la 1 | `insertion_dialog.py`, `set_pages` |
| IDE-005 | Se numeran las blancas anteriores a la pág. 1 o posteriores a la última | `calculate_numbering_range` |
| IDE-006 | Config incompleta: anverso/reverso, orden inverso, bordes, abrir PDF, ajustes, casilla de numeración | `main_window.py` `guardar_configuracion` y `abrir_configuracion` |
| IDE-007 | En A6 el sobrante usa cuadernillos de 8, no el patrón más grande posible | `booklet_a5.py` `generar_orden_imposicion` |

## Funciones que faltan
| ID | Idea |
|---|---|
| IDE-008 | Menú Archivo: Generar, Generar (sobrescribir), Abrir/Guardar proyecto con archivos, Salir |
| IDE-009 | «Guardar como» si el PDF de salida ya existe |
| IDE-010 | Avisar «Archivo incompatible» o «parcialmente incompatible» al abrir configuración |
| IDE-011 | Calcular patrón óptimo con resumen de blancas |
| IDE-012 | Ajuste: posición X/Y, modos (encajar, rellenar, ancho, alto), Abrir/Reemplazar |
| IDE-013 | Insertar páginas de otro PDF o fusionar |
| IDE-014 | Agregar páginas con «+» desde el visor |
| IDE-015 | Hoja horizontal y otros tamaños (oficio, etc.) |

## Detalles
| ID | Idea |
|---|---|
| IDE-016 | Botones «Config» de tapa y módulos deshabilitados si la casilla está sin tildar |
| IDE-017 | Diálogo de módulos con uno cargado por defecto |
| IDE-018 | «Reverso en orden inversa» tildado por defecto |
| IDE-019 | Con «Abrir PDF» no mostrar aviso final; abrir también los separados |
| IDE-020 | Ventana principal más chica (hoy mínimo 900×900) |
