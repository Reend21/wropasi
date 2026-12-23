# Contributing to wropasi

Thanks for taking the time to contribute. This guide covers the basic workflow and conventions used in this repository.

## Ways to Contribute

- Report bugs with clear reproduction steps, your distro name, desktop environment, and `wropasi --diagnose` output.
- Suggest features or support for additional package formats.
- Improve translations in `po/` (currently Turkish `po/tr.po`).
- Fix bugs or add package format handlers via pull requests.

## Development Setup

Prerequisites:
- Python 3.10+
- GTK 4 and Libadwaita
- PyGObject
- `xdg-utils` (`xdg-mime`)
- `gettext` (`msgfmt`, `xgettext`) for translation changes

Clone the repository and run tests without installing:

```bash
git clone https://github.com/Reend21/wropasi.git
cd wropasi
PYTHONPATH=app/src python3 -m unittest discover -s app/tests -v
```

To test UI dialogs without creating real package files:

```bash
PYTHONPATH=app/src python3 -m wropasi --test list
PYTHONPATH=app/src python3 -m wropasi --test <scenario-id>
```

To test desktop and MIME integration locally:

```bash
PYTHONPATH=app/src python3 -m wropasi --install
```

Remove the local installation with:

```bash
wropasi --uninstall
```

## Project Structure

- `app/src/wropasi/app.py` - CLI entry point, package dialog window, and dashboard app lifecycle.
- `app/src/wropasi/dashboard.py` - Dashboard window (System, Tools, Settings, About).
- `app/src/wropasi/tray.py` - System tray integration (StatusNotifierItem + DBusMenu).
- `app/src/wropasi/system.py` - System probing, MIME registration, settings, and shared helpers.
- `app/src/wropasi/handlers/` - Package format handlers (`base.py` and one module per format).
- `app/src/wropasi/constants.py` - App ID, version, MIME list, and desktop/MIME templates.
- `app/data/` - Static `.desktop` and `.mime.xml` files for packaging.
- `app/tests/` - Unit tests.
- `po/` - Translation templates and `.po` files.

## Adding a Package Format Handler

1. Create a new handler module under `app/src/wropasi/handlers/` inheriting from `BaseFormatHandler` or `NativeFormatHandler`.
2. Register the handler in `app/src/wropasi/handlers/__init__.py`.
3. Add its MIME type and XML definition to `app/src/wropasi/constants.py` and `app/data/io.github.wropasi.mime.xml` (and `app/data/io.github.wropasi.desktop`).
4. Add a test scenario in `_TEST_SCENARIOS` inside `app/src/wropasi/app.py` and unit tests in `app/tests/test_handlers.py`.
5. Update `po/POTFILES.in`, `po/tr.po`, and recompile the `.mo` file.
6. Update `README.md`, `README/readmeTr.md`, and `TODO.md`.

## Translations

When adding or changing user-facing strings wrapped in `_()`:

1. Update `po/tr.po`.
2. Compile and check the catalog:

```bash
msgfmt --check --statistics -o app/src/wropasi/locale/tr/LC_MESSAGES/io.github.wropasi.mo po/tr.po
```

Make sure there are no fuzzy or missing entries left before opening a pull request.

## Pull Request Checklist

- Changes are focused and keep existing code style.
- Dynamic text interpolated into Pango markup is escaped with `escape_markup()` or `GLib.markup_escape_text()`.
- No temporary files, logs, or debug artifacts are left in the repository.
- Unit tests pass (`python3 -m unittest discover -s app/tests -v`).
- Relevant docs (`README.md`, `README/readmeTr.md`, `TODO.md`) are updated if behavior or supported formats changed.
