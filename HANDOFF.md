# HANDOFF
Fecha: 2026-12-29 | Rama: `amds-piloto` | Punto de retorno: tag `retorno-2026-12-29`

- **Foco:** ninguno activo. El agente trabajó solo por todo INBOX (2026-12-29): IDE-001, IDE-005 a IDE-014, IDE-016 a IDE-020, IDE-024, IDE-026, IDE-028, IDE-033 a IDE-035. Estado: **probado con pruebas automáticas, falta validación del usuario**.
- **Segundo plano:** `ui/background.py` corre los trabajos; `ui/page_source.py` consigue solo lo visible. El trabajo de fondo no puede tocar la ventana: recibe copias (`OpcionesLibro`). En las pruebas usar la app corriendo (`exec`) o `processEvents` con `sleep`, no `QTest.qWait`, que frena los hilos.
- **Dónde salen las tapas:** se elige en «Crear PDF» (`output_section.py`). Usar `MainWindow.tapas_en_libro()`, no la casilla: con pliego aparte, el libro va sin tapas ni sus blancas.
- **Tapas:** la ventana es `insertion_dialog.py`; la vista, `cover_faces_view.py`; los controles de ajuste, `image_adjust_panel.py` (compartidos con «Ajustar PDF»). Cada cara guarda `origen` (`archivo` o `plantilla`) y conserva los datos de ambos.
- **Plantillas:** un `.json` por diseño en `plantillas/`; formato en `plantillas/LEEME.md`. El lomo solo sale en el pliego (`core/cover_sheet.py`), no en el cuadernillo.
- **PDF largos:** para una página suelta usar `abrir_pagina_pdf` y `contar_paginas_pdf` (`image_utils.py`), nunca convertir el PDF entero.
- **Página real:** `apply_image_adjustments` coloca toda imagen en una página A4 (escala 1 = entra justo); por eso las vistas y el PDF coinciden. `ubicar_imagen` repite la misma cuenta para la pantalla: cambiar las dos juntas.
- **Vista de impresión:** `preparar_paginas` marca cada página en `info["tipo_pagina"]`; `estado_hojas()` detecta si la vista quedó vieja (sumar ahí toda opción nueva que cambie las hojas); `dibujar_lineas_guia` usa color solo en la vista.
- **Validado por el usuario (2026-12-29):** T-001, tapa y contratapa sin estirar, página recordada y temas claro/oscuro (IDE-002, IDE-004). T-002, generador de tapas con 3 plantillas (IDE-025; RF-009). T-003, relleno mínimo (múltiplo de 4) en todos los formatos, líneas de corte de A7 y sentido de apertura de A8 (IDE-007, IDE-027). T-004, vista de impresión con páginas marcadas, líneas de colores y aviso de vista vieja (IDE-021, IDE-022, IDE-023, IDE-029). T-005, vistas con la página real y escala que cambia el PDF (IDE-030, IDE-003). T-006 y T-007, mover la imagen, ventana única, lomo y plantillas en archivos (IDE-031). T-008, hoja oficio y rango del lomo. T-009, dónde se guardan las tapas. T-010, velocidad y segundo plano (IDE-032).
- **Datos útiles:** Estilos: usar `palette(...)`; si se fija el fondo, fijar también el texto.
- **Pruebas:** `python -m unittest discover -s tests -t .` (53, alrededor de 1 min). Simulan cortar y doblar las hojas. Falta la prueba en papel de los números en A7 y A8, del patrón de 2 hojas de A7, del pliego con borde, y leer el QR y el ISBN con un teléfono.
- **Git:** T-001 a T-010 y todo lo de INBOX en commits locales, uno por tema. `main` sigue en `d8297a6`, igual que GitHub. Nada subido. `notas/` está sin versionar.
- **Próxima acción:** el usuario prueba lo nuevo, sobre todo «Texto nítido» en papel, y contesta las preguntas de MASTER.
- **Volver atrás:** guardar o descartar lo pendiente con OK del usuario y crear una rama desde el tag: `git switch -c recuperar retorno-2026-12-29`.
