# Bandeja de ideas
Una idea registrada no autoriza ejecución. Todas en estado **propuesta**, ordenadas por prioridad sugerida. IDE-002, IDE-004, IDE-007, IDE-025 e IDE-027 pasaron a HANDOFF.

## Anotaciones rápidas del usuario
Escribir acá sin formato, una por línea. El agente las pasa a las tablas con su ID y las quita de esta lista.

- 

## 1. Da un resultado incorrecto
| ID | Problema | Dónde |
|---|---|---|
| IDE-003 | La escala de «Ajustar» no cambia el PDF | `apply_image_adjustments` cambia píxeles y `draw_image` reajusta a la celda |
| IDE-001 | «Contar inversa» se guarda pero no se aplica | `core/pdf_utils.py` `apply_module_insertions` |
| IDE-005 | Se numeran las blancas anteriores a la pág. 1 o posteriores a la última | `calculate_numbering_range` |
| IDE-006 | Config incompleta: anverso/reverso, orden inverso, bordes, abrir PDF, ajustes, casilla de numeración | `main_window.py` `guardar_configuracion` y `abrir_configuracion` |
| IDE-028 | En A7 y A8 el número de página sale girado 90° respecto de la página | `draw_page_number` no recibe el giro de la celda |
| IDE-029 | En A8 «Doblado» no dibuja ninguna línea | `booklet_a8.py`; el doblez va en x = 1/4 y 3/4 |

## 2. Vista de impresión
| ID | Idea |
|---|---|
| IDE-021 | Simulación: indicar tapa, contratapa y blancas (hoy `on_sheet_preview_requested` reemplaza todo por números) |
| IDE-022 | «Actualizar Vista» cambia de color cuando la vista quedó desactualizada |
| IDE-023 | Líneas de corte y de doblado en colores distintos, solo en la vista |

## 3. Tapas e imprenta
| ID | Idea |
|---|---|
| IDE-024 | Salida para gráfica: sangrado, margen de seguridad y marcas de corte |
| IDE-012 | Ajuste: posición X/Y, modos (encajar, rellenar, ancho, alto), Abrir/Reemplazar |
| IDE-026 | Tapas con plantilla, segunda etapa: QR/ISBN, bio con foto, colección, paleta automática, punto focal, pliego con lomo |

## 4. Archivos y proyectos
| ID | Idea |
|---|---|
| IDE-009 | «Guardar como» si el PDF de salida ya existe |
| IDE-008 | Menú Archivo: Generar, Generar (sobrescribir), Abrir/Guardar proyecto con archivos, Salir |
| IDE-010 | Avisar «Archivo incompatible» o «parcialmente incompatible» al abrir configuración |

## 5. Detalles de la interfaz
| ID | Idea |
|---|---|
| IDE-019 | Con «Abrir PDF» no mostrar aviso final; abrir también los separados |
| IDE-018 | «Reverso en orden inversa» tildado por defecto |
| IDE-016 | Botones «Config» de tapa y módulos deshabilitados si la casilla está sin tildar |
| IDE-017 | Diálogo de módulos con uno cargado por defecto |
| IDE-020 | Ventana principal más chica (hoy mínimo 900×900) |

## 6. Funciones grandes, para más adelante
| ID | Idea |
|---|---|
| IDE-011 | Calcular patrón óptimo con resumen de blancas |
| IDE-013 | Insertar páginas de otro PDF o fusionar |
| IDE-014 | Agregar páginas con «+» desde el visor |
| IDE-015 | Hoja horizontal y otros tamaños (oficio, etc.) |
