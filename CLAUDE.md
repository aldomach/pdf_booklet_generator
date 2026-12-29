# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md
@HANDOFF.md

PySide6 desktop app that turns a PDF into print-ready booklets imposed on A4 sheets. UI text, comments, docstrings and most identifiers are in Spanish; keep new code consistent with that.

## Commands

```bash
pip install -r requirements.txt   # Python 3.8+
python main.py                    # run the app (from the repo root; imports are root-relative)
```

Poppler must be installed separately and be on `PATH` (`pdf2image` shells out to it).

There is no test suite, linter config or build step. For a quick headless check, set `QT_QPA_PLATFORM=offscreen`, create a `QApplication`, and instantiate `ui.main_window.MainWindow`. Actions that open a `QMessageBox` or dialog will block when run this way. The `core/` booklet classes can be called directly with a list of PIL images and a `PageNumberingConfig`.

Nothing calls `logging.basicConfig`, so the many `logging.info` progress messages are hidden unless you configure logging.

## Architecture

Every page is a rasterized PIL image. The source PDF is converted with `pdf_to_images`, the list of images is transformed step by step, and a `Booklet*` class draws them onto A4 with ReportLab. No vector content or text survives into the output.

- `config/`: state objects with `to_dict`/`from_dict`, saved as JSON by `ProjectConfig`.
- `core/`: page-list transformations (`pdf_utils.py`), image helpers, and one imposition class per format.
- `ui/main_window.py`: `MainWindow` owns all config state and orchestrates everything. Widgets in `ui/widgets/` only emit signals and expose getters; dialogs return their data through `dlg.result` (`PageNumberingDialog` instead mutates the config it is given).

### Class names do not match the UI format names

The classes are named after an older scheme. The first two are swapped relative to what you would expect:

| UI type (`booklet_section.get_type()`) | Class | Pages per A4 sheet | Size argument |
|---|---|---|---|
| `Libro (A5) ...` | `BookletA4` (landscape, folded) | 4 | `get_candidato()` |
| `Libro (A6) ...` | `BookletA5` (cut in half, then folded) | 8 | `get_firma_size()` |
| `Pocket (A7) ...` | `BookletA7` | 16 | `get_firma_size()` |
| `Mini (A8) ...` | `BookletA8` | 32 | `get_firma_size()` |

`get_type()` returns the full combo text including dimensions, so dispatch uses substring checks such as `"Libro (A6)" in modo`, never equality. Signature sizes are also parsed out of the pattern combo's text, so changing those labels changes behavior.

Each class has static `calcular_paginacion(total, base)` and `crear_pdf(...)` with the same positional signature. A7 and A8 use hard-coded position maps derived from `pstops` specs; A4 and A5 generate an imposition order. `crear_pdf` ignores `input_pdf`, and it may mutate both `pages` and `numbering_config.omit_last` when it has to pad, so pass copies.

### Page pipeline (order matters)

1. Load, then apply global rotation/flip/scale (`adjustment_config`)
2. Exclude pages (1-based numbers in the original PDF)
3. Insert blank modules
4. Compute the numbering range, so covers and their blanks are not numbered
5. Add front/back covers
6. Pad with blanks to the format's multiple, inserted *before* the back cover so it stays last
7. Impose and draw, numbering at draw time

This pipeline is implemented twice in `MainWindow`: `procesar_pdf` (final output, 150 dpi) and `prepare_pages_for_booklet` (preview, 100 dpi). The format dispatch is repeated in both, and again in `on_sheet_preview_requested`; `actualizar_contador_paginas` separately recomputes the page count. A change to the pipeline or a new format has to be applied in all of these, plus the combos in `BookletSection` and the text in `BookletHelpDialog`.

`total_real_pages` is the page count before padding. It is passed to `crear_pdf` so padding is left out of numbering.

### Preview

`PreviewSection` has two tabs: `AdvancedViewer` (open-book view, refreshed automatically) and `SheetViewer` (imposed sheets, front/back). The sheet view deliberately refreshes only when the user presses "Actualizar Vista", because it generates a real temporary PDF and rasterizes it again. With no PDF loaded, or in simulation mode, it uses numbered dummy pages from `core/simulation_utils.py`, which is the easiest way to check imposition order visually.

### Unused code

`PagesSection` replaced `CounterSection`, `CoversSection`, `ModulesSection`, `NumberingSection` and `PagesExclusionSection`, and `OutputSection` absorbed `LinesSection`. The old widgets are still exported but never instantiated, as are `ImagePositionDialog` and `apply_blank_insertion_config`. Edit the replacements, not these.

## Repository notes

- `.gitignore` excludes `*.pdf` and `*.json` (except `package.json` and `.amds.json`); use `git add -f` for any that should be tracked.
- `README.md` is outdated: it covers only the first two formats and refers to `setup.py`, `INSTALL.md`, `LICENSE.md` and `CONTRIBUTING.md`, which do not exist. `CHANGELOG.md` is more current (Keep a Changelog format, in Spanish).
