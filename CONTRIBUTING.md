# Contributing to Inkflow

Thanks for your interest! Issues, bug reports, ideas and pull requests are
welcome.

## Ground rules

1. **Gates in code, not prose.** If a workflow step is required, enforce it in
   the toolkit with a clear `BLOCKED` reason — not in a document the model
   might forget.
2. **Honesty over capability.** A real `UNAVAILABLE` beats a fake success.
   Never add demand predictions, rank-to-sales conversions or unattended
   account actions.
3. **Stdlib first.** Core features must run on a bare Python 3.11+. Optional
   renderers (reportlab, python-docx) are imported lazily and reported as
   unavailable when missing.

## Development

```sh
python -m unittest discover -s skills/inkflow/scripts -p "test_*.py" -v
python skills/inkflow/scripts/inkflow.py doctor
```

- Every change must keep the 18-test suite green on Linux, Windows and macOS
  (CI enforces this).
- Add tests for every new gate or mutation.
- Never break existing workspaces: stored data stays readable forever.

## Pull requests

Small, focused PRs with a clear rationale. Describe what gate, record or
export you changed and why. By contributing you agree your work is licensed
under the MIT license.
