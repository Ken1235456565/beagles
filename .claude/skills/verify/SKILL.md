---
name: verify
description: Run the project's fast checks (make check) before a commit or when asked to verify the repo.
---
1. Run `make check`.
2. If it fails, report the failing checks and fix the cause. Never edit expected results, recordings,
   official files or predictions to make it pass; those need a human.
3. Commit only when it passes.
