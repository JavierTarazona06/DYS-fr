# DYS-fr

DYS-fr corrects French text for people with dyslexia. It is a Windows program that works without Internet: the text never leaves the computer.

It fixes the form (spelling, accents, agreements, words cut or joined in the wrong place) and never the content. It does not add a word, delete one, or touch a figure, a date, a link or a name. When it is not sure, it asks.

> **Status.** Version 2 is being finished on the branch `v2`. There is no public installer yet: see [docs/TODO.md](docs/TODO.md). Version 0.1 (Streamlit) is the tag `v1-final`.

## For the person who writes

[**Guide DYS-fr.pdf**](docs/guide/Guide%20DYS-fr.pdf): install, write, correct, choose and copy, in five steps and four pages, in French.

- **Correct**: the corrected text appears next to the original. A solid line marks what was changed; a dashed line and a «?» mark what DYS-fr is not sure about.
- **Choose**: clicking a marked word explains the change in one short sentence, and offers other words or keeping your own.
- **Remember**: «Ne plus jamais corriger» keeps a word, such as a first name, in a personal dictionary.
- **Listen** to the corrected text with a French voice of Windows, and **copy** it.
- **Read comfortably**: four colour themes, one of them high contrast; three reading fonts and Verdana; size of the text; space between lines, letters and words. Everything works with the keyboard.
- **Minou**, a cat, says in one sentence what to do next. Its glasses, hat and coat can be changed, and «Calme» stops it moving.

It needs Windows 10 (1809 or later) or 11, 64 bits. It installs without an administrator, and nothing else has to be installed before.

## How well it corrects

Measured on 28 December 2026 with `python -m bench` and the real engine. The sentences were written by agents imitating the mistakes, not by people with dyslexia: they compare versions and are no clinical measure.

| | 0.1 | Version 2 |
|---|---|---|
| Wrong words left in 24 realistic sentences (103 wrong) | 53 | 23 |
| Wrong words left in 30 texts nobody tuned for (100 wrong) | 48 | 27 |
| Harmful changes applied without asking | 58 of the first 80 | 0 of 260 |
| Correct texts changed, of 104 | 4 | 0 |
| Words added or deleted in all the texts of the bench | 3 | 0 |
| One or two sentences, p95 | about 3 s | 0.21 s |
| Installer | 572 MB | 122 MB |

The first correction has no artificial intelligence in it. From the settings, a person can download one that runs on the same computer (Gemma 4 E2B, a download of 2.8 GB, about 2 GB of free memory): it reads the text again, sentence by sentence, and leaves about half of the mistakes that the first correction missed. It is off by default ([ADR-004](docs/adr/ADR-004-P4.md)).

## For developers

```powershell
$env:PYTHONPATH = "src"
python -m dysfr                 # the window; needs pywebview, Java 17+ and LanguageTool
python -m pytest tests/v2 -q    # Python tests
node --test                     # JavaScript tests
```

What each one needs is in [docs/development.md](docs/development.md).

### Where to read

| You want to | Read |
|---|---|
| Set up, run, test, measure or package | [docs/development.md](docs/development.md) |
| Understand how a text travels, and where to change something | [docs/architecture.md](docs/architecture.md) |
| Know what the product promises, and what holds today | [docs/business-rules.md](docs/business-rules.md) |
| Know what is missing | [docs/TODO.md](docs/TODO.md) |
| Hand it to somebody | [docs/release-checklist.md](docs/release-checklist.md), [packaging/v2/windows/README.md](packaging/v2/windows/README.md) |
| See what was measured on the packaged program | [docs/audit-2.0.md](docs/audit-2.0.md) |
| Know why it is made this way | the window ([ADR-001](docs/adr/ADR-001-P1.md)), the engine ([ADR-002](docs/adr/ADR-002-P2.md)), the exam of the guard ([ADR-003](docs/adr/ADR-003-P3.md)), the AI ([ADR-004](docs/adr/ADR-004-P4.md)), the page ([ADR-005](docs/adr/ADR-005-page.md)) |
| Work on it as a coding agent | [AGENTS.md](AGENTS.md) |
| Look into version 0.1 | [docs/archive/](docs/archive/README.md) |

## How it is made

```text
DYS-fr.exe (Python)
  window     pywebview over WebView2, the Edge that Windows already has ── ui/
  service    one correction at a time; the newest text wins
  core       proposals → apply, doubt or refuse → corrected text
  engine     LanguageTool, only French, on its own small Java, at 127.0.0.1
  AI         Gemma 4 E2B on llama-server, at 127.0.0.1; only if the person downloads it
```
