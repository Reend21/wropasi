# Contributing to wropasi

Thanks for taking the time to contribute. This guide covers the basic workflow and conventions used in this repository.

## Ways to Contribute

- Report bugs on the issues page of the repository, fill the form and send it.
- Suggest features or support for additional package formats.
- Improve translations & strings in our weblate page. (Soon).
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
6. Update `README.md`, `README/readmeTr.md`, and `TODO.md` for your changes.

## Translations

Do translations on our weblate page: (soon)

## Pull Request Checklist

- Changes are focused and keep existing code style.
- Dynamic text interpolated into Pango markup is escaped with `escape_markup()` or `GLib.markup_escape_text()`.
- No temporary files, logs, or debug artifacts are left in the repository.
- Unit tests pass (`python3 -m unittest discover -s app/tests -v`).
- Relevant docs (`README.md`, `README/readmeTr.md`, `TODO.md`) are updated if behavior or supported formats changed.

## Large Language Model (AI) Usage Disclosure

I did use LLM (AI) models for this project. So of course you can also use AI models for contribution. But please watch out for these when you contributing with assist of an AI model:

- Please tell me which AI model and Interface did you use so i can add it on the README.md. This is just for reference and this will not going to change my mind for your contrbution.
- Don't use generative AI models and don't contribute contents created with generative AI.
- Don't directly translate or add strings to the project with an AI model. I always prefer human-made strings. And if you're going to, Review it carefully, check for the context and change the strings that looks like "sloppy" or very formal.
- Be sure that your AI model read the TODO.md and CONTRIBUTE.md file before writing any code.
- also i'm gay.