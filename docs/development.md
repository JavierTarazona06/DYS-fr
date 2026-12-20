# Development

Everything here is for Windows. Commands are PowerShell, from the root of the repository.

## Set up

1. Python 3.11 or 3.12, Node 22 or later (only for the tests) and a Java 17 or later.
2. A virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install "pywebview>=5.3,<7" pytest==9.0.1 psutil==7.1.3
   ```

3. LanguageTool, unpacked in `resources/languagetool/` (the folder with `languagetool-server.jar`). `python scripts/download_languagetool.py` downloads the current snapshot, about 400 MB. The measures of this repository use 6.8-SNAPSHOT.

If Java is not in `C:/Program Files/Java/jdk-25`, say where: `$env:DYSFR_JAVA = "D:/jdk/bin/java.exe"`. Never the `java` of the `PATH`: it is a launcher that leaves the real process alive.

## Run

```powershell
$env:PYTHONPATH = "src"
python -m dysfr                              # the real window
$env:DYSFR_FAKE = "1"; python -m dysfr       # the window without Java; it only knows a few words
python -m http.server -d ui 8000             # the page alone, in a browser, with the same few words
```

| Variable | What for |
|---|---|
| `DYSFR_ASSETS` | folder that holds `languagetool/`; by default `resources/` |
| `DYSFR_JAVA` | the `java.exe` to use |
| `DYSFR_ENGINE` | a packaged engine (`jre/` and `lt/`) instead of the two above |
| `DYSFR_LT_URL` | borrow a LanguageTool that is already running, such as the one of `python tools/dev_lt.py start` |
| `DYSFR_DATA` | folder for the settings; from source, `build/v2/data` |
| `DYSFR_LLAMA` | the `llama-server.exe` that runs the optional AI; the official build or the one inside Ollama. Without it the window does not offer the AI |
| `DYSFR_FAKE` | no engine |
| `DYSFR_DEBUG` | developer tools of the window (F12) |

## Test

| What | Command |
|---|---|
| Everything in Python | `python -m pytest tests/v2 -q` |
| Without its own Java, real windows or packaging | `python -m pytest tests/v2 -q -m "not slow"` |
| JavaScript | `node --test` |
| The page in a real Edge, with the keyboard | `node tests/v2/ui/keyboard.browser.mjs`, and also `ai`, `changes`, `comfort`, `editor` and `minou` |
| The real window | `python tests/v2/app/window_tour.py` |
| What has to pass before joining anything | `python tools/gate_fast.py` |

The tests that need LanguageTool are skipped when the shared one is not running.

## Measure the corrections

```powershell
python -m bench --pipeline dysfr.app.build:ready
python -m bench --pipeline dysfr.app.build:ready --pairs trampas arreglos
python -m bench --pipeline dysfr.app.build:ready --cases dev realista --details
python -m bench.perf
python -m bench --pipeline dysfr.app.build:with_ai --ai
```

The last one measures the optional AI, on the processor: about 1.4 s for each sentence it reads. The model has to be in `models/` of the data folder, where the button of the window leaves it.

The corpus is described in [bench/cases/README.md](../bench/cases/README.md) and the exam of the guard in [ADR-003](adr/ADR-003-P3.md). Save a run before a change and compare it afterwards: a rule that blocks harm usually refuses something legitimate too.

## Package

See [packaging/v2/windows/README.md](../packaging/v2/windows/README.md) for the steps and [release-checklist.md](release-checklist.md) before handing anything to a client. While developing, build with `--test`: a real build shares its identity with the DYS-fr installed on the computer.

## The user guide

`docs/guide/guide.html` is the source. After a change in the window, take the pictures again and print:

```powershell
python docs/guide/shots.py
node docs/guide/build.mjs
```

The first command opens the real window for a few seconds, with its own settings.
