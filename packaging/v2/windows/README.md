# Windows packaging of DYS-fr 2

```text
../engine/build_engine.py --jdk <JDK>   build/v2/engine/            Java and LanguageTool, only French
../engine/verify_engine.py <engine>     fails if it answers anything different from the whole LanguageTool
build.py freeze                         dist/v2/DYS-fr/             PyInstaller plus the engine
smoke_test_v2.py <folder> [model]       corrects without and with the window; checks processes and connections
build.py installer --test               dist/v2/DYS-fr-prueba-<version>-Setup.exe
install_test.py [setup [model]]         installs, upgrades and removes the test build next to somebody else's files
build.py installer                      dist/v2/DYS-fr-<version>-Setup.exe
```

- `freeze` needs a Python with `pywebview` and `PyInstaller` ([versions](../../../docs/development.md#set-up)); the rest only needs the standard library and Inno Setup 6.3 or later. Nothing is downloaded.
- **A public build needs Eclipse Temurin 21.** Build the engine with `--release`, which refuses any other JDK. `build.py installer` also refuses a bundle whose Java may not be distributed; `--test` accepts it.
- `verify_engine.py` runs the two engines one after the other, about 4 minutes each. `--every 8` takes a sample, in about a minute. `--java` is the `java.exe` for the whole LanguageTool, by default the JDK 25. Its reasons and results are in [ADR-002](../../../docs/adr/ADR-002-P2.md).
- `freeze` stops if the engine is not whole, or if something that must not travel slips into the bundle (Streamlit, pyarrow, spaCy, a second Java…): the list is `FORBIDDEN` in `build.py`.

## What `--test` changes

It makes another product, «DYS-fr prueba», with its own AppId, install folder and data folder (`%LOCALAPPDATA%\DYS-fr prueba`), and it does not offer to remove version 0.1. **On a computer that somebody uses, install only this one.** A real build writes in the settings of the DYS-fr already there. `install_test.py` refuses any installer without «prueba» in its name, and stops if a test build is already in use.

The program inside is the same, and only one window opens at a time: with a real DYS-fr 2 open, the test one brings it to the front instead of opening.

## What may travel inside

- `build/v2/vendor/MicrosoftEdgeWebview2Setup.exe`: if it exists, the installer runs it when WebView2 is missing. Without it, the installer offers to open Microsoft's page.
- `build/v2/vendor/llama/`: if it holds the official build of llama.cpp for the processor, unpacked and complete, `llama-server.exe`, its libraries and their licences travel in `engine/llama/` and the window offers the optional AI. The model never travels. `freeze` asks `llama.exe`, of the same build, for the licences, and stops without them.

## The optional model in the tests

With a second argument, the `.gguf` of the AI, `smoke_test_v2.py` and `install_test.py` also turn the AI on from the settings, wait for a better correction, turn it off and look for the text in the files. The file must have the name that the download gives it, `gemma-4-E2B-it-Q4_0.gguf`. The bundle must carry `llama/`.

## The windows

They are the ones of the design, with Minou, drawn inside Inno Setup: nothing else runs, and there is no library to carry.

| File | What it has |
|---|---|
| `look.iss` | how things are drawn: colours, letters, cards, buttons, pictures. It knows nothing of DYS-fr |
| `screens.iss` | what each window says, and in which order the uninstaller shows them |
| `art/` | the pictures and the font. `art/make.mjs` draws them again from `ui/minou.js`, and `art/font.py` converts Lexend |

- **They are real buttons and boxes of Windows**, only painted by us: the keyboard, the screen reader and the scale of the screen work as in any other window. With high contrast, the colours are the ones of Windows.
- **If the drawings cannot be loaded, the plain windows of Inno Setup appear** and everything still installs. The reason is in the log.
- **«Tout le monde»** starts the installer again as an administrator, and the first window waits hidden. If the person refuses, it is still there. From the command line it is `/ALLUSERS`. A silent update of a copy installed for everybody needs it too: without it, Setup installs another copy for that account.
- **The uninstaller starts itself again** with `/SILENT /WINDOWS`, because Inno Setup shows its own boxes in any other case. `/SILENT` and `/VERYSILENT` without `/WINDOWS` ask nothing and keep the data, unless `/PURGEDATA` says otherwise.
- The boxes that Inno Setup shows by itself (choose a folder, not enough space, the folder already exists) are still the ones of Windows, with our words.

Tried with Inno Setup 6.7.3. To look for buttons that blink, record the screen itself: `PrintWindow` makes the window paint again and hides them.

## What the installer leaves alone

It works per user, without an administrator. It never removes `{app}` as a whole: the uninstaller follows its own log, and an upgrade deletes only what the previous `installed-files.txt` lists. Settings, dictionary and model stay unless the person says otherwise.
