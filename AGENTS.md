# AGENTS.md

Onboarding notes for coding agents working on this repository.

## Project Overview

Jimmy converts notes from ~50 note apps and document formats into Markdown (+ frontmatter).
The output is importable into Joplin, Obsidian, and similar apps. Two interfaces:
CLI (`jimmy cli`, full features) and TUI (`jimmy tui`, Textual-based, beta).

- Python **3.12–3.15** (lowest supported version pinned via `.python-version` and
  `requires-python = ">=3.12"`; CI tests the full range)
- Package manager: **uv** (lockfile `uv.lock`), build backend: hatchling
- License: GPL-3.0
- Main docs: `readme.md`, `docs/contributing/contributing.md`

## Architecture / Data Flow

```
input (files/folders/archives)
  → converter (src/jimmy/formats/<app>.py or DefaultConverter)
  → intermediate format tree (Notebook → Note, with Tag/Resource/NoteLink)
  → filters (include/exclude notes & tags)
  → writer (PathDeterminer pass 1, FilesystemWriter pass 2)
  → output folder of Markdown files + resources
```

Key principle: converters **never write files**. They only build the intermediate
format tree; the writer resolves note links, resource paths, and name collisions.
Frontmatter/templates are applied centrally in `BaseConverter.apply_postprocessing()`.

Markdown conversion paths: pandoc (via `pypandoc`) for most document formats,
BeautifulSoup preprocessing for HTML, `pyparsing`/external libs for formats pandoc
doesn't support, `pdf_oxide` for PDFs. See `docs/contributing/development_considerations.md`.

## Key Modules

| Path | Purpose |
| --- | --- |
| `src/jimmy/main.py` | Pipeline entry: `convert_all_inputs()` (format dispatch) → filters → writer |
| `src/jimmy/variables.py` | `VERSION` and `FORMAT_REGISTRY` (format → accepted extensions / folder acceptance) |
| `src/jimmy/jimmy_cli.py` | argparse CLI; console script entry point (`jimmy = jimmy.jimmy_cli:main`) |
| `src/jimmy/jimmy_tui.py` | Textual TUI (feature subset, beta) |
| `src/jimmy/converter.py` | `BaseConverter` (abstract: `convert()`, `convert_note()`, postprocessing, empty-note pruning) + `DefaultConverter` (pandoc-based catch-all) |
| `src/jimmy/intermediate_format.py` | `Notebook`, `Note`, `Tag`, `Resource`, `NoteLink` dataclasses; tag normalization; frontmatter variants (`futo`/`joplin`/`obsidian`/`qownnotes`/`dendron`) |
| `src/jimmy/common.py` | `Config`, `safe_path()` (Windows-safe filenames), archive extraction (zip/tar), md5 dedup, stats, `catch_all_exceptions()` decorator |
| `src/jimmy/filters.py` | include/exclude notes and tags via `fnmatch` |
| `src/jimmy/writer.py` | `PathDeterminer` + `FilesystemWriter` (two-pass write, link resolution, relative path quoting) |
| `src/jimmy/formats/` | One module per supported app (~42 converters, e.g. `evernote.py`, `notion.py`, `bear.py`) |
| `src/jimmy/md_lib/` | Shared helpers: `convert.py` (pandoc wrapper: `markup_to_markdown`, `html_to_markdown`, `PANDOC_INPUT_FORMAT_MAP`), `links.py`, `tags.py`, `tables.py`, `html_filter.py`, plus format-specific parsers (`eml.py`, `evernote.py`, `zim.py`, ...) |
| `test/` | pytest suites (`test_convert.py`, `test_filters.py`, `test_html_filter.py`, `test_intermediate_format.py`), `smoke-test.bats` (against built binary) |
| `docs/` | MkDocs/zensical site; per-format pages in `docs/formats/`; contributing guides in `docs/contributing/` |
| `jimmy.spec` | PyInstaller spec for the standalone binaries |
| `download_binaries.py` | Downloads pandoc (+ `one2html`) into `bin/` |
| `lint.sh` | Full lint chain (ruff, mypy, pylint) |

## Commands

All commands use `uv` (it manages the `.venv` automatically).

