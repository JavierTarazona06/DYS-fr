# TODO

What is missing in version 2. The queue of 0.1, with its whole history, is in [archive/TODO-0.1.md](archive/TODO-0.1.md); the last section says what became of it.

When something is finished, delete it here and update its row in [business-rules.md](business-rules.md).

## Before publishing 2.0

| # | What | Why it waits |
|---|---|---|
| P-2 | Choose a `LICENSE`, and ship the notices of LanguageTool (LGPL), its dictionary (MPL 2.0), Java, Python and pywebview | A decision of the authors |
| P-3 | Sign the program and the installer | A decision and a payment. Without it, Windows shows a warning, which the guide explains |
| P-4 | The whole [release checklist](release-checklist.md) | A clean machine. The installer without `--test` has been built, with Temurin 21, the fonts and the WebView2 setup inside, but never run: the computers of the project have 0.1 installed |
| P-5 | The version without `.dev`, and build again | The day it is published |

## Decisions of the user

- **U-1. Sentences that are too long** (C2, C10, H6). Version 2 never cuts them. It could point them out without touching them, which keeps the promise of adding nothing.
- **U-2. The conditions of Gemma.** Google's Gemma Terms of Use are not an open licence: they forbid some uses and have to reach whoever receives the model. DYS-fr does not ship it, it links to it and names the conditions before the download. The authors decide whether that is enough.
- **U-3. Tell the client about D3.** The proposal promised Mistral, and Gemma as a second choice. Only Gemma stays, optional and off by default.

## Corrections

Found with the real engine on 2026-12-28.

- **C-1. In Fidèle, «Je sui» is only offered.** That level promises to correct the words that do not exist, and «sui» is in the dictionary, because of «sui generis». `_mends_unknown_word` in `core/pipeline.py` could count very rare words as unknown, as the guard already does.
- **C-2. The number of «l'».** «Nous l'avon mangéée» → «Nous l'avons mangées»: nothing in the sentence is plural.
- **C-3. «ki» before a verb.** «Il m'a di ki vien demin» → «Il m'a dit qui viens demain»: it wanted «qu'il vient».
- **C-4. A town in small letters.** «jhabite a bordeaux» → «J'habite à bordeaux», with the small letter and without a doubt.
- **C-5. «ou» → «où»** cannot be told apart without understanding the sentence. Known since the plan.
- **C-6. «Je suis contant»** is neither corrected nor offered. «contant» exists, so LanguageTool does not report it, and the words that sound alike are only looked for when the one written does not exist. Found by the user.
- **C-7. «Mon frer»** → «Mon fret», and the AI does not change it to «frère». A wrong word that exists, applied without asking.

## To be checked

- **V-2. A modest computer**: 8 GB of RAM, 4 cores. All the times are from a fast one.
- **V-3. Screen readers**: NVDA and Narrator. Names, roles and order have been looked at; nobody has listened to them.
- **V-4. Windows 10 without WebView2.**
- **V-6. Each new WebView2.** It updates itself, and what keeps its sign-in off is not documented by Microsoft. `smoke_test_v2.py` says if it comes back ([ADR-001](adr/ADR-001-P1.md)). Tried with 159.0.4402.78.
- **V-5. People with dyslexia** (H7). No text of the bench was written by one.
- **V-7. The AI with its final files.** It was measured with the Gemma and the `llama-server` of Ollama. The official build of llama.cpp and the file of `ggml-org` have to pass the same bench ([release checklist](release-checklist.md)).

## What became of the queue of 0.1

| 0.1 | In version 2 |
|---|---|
| TODO-4, 5, 7, 8 (settings of Mistral and Ollama) | Gone with their code |
| TODO-11 (neighbouring words rewritten into nonsense) | Fixed: «montrré commen» → «montré comment» |
| TODO-16 (a capital after a blank) | Fixed |
| TODO-18 (a one-letter word added) | Fixed: «Il fiat chaud» is not touched |
| TODO-19 (capitals the user wrote) | Fixed: «Luer fille» → «Leur fille», and «avon» is no longer a brand. What is left is C-2 |
| TODO-20 (80 % with one set of texts only) | Replaced by the bench, which compares with the correct text (H4) |
| REL-1 to REL-5 | Replaced by the release checklist |
| E1, E4, C10, C11, G1, H8, H10, H11 | Built; C10 in part |
| C2, H6, H7 | Still open, above |
