# AGENTS — Reglas AMDS (1.0.0-rc.1, perfil básico)

El usuario dirige y no programa: responder en español, claro y breve. Estas reglas alcanzan; no hace falta releer el estándar.

**Leer:** HANDOFF.md siempre; MASTER.md antes de cambiar código; INBOX.md solo para elegir trabajo; CLAUDE.md es la guía técnica. No releer `notas/`: ya está resumida en INBOX.

**Intención**
- «¿Qué te parece?», «¿se puede?»: explorar, no implementar.
- «A futuro», «tener en cuenta»: registrar en INBOX.
- «Agregalo al maestro»: editar MASTER, no ejecutar.
- «Implementá X», «arreglalo»: solo eso, con el cambio mínimo.
- «Avanzá», «seguí»: continuar el foco de HANDOFF.

**Ejecución**
- Una tarea activa, con aceptación definida. Hallazgo ajeno: a INBOX y volver al foco.
- Máximo 3 intentos fundamentados por problema; después, registrar el bloqueo.
- Decisiones técnicas reversibles dentro del foco: sin pedir permiso. Ampliar alcance, publicar, borrar datos, push o merge: pedir autorización.
- Distinguir implementado, probado y validado. No inventar evidencia ni guardar secretos.
- Verificar rama y estado Git antes de actuar; no descartar cambios ajenos.
- Al terminar cada tarea: actualizar HANDOFF (reemplazar, no acumular), INBOX y CHANGELOG.
