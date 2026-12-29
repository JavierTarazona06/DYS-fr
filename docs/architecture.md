# Architecture

How version 2 is put together, for whoever opens the repository for the first time. The rules the product must keep are in [business-rules.md](business-rules.md), how to run, test and package it in [development.md](development.md), and the reasons behind the large choices in the ADRs: [the window](adr/ADR-001-P1.md), [the engine](adr/ADR-002-P2.md), [the guard](adr/ADR-003-P3.md), [local AI](adr/ADR-004-P4.md) and [the page](adr/ADR-005-page.md).

DYS-fr is one Windows program. A Python process opens a window with a local web page and starts LanguageTool, and the AI if the person turned it on, as child processes. Nothing leaves the computer except the download of the AI model, when the person asks for it.

## The path of a text

```
ui/app.js      the person presses «Corriger»
   │  {request_id, revision, text, level}
ui/bridge.js ─► app/api.py ─► app/service.py          answers «accepted» at once
                                   │  thread «corrections»
                              core/pipeline.py        cuts the text into passages
                                   ├─ engines/lt/     LanguageTool proposes edits
                                   ├─ core/guards.py  judge_all: apply, doubt or refuse each one
                                   └─ core/render.py  text + edits = corrected text
                                   │  Result
ui/session.js ◄─ ui/bridge.js ◄─ app/window.py        event «result», positions in UTF-16
   │
ui/changes.js  draws the marks and the card of each word

               then, if the AI is on: thread «ai», engines/llm/, one more «result» per improved sentence
```

1. **The page** sends the text with a `request_id` and a `revision`, the number of the version of the text. `ui/session.js` keeps the text, the correction on screen and what the person decided. It does not touch the page, so it is tested without a browser.
2. **The bridge** (`ui/bridge.js`) only forwards calls and hands out events. In an ordinary browser it uses `ui/bridge.fake.js`, so the page can be worked on without Python.
3. **`Api`** (`app/api.py`) has one public method for each call. A correction does not come back as its return value: it arrives later as an event.
4. **`CorePipeline`** (`core/pipeline.py`) asks LanguageTool twice, the second time over the sentences already corrected, because one mistake can hide another. It chooses among the suggestions by sound (`core/choice.py`).
5. **The proposers** (`engines/lt/`, `engines/llm/`) only propose an `Edit`: from here to there, this replacement. The AI writes a whole sentence, and `core/align.py` turns it into edits.
6. **The guard** (`judge_all` in `core/guards.py`) gives each edit a verdict. An applied edit changes the text, a doubt is shown as a question, and a refused one is only counted. At the level «Fidèle», an applied edit that touches a word that exists becomes a doubt. No edit is applied on its own without passing here, whoever proposed it.
7. **The text shown is always `render(text, edits)`**. It exists in Python and in `ui/contracts.js`, and the page never takes a corrected text already written.

**Positions.** Python counts Unicode codepoints and JavaScript counts UTF-16 units. They differ after an emoji. `result_to_wire` in `contracts.py` converts them just before a result leaves for the window. LanguageTool also answers in UTF-16, and `engines/lt/matches.py` converts that on the way in. The page never sends positions to Python.

## The pieces

| Folder | What it holds | May import |
|---|---|---|
| `src/dysfr/contracts.py` | `Edit`, `Result`, `Verdict`, the default settings, the format of the events | the standard library |
| `src/dysfr/core/` | cutting, guard, alignment, rendering, the sentences that give a reason | `contracts.py` and the standard library |
| `src/dysfr/engines/` | LanguageTool and `llama-server`: starting them, asking them, reading the answer | `core/`, `contracts.py`, `platform/` |
| `src/dysfr/platform/` | what only exists on Windows: one instance, children that die with their parent | |
| `src/dysfr/app/` | window, calls, threads, settings, AI model. `app/build.py` puts the pieces together | all of the above |
| `ui/` | the page | nothing from outside the folder |

`tools/gate_fast.py` fails if `core/` or `contracts.py` import anything else. `ui/contracts.js` is the mirror of `contracts.py`, and both are tested against the same examples, in `contracts/fixtures/`. `src/dysfr/fakes.py` has a stand-in for each piece.

`python -m dysfr --headless` is the same application without a window: one JSON call per line in, events out.

## Processes and threads

| Process | Notes |
|---|---|
| `DYS-fr.exe` (Python) | A second launch brings the first window to the front and ends |
| WebView2 | Draws the page. It cannot resolve names, so it does not reach the network |
| `java.exe` | LanguageTool, on a random port of 127.0.0.1. One request at a time |
| `llama-server.exe` | Only with the AI on. Random port and key, on the processor. It leaves the memory after some minutes without work and comes back with the next text |

Inside Python, the window has the main thread and each call from the page runs in its own. `app/service.py` adds three: `corrections`, `ai`, and `prepare`, which starts the engines while the window is still opening. A text sent before Java is ready waits for it.

**The newest text wins.** While the person types, `ui/session.js` raises the revision and the page cancels the request it had made. A newer request takes the place of the one that was waiting. A correction already in LanguageTool is not interrupted: it ends and its result is dropped. The AI stops at the next sentence, and a new text never waits for it. The page checks again, and ignores a result with another `request_id` or `revision`.

