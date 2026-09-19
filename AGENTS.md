# AGENTS.md

## What this repo is
DYS-fr is an offline French text corrector for dyslexic readers: a Streamlit UI over LanguageTool, spaCy and an optional local LLM, shipped as a self-installing Windows launcher.

## Version 2 in progress (branch `v2`)
Version 2 replaces the Streamlit app with a desktop window (`pywebview`), a French-only LanguageTool and an optional `llama-server`. The rest of this file describes 0.1 until its code is retired.
- New code lives in `src/dysfr/` (package `dysfr`), `ui/`, `packaging/v2/`, `bench/` and `tests/v2/`. Everything hangs from `src/dysfr/contracts.py`, mirrored in `ui/contracts.js`; the canonical examples are in `contracts/fixtures/`.
- `src/dysfr/core/` and `contracts.py` import only the standard library. The engine returns `Edit`s, never strings; the corrected text is always `render(text, edits)`.
- Python counts codepoints and JavaScript counts UTF-16 units. Only the bridge converts between them.
- Test: `python -m pytest tests/v2 -q` and `node --test`. `pyproject.toml` sets the import path: never `pip install -e` into the shared `.venv`.
- Work in a worktree on branch `w/<agent>`; `v2` stays checked out nowhere, because `board.py land` pushes to it. Heavy assets are read from `DYSFR_ASSETS` (`resources/` in the main copy), read-only.
- Never start Java through the `java` on the `PATH`: it leaves orphan processes. Use the real `java.exe`.

## Tooling
- Python 3.11 in a repo-root `.venv`. `pyproject.toml` covers version 2 only; 0.1 dependencies are pinned across layered requirements files:
  - `requirements-base.txt` — app runtime (Streamlit, spaCy, LanguageTool client)
  - `requirements-hybrid.txt` — base + local LLM (`llama_cpp_python`, `ollama`)
  - `requirements-dev.txt` — hybrid + pytest
  - `requirements-build.txt` — PyInstaller, build only
- LanguageTool needs a Java 17+ runtime; spaCy needs `fr_core_news_md`. Both are fetched by the helpers in `scripts/`.
- No linter, formatter, typechecker or CI is configured. Don't introduce one as a side effect of another change.

## Commands
- Run: `python runner.py` — starts the LanguageTool server, then Streamlit on http://localhost:8501
- Test: `pytest tests/ -v -s` — per-file and per-case targets in [docs/Running_Tests.md](docs/Running_Tests.md)
- Setup: [docs/installation.md](docs/installation.md)
- Windows build: [docs/windows_distribution.md](docs/windows_distribution.md) — `build.ps1 -Channel installer` is the client artifact; `-Channel portable` is the legacy downloader. Use the documented invocation; don't invent flags
- Release steps: [docs/windows_release_checklist.md](docs/windows_release_checklist.md)

## Layout
- `src/improvers/` — correction engines (`lt_improver`, `llm_improver`, `ollama_improver`) behind `base.Improver`
- `src/guardrails/` — entity masking, and the final gate every correction passes (`policy.py`)
- `src/qa/` — QA corpus, metrics and runner; excluded from the packaged build
- `src/runtime/` — launcher, single-instance manager, LanguageTool process supervision (used by the packaged build)
- `src/ui/` — Streamlit layout; all user-facing French strings live in `content.py`
- `packaging/windows/` — PyInstaller spec, component packager, C bootstrap, Inno Setup script
- `resources/` — downloaded assets (LanguageTool jar, spaCy model, GGUF). Never commit them.
- `app.py` is the Streamlit entrypoint; `preapp.py` is an earlier POC, not the app.

## Rules that matter
- **Read [docs/business-rules.md](docs/business-rules.md) before changing correction behaviour.**
  It catalogues all 71 documented rules against their real implementation status. Open
  defects and pending decisions are in [docs/TODO.md](docs/TODO.md). The conception
  documents in `docs/archive/` are historical intent, not requirements.
- **No new information.** A correction may fix orthography, accents, punctuation and segmentation; it must never add entities, numbers, dates or paraphrase, nor drop a word the user wrote. Two layers enforce it: per-replacement guards on LanguageTool suggestions (`src/improvers/lt_improver.py`), and the final gate `should_accept_correction` (`src/guardrails/policy.py`), which all three improvers call. When a hybrid-mode output fails, the improver falls back to light mode's correction.
- **Measure guard changes, in both directions.** A guard that blocks an invention usually also refuses a legitimate fix somewhere. Run `python -m src.qa.runner` (needs LanguageTool) before and after, and check that H3 stays 0; the corpus has caught what review missed.
- `LT_DEBUG_FILTER=1` traces every filtering decision. It is off by default because the trace quotes the user's text, and the packaged build logs stdout to disk.
- The runtime must work fully offline once assets are installed, and the correction path never touches the network. The one deliberate exception is the in-app model download (`src/services/model_downloader.py`), which is a user-initiated UI action; do not "fix" it back out.
- User-facing text is French. Add new strings to `src/ui/content.py`.
- `config.yaml` selects the engine (`improver: lt | hybrid`) and holds paths and ports. Read it instead of hardcoding.

## Navigation
If a subdirectory gains its own `AGENTS.md`, read it before working there.

## Skills
- `accessibility` — the UI exists for dyslexia accessibility; use it when touching `src/ui/`
- `adr-drafting` — record architectural decisions as ADRs under `docs/`
- `documentation`, `python-code-quality` — available externally, not repo-local