```bash
# setup (dev)
uv sync --group dev
uv run download_binaries.py          # downloads pandoc/one2html into bin/
git submodule update --init          # test/data (jimmy-test-data repo)

# run tests (pytest config lives in pyproject.toml:
# testpaths src/ + test/*.py, --doctest-modules enabled)
uv run pytest --capture=no --numprocesses=auto
uv run pytest test/test_convert.py -k bear     # single format

# lint (exactly what CI runs)
./lint.sh        # ruff check; ruff check --select I; mypy src; pylint src

# run jimmy locally
uv run jimmy cli path/to/input --format evernote --frontmatter joplin
uv run jimmy tui

# build standalone binary
uv sync --group build
uv run pyinstaller jimmy.spec        # → dist/jimmy*

# docs (zensical/mkdocs)
uv sync --group docs
uv run zensical build --clean        # CI uses this; serve locally with: uv run zensical serve
```

CI workflows (`.github/workflows/`): `lint.yml` (`./lint.sh`), `tests.yml`
(pytest + submodule + `JIMMY_TEST_PASSWORD`), `build.yml` (PyInstaller on
windows/ubuntu-22.04/arm/macos + bats smoke test), `docs.yml` (GitHub Pages).
Releases trigger on `v*` tags.

## Tests

- `test/test_convert.py`: end-to-end, parameterized per format. Converts input from
  `test/data/test_data/<format>/test_N/` into `tmp_output/<format>/test_N` and compares
  the full tree against `test/data/reference_data/<format>/test_N`.
- `test/data` is a **git submodule** (`marph91/jimmy-test-data`). Missing data → tests
  *skip*, not fail. New formats usually need new test data added to that repo.
- Encrypted test cases need env var `JIMMY_TEST_PASSWORD` (they skip without it);
  some others have passwords hardcoded in `test_convert.py` `setUp`.
- Doctests run automatically (pytest `--doctest-modules` over `src/`); add `>>>`
  examples for utility functions.
- Tests are unittest-style + `parameterized`, executed via pytest (also with `pytest-xdist`).

## Onboarding Notes for Agents

### Adding a new format (most common task)

1. Create `src/jimmy/formats/<app>.py`:
   `class Converter(converter.BaseConverter)` implementing `convert(self, file_or_folder)`
   (build notebook/note tree) and `convert_note(...)`.
   Decorate `convert_note` with `@common.catch_all_exceptions()` — it cannot be
   inherited from the abstract method.
2. Register in `src/jimmy/variables.py` → `FORMAT_REGISTRY` (accepted extensions,
   `accept_folder`).
3. Register in `src/jimmy/main.py` → lazy import + `match config.format` case.
4. Provide an example file and add a parameterized entry in `test/test_convert.py`
   (test data goes into the `jimmy-test-data` submodule repo).
5. Lint: `./lint.sh`.
6. Document in `docs/formats/<app>.md` and add the page to `mkdocs.yml` nav
   (keep the list alphabetical).
7. Reference: the "good example commit" linked in `docs/contributing/contributing.md`;
   simple example: `formats/bear.py` (delegates to textbundle), full example:
   `formats/evernote.py`.

### Conventions and gotchas

- **Reproducibility over performance**: always iterate with `sorted()`
  (e.g. `sorted(file_or_folder.iterdir())`) — required by `docs/contributing/development_considerations.md`.
- Version lives in `src/jimmy/variables.py` (`VERSION`); hatchling reads it from there.
- Note bodies are converted to Markdown early. Internal links/resources become
  `imf.NoteLink` / `imf.Resource` with `original_text` placeholders that the writer
  replaces at write time.
- Format modules are lazily imported in `main.py` to avoid loading all dependencies.
- Check `formats/` and `md_lib/` before writing new helpers — many converters reuse
  others (bear→textbundle, md_lib has per-format parsers already).
- Sanitize any user-provided title/filename with `common.safe_path()`; use
  `common.unique_title()` for missing titles.
- Remove empty notebooks/notes before export
  (`remove_empty_notebooks()` / `remove_empty_notes()`).
- `pandoc` is expected in `bin/` (`main.add_binaries_to_path()` prepends it to PATH).
- Log via `logging.getLogger("jimmy")` (`self.logger` in converters); per-note
  failures must not crash the whole conversion (that's what `catch_all_exceptions` is for).
- `docs/contributing/more_note_apps.md` lists candidate apps that are not supported yet,
  including export instructions.
- Untracked noise in the repo (`build/`, `dist/`, `site/`, `tmp/`, `tmp_output/`,
  `jimmy.log`, vendored AppImage) is local build/test output — don't commit it.
