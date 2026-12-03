# Release checklist

What has to be true before an installer reaches a client. Nothing of this has been done for 2.0 yet; test builds (`--test`) do not count.

## Before building

- [ ] The JDK is Eclipse Temurin 21. The one of Oracle may not be distributed, and `build.py installer` refuses it.
- [ ] `python packaging/v2/engine/build_engine.py --release --jdk <Temurin>`, then `verify_engine.py build/v2/engine`: no difference with the whole LanguageTool.
- [ ] The version of `pyproject.toml` has no `.dev`, and it is the one named in the [guide](guide/guide.html).
- [ ] `python -m pytest tests/v2 -q`, `node --test` and the four `*.browser.mjs` tours pass.
- [ ] The bench: 0 of 104 in `limpio`, 0 of 260 in `trampas`, and no file worse than `bench/results/e1/base.json`.
- [ ] `LICENSE` exists, and the notices of LanguageTool, Java, Python and pywebview travel with the program.

## The build

`build.py` puts the WebView2 setup in the installer if it finds it in `build/v2/vendor/MicrosoftEdgeWebview2Setup.exe`. Both installers must come from the same `freeze`: only the `--test` one can be tried on a computer that has DYS-fr.

- [ ] `build.py freeze` and `build.py installer`; note size and SHA-256.
- [ ] `smoke_test_v2.py` over the frozen folder, with the newest WebView2, and `install_test.py` over the `--test` build.
- [ ] Signed, or the client has been told about the warning of SmartScreen. The guide explains it.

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

## With people

- [ ] Somebody who has not seen DYS-fr installs it and corrects a text with the guide alone.
- [ ] A screen reader (NVDA and Narrator): write, correct, decide on a word, copy.
- [ ] 6 to 8 people with dyslexia (rule H7).
