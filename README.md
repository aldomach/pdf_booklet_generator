# Generador de Booklet PDF

Aplicación de escritorio para convertir archivos PDF en booklets (cuadernillos) listos para imprimir.

## Autor

Sitio web: [https://www.aldo.net.ar](https://www.aldo.net.ar)

## Características

- **Dos modos de booklet:**
  - Hojas A4 cortadas a la mitad (4 páginas por hoja)
  - Hojas A4 dobladas a la mitad (2 páginas por hoja)

- **Exclusión de páginas:** ✨ NUEVO
  - Filtrar páginas específicas del PDF original antes de generar el booklet
  - Sintaxis flexible: rangos, páginas individuales, combinaciones
  - Soporte para conteo inverso desde el final (`-1`, `-5:-1`)
  - Vista previa en tiempo real de páginas excluidas

- **Numeración de páginas personalizable:**
  - Posición configurable (9 posiciones disponibles)
  - Fuente y tamaño personalizables
  - Color y rotación ajustables
  - Patrón de numeración personalizado
  - Omitir páginas específicas de la numeración

- **Inserción de páginas en blanco:**
  - Agregar tapa y contratapa con imágenes o PDFs
  - Módulos de inserción personalizados en posiciones específicas
  - Vista previa de tapas
  - Control de páginas en blanco adicionales

- **Opciones de impresión:**
  - Líneas de corte y doblado opcionales
  - Separación de anverso y reverso
  - Orden inverso para reverso (facilita impresión dúplex)

## Estructura del Proyecto

```
pdf_booklet_generator/
│
├── main.py                      # Punto de entrada
├── requirements.txt             # Dependencias
├── setup.py                     # Script de instalación
├── README.md                    # Este archivo
├── CHANGELOG.md                 # Historial de cambios
├── INSTALL.md                   # Guía de instalación detallada
├── LICENSE.md                   # Licencia MIT
│
├── core/                        # Lógica principal
│   ├── __init__.py
│   ├── booklet_a5.py           # Booklets A5 (cortadas)
│   ├── booklet_a4.py           # Booklets A4 (dobladas)
│   ├── pdf_utils.py            # Utilidades PDF
│   └── image_utils.py          # Utilidades de imagen
│
├── config/                      # Configuraciones
│   ├── __init__.py
│   ├── page_numbering.py       # Config de numeración
│   ├── blank_insertion.py      # Config de inserción
│   ├── pages_exclusion.py      # Config de exclusión ✨ NUEVO
│   └── project_config.py       # Manejo de proyectos
│
└── ui/                          # Interfaz de usuario
    ├── __init__.py
    ├── main_window.py          # Ventana principal
    ├── dialogs/                # Diálogos
    │   ├── __init__.py
    │   ├── numbering_dialog.py
    │   ├── insertion_dialog.py
    │   ├── modules_dialog.py
    │   ├── pages_exclusion_dialog.py  ✨ NUEVO
    │   └── image_position_dialog.py
    └── widgets/                # Widgets personalizados
        ├── __init__.py
        ├── pdf_section.py
        ├── booklet_section.py
        ├── modules_section.py
        ├── covers_section.py
        ├── numbering_section.py
        ├── lines_section.py
        ├── counter_section.py
        ├── output_section.py
        └── pages_exclusion_section.py  ✨ NUEVO
```

## Instalación

### Requisitos previos

#### Windows
1. Python 3.8 o superior
2. Descargar poppler para Windows:
   - Ir a https://github.com/oschwartz10612/poppler-windows/releases/
   - Descargar la última versión
   - Extraer y añadir el directorio `bin` a la variable PATH

#### Linux
```bash
sudo apt-get update
sudo apt-get install python3-pip poppler-utils
```

#### macOS
```bash
brew install python poppler
```

### Instalación del proyecto

1. Clonar o descargar el repositorio

2. Crear un entorno virtual (recomendado):
```bash
python -m venv venv
```

3. Activar el entorno virtual:
   - Windows: `venv\Scripts\activate`
   - Linux/macOS: `source venv/bin/activate`

4. Instalar dependencias:
```bash
pip install -r requirements.txt
```

Para instalación detallada por sistema operativo, consultar [INSTALL.md](INSTALL.md).

## Uso

### Ejecutar la aplicación

```bash
python main.py
```

### Flujo de trabajo básico

1. **Seleccionar PDF**: 
   - Usar el botón "Seleccionar PDF" para cargar el archivo
   - El contador muestra las páginas originales

2. **Excluir páginas (opcional):** ✨ NUEVO
   - Marcar "Habilitar" en la sección "Excluir Páginas"
   - Clic en "Configurar..." para abrir el diálogo
   - Ingresar páginas a excluir (ver sintaxis abajo)
   - Ver vista previa de páginas que serán excluidas

3. **Configurar tipo de booklet**:
   - Elegir "Cortar Hojas A4 a la mitad" o "Doblar A4 a la mitad"
   - Seleccionar el patrón (número de hojas por firma)

4. **Configurar inserción de páginas (opcional)**:
   - **Módulos**: Insertar páginas en blanco en posiciones específicas
   - **Tapa/Contratapa**: Agregar portadas con imágenes o PDFs
   - Clic en "Configurar..." para personalizar

5. **Configurar numeración (opcional)**:
   - Marcar "Numerar Páginas"
   - Clic en "Configurar..." para personalizar estilo, posición, etc.

6. **Configurar líneas**:
   - Marcar/desmarcar "Línea de Corte" y "Línea de Doblado"

7. **Verificar contador**:
   - Revisar el recuento final de páginas
   - Usar "🔄 Actualizar" si es necesario

8. **Generar booklet**:
   - Configurar opciones de salida (separar anverso/reverso, etc.)
   - Clic en "Generar PDF Booklet"
   - El archivo se guardará como `[nombre_original]_booklet.pdf`

### Guardar y cargar configuraciones

- **Archivo > Guardar Configuración**: Guarda todas las opciones (sin archivos)
- **Archivo > Abrir Configuración**: Carga una configuración guardada

## Configuraciones avanzadas

### Exclusión de páginas ✨ NUEVO

La sintaxis es flexible y potente:

**Páginas individuales:**
```
3, 7, 10
```
Excluye las páginas 3, 7 y 10.

**Rangos:**
```
1-5
```
Excluye las páginas de la 1 a la 5 (inclusive).

**Combinaciones:**
```
1-3, 8, 10-12
```
Excluye páginas 1, 2, 3, 8, 10, 11 y 12.

**Conteo desde el final:**
```
-1
```
Excluye la última página.

```
-3
```
Excluye la antepenúltima página.

```
-5:-1
```
Excluye las últimas 5 páginas.

**Ejemplos complejos:**
```
1-2, 5, 8-10, -3:-1
```
Excluye páginas 1, 2, 5, 8, 9, 10 y las últimas 3 páginas.

**Notas importantes:**
- Los números negativos siempre cuentan desde el final
- La vista previa muestra exactamente qué páginas serán excluidas
- Las páginas excluidas se eliminan ANTES de cualquier otra operación

### Numeración de páginas

- **Patrón**: Usar `{NUM}` para número de página y `{COUNT}` para total
  - Ejemplo: `Página {NUM} de {COUNT}` → "Página 1 de 32"
- **Posición**: 9 posiciones disponibles en grilla 3x3
- **Omitir primeras/últimas**: Útil para no numerar tapas o anexos
- **Color y rotación**: Personalización completa del estilo

### Inserción de páginas

**Tapa/Contratapa:**
- Soporta imágenes (PNG, JPG, BMP) o PDFs
- Opción de agregar páginas en blanco antes/después
- Control de cantidad de páginas en blanco
- Vista previa de la imagen seleccionada

**Módulos de inserción:**
- Insertar páginas en blanco en posiciones específicas
- Ejemplo: "Después de la página 10, agregar 2 páginas en blanco"
- Soporte para cuenta inversa
- Múltiples módulos pueden ser configurados

### Opciones de salida

- **Guardar Anverso y Reverso por separado**: Útil para impresoras que no tienen dúplex automático
- **Imprimir reverso en orden inversa**: Facilita la impresión manual en dúplex
- **Abrir PDF**: Abre automáticamente el PDF generado

## Flujo de procesamiento interno

El orden en que se procesan las páginas es:

1. **Cargar PDF original** → `N` páginas
2. **Excluir páginas** ✨ → `N - exclusiones` páginas
3. **Insertar módulos de páginas blancas** → `+ módulos` páginas
4. **Calcular rango de numeración**
5. **Agregar tapa y contratapa** → `+ tapas` páginas
6. **Ajustar a múltiplo requerido** → `+ ajuste automático` páginas
7. **Generar booklet final**

Este orden garantiza que las exclusiones se apliquen al documento original, antes de cualquier modificación.

## Solución de problemas

### Error "poppler-utils no encontrado"

Asegurarse de instalar poppler según las instrucciones de instalación para tu sistema operativo.

### El PDF generado está vacío

Verificar que el PDF original no esté protegido o corrupto.

### Error de memoria con PDFs grandes

Reducir el DPI en `core/pdf_utils.py` (línea que dice `dpi=150`) a un valor más bajo como `dpi=100`.

### Las páginas excluidas no se reflejan en el contador

Hacer clic en el botón "🔄 Actualizar" en la sección de Recuento de Páginas.

### Sintaxis de exclusión no funciona

- Verificar que no haya espacios innecesarios
- Usar comas para separar elementos
- Usar guiones para rangos
- Usar `:` para rangos con negativos (`-5:-1`)
- Ver la vista previa para confirmar que las páginas son correctas

## Ejemplos de uso

### Caso 1: Libro con portada y contraportada
1. Seleccionar PDF del libro
2. Excluir páginas: `1, -1` (primera y última página)
3. Habilitar Tapa/Contratapa, configurar con imágenes de portada
4. Configurar numeración omitiendo las tapas
5. Generar booklet

### Caso 2: Manual técnico con anexos
1. Seleccionar PDF del manual
2. Excluir anexos: `-10:-1` (últimas 10 páginas)
3. Configurar numeración normal
4. Generar booklet solo del manual principal

### Caso 3: Revista con páginas publicitarias
1. Seleccionar PDF de la revista
2. Excluir páginas publicitarias: `5, 12, 18-20, 35`
3. Insertar páginas en blanco donde estaban los anuncios si es necesario
4. Generar booklet

## Licencia

Este proyecto está licenciado bajo la Licencia MIT. Ver [LICENSE.md](LICENSE.md) para más detalles.

## Contribuciones

Las contribuciones son bienvenidas. Por favor consultar [CONTRIBUTING.md](CONTRIBUTING.md) para las guías de contribución.

Proceso rápido:
1. Fork el proyecto
2. Crear una rama para tu feature (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abrir un Pull Request

## Historial de cambios

Ver [CHANGELOG.md](CHANGELOG.md) para un historial detallado de cambios.

## Contacto

Sitio web del autor: [https://www.aldo.net.ar](https://www.aldo.net.ar)

---

**Versión actual:** 1.3.0
