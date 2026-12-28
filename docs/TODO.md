# TODO

What is missing in version 2. The queue of 0.1 is in [archive/TODO-0.1.md](archive/TODO-0.1.md): what is not repeated here is fixed, replaced or gone with its code.

When something is finished, delete it here and update its row in [business-rules.md](business-rules.md).

## Before publishing 2.0

| # | What | Why it waits |
|---|---|---|
| P-2 | Choose a `LICENSE`, and ship the notices still missing: Python, pywebview and what it needs, and the MPL 2.0 of the French dictionary. Those of LanguageTool, Java, llama.cpp and the fonts travel already. Gemma 4 (Apache 2.0) is downloaded by each person | A decision of the authors |
| P-3 | Sign the program and the installer | A decision and a payment. Without it, Windows shows a warning, which the guide explains |
| P-4 | The whole [release checklist](release-checklist.md) | A clean machine. The present installer has not been run, and no public one (without `--test`) ever has |
| P-5 | The version without `.dev`, and build again. The guide already says `DYS-fr-2.0.0-Setup.exe` | The day it is published |
| P-6 | The authors read the privacy page (`guide/confidentialite.html`) and the report for the client | Nobody gets them before |

## Decisions of the user

- **U-1. Sentences that are too long** (C2, C10, H6). Version 2 never cuts them. It could point them out without touching them.
- **U-3. Tell the client what is not as promised.** The model (D3): Mistral, with Gemma 3 as a second choice, is now Gemma 4 E2B, optional. Rephrasing: version 2 only corrects. The signature (P-3). The report for the client says the three; this stays until the authors send it.
- **U-4. «tu» or «vous».** The page and the guide say «tu»; the installer and the label of the text box («Votre texte») say «vous».
- **U-5. The original words, struck through in the text.** The option to show them is gone, as in the design of the author: each one is in the card of its word ([ADR-005](adr/ADR-005-page.md)). It can come back.

## Corrections

All of them happened on 2026-12-29 with the real engine. C-2 to C-8 were also tried with the AI: where it helps, the entry says so.

- **C-1. In Fidèle, «Je sui» is only offered**: «sui» is in the dictionary, because of «sui generis». `_mends_unknown_word` in `core/pipeline.py` could count very rare words as unknown, as the guard already does.
- **C-2. The number of «l'».** «La pomme, nous l'avon mangéée» → «nous l'avons mangées»: nothing in the sentence is plural. The AI puts it right.
- **C-3. «ki» before a verb.** «Il m'a di ki vien demin» → «Il m'a dit qui viens demain»: it wanted «qu'il vient». «C'est Paul ki vien» → «qui viens», which the AI puts right.
- **C-4. A town that is also a common word.** «bordeaux» and «paris» keep their small letter; only the AI offers the capital. «lyon» and «marseille» get their capital.
- **C-5. «ou» → «où».** «La maison ou il habite» is corrected; «Le restaurant ou on mange» and «Tu habites ou ?» are only offered.
- **C-6. «Je suis contant»** is neither corrected nor offered. «contant» exists, and the words that sound alike are only looked for when the one written does not.
- **C-7. «Mon frer»** → «Mon fret»: a wrong word that exists, applied without asking, and the AI leaves it.
- **C-8. A synonym is offered.** In «Je suis très contant de te voir», «vraiment» for «très» (rule `TRES` of LanguageTool). It is never applied.
- **C-9. «parsqu'il pleut»** is not corrected: the card offers «presqu'île».

## Defects of the program and its tests

- **T-1. The test build and the real one cannot be open at the same time.** The program uses one name for both (`platform/instance.py`).
- **T-2. `tests/v2/app/test_window.py`** has the Python of one computer by default. On any other, set `DYSFR_WEBVIEW_PYTHON`, or it is skipped.
- **T-3. What uninstalling leaves behind.** Even with «Oui», `%TEMP%\dysfr-lt.properties`, which has no text of the person (`engines/lt/server.py`). Installed for all the users, it neither asks nor deletes the data (`IsAdminInstallMode` in `installer.iss`). The privacy page says both.

## To be checked

- **V-2. A modest computer**: 8 GB of RAM, 4 cores. All the times are from a fast one.
- **V-3. Screen readers**: NVDA and Narrator. Names, roles and order have been looked at; nobody has listened to them.
- **V-4. Windows 10 without WebView2.**
- **V-5. People with dyslexia** (H7), and anybody with the guide alone. No text of the bench was written by one.
- **V-6. Each new WebView2.** It updates itself, and what keeps its sign-in off is not documented by Microsoft. `smoke_test_v2.py` says if it comes back ([ADR-001](adr/ADR-001-P1.md)). Tried with 159.0.4402.78.
- **V-7. The download of the AI**, 2.8 GB from its button, start to end. It has only been tried against a local server (`tests/v2/llm/test_download.py`).
- **V-8. From opening to the first correction**, on a quiet computer: the last two medians were 12.3 and 11.7 s, and the limit is 12 ([audit](audit-2.0.md)).