**What the person decided stays.** A second result can arrive for the same text, from the AI or after pressing «Corriger» again. A word the person already answered keeps that answer, and proposals that touch it are dropped. The answer is forgotten when the person rewrites the word or starts a new text. If a card is open when the result arrives, the page redraws after it closes. The cases are in `tests/v2/ui/session.test.js`.

## When something fails

| What fails | What happens |
|---|---|
| LanguageTool does not start, or dies | The window opens anyway. The correction is tried once more, with a new process if the old one died. If it fails again, the page says so and the text does not change |
| One passage of a long text | The result is `partial`: the other passages are corrected and the page says that a part could not be checked |
| The AI: not enough free memory, too slow, a crash | The first correction stays on the screen and the next text tries again. If it had begun to read, the page says that it could not finish |
| The download of the model is cut | The part already downloaded is kept and continued. The file gets its name only after its size and SHA-256 match |
| An error nobody expected | The result is `failed` and the text does not change. Only the traceback is logged, never the text |
| The window is closed | `app/window.py` stops Java and `llama-server` and leaves |
| The program is killed | Windows ends the children: they belong to a job object (`platform/job.py`) |

## What is stored

In `%LOCALAPPDATA%\DYS-fr` for the installed program and in `build/v2/data` from source (`app/paths.py`).

| Name | Content |
|---|---|
| `settings.json` | Preferences, and what Minou wears. A value that makes no sense is ignored, and the others stay |
| `dictionary.txt` | The words the person asked to keep, one per line |
| `models/` | The AI model, if it was downloaded |
| `webview/` | The profile of WebView2, in InPrivate mode |

No text of the person is saved, neither what they write nor its correction. There is no log file: the messages of `logging` go to the console, and the installed program has none.

## To change something

| To change | Look at | What checks it |
|---|---|---|
| A reason of the guard | The key in `core/guards.py` or `core/grammar.py`, its French sentence in `core/reasons.py` | `tests/v2/core/test_reasons.py`: no key without a sentence. `tests/v2/core/test_guards.py` and the bench: no new harm |
| What is accepted from LanguageTool | `engines/lt/matches.py`; `engines/lt/heard.py` for words written as they sound; `core/choice.py` for the order | `tests/v2/lt/test_proposer.py`, `tests/v2/lt/test_heard.py`, `tests/v2/core/test_grammar_and_choice.py` |
| A setting | `DEFAULT_SETTINGS` in `contracts.py` and `ui/contracts.js`, its values in `app/settings.py`, its control in `ui/index.html` and `ui/comfort.js` | `tests/v2/contracts/test_contracts.py`: same defaults on both sides. `tests/v2/app/test_settings.py` |
| A reading theme | `ui/styles/themes.css`, `THEMES` in `ui/comfort.js`, its icon in `ui/drawing.js`, the city in `ui/minou.js`, `CHOICES` in `app/settings.py`, `BACKGROUNDS` in `app/window.py` | `tests/v2/ui/comfort.test.js` measures the contrast of the themes in its list: add the new one there. `tests/v2/app/test_window.py` |
| Clothing for Minou | The drawing and `WARDROBE` in `ui/minou.js`, the same name in `CHOICES` of `app/settings.py` | `tests/v2/ui/minou.test.js`: same wardrobe in Python, every combination drawn |
| A sentence the person reads | The file in `ui/` that shows it; `ui/mascot.js` for what Minou says; `ui/index.html` for the fixed ones; `core/reasons.py` for the reasons | The tests that quote it |
| A call from the page to Python | `app/api.py`, `BRIDGE_CALLS` in `ui/contracts.js`, its stand-in in `ui/bridge.fake.js` | `tests/v2/contracts/contracts.test.js` checks the stand-in. Nothing compares the list with `Api` |
| A field of `Edit` or `Result` | `contracts.py` and `ui/contracts.js`: optional, with a default value | `contracts/fixtures/`, from both languages |
| The AI model, or what it is told | `GEMMA` in `app/models.py`, the instructions in `engines/llm/proposer.py`, how it starts in `engines/llm/server.py` | `tests/v2/app/test_models.py`, and the measurements of [ADR-004](adr/ADR-004-P4.md) again |
| How the windows of the installer look, or what they say | `packaging/v2/windows/look.iss`, `packaging/v2/windows/screens.iss`, `packaging/v2/windows/art/` | `tests/v2/packaging/test_installer.py`, and by eye |
| What the installer carries | `packaging/v2/windows/build.py`, `packaging/v2/windows/dysfr.spec`, `packaging/v2/windows/installer.iss` | `tests/v2/packaging/test_freeze.py`, `tests/v2/packaging/test_installer.py` |
| What the engine contains | `packaging/v2/engine/build_engine.py` | `packaging/v2/engine/verify_engine.py`, `tests/v2/lt/test_slim.py` |
| What may use the network | `OFFLINE` in `app/window.py`, `engines/llm/download.py` | `tests/v2/app/test_offline.py`, `packaging/v2/windows/smoke_test_v2.py` |
