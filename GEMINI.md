# Wropasi Project Rules

1. **Post-Feature Code Review:** Whenever you finish implementing a feature or change in the `wropasi` project, always re-read and verify the code you wrote (check logic, edge cases, Pango markup escaping, `po/tr.po` + `.mo` translations, and run verification tests).
2. **TODO.md Synchronization:** After completing a feature, update `TODO.md` according to its legend (`[ !STABLE! ]`, `[ ¡UNSTABLE¡ ]`, `[ NEXT ]`, `[ LATER ]`, `[ ^DEPRECATED^ ]`):
   - If the feature is already listed in `TODO.md`, update its status tag and wording accordingly.
   - If the feature is not listed in `TODO.md`, add it under the appropriate section with its current status tag.
