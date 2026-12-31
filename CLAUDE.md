# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md
@HANDOFF.md

PySide6 desktop app that turns a PDF into print-ready booklets imposed on A4 or A3 sheets. UI text, comments, docstrings and most identifiers are in Spanish; keep new code consistent with that.

## Commands

```bash
pip install -r requirements.txt   # Python 3.8+
python empaquetar.py              # Windows app in dist/, self-checked with main.py --comprobar
python main.py                    # run the app (from the repo root; imports are root-relative)
```

Poppler must be installed separately and be on `PATH` (`pdf2image` shells out to it).

```bash
python -m unittest discover -s tests -t .                                   # all tests, about 5 min; run files in parallel
python -m unittest tests.test_ventana.TestGenerar.test_el_original_no_se_toca  # a single test
```

Tests run headless (`QT_QPA_PLATFORM=offscreen`, set in `tests/ayudas.py`). `test_imposicion.py` simulates cutting, flipping and folding the printed sheets, so run it after touching any `booklet_a*.py`. Window tests inherit `PruebaVentana`, which replaces preferences and message boxes; wait for background jobs with `esperar`. Offscreen has no fonts, so check text rendering with the normal platform. There is no linter or build step.

Nothing calls `logging.basicConfig`, so the many `logging.info` progress messages are hidden unless you configure logging.

## Architecture

By default every page is a rasterized PIL image. The pipeline works on a list where source pages are `PaginaPdf` placeholders, converted only when drawn or shown (`core/pdf_loader.py`), and a `Booklet*` class draws them onto the sheet (`papel`) with ReportLab. With "Texto nítido" (`SalidaLibro.nitido`), `core/vector_pages.py` places the original pages instead: a `PaginaVectorial` mimics the image methods the imposition classes use (`size`, `rotate`, `transpose`), records where it was drawn, and `incrustar` adds the real page afterwards. Any new image method used on a page while drawing needs an equivalent there.

- `config/`: state objects with `to_dict`/`from_dict`, saved as JSON by `ProjectConfig`.
- `core/`: page-list transformations (`pdf_utils.py`), image helpers, one imposition class per format, and `booklet_builder.py`, which runs the whole pipeline without touching widgets.
- `ui/main_window.py`: `MainWindow` owns all config state and orchestrates everything. `acomodar_paneles` places the panels in one or two columns depending on window width; sections that must fit the narrow column have `set_angosta`. Widgets in `ui/widgets/` only emit signals and expose getters; dialogs return their data through `dlg.result` (`PageNumberingDialog` instead mutates the config it is given).

### Class names do not match the UI format names

The classes are named after an older scheme. The first two are swapped relative to what you would expect:

| Key in `ARMADOS` | Class | Pages per sheet | Book on A4 | Book on A3 |
|---|---|---|---|---|
| `A5` | `BookletA4` (landscape, folded) | 4 | A5 | A4 |
| `A6` | `BookletA5` (cut in half, stacked, then folded) | 8 | A6 | A5 |
| `A7` | `BookletA7` | 16 | A7 | A6 |
| `A8` | `BookletA8` | 32 | A8 | A7 |

`core/formatos.py` is the only source for sheets, book sizes, pattern labels and folding steps (`pasos` for the drawing, `instrucciones` for the full help); update both if an armado changes. `OpcionesLibro.formato` is the finished book size (use it for `ESCALA_FORMATO`, covers and print shop) and `OpcionesLibro.armado` is how the sheet is cut and folded (use it for `CLASES` and `PAGINAS_POR_HOJA`). They only match on A4. Page shape also depends on `formato`: `medida_cara` is the page in mm at A4 scale (210 x 297 for A sizes, other shapes for carta, oficio and "apaisado"), and `proporcion` must reach `apply_image_adjustments`, `ubicar` and `tamano_pagina`. Cover templates are designed on A4 and `_en_pagina` fits them. Armados ending in "H" reuse the A6 and A8 classes on a landscape sheet. Saved `tipo` is an index into the formats of the saved `hoja`.

Each class has static `calcular_paginacion(total, base)` and `crear_pdf(...)` with the same positional signature. `BookletA4` generates its own order; the books that are cut (`BookletA5`, `A7`, `A8`) share `core/imposicion.py`, which places the pieces so that cutting a whole signature and stacking the piles in reading order leaves them sorted. `solo_hoja` draws a single sheet (used by the preview). `crear_pdf` ignores `input_pdf`, and it may mutate both `pages` and `numbering_config.omit_last` when it has to pad, so pass copies.

### Page pipeline (order matters)

1. Load, then apply global rotation/flip/scale (`adjustment_config`)
2. Insert blank pages or pages from other files; positions refer to the original PDF
3. Exclude pages (1-based numbers in the original PDF)
4. Compute the numbering range, so covers and their blanks are not numbered
5. Add front/back covers
6. Pad with blanks to the format's multiple, inserted *before* the back cover so it stays last
7. Impose and draw, numbering at draw time

Steps 2-6 live in `booklet_builder.preparar_paginas`, shared by the final PDF (`guardar_libro`, 150 dpi) and the previews. User choices reach it as an `OpcionesLibro` snapshot, so it can run in a background thread. `actualizar_contador_paginas` still recomputes the page count separately. A new format needs entries in `CLASES`, `PAGINAS_POR_HOJA` and `core/formatos.py`; the combos, the drawing (`ui/widgets/format_diagram.py`) and the help dialog read from there. All cells of a book must keep its `proporcion`. Append new books at the end of `formatos`: saved files store the index.

