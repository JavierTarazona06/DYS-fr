# Release checklist

What has to be true before an installer reaches a client. Nothing of this is done for 2.0 yet: test builds (`--test`) do not count. The scripts are in [packaging/v2/windows/](../packaging/v2/windows/README.md).

## Before building

- [ ] The JDK is Eclipse Temurin 21: `build.py installer` refuses the one of Oracle.
- [ ] `python packaging/v2/engine/build_engine.py --release --jdk <Temurin>`, then `python packaging/v2/engine/verify_engine.py build/v2/engine`: no difference with the whole LanguageTool.
- [ ] The version of `pyproject.toml` has no `.dev`, and it is the one named in the [guide](guide/guide.html).
- [ ] `python -m pytest tests/v2 -q -rs`, `node --test` and the `*.browser.mjs` tours pass.
- [ ] The bench: 0 of 104 in `limpio`, 0 of 260 in `trampas` (`--pairs trampas arreglos`), and no file worse than `bench/results/e1/base.json`.
- [ ] `LICENSE` exists, and the notices still missing travel with the program ([TODO](TODO.md), P-2). `engine/llama/LICENSES.txt` has the ones of llama.cpp.
- [ ] The guide and the privacy page: new pictures (`docs/guide/shots.py`), both PDFs printed again (`docs/guide/build.mjs`) and read by the authors.

## The build

The WebView2 setup and `llama-server` only travel if they are in `build/v2/vendor/`; without the second, the AI is not offered. Both installers come from the same `freeze`: only the `--test` one can be tried on a computer that has DYS-fr.

- [ ] `build.py freeze`, `build.py installer --test` and `build.py installer`; note size and SHA-256. `build-manifest.json` says `ai: true` and `distributable: true`.
- [ ] `smoke_test_v2.py dist/v2/DYS-fr`, with the newest WebView2, and `install_test.py`, which takes the `--test` build.
- [ ] `python -m bench.audit <test installer>`: the times, the memory and the privacy of [the audit](audit-2.0.md).
- [ ] Signed, or the client knows about the warning of SmartScreen, which the guide explains.

## On a clean machine

- [ ] Windows 11, standard user: no question for an administrator.
- [ ] Windows 10 without WebView2: the installer explains what to do, and afterwards DYS-fr opens.
- [ ] No network: it installs, opens and corrects.
- [ ] A user folder with accents and spaces.
- [ ] Over 0.1: it offers to remove it, and text size and line spacing survive.
- [ ] Over the previous 2.x, with a file of somebody else in the folder: the file stays.
- [ ] Window ready to write in 3 s or less, first correction in 12 s or less.
- [ ] Nothing of DYS-fr is running after closing it, or after ending it from the Task Manager.
- [ ] A sentence written only for this test appears in no file of the disk.
- [ ] Uninstalling asks about settings and dictionary, and keeps them by default.

## The optional AI

- [ ] `python -m bench --pipeline dysfr.app.build:with_ai --ai` with the `llama-server.exe` and the model that people will get: 0 words added, 0 of 104 in `limpio`, no file worse than without the AI.
- [ ] From the button, with the real file of 2.8 GB: the download ends, stops and goes on; the box turns the AI on and off, and off gives the memory back.
- [ ] With less than 2.2 GB of free memory, the window says so and the first correction still works.
- [ ] No connection other than the download the person started, and none while the AI reads.
- [ ] `smoke_test_v2.py <folder> <model.gguf>`, or the same second argument in `install_test.py`: off at first, on from the settings, better after reading, off again, and the text in no file.

## With people

- [ ] Somebody who has not seen DYS-fr installs it and corrects a text with the guide alone.
- [ ] A screen reader (NVDA and Narrator): write, correct, decide on a word, copy.
- [ ] 6 to 8 people with dyslexia (rule H7).
