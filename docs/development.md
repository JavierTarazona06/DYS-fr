# Development

Everything here is for Windows. Commands are PowerShell, from the root of the repository. How the program is put together, and where to change what, is in [architecture.md](architecture.md).

## Set up

1. Python 3.11 or 3.12, a Java 17 or later, and Node 22 or later. Node is only for the JavaScript tests and the guide: the program does not use it.
2. A virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install "pywebview>=5.3,<7" pytest==9.0.1
   ```

3. LanguageTool, unpacked in `resources/languagetool/` (the folder with `languagetool-server.jar`). `python scripts/download_languagetool.py` downloads the latest snapshot and replaces what is there; unpacked, it takes about 400 MB. The measures of this repository use 6.8-SNAPSHOT.
4. Where things are, if they are not where the code looks for them:

   ```powershell
   $env:DYSFR_JAVA = "D:/jdk/bin/java.exe"      # by default, C:/Program Files/Java/jdk-25/bin/java.exe
   $env:DYSFR_MAIN = (Get-Location).Path        # for tools/dev_lt.py and the fast gate
   ```

Never use the `java` of the `PATH`: it is a launcher that leaves the real process alive.

What each thing needs in its Python:

| To | Packages | Besides |
|---|---|---|
| Correct without a window (`python -m dysfr --headless`, `python -m bench`) | none | Java and LanguageTool |
| Open the window, or take the pictures of the guide | `pywebview` | Java and LanguageTool |
| Run the tests | `pytest` | see [what is skipped](#what-is-skipped) |
| `build.py freeze` | `pywebview`, `pyinstaller==6.18.0`, `pyinstaller-hooks-contrib>=2025.8,<2026.0` | the engine, already built |
| `build.py installer` | none | Inno Setup 6.3 or later |

## Run

```powershell
$env:PYTHONPATH = "src"
python -m dysfr                              # the real window
python -m dysfr --headless                   # no window: JSON lines on stdin and stdout
node tests/v2/ui/browser.mjs                 # the page alone, at http://127.0.0.1:8199/, for any browser

$env:DYSFR_FAKE = "1"; python -m dysfr       # the window without Java; it only knows a few words
Remove-Item Env:DYSFR_FAKE                   # back to the real engine
```

The page alone uses `ui/bridge.fake.js`, which knows the same few words.

Only one DYS-fr 2 opens at a time, and the installed one counts. If it is open, `python -m dysfr` brings it to the front and ends. Close it, or give yours another name with `DYSFR_INSTANCE`.

What the program reads:

| Variable | What for |
|---|---|
| `DYSFR_ASSETS` | folder that holds `languagetool/`; by default `resources/` |
| `DYSFR_JAVA` | the `java.exe` to use |
| `DYSFR_ENGINE` | a packaged engine (`jre/`, `lt/` and maybe `llama/`) instead of the two above. The packaged program finds its own |
| `DYSFR_LT_URL` | borrow a LanguageTool that is already running, such as the one of `python tools/dev_lt.py start` |
| `DYSFR_DATA` | folder for the settings, the dictionary and the AI model; from source, `build/v2/data` |
| `DYSFR_LLAMA` | the `llama-server.exe` that runs the optional AI; the official build or the one inside Ollama. Without it the window does not offer the AI |
| `DYSFR_FAKE` | any value: no engine. The packaged program ignores it |
| `DYSFR_DEBUG` | any value: the window opens with its developer tools |
| `DYSFR_INSTANCE` | another name for the single instance, so that this window and an open DYS-fr do not see each other |

What only the tests and the tools read. The defaults of these three are paths of the computer where version 2 was made: on any other, set the ones you need.

| Variable | What for |
|---|---|
| `DYSFR_MAIN` | the repository, for `tools/dev_lt.py`: it takes LanguageTool from its `resources/` and keeps its log in its `agent-logs/`, which must not be committed |
| `DYSFR_WEBVIEW_PYTHON` | the `python.exe` with `pywebview` that opens the real window in `tests/v2/app/test_window.py` |
| `DYSFR_BOARD` | the folder where `bench/reserved_score.py` writes down each run of the sealed exam |

`tools/board.py` and `tools/make_worktrees.py` are the task board and the worktrees of the agents that built version 2 at the same time; nothing else needs them.

## Test

| What | Command |
|---|---|
| Everything in Python | `python -m pytest tests/v2 -q` |
| Without its own Java, real windows or packaging | `python -m pytest tests/v2 -q -m "not slow"` |
| JavaScript | `node --test`, or `npm test`, which only looks in `tests/v2/` |
| The page in a real Edge | `node tests/v2/ui/keyboard.browser.mjs`, and also `ai`, `changes`, `comfort`, `editor` and `minou` |
| All of those in a row | `node --test --test-concurrency=1 "tests/v2/ui/*.browser.mjs"` |
| The real window | `$env:DYSFR_WEBVIEW_PYTHON = (Get-Command python).Source; python -m pytest tests/v2/app/test_window.py -q` |
| What has to pass before joining anything | `python tools/gate_fast.py` |

The fast gate runs the Python tests that are not slow, the JavaScript ones, a check that the core imports only the standard library, and twelve sentences through the real corrector. For those it starts a shared LanguageTool at `http://127.0.0.1:18081` and leaves it running, as two of the Python tests do. `python tools/dev_lt.py status` looks at it and `stop` ends it.

