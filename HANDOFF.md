# HANDOFF
Fecha: 2026-12-29 | Rama: `amds-piloto` | Punto de retorno: tag `retorno-2026-12-29`

- **Foco:** T-008, hoja oficio y rango sugerido del lomo (RF-010). En curso.
- **Tapas:** la ventana es `insertion_dialog.py`; la vista, `cover_faces_view.py`; los controles de ajuste, `image_adjust_panel.py` (compartidos con «Ajustar PDF»). Cada cara guarda `origen` (`archivo` o `plantilla`) y conserva los datos de ambos.
- **Plantillas:** un `.json` por diseño en `plantillas/`; formato en `plantillas/LEEME.md`. El lomo solo sale en el pliego (`core/cover_sheet.py`), no en el cuadernillo.
- **PDF largos:** para una página suelta usar `abrir_pagina_pdf` y `contar_paginas_pdf` (`image_utils.py`), nunca convertir el PDF entero.
- **Página real:** `apply_image_adjustments` coloca toda imagen en una página A4 (escala 1 = entra justo); por eso las vistas y el PDF coinciden. `ubicar_imagen` repite la misma cuenta para la pantalla: cambiar las dos juntas.
- **Vista de impresión:** `prepare_pages_for_booklet` marca cada página en `imagen.info["tipo_pagina"]`; `estado_hojas()` detecta si la vista quedó vieja (sumar ahí toda opción nueva que cambie las hojas); `dibujar_lineas_guia` usa color solo en la vista.
- **Validado por el usuario (2026-12-29):** T-001, tapa y contratapa sin estirar, página recordada y temas claro/oscuro (IDE-002, IDE-004). T-002, generador de tapas con 3 plantillas (IDE-025; RF-009). T-003, relleno mínimo (múltiplo de 4) en todos los formatos, líneas de corte de A7 y sentido de apertura de A8 (IDE-007, IDE-027). T-004, vista de impresión con páginas marcadas, líneas de colores y aviso de vista vieja (IDE-021, IDE-022, IDE-023, IDE-029). T-005, vistas con la página real y escala que cambia el PDF (IDE-030, IDE-003). T-006 y T-007, mover la imagen, ventana única, lomo y plantillas en archivos (IDE-031; visto bueno del usuario mientras seguía probando).
- **Probado, sin validación expresa:** sobrescritura del original, error al separar anverso/reverso, contador de páginas, línea de corte en A5 y número inicial.
- **Datos útiles:** Estilos: usar `palette(...)`; si se fija el fondo, fijar también el texto.
- **Pruebas:** scripts temporales con PDF de prueba en los 4 formatos. El repo no tiene tests. Con `QT_QPA_PLATFORM=offscreen` no hay letras: para revisar texto, usar la plataforma normal.
- **Git:** T-001 a T-007 en commits locales. `main` sigue en `d8297a6`, igual que GitHub. Nada subido. `notas/` está sin versionar.
- **Próxima acción:** el usuario prueba T-006 y T-007; si valida, commit. Después, sugerido: IDE-028 (números girados en A7 y A8).
- **Volver atrás:** guardar o descartar lo pendiente con OK del usuario y crear una rama desde el tag: `git switch -c recuperar retorno-2026-12-29`.
