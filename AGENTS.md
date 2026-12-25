# Wropasi Project Rules

## Output & Behavior

- Be extremely concise. Output code/diffs only; skip explanations, intros, and summaries unless asked.
- Think briefly. Use minimal reasoning steps for straightforward edits.
- Never rewrite entire files for small changes; apply surgical, targeted edits.
- If a fix fails twice, stop immediately, state the root cause in 2 sentences, and ask before retrying.

## File & Search Discipline

- Never read entire large files (>200 lines) at once; read specific line ranges or grep for exact symbols first.
- Do not re-read files you just edited unless verifying external changes.
- Ignore `__pycache__/`, `*.pyc`, `.venv/`, `build/`, `dist/`, `.git/`, and binary/asset directories.
- Do not scan the whole repo when file paths are already provided.

## Shell & Logs

- Pipe verbose command outputs through `| tail -n 30` to avoid context flooding.
- Run non-interactive commands only.

## Project Workflow & Context

- **Stack:** Python, GTK4, Libadwaita (`gtk-prototype/src/wropasi.py`)
- **Verification:** After edits, verify logic, edge cases, and Pango markup escaping (`GLib.markup_escape_text`). If strings changed, update `po/tr.po` and compile `.mo` via `msgfmt`, then run tests.
- **Docs Sync:**
  - After completing a distinct feature, update `TODO.md` (`[ !STABLE! ]`, `[ ¡UNSTABLE¡ ]`, `[ NEXT ]`, `[ LATER ]`, `[ ^DEPRECATED^ ]`) preserving its exact layout and `stable > next > later` order.
  - When adding a new package manager (PM) handler, document it in `README.md`.
  - When adding a new handler, add corresponding test scenarios to `_TEST_SCENARIOS` in `app/src/wropasi/app.py` so the handler is testable from both the GUI test scenario launcher and the `--test` CLI (cover at least compatible and incompatible/missing-PM cases).
- **Clean Workspace:** Remove any temporary scripts, logs, or test artifacts before finishing.
