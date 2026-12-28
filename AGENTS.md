# AGENTS.md

## What this repo is
DYS-fr 2 is an offline French corrector for dyslexic writers: a `pywebview` window over a Python core and a French-only LanguageTool, with an optional local AI, shipped as a per-user Windows installer. Version 0.1 (Streamlit, spaCy, Mistral) is the tag `v1-final`; nothing of its code is left here. Its documents are in `docs/archive/`: history, not requirements.

## Commands
- Run: `$env:PYTHONPATH="src"; python -m dysfr` (`--headless`: JSON lines on stdin and stdout)
- Python tests: `python -m pytest tests/v2 -q`; without the slow ones, add `-m "not slow"`
- JavaScript tests: `node --test`; the tours with a real Edge: `node tests/v2/ui/<name>.browser.mjs`
- Fast gate, under 45 s: `python tools/gate_fast.py`
- Quality of the corrections: `python -m bench --pipeline dysfr.app.build:ready`
- Everything else (set up, package, release): [docs/development.md](docs/development.md)
- How a text travels, the threads, and where to change what: [docs/architecture.md](docs/architecture.md)

## Layout
- `src/dysfr/contracts.py`: the types everything hangs from, mirrored in `ui/contracts.js`; canonical examples in `contracts/fixtures/`
- `src/dysfr/core/`: pure text logic. `guards.py` decides, `pipeline.py` orders the steps, `reasons.py` explains
- `src/dysfr/engines/lt/`: LanguageTool as a `Proposer`, and the French lexicon. `engines/llm/` is the optional local AI (Gemma 4 E2B), off until the person downloads it and turns it on ([ADR-004](docs/adr/ADR-004-P4.md))
- `src/dysfr/app/`: window, service, settings, bridge API; `build.py` puts the pieces together
- `src/dysfr/platform/`: Windows only (job object, single instance)
- `ui/`: HTML, CSS and ES modules. No dependencies, no bundler, no image files: Minou is drawn by `ui/minou.js` ([ADR-005](docs/adr/ADR-005-page.md))
- `bench/`: corpus and measures; `packaging/v2/`: engine, program and installer; `docs/guide/`: the French guide and privacy page, printed to PDF
- `resources/`: downloaded assets. Never commit them

## Rules that matter
- **No new information.** A correction fixes the form; it never adds a word, deletes one, or changes figures, names, negation or who does what. The engine returns `Edit`s, `judge_all` says apply, doubt or refuse, and the corrected text is always `render(text, edits)`. Never build it another way.
- **Read [docs/business-rules.md](docs/business-rules.md) before changing what is corrected**, and update its row when the change is in.
- **Measure in both directions.** Run the bench before and after: `limpio` must stay at 0 changed texts, `trampas` at 0 applied, and no file may get worse. Do not tune with `test`. Do not open `bench/cases/reservado/`: whoever has seen it can no longer be examined with it ([ADR-003](docs/adr/ADR-003-P3.md)).
- **The text of the person is never written**: not in logs, not in settings, not in an exception message that reaches a log.
- **No network.** Only `127.0.0.1`, except the download of the AI model that the person starts (`app/models.py`). WebView2 is kept offline by `OFFLINE` in `app/window.py`; do not remove it.
- `core/` and `contracts.py` import only the standard library. The gate checks it.
- Python counts codepoints and JavaScript UTF-16 units. `result_to_wire` in `contracts.py` converts, just before a result leaves for the window; nobody else does.
- What the person reads is French, in short sentences that say «tu», without grammar terms. A new reason in the guard needs its sentence in `core/reasons.py`; a test fails otherwise.
- Never start the `java` of the `PATH`: it leaves orphan processes. Use the real `java.exe` (`DYSFR_JAVA`).

## Environment
- Python 3.11 or 3.12. `pyproject.toml` sets the import path for the tests: never `pip install -e` into a shared `.venv`.
- The `DYSFR_*` variables (which Java, a borrowed LanguageTool, no engine at all…) are in [docs/development.md](docs/development.md#run).
- From source, settings go to `build/v2/data`, never to those of the installed program.
- No linter, formatter, type checker or CI is configured. Don't introduce one as a side effect of another change.

## Skills
- `accessibility`: use it when touching `ui/`
- `adr-drafting`: record architectural decisions in `docs/adr/`