`total_real_pages` is the page count before padding. It is passed to `crear_pdf` so padding is left out of numbering.

Pages inserted from other files are numbered from `SEPARACION` up, so `Documento` (`core/pdf_loader.py`) can treat every file as one document. Adjustments apply only to the original PDF and can differ per page: `ajuste_de` picks the one for a page (chosen pages, then odd/even, then general), so place PDF pages with `ubicar`, never by calling `apply_image_adjustments` with the whole config.

"Ordenar páginas" (`ui/dialogs/page_order_dialog.py`) runs before this pipeline: `core/page_order.py` writes a new PDF and the window opens it as the book, so nothing else needs to know about reordering.

### Covers and extra outputs

`ui/dialogs/insertion_dialog.py` edits front cover, back cover and spine. Templates are JSON files in `plantillas/` (format in `plantillas/LEEME.md`; `core/plantillas_basicas.py` holds a fallback copy of three, regenerated with `python -m core.plantillas_basicas` after editing them), drawn by `core/cover_templates.py` with Qt. Book data (title, author, etc.) is shared by the three faces; `datos["lugares"]` says on which faces each item goes, and a template only shows it if it has an element for it there. A new text field goes in `CAMPOS` and `LUGARES_INICIALES`, in `GRUPOS_LIBRO` (the dialog) and in every template, usually inside a `columna`; image files go in `IMAGENES` and `IMAGENES_PLANTILLA`. New images start fitted (`imagen_entera`), which overrides a template's `"modo": "cubrir"`; saved books without that key keep cropping. Each face keeps its previous files in `otros_archivos` (see `poner_archivo`), so the user can switch back. A face can differ from the shared image, photo or image adjustment: `datos["imagenes_caras"]` holds only what differs, so read images with `datos_de(datos, cara)`, never from `datos` directly. Every image button goes through `opciones_imagen(destino)`, where a destino is a template image, one face's own (`(cara, clave)`) or a face that uses the file whole. Color palettes live in `core/palettes.py`; the user's own go in `ui/preferencias.py` settings, never in a project. Always call `preferencias.abrir()`, which tests replace. Questions with custom buttons and every "Restablecer" button go through `ui/messages.py` (tests replace `messages.preguntar`). `MainWindow.nuevo` reapplies `opciones_iniciales`, so options covered by `reunir_opciones` are reset for free; other per-book state must be cleared there. File pickers go through `ui/file_dialogs.py` (Linux does not add extensions). `ui/printing.py` prints a PDF at real size; `ui/cover_output.py` prints or saves covers for both windows. Dialogs with many controls call `permitir_maximizar`. The spine only appears in the cover sheet or on its own page (`core/cover_sheet.py`). `core/print_shop.py` writes single pages with bleed and crop marks. `SalidaLibro` decides file names; the source PDF must never be written.

Settings and projects share one JSON format; `ESQUEMA` in `config/project_config.py` lists every accepted key, so new options must be added there as well as in `reunir_opciones`, `aplicar_opciones` and `PARTES`. `config/partes.py` cuts a saved dict to the parts the user ticked (`recortar`) and merges them over the current state (`combinar`); files without `"partes"` are older ones that hold everything. Book data and cover design live together in each face's `plantilla` and in `blank_insertion["libro"]`; `CLAVES_DATOS` tells them apart.

`core/book_search.py` queries Open Library, plus Spanish Wikipedia (through the author's Wikidata id) for biography, photo and spelling suggestions when few books match, only on user request; tests replace `_pedir` and `_descargar` and never connect. It uses certifi because Python on Windows fails with expired certificates in the system store; never disable verification. Images are saved in the user's Pictures folder, never overwriting.

### Preview

`PreviewSection` has two tabs: `AdvancedViewer` (open-book view) and `SheetViewer` (imposed sheets, front/back). Nothing is converted up front: `FuentePaginas` and `ColaVisible` (`ui/page_source.py`) fetch only what is on screen, in the background, and thumbnails and sheets request their content from `paintEvent`. The sheet view takes a snapshot of the options; when `estado_hojas()` differs from it, `revisar_vista_hojas` rebuilds it (while visible, after a short wait) or, with "Actualizar sola" off, turns the "Actualizar Vista" button orange. Simulation mode shows numbered pages, the easiest way to check imposition order; it is painted directly (`ui/viewers/simulated_sheet.py`) from `VistaHojas.caras_simuladas`, which runs the real imposition with stand-in pages, and `tests/test_simulacion.py` compares it with the PDF in every format. The open book and turning leaf are painted by `ui/viewers/book_canvas.py`, the closed 3D book by `book_3d.py`. Sheets are cached as PNG and their widgets drop the pixmap when out of view; keep view caches bounded. Reading mode (`ReadingWindow`) borrows the tabs from `PreviewSection` and returns them on close. Page numbers on screen come from `numero_en_libro`, shared with the PDF. Each page has a number state (`ESTADOS_NUMERO`): PDF pages in `PageNumberingConfig.ocultas`/`sin_contar`, inserted ones in their module; `preparar_numeracion` turns both into book positions. Preview quality (`CALIDADES`) never affects the final PDF.

Background work goes through `Trabajos` (`ui/background.py`); jobs must not touch widgets.

## Repository notes

- `.gitignore` excludes `*.pdf` and `*.json` (except `package.json` and `.amds.json`); use `git add -f` for any that should be tracked.
- `CHANGELOG.md` follows Keep a Changelog, in Spanish.