The tours in Edge need nothing but Node and Edge: the page talks to its stand-in, without Python or Java.

With a test installer in `dist/v2/`, the slow tests install it and remove it. That one test fails, without touching anything, if a test build is already in use in this account.

### What is skipped

| If this is missing | Then |
|---|---|
| LanguageTool or Java | the tests with the real engine are skipped: some in `tests/v2/app/test_union.py`, `tests/v2/lt/test_server.py` and `tests/v2/lt/test_slim.py`, which wants a whole JDK, with `jlink`. Without LanguageTool, all of `tests/v2/lt/test_lexicon.py` too. The fast gate fails, because of its twelve sentences |
| the shared LanguageTool, because nobody started it | one test of `tests/v2/lt/test_proposer.py` is skipped |
| the Python of `DYSFR_WEBVIEW_PYTHON` | the test of the real window is skipped |
| `dist/v2/DYS-fr/`, or the test installer in `dist/v2/` | its test in `tests/v2/packaging/` is skipped |
| Edge | the tours fail. They are not part of `pytest` nor of `node --test` |

`python -m pytest tests/v2 -q -rs` says what was skipped and why.

## Measure the corrections

```powershell
python -m bench --pipeline dysfr.app.build:ready                                     # the seven files of texts
python -m bench --pipeline dysfr.app.build:ready --pairs trampas arreglos            # only the known pairs
python -m bench --pipeline dysfr.app.build:ready --cases dev realista --details      # text by text
python -m bench --pipeline dysfr.app.build:with_ai --ai                              # with the optional AI
python -m bench.perf                                                                 # time and memory
python -m bench.audit --app dist/v2/DYS-fr/DYS-fr.exe                                # privacy of the packaged program
```

- Without `--pipeline`, the bench measures the stand-in. `--out <file>` saves the result.
- To have texts and pairs in one file, name both: `--cases` with the texts and `--pairs` with the pairs.
- The AI runs on the processor: about 1.4 s for each sentence it reads. It needs `DYSFR_LLAMA`, and the model in `models/` of the data folder, where the button of the window leaves it.
- `bench.perf --app <DYS-fr.exe>` measures a packaged program, and `--openings 5` only its start.

The corpus is described in [bench/cases/README.md](../bench/cases/README.md), the saved results in [bench/results/README.md](../bench/results/README.md) and the exam of the guard in [ADR-003](adr/ADR-003-P3.md). Save a run before a change and compare it afterwards: a rule that blocks harm usually refuses something legitimate too.

## Package

See [packaging/v2/windows/README.md](../packaging/v2/windows/README.md) for the steps and [release-checklist.md](release-checklist.md) before handing anything to a client. While developing, build the installer with `--test`: a real one uses the settings of the DYS-fr installed on the computer.

## The guide and the other PDFs

`docs/guide/guide.html` is the source of the guide. After a change in the window, take the pictures again and print:

```powershell
python docs/guide/shots.py
node docs/guide/build.mjs
```

The first command opens the real window for a few seconds, with settings of its own, and writes seven files in `docs/guide/img/`: six pictures and `minou.svg`. It needs what the window needs (`pywebview`, Java and LanguageTool) and Node. Close DYS-fr before: with one already open it takes no picture and still says «ok». The optional AI does not run; its picture only shows how it is offered.

The second command only needs Edge. It prints all the PDFs of the repository from their HTML, among them the guide and the privacy page (`docs/guide/confidentialite.html`).
