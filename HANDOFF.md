# HANDOFF
Fecha: 2026-12-29 | Rama: `amds-piloto` | Punto de retorno: tag `retorno-2026-12-29`

- **Foco:** ninguno activo. Falta que el usuario elija la próxima tarea.
- **Validado por el usuario (2026-12-29):** T-001, tapa y contratapa sin estirar, página recordada y temas claro/oscuro (IDE-002, IDE-004). T-002, generador de tapas con 3 plantillas (IDE-025; RF-009). T-003, relleno mínimo (múltiplo de 4) en todos los formatos, líneas de corte de A7 y sentido de apertura de A8 (IDE-007, IDE-027).
- **Probado, sin validación expresa:** sobrescritura del original, error al separar anverso/reverso, contador de páginas, línea de corte en A5 y número inicial.
- **Datos útiles:** las plantillas están en `core/cover_templates.py`; se guardan como `tapa["plantilla"]` y tienen prioridad sobre `archivo`. Estilos: usar `palette(...)`; si se fija el fondo, fijar también el texto.
- **Pruebas:** scripts temporales con PDF de prueba en los 4 formatos. El repo no tiene tests. Con `QT_QPA_PLATFORM=offscreen` no hay letras: para revisar texto, usar la plataforma normal.
- **Git:** T-001, T-002 y T-003 en commits locales. `main` sigue en `d8297a6`, igual que GitHub. Nada subido. `notas/` está sin versionar.
- **Próxima acción:** elegir tarea. Recomendado: IDE-028 (números girados en A7 y A8) e IDE-029 (línea de doblez en A8), juntos; después IDE-003.
- **Volver atrás:** guardar o descartar lo pendiente con OK del usuario y crear una rama desde el tag: `git switch -c recuperar retorno-2026-12-29`.
