# Windows packaging of DYS-fr 2

```text
../engine/build_engine.py  build/v2/engine/                         Java and LanguageTool, only French, ~1 min
build.py freeze            dist/v2/DYS-fr/                          PyInstaller plus the engine, ~40 s
build.py installer --test  dist/v2/DYS-fr-prueba-<version>-Setup.exe
build.py installer         dist/v2/DYS-fr-<version>-Setup.exe
smoke_test_v2.py <folder>  corrects without and with the window, checks processes and connections
install_test.py            installs, upgrades and removes the test build next to somebody else's files
```

- `freeze` needs a Python with `pywebview` and `PyInstaller`; the rest only needs the standard library and Inno Setup 6.3+. Nothing is downloaded.
- **Test with `--test` builds only.** They have their own AppId, folder, data folder and mutex. A real build shares its identity with the DYS-fr the user has installed, and `install_test.py` refuses it.
- The installer works per user, without an administrator. It never removes `{app}` as a whole: the uninstaller follows its own log, and an upgrade deletes only what the previous `installed-files.txt` lists.
- If `build/v2/vendor/MicrosoftEdgeWebview2Setup.exe` exists, it travels inside and installs WebView2 when it is missing. Without it, the user is sent to Microsoft's page.
- If `build/v2/vendor/llama/` holds the official build of llama.cpp for the processor, `llama-server.exe` and its libraries travel in `engine/llama/` and the window offers the optional AI. The model never travels.
- **A public build needs Eclipse Temurin 21.** `build.py installer` refuses a bundle whose Java may not be distributed; `--test` accepts it.
- The build stops if a retired dependency (Streamlit, pyarrow, spaCy, a full Java…) slips into the bundle.
