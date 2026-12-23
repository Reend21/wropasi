# Wropasi Project Rules

1. **Post-Feature Code Review:** Whenever you finish implementing a feature or change in the `wropasi` project, always re-read and verify the code you wrote (check logic, edge cases, Pango markup escaping, `po/tr.po` + `.mo` translations, and run verification tests).
2. **TODO.md Synchronization:** After completing a feature, update `TODO.md` according to its legend (`[ !STABLE! ]`, `[ ¡UNSTABLE¡ ]`, `[ NEXT ]`, `[ LATER ]`, `[ ^DEPRECATED^ ]`):
   - If the feature is already listed in `TODO.md`, update its status tag and wording accordingly.
   - If the feature is not listed in `TODO.md`, add it under the appropriate section with its current status tag.
   - Never alter the layout/structure of `TODO.md`; only maintain ordering as `stable` > `next` > `later`.
3. **Concise Responses:** Keep responses brief and to the point to save tokens; avoid unnecessary explanations or repetition.
4. **Clean Workspace:** Do not leave temporary scripts, logs, or test artifacts inside the repository; clean up any temporary files when done.
5. **README.md Synchronization:** When a new PM (package manager) handler is added, update the relevant section in `README.md` to document the new support.
